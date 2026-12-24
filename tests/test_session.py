from __future__ import annotations

import cv2
import numpy as np
import pytest
from cryptography.fernet import InvalidToken

from video_watermark.cli import generate_qr, main
from video_watermark.final_watermark import FinalVideoWatermark, calc_nc
from video_watermark.session import (
    InvalidSessionError,
    create_key,
    load_session,
    save_session,
)


def _write_demo_video(path: str) -> None:
    width, height, fps = 1280, 720, 30
    writer = cv2.VideoWriter(
        path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    x = np.linspace(20, 220, width, dtype=np.float32)
    y = np.linspace(30, 210, height, dtype=np.float32)
    for _ in range(4):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:, :, 0] = np.clip(x[None, :] + y[:, None] * 0.25, 0, 255)
        frame[:, :, 1] = np.clip(x[None, :] * 0.4 + y[:, None], 0, 255)
        frame[:, :, 2] = np.clip(240 - x[None, :] * 0.5 - y[:, None] * 0.3, 0, 255)
        cv2.circle(frame, (220, 240), 100, (40, 180, 220), -1)
        writer.write(frame)
    writer.release()


def test_encrypted_session_supports_fresh_instance_extraction(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    _write_demo_video("input.mp4")
    watermark = generate_qr("Open Source Watermark Demo", size=128)

    system = FinalVideoWatermark(alpha=0.1, block_size=4, k=4)
    embedded = system.embed_video(
        "input.mp4", "marked.mp4", watermark, embed_ratio=1.0
    )
    assert embedded == 4
    save_session(system, "demo.wmsession", "demo.wmkey")

    fresh = load_session("demo.wmsession", "demo.wmkey")
    extracted = fresh.extract_video("marked.mp4")
    assert extracted is not None
    assert extracted.shape == watermark.shape
    assert calc_nc(watermark, extracted) >= 0.8

    decoded, points, _ = cv2.QRCodeDetector().detectAndDecode(extracted)
    assert points is not None
    assert decoded == "Open Source Watermark Demo"


def test_session_rejects_wrong_key(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _write_demo_video("input.mp4")
    watermark = generate_qr("Wrong Key Test", size=128)
    system = FinalVideoWatermark(alpha=0.1, block_size=4, k=4)
    system.embed_video(
        "input.mp4", "marked.mp4", watermark, embed_ratio=1.0
    )
    save_session(system, "demo.wmsession", "correct.wmkey")
    create_key("wrong.wmkey", overwrite=True)
    with pytest.raises(InvalidToken):
        load_session("demo.wmsession", "wrong.wmkey")


def _save_minimal_session(tmp_path):
    """Save a valid session without embedding a video (fast fixture)."""
    system = FinalVideoWatermark(alpha=0.1, block_size=4, k=4)
    system.watermark_shape = (128, 128)
    system.frame_data = {0: {"frame": 0}}
    system.original_S = {0: [np.ones(4), np.ones(4)]}
    session_path = tmp_path / "demo.wmsession"
    key_path = tmp_path / "demo.wmkey"
    save_session(system, session_path, key_path)
    return session_path, key_path


@pytest.mark.parametrize(
    "corrupt",
    [
        pytest.param(lambda data: data[: len(data) // 2], id="truncated"),
        pytest.param(lambda data: data[:-8] + b"AAAAAAAA", id="modified"),
        pytest.param(lambda data: b"", id="empty"),
        pytest.param(lambda data: b"not a session", id="garbage"),
    ],
)
def test_corrupted_session_raises_actionable_error(tmp_path, corrupt):
    session_path, key_path = _save_minimal_session(tmp_path)
    session_path.write_bytes(corrupt(session_path.read_bytes()))

    with pytest.raises(InvalidSessionError, match="truncated, modified or corrupted"):
        load_session(session_path, key_path)
    # Backwards compatible: existing `except InvalidToken` handlers still work,
    # but the message is no longer empty.
    with pytest.raises(InvalidToken) as excinfo:
        load_session(session_path, key_path)
    assert str(session_path) in str(excinfo.value)


def test_missing_key_file_raises_actionable_error(tmp_path):
    session_path, _ = _save_minimal_session(tmp_path)
    missing_key = tmp_path / "missing.wmkey"

    with pytest.raises(FileNotFoundError, match="Session key does not exist"):
        load_session(session_path, missing_key)


def test_invalid_key_file_raises_actionable_error(tmp_path):
    session_path, key_path = _save_minimal_session(tmp_path)
    key_path.write_bytes(b"junk")

    with pytest.raises(ValueError, match="not a valid Fernet key"):
        load_session(session_path, key_path)


def test_missing_session_file_raises_actionable_error(tmp_path):
    _, key_path = _save_minimal_session(tmp_path)

    with pytest.raises(FileNotFoundError, match="Session file does not exist"):
        load_session(tmp_path / "missing.wmsession", key_path)


@pytest.mark.parametrize("failure", ["truncated", "missing-key"])
def test_cli_extract_failure_writes_no_partial_output(tmp_path, failure):
    session_path, key_path = _save_minimal_session(tmp_path)
    if failure == "truncated":
        data = session_path.read_bytes()
        session_path.write_bytes(data[: len(data) // 2])
        expected = InvalidSessionError
    else:
        key_path = tmp_path / "missing.wmkey"
        expected = FileNotFoundError
    output_path = tmp_path / "extracted.png"

    with pytest.raises(expected):
        main(
            [
                "extract",
                str(tmp_path / "marked.mp4"),
                "--session",
                str(session_path),
                "--key",
                str(key_path),
                "--output",
                str(output_path),
            ]
        )
    assert not output_path.exists()


def test_cli_extract_failure_leaves_existing_output_untouched(tmp_path):
    session_path, key_path = _save_minimal_session(tmp_path)
    data = session_path.read_bytes()
    session_path.write_bytes(data[:-8] + b"AAAAAAAA")
    output_path = tmp_path / "extracted.png"
    output_path.write_bytes(b"previous result")

    with pytest.raises(InvalidSessionError):
        main(
            [
                "extract",
                str(tmp_path / "marked.mp4"),
                "--session",
                str(session_path),
                "--key",
                str(key_path),
                "--output",
                str(output_path),
            ]
        )
    assert output_path.read_bytes() == b"previous result"
