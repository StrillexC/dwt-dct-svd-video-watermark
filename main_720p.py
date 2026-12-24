"""Run a reproducible 720p watermark demo with 13 simulated attacks."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
import qrcode
from PIL import Image

from video_watermark.final_watermark import (
    FinalVideoWatermark,
    calc_nc,
    calc_psnr,
)


def generate_qr(text: str, size: int = 128) -> np.ndarray:
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(text)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    image = image.convert("L").resize((size, size), Image.Resampling.NEAREST)
    return np.asarray(image)


def create_720p_video(path: str | Path, duration: int = 5, fps: int = 30) -> None:
    width, height = 1280, 720
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
    total_frames = duration * fps

    for frame_id in range(total_frames):
        progress = frame_id / total_frames
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        for y in range(height):
            red = int(80 + 40 * np.sin(progress * 4 + y / 100))
            green = int(80 + 40 * np.sin(progress * 4 + y / 100 + 2))
            blue = int(80 + 40 * np.sin(progress * 4 + y / 100 + 4))
            frame[y, :] = [blue, green, red]

        for marker in range(5):
            cx = int(width * (0.1 + 0.8 * ((progress * (marker + 1) * 0.5) % 1)))
            cy = int(height * (0.2 + 0.6 * np.sin(progress * 3 + marker)))
            radius = 30 + marker * 10
            color = (
                int(150 + 100 * np.sin(marker)),
                int(150 + 100 * np.sin(marker + 2)),
                int(150 + 100 * np.sin(marker + 4)),
            )
            cv2.circle(frame, (cx, cy), radius, color, -1)

        cv2.putText(
            frame,
            f"720p Test - Frame {frame_id}",
            (50, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.2,
            (255, 255, 255),
            2,
        )
        noise = np.random.randint(0, 15, (height, width, 3), dtype=np.uint8)
        out.write(cv2.add(frame, noise))

    out.release()
    print(
        f"视频已创建: {path} ({width}x{height}, {fps}fps, {total_frames}帧)"
    )


def attack_frame(frame: np.ndarray, attack_type: str, param: float) -> np.ndarray:
    if attack_type == "gaussian":
        noise = np.random.normal(0, param * 255, frame.shape)
        return np.clip(frame.astype(float) + noise, 0, 255).astype(np.uint8)
    if attack_type == "salt_pepper":
        result = frame.copy()
        count = int(param * frame.shape[0] * frame.shape[1])
        ys = np.random.randint(0, frame.shape[0], count)
        xs = np.random.randint(0, frame.shape[1], count)
        result[ys, xs] = 255
        ys = np.random.randint(0, frame.shape[0], count)
        xs = np.random.randint(0, frame.shape[1], count)
        result[ys, xs] = 0
        return result
    if attack_type == "median":
        kernel = int(param)
        return cv2.medianBlur(frame, kernel if kernel % 2 == 1 else kernel + 1)
    if attack_type == "jpeg":
        _, encoded = cv2.imencode(
            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(param)]
        )
        return cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if attack_type == "scale":
        height, width = frame.shape[:2]
        scaled = cv2.resize(frame, None, fx=param, fy=param)
        return cv2.resize(scaled, (width, height))
    return frame


def attack_video(
    input_path: str | Path,
    output_path: str | Path,
    attack_type: str,
    param: float,
) -> None:
    capture = cv2.VideoCapture(str(input_path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        out.write(attack_frame(frame, attack_type, param))
    capture.release()
    out.release()


def main(output_dir: str | Path = "output") -> int:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    print("=" * 60)
    print("视频水印版权保护系统 - 演示程序")
    print("=" * 60)

    watermark_text = "Open Source Watermark Demo"
    print("\n[1] 生成二维码水印")
    watermark = generate_qr(watermark_text, size=128)
    Image.fromarray(watermark).save(output_dir / "watermark.png")
    print(f"  水印内容: {watermark_text}")
    print(f"  水印尺寸: {watermark.shape[0]}x{watermark.shape[1]}")

    print("\n[2] 创建720p测试视频")
    test_video = output_dir / "test_720p.mp4"
    create_720p_video(test_video, duration=5, fps=30)

    print("\n[3] 嵌入水印（嵌入比例=0.25）")
    system = FinalVideoWatermark(alpha=0.1, block_size=4, k=4)
    watermarked_video = output_dir / "watermarked_720p.mp4"
    embedded = system.embed_video(
        test_video, watermarked_video, watermark, embed_ratio=0.25
    )

    print("\n[4] 透明性分析")
    original_cap = cv2.VideoCapture(str(test_video))
    watermarked_cap = cv2.VideoCapture(str(watermarked_video))
    psnr_values = []
    saved_compare = False
    while True:
        ok1, original = original_cap.read()
        ok2, marked = watermarked_cap.read()
        if not ok1 or not ok2:
            break
        value = calc_psnr(original, marked)
        if value != float("inf"):
            psnr_values.append(value)
        if not saved_compare:
            Image.fromarray(cv2.cvtColor(original, cv2.COLOR_BGR2RGB)).save(
                output_dir / "test_frame_orig.png"
            )
            Image.fromarray(cv2.cvtColor(marked, cv2.COLOR_BGR2RGB)).save(
                output_dir / "test_frame_wm.png"
            )
            saved_compare = True
    original_cap.release()
    watermarked_cap.release()
    average_psnr = float(np.mean(psnr_values))
    print(f"  平均PSNR: {average_psnr:.2f} dB")

    print("\n[5] 无攻击水印提取")
    extracted = system.extract_video(watermarked_video)
    Image.fromarray(extracted).save(output_dir / "extracted_no_attack.png")
    nc = calc_nc(watermark, extracted)
    print(f"  NC值: {nc:.4f}")

    print("\n[6] 鲁棒性测试")
    attacks = [
        ("gaussian", 0.01, "高斯噪声 σ=0.01"),
        ("gaussian", 0.03, "高斯噪声 σ=0.03"),
        ("gaussian", 0.05, "高斯噪声 σ=0.05"),
        ("salt_pepper", 0.01, "椒盐噪声 1%"),
        ("salt_pepper", 0.03, "椒盐噪声 3%"),
        ("salt_pepper", 0.05, "椒盐噪声 5%"),
        ("median", 3, "中值滤波 3×3"),
        ("median", 5, "中值滤波 5×5"),
        ("jpeg", 90, "JPEG Q=90"),
        ("jpeg", 50, "JPEG Q=50"),
        ("jpeg", 30, "JPEG Q=30"),
        ("scale", 0.75, "缩放 75%"),
        ("scale", 0.5, "缩放 50%"),
    ]

    results = []
    for attack_type, param, name in attacks:
        attacked_path = output_dir / f"attacked_{attack_type}_{param}.mp4"
        attack_video(watermarked_video, attacked_path, attack_type, param)
        extracted = system.extract_video(attacked_path)
        attack_nc = calc_nc(watermark, extracted)
        status = "✓" if attack_nc >= 0.95 else "△" if attack_nc >= 0.8 else "✗"
        print(f"  {name}: NC = {attack_nc:.4f} {status}")
        results.append((name, attack_nc))

    passed = sum(value >= 0.8 for _, value in results)
    print(
        f"\n[7] 测试结果: {passed}/{len(results)} 通过 "
        f"({100 * passed / len(results):.1f}%)"
    )

    report_path = output_dir / "report_720p.txt"
    with report_path.open("w", encoding="utf-8") as stream:
        stream.write("=" * 60 + "\n")
        stream.write("视频水印版权保护系统 - 实验报告\n")
        stream.write("=" * 60 + "\n\n")
        stream.write("系统参数:\n")
        stream.write(f"  嵌入强度 α = {system.alpha}\n")
        stream.write(f"  块大小 = {system.block_size}\n")
        stream.write("  嵌入比例 = 0.25 (约25%帧嵌入水印)\n")
        stream.write(f"  水印内容 = {watermark_text}\n")
        stream.write(f"  水印尺寸 = {watermark.shape[0]}x{watermark.shape[1]}\n")
        stream.write("  视频分辨率 = 1280x720 (720p)\n\n")
        stream.write("透明性分析:\n")
        stream.write(f"  平均 PSNR = {average_psnr:.2f} dB\n")
        stream.write(f"  嵌入帧数 = {embedded}\n\n")
        stream.write("无攻击提取:\n")
        stream.write(f"  NC = {nc:.4f}\n\n")
        stream.write("鲁棒性测试结果:\n")
        stream.write(f"{'  攻击类型':<20s} {'NC值':>8s}  {'状态':>4s}\n")
        stream.write("  " + "-" * 38 + "\n")
        for name, attack_nc in results:
            status = "✓ 通过" if attack_nc >= 0.8 else "✗ 未通过"
            stream.write(f"  {name:<20s} {attack_nc:>8.4f}  {status}\n")
        stream.write("  " + "-" * 38 + "\n")
        stream.write(
            f"  总计: {len(results)} 项测试, {passed} 项通过, "
            f"通过率 {100 * passed / len(results):.1f}%\n"
        )
    print(f"  报告已保存: {report_path}")
    print("\n" + "=" * 60)
    print(f"演示完成! 结果保存在 {output_dir} 目录")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the 720p watermark demo")
    parser.add_argument("--output-dir", default="output")
    arguments = parser.parse_args()
    raise SystemExit(main(arguments.output_dir))
