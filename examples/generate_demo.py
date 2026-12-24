"""Generate a small 720p synthetic video for local trials."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def create_demo_video(path: str | Path, duration: int = 3, fps: int = 30) -> None:
    width, height = 1280, 720
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    for frame_id in range(duration * fps):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:, :, 0] = np.linspace(30, 210, width, dtype=np.uint8)
        frame[:, :, 1] = np.linspace(40, 180, height, dtype=np.uint8)[:, None]
        frame[:, :, 2] = 90
        x = 120 + frame_id * 8
        cv2.circle(frame, (x % width, 360), 90, (40, 210, 230), -1)
        cv2.putText(
            frame,
            f"DEMO {frame_id:03d}",
            (40, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.4,
            (255, 255, 255),
            3,
        )
        writer.write(frame)
    writer.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", nargs="?", default="demo_input.mp4")
    parser.add_argument("--duration", type=int, default=3)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    create_demo_video(args.output, duration=args.duration, fps=args.fps)
    print(f"Created {Path(args.output).resolve()}")
