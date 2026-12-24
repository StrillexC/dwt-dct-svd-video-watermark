from __future__ import annotations

import cv2
import numpy as np
import pytest
from cryptography.fernet import InvalidToken

from video_watermark.cli import generate_qr
from video_watermark.final_watermark import FinalVideoWatermark, calc_nc
from video_watermark.session import create_key, load_session, save_session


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
