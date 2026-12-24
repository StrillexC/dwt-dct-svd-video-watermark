"""
攻击模拟模块
模拟视频传输中常见的攻击情况
"""
import numpy as np
import cv2
from .config import (GAUSSIAN_NOISE_VAR, SALT_PEPPER_DENSITY,
                     MEDIAN_FILTER_SIZE, JPEG_QUALITY)

class AttackSimulator:
    """攻击模拟器"""

    @staticmethod
    def add_gaussian_noise(frame, variance=0.01):
        """
        添加高斯噪声攻击
        variance: 噪声方差
        """
        frame_float = frame.astype(np.float64) / 255.0
        noise = np.random.normal(0, np.sqrt(variance), frame.shape)
        noisy = frame_float + noise
        noisy = np.clip(noisy * 255, 0, 255).astype(np.uint8)
        return noisy

    @staticmethod
    def add_salt_pepper_noise(frame, density=0.01):
        """
        添加椒盐噪声攻击
        density: 噪声密度
        """
        result = frame.copy()
        h, w = frame.shape[:2]
        num_salt = int(density * h * w / 2)
        num_pepper = int(density * h * w / 2)

        # 添加盐噪声 (白点)
        coords = [np.random.randint(0, i, num_salt) for i in frame.shape[:2]]
        if len(frame.shape) == 3:
            result[coords[0], coords[1], :] = 255
        else:
            result[coords[0], coords[1]] = 255

        # 添加椒噪声 (黑点)
        coords = [np.random.randint(0, i, num_pepper) for i in frame.shape[:2]]
        if len(frame.shape) == 3:
            result[coords[0], coords[1], :] = 0
        else:
            result[coords[0], coords[1]] = 0

        return result

    @staticmethod
    def apply_median_filter(frame, kernel_size=3):
        """
        中值滤波攻击
        kernel_size: 滤波核大小
        """
        return cv2.medianBlur(frame, kernel_size)

    @staticmethod
    def apply_jpeg_compression(frame, quality=50):
        """
        JPEG压缩攻击
        quality: 压缩质量因子 (1-100)
        """
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
        _, encoded = cv2.imencode('.jpg', frame, encode_param)
        decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR if len(frame.shape) == 3 else cv2.IMREAD_GRAYSCALE)
        return decoded

    @staticmethod
    def apply_scaling(frame, scale_factor=0.5):
        """
        缩放攻击
        """
        h, w = frame.shape[:2]
        scaled = cv2.resize(frame, None, fx=scale_factor, fy=scale_factor)
        restored = cv2.resize(scaled, (w, h))
        return restored

    @staticmethod
    def apply_cropping(frame, crop_ratio=0.1):
        """
        裁剪攻击
        crop_ratio: 裁剪比例
        """
        h, w = frame.shape[:2]
        crop_h = int(h * crop_ratio)
        crop_w = int(w * crop_ratio)

        result = frame.copy()
        result[:crop_h, :] = 0
        result[-crop_h:, :] = 0
        result[:, :crop_w] = 0
        result[:, -crop_w:] = 0

        return result

    @staticmethod
    def apply_rotation(frame, angle=5):
        """
        旋转攻击
        """
        h, w = frame.shape[:2]
        center = (w // 2, h // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(frame, matrix, (w, h))
        # 旋转回来
        matrix_back = cv2.getRotationMatrix2D(center, -angle, 1.0)
        restored = cv2.warpAffine(rotated, matrix_back, (w, h))
        return restored

def attack_video(video_path, output_path, attack_type, **kwargs):
    """
    对视频应用攻击
    """
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        raise ValueError(f"无法打开视频: {video_path}")

    fps = int(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    simulator = AttackSimulator()

    attack_funcs = {
        'gaussian': simulator.add_gaussian_noise,
        'salt_pepper': simulator.add_salt_pepper_noise,
        'median': simulator.apply_median_filter,
        'jpeg': simulator.apply_jpeg_compression,
        'scaling': simulator.apply_scaling,
        'cropping': simulator.apply_cropping,
        'rotation': simulator.apply_rotation,
    }

    if attack_type not in attack_funcs:
        raise ValueError(f"未知攻击类型: {attack_type}")

    attack_func = attack_funcs[attack_type]

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        attacked_frame = attack_func(frame, **kwargs)
        out.write(attacked_frame)

    cap.release()
    out.release()

    print(f"攻击完成: {attack_type}, 输出: {output_path}")
