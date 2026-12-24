"""Encrypted persistence for the non-blind extraction side information."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from cryptography.fernet import Fernet, InvalidToken

from .final_watermark import FinalVideoWatermark


SESSION_FORMAT = 1


class InvalidSessionError(ValueError, InvalidToken):
    """The session file cannot be decrypted or its contents are invalid.

    Subclasses :class:`cryptography.fernet.InvalidToken` so existing
    ``except InvalidToken`` handlers keep working, while carrying an
    actionable message (a bare ``InvalidToken`` has an empty one).
    """


def create_key(key_path: str | Path, overwrite: bool = False) -> Path:
    """Create a Fernet key file if it does not exist."""
    path = Path(key_path)
    if path.exists() and not overwrite:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(Fernet.generate_key())
    return path


def _load_fernet(key_path: str | Path) -> Fernet:
    path = Path(key_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Session key does not exist: {path}. "
            "Pass the .wmkey file that was created when the session was saved."
        )
    try:
        return Fernet(path.read_bytes().strip())
    except ValueError as exc:
        raise ValueError(
            f"Session key file is not a valid Fernet key: {path}. "
            "Use the original .wmkey file created when the session was saved."
        ) from exc


def save_session(
    system: FinalVideoWatermark,
    session_path: str | Path,
    key_path: str | Path,
    *,
    overwrite_key: bool = False,
) -> Path:
    """Encrypt and save the data required for later non-blind extraction."""
    if not system.frame_data or not system.original_S:
        raise ValueError("The watermark system has no embedded frame metadata.")
    if system.watermark_shape is None:
        raise ValueError("The watermark must be preprocessed before saving a session.")

    key_file = create_key(key_path, overwrite=overwrite_key)
    fernet = _load_fernet(key_file)

    frame_ids = sorted(system.frame_data)
    header = {
        "format": SESSION_FORMAT,
        "alpha": float(system.alpha),
        "block_size": int(system.block_size),
        "k": int(system.k),
        "watermark_shape": [int(v) for v in system.watermark_shape],
        "target_dim": (
            None if getattr(system, "target_dim", None) is None else int(system.target_dim)
        ),
        "qr_version": int(getattr(system, "qr_version", 2)),
        "qr_border": int(getattr(system, "qr_border", 2)),
        "frame_ids": frame_ids,
        "frame_data": {str(fid): system.frame_data[fid] for fid in frame_ids},
    }

    arrays: dict[str, np.ndarray] = {
        "header": np.frombuffer(
            json.dumps(header, ensure_ascii=True).encode("utf-8"), dtype=np.uint8
        )
    }
    if hasattr(system, "qr_struct_mask"):
        arrays["qr_struct_mask"] = np.asarray(system.qr_struct_mask, dtype=bool)
    if hasattr(system, "qr_struct_vals"):
        arrays["qr_struct_vals"] = np.asarray(system.qr_struct_vals, dtype=np.uint8)
    if getattr(system, "original_watermark", None) is not None:
        arrays["original_watermark"] = np.asarray(
            system.original_watermark, dtype=np.uint8
        )
    for fid in frame_ids:
        arrays[f"s_{fid}"] = np.stack(
            [np.asarray(item, dtype=np.float64) for item in system.original_S[fid]],
            axis=0,
        )

    payload = io.BytesIO()
    np.savez_compressed(payload, **arrays)
    encrypted = fernet.encrypt(payload.getvalue())

    session_file = Path(session_path)
    session_file.parent.mkdir(parents=True, exist_ok=True)
    session_file.write_bytes(encrypted)
    return session_file


def load_session(
    session_path: str | Path, key_path: str | Path
) -> FinalVideoWatermark:
    """Load encrypted side information into a fresh watermark system."""
    session_file = Path(session_path)
    if not session_file.exists():
        raise FileNotFoundError(
            f"Session file does not exist: {session_file}. "
            "Pass the .wmsession file that was created when embedding."
        )

    fernet = _load_fernet(key_path)
    try:
        plain = fernet.decrypt(session_file.read_bytes())
    except InvalidToken as exc:
        raise InvalidSessionError(
            f"Could not decrypt session file: {session_file}. "
            "It may be truncated, modified or corrupted, or the key file "
            "does not match this session. Re-copy the original .wmsession "
            "file and use the .wmkey file created with it."
        ) from exc
    try:
        return _system_from_payload(plain, session_file)
    except InvalidSessionError:
        raise
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise InvalidSessionError(
            f"Session file contents are invalid or corrupted: {session_file}. "
            "Re-copy the original .wmsession file and try again."
        ) from exc


def _system_from_payload(plain: bytes, session_file: Path) -> FinalVideoWatermark:
    with np.load(io.BytesIO(plain), allow_pickle=False) as payload:
        header = json.loads(payload["header"].tobytes().decode("utf-8"))
        if header.get("format") != SESSION_FORMAT:
            raise InvalidSessionError(
                f"Unsupported session format: {header.get('format')} "
                f"in {session_file}."
            )

        system = FinalVideoWatermark(
            alpha=float(header["alpha"]),
            block_size=int(header["block_size"]),
            k=int(header["k"]),
        )
        system.watermark_shape = tuple(header["watermark_shape"])
        target_dim = header.get("target_dim")
        system.target_dim = None if target_dim is None else int(target_dim)
        system.qr_version = int(header["qr_version"])
        system.qr_border = int(header["qr_border"])
        system.frame_data = {
            int(fid): header["frame_data"][str(fid)] for fid in header["frame_ids"]
        }
        system.original_S = {
            int(fid): [
                payload[f"s_{fid}"][index].copy()
                for index in range(payload[f"s_{fid}"].shape[0])
            ]
            for fid in header["frame_ids"]
        }
        system.original_U = {fid: [] for fid in system.frame_data}
        system.original_V = {fid: [] for fid in system.frame_data}
        if "qr_struct_mask" in payload:
            system.qr_struct_mask = payload["qr_struct_mask"].copy()
        if "qr_struct_vals" in payload:
            system.qr_struct_vals = payload["qr_struct_vals"].copy()
        if "original_watermark" in payload:
            system.original_watermark = payload["original_watermark"].copy()

    return system
