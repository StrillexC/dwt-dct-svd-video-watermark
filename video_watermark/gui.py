"""
视频水印版权保护系统 - 科技风UI（中文版）
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk
import os
import threading
import qrcode

from .final_watermark import FinalVideoWatermark, calc_psnr, calc_nc


class WatermarkGUI:
    # 科技风配色
    BG_DARK = '#0a0e17'
    BG_CARD = '#111827'
    BG_INPUT = '#1f2937'
    ACCENT = '#00d4ff'
    ACCENT2 = '#00ff88'
    TEXT = '#e5e7eb'
    TEXT_DIM = '#6b7280'
    BORDER = '#374151'
    SUCCESS = '#10b981'
    WARNING = '#f59e0b'
    ERROR = '#ef4444'

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("视频水印版权保护系统")
        self.root.geometry("1100x950")
        self.root.configure(bg=self.BG_DARK)
        self.root.resizable(True, True)

        self._setup_styles()

        self.video_path = None
        self.watermarked_path = None
        self.watermark = None
        self.wm_system = None
        self.output_dir = "output"
        self.extracted_watermark = None

        os.makedirs(self.output_dir, exist_ok=True)
        self._create_widgets()

    def _setup_styles(self):
        self.style = ttk.Style()
        self.style.theme_use('clam')

        self.style.configure('Dark.TFrame', background=self.BG_DARK)
        self.style.configure('Card.TFrame', background=self.BG_CARD)

        self.style.configure('Dark.TLabel', background=self.BG_DARK, foreground=self.TEXT,
                            font=('Microsoft YaHei UI', 10))
        self.style.configure('Card.TLabel', background=self.BG_CARD, foreground=self.TEXT,
                            font=('Microsoft YaHei UI', 10))
        self.style.configure('Title.TLabel', background=self.BG_DARK, foreground=self.ACCENT,
                            font=('Microsoft YaHei UI', 24, 'bold'))
        self.style.configure('Subtitle.TLabel', background=self.BG_DARK, foreground=self.TEXT_DIM,
                            font=('Microsoft YaHei UI', 10))

        self.style.configure('TNotebook', background=self.BG_DARK, borderwidth=0)
        self.style.configure('TNotebook.Tab', background=self.BG_CARD, foreground=self.TEXT_DIM,
                            font=('Microsoft YaHei UI', 10, 'bold'), padding=(25, 12))
        self.style.map('TNotebook.Tab',
                      background=[('selected', self.BG_INPUT)],
                      foreground=[('selected', self.ACCENT)])

        self.style.configure('TCombobox', fieldbackground=self.BG_INPUT, foreground=self.TEXT,
                            background=self.BG_INPUT, arrowcolor=self.ACCENT)

        self.style.configure('Horizontal.TProgressbar', background=self.ACCENT,
                            troughcolor=self.BG_INPUT, borderwidth=0, thickness=6)

    def _create_cyber_button(self, parent, text, command, primary=True):
        """创建科技风按钮，固定尺寸"""
        if primary:
            btn = tk.Button(parent, text=text, command=command,
                           bg=self.ACCENT, fg=self.BG_DARK,
                           font=('Microsoft YaHei UI', 10, 'bold'),
                           relief='flat', cursor='hand2',
                           activebackground=self.ACCENT2, activeforeground=self.BG_DARK,
                           width=16, height=2)
        else:
            btn = tk.Button(parent, text=text, command=command,
                           bg=self.BG_INPUT, fg=self.TEXT,
                           font=('Microsoft YaHei UI', 9),
                           relief='flat', cursor='hand2',
                           activebackground=self.BORDER, activeforeground=self.TEXT,
                           width=12, height=2)
        return btn

    def _create_card(self, parent, title):
        """创建科技风卡片"""
        outer = tk.Frame(parent, bg=self.BG_DARK, padx=2, pady=2)
        card = tk.Frame(outer, bg=self.BG_CARD, padx=20, pady=15)
        card.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(card, bg=self.BG_CARD)
        header.pack(fill=tk.X, pady=(0, 12))

        tk.Frame(header, bg=self.ACCENT, width=4, height=20).pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(header, text=title, bg=self.BG_CARD, fg=self.TEXT,
                font=('Microsoft YaHei UI', 11, 'bold')).pack(side=tk.LEFT)

        content = tk.Frame(card, bg=self.BG_CARD)
        content.pack(fill=tk.BOTH, expand=True)

        return outer, content

    def _create_widgets(self):
        main = tk.Frame(self.root, bg=self.BG_DARK, padx=25, pady=20)
        main.pack(fill=tk.BOTH, expand=True)

        # 头部
        header = tk.Frame(main, bg=self.BG_DARK)
        header.pack(fill=tk.X, pady=(0, 20))

        title_frame = tk.Frame(header, bg=self.BG_DARK)
        title_frame.pack()

        tk.Label(title_frame, text="◆", bg=self.BG_DARK, fg=self.ACCENT,
                font=('Microsoft YaHei UI', 20)).pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(title_frame, text="视频水印版权保护系统", bg=self.BG_DARK, fg=self.TEXT,
                font=('Microsoft YaHei UI', 22, 'bold')).pack(side=tk.LEFT)
        tk.Label(title_frame, text="◆", bg=self.BG_DARK, fg=self.ACCENT,
                font=('Microsoft YaHei UI', 20)).pack(side=tk.LEFT, padx=(10, 0))

        tk.Label(header, text="DWT-DCT-SVD变换  |  Arnold置乱  |  稀疏周期性冗余嵌入",
                bg=self.BG_DARK, fg=self.TEXT_DIM, font=('Consolas', 9)).pack(pady=(8, 0))

        # 选项卡
        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        tabs = [
            ("  水印嵌入  ", self._create_embed_tab),
            ("  水印提取  ", self._create_extract_tab),
            ("  鲁棒性测试  ", self._create_attack_tab),
            ("  高级功能  ", self._create_advanced_tab),
        ]

        for name, create_func in tabs:
            frame = tk.Frame(self.notebook, bg=self.BG_DARK, padx=10, pady=15)
            self.notebook.add(frame, text=name)
            create_func(frame)

        # 状态栏
        status_frame = tk.Frame(main, bg=self.BG_INPUT, padx=15, pady=10)
        status_frame.pack(fill=tk.X)

        tk.Label(status_frame, text="状态", bg=self.BG_INPUT, fg=self.ACCENT,
                font=('Microsoft YaHei UI', 8, 'bold')).pack(side=tk.LEFT, padx=(0, 15))

        self.status_var = tk.StringVar(value="系统就绪")
        tk.Label(status_frame, textvariable=self.status_var, bg=self.BG_INPUT, fg=self.TEXT,
                font=('Microsoft YaHei UI', 10)).pack(side=tk.LEFT)

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(status_frame, variable=self.progress_var,
                                           maximum=100, length=200, style='Horizontal.TProgressbar')
        self.progress_bar.pack(side=tk.RIGHT)

        tk.Label(status_frame, text="进度", bg=self.BG_INPUT, fg=self.ACCENT,
                font=('Microsoft YaHei UI', 8, 'bold')).pack(side=tk.RIGHT, padx=(0, 10))

    def _create_embed_tab(self, parent):
        # 视频选择卡片
        card1, content1 = self._create_card(parent, "视频输入")
        card1.pack(fill=tk.X, pady=(0, 10))

        input_row = tk.Frame(content1, bg=self.BG_CARD)
        input_row.pack(fill=tk.X)

        self.video_path_var = tk.StringVar()
        entry = tk.Entry(input_row, textvariable=self.video_path_var, bg=self.BG_INPUT,
                        fg=self.TEXT, font=('Consolas', 10), insertbackground=self.ACCENT,
                        relief='flat', width=50)
        entry.pack(side=tk.LEFT, ipady=8, padx=(0, 10))

        tk.Button(input_row, text="浏览文件", bg=self.BG_INPUT, fg=self.TEXT,
                 font=('Microsoft YaHei UI', 9), relief='flat', width=10, height=1,
                 activebackground=self.BORDER, cursor='hand2',
                 command=self._select_video).pack(side=tk.LEFT, padx=(0, 15))

        self.video_info_var = tk.StringVar(value="")
        tk.Label(input_row, textvariable=self.video_info_var, bg=self.BG_CARD, fg=self.ACCENT,
                font=('Consolas', 9)).pack(side=tk.LEFT, padx=10)

        # 水印设置卡片
        card2, content2 = self._create_card(parent, "水印配置")
        card2.pack(fill=tk.X, pady=(0, 10))

        # 水印内容类型选择
        type_row = tk.Frame(content2, bg=self.BG_CARD)
        type_row.pack(fill=tk.X, pady=(0, 10))

        tk.Label(type_row, text="水印类型:", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9)).pack(side=tk.LEFT, padx=(0, 10))

        self.wm_type_var = tk.StringVar(value="custom")
        wm_types = [
            ("自定义文本", "custom"),
            ("网站URL", "url"),
            ("小程序码", "miniapp"),
        ]
        for text, value in wm_types:
            rb = tk.Radiobutton(type_row, text=text, variable=self.wm_type_var, value=value,
                               bg=self.BG_CARD, fg=self.TEXT, selectcolor=self.BG_INPUT,
                               activebackground=self.BG_CARD, activeforeground=self.ACCENT,
                               font=('Microsoft YaHei UI', 9), indicatoron=0,
                               width=10, height=1, relief='flat', borderwidth=0, cursor='hand2',
                               command=self._on_wm_type_change)
            rb.pack(side=tk.LEFT, padx=3)

        # 水印文本输入行
        text_row = tk.Frame(content2, bg=self.BG_CARD)
        text_row.pack(fill=tk.X, pady=(0, 15))

        self.wm_text_label = tk.Label(text_row, text="水印文本:", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9))
        self.wm_text_label.pack(side=tk.LEFT, padx=(0, 10))

        self.watermark_text_var = tk.StringVar(value="版权所有 2026")
        self.wm_text_entry = tk.Entry(text_row, textvariable=self.watermark_text_var, bg=self.BG_INPUT,
                fg=self.TEXT, font=('Microsoft YaHei UI', 10), insertbackground=self.ACCENT,
                relief='flat', width=35)
        self.wm_text_entry.pack(side=tk.LEFT, ipady=6, padx=(0, 10))

        # 预设内容提示
        self.wm_hint_var = tk.StringVar(value="")
        tk.Label(text_row, textvariable=self.wm_hint_var, bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 8)).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(text_row, text="生成二维码", bg=self.ACCENT, fg=self.BG_DARK,
                 font=('Microsoft YaHei UI', 9, 'bold'), relief='flat', width=10, height=1,
                 activebackground=self.ACCENT2, cursor='hand2',
                 command=self._generate_qr).pack(side=tk.LEFT)

        # 参数设置
        param_row = tk.Frame(content2, bg=self.BG_CARD)
        param_row.pack(fill=tk.X)

        params = [
            ("嵌入强度:", "alpha_var", "0.1", ["0.05", "0.08", "0.1", "0.15", "0.2", "0.25"]),
            ("嵌入比例:", "embed_ratio_var", "0.25", ["0.15", "0.2", "0.25", "0.3", "0.35", "0.5"]),
            ("块大小:", "block_size_var", "8", ["4", "8", "16"]),
        ]

        for label, var_name, default, values in params:
            tk.Label(param_row, text=label, bg=self.BG_CARD, fg=self.TEXT_DIM,
                    font=('Microsoft YaHei UI', 9)).pack(side=tk.LEFT, padx=(0, 5))
            var = tk.StringVar(value=default)
            setattr(self, var_name, var)
            combo = ttk.Combobox(param_row, textvariable=var, values=values, width=6,
                                state='readonly', font=('Consolas', 9))
            combo.pack(side=tk.LEFT, padx=(0, 20))

        # 嵌入比例说明
        self.ratio_hint_var = tk.StringVar(value="约35%帧嵌入水印，兼顾画质与鲁棒性")
        tk.Label(param_row, textvariable=self.ratio_hint_var, bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 8)).pack(side=tk.LEFT, padx=(5, 0))

        # 操作按钮（放在配置区下方，确保始终可见）
        btn_row = tk.Frame(parent, bg=self.BG_DARK)
        btn_row.pack(fill=tk.X, pady=10)

        self.embed_btn = self._create_cyber_button(btn_row, "▶ 开始嵌入", self._embed_watermark, primary=True)
        self.embed_btn.pack(side=tk.LEFT, padx=(0, 15))

        open_btn = self._create_cyber_button(btn_row, "打开输出目录", self._open_output_dir, primary=False)
        open_btn.pack(side=tk.LEFT)

        # 预览卡片
        card3, content3 = self._create_card(parent, "二维码预览")
        card3.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        preview_row = tk.Frame(content3, bg=self.BG_CARD)
        preview_row.pack(pady=15)

        qr_frame = tk.Frame(preview_row, bg=self.BORDER, padx=2, pady=2)
        qr_frame.pack(side=tk.LEFT, padx=15)
        self.qr_label = tk.Label(qr_frame, text="二维码", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                font=('Microsoft YaHei UI', 9), width=18, height=9)
        self.qr_label.pack()

        tk.Label(preview_row, text="→", bg=self.BG_CARD, fg=self.ACCENT,
                font=('Arial', 20, 'bold')).pack(side=tk.LEFT, padx=15)

        self.subimg_labels = []
        for i in range(4):
            sub_frame = tk.Frame(preview_row, bg=self.BORDER, padx=1, pady=1)
            sub_frame.pack(side=tk.LEFT, padx=5)
            lbl = tk.Label(sub_frame, text=f"子图{i+1}", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                          font=('Microsoft YaHei UI', 8), width=10, height=5)
            lbl.pack()
            self.subimg_labels.append(lbl)

        # 视频帧预览卡片
        card4, content4 = self._create_card(parent, "视频帧预览")
        card4.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        video_preview_row = tk.Frame(content4, bg=self.BG_CARD)
        video_preview_row.pack(pady=10)

        # 原始帧
        orig_col = tk.Frame(video_preview_row, bg=self.BG_CARD)
        orig_col.pack(side=tk.LEFT, padx=20)
        tk.Label(orig_col, text="保护前（原始视频）", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9)).pack(pady=(0, 5))
        orig_border = tk.Frame(orig_col, bg=self.ACCENT, padx=2, pady=2)
        orig_border.pack()
        self.orig_frame_label = tk.Label(orig_border, text="未加载视频", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                        font=('Microsoft YaHei UI', 9), width=28, height=10)
        self.orig_frame_label.pack()

        # 箭头
        tk.Label(video_preview_row, text="→", bg=self.BG_CARD, fg=self.ACCENT,
                font=('Arial', 24, 'bold')).pack(side=tk.LEFT, padx=15)

        # 含水印帧
        wm_col = tk.Frame(video_preview_row, bg=self.BG_CARD)
        wm_col.pack(side=tk.LEFT, padx=20)
        tk.Label(wm_col, text="保护后（含水印视频）", bg=self.BG_CARD, fg=self.ACCENT2,
                font=('Microsoft YaHei UI', 9)).pack(pady=(0, 5))
        wm_border = tk.Frame(wm_col, bg=self.ACCENT2, padx=2, pady=2)
        wm_border.pack()
        self.wm_frame_label = tk.Label(wm_border, text="未嵌入水印", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                      font=('Microsoft YaHei UI', 9), width=28, height=10)
        self.wm_frame_label.pack()

        # PSNR指标
        self.embed_psnr_var = tk.StringVar(value="")
        tk.Label(video_preview_row, textvariable=self.embed_psnr_var, bg=self.BG_CARD, fg=self.ACCENT,
                font=('Consolas', 11, 'bold')).pack(side=tk.LEFT, padx=15)

    def _create_extract_tab(self, parent):
        card1, content1 = self._create_card(parent, "已嵌入水印的视频")
        card1.pack(fill=tk.X, pady=(0, 10))

        input_row = tk.Frame(content1, bg=self.BG_CARD)
        input_row.pack(fill=tk.X)

        self.wm_video_path_var = tk.StringVar()
        tk.Entry(input_row, textvariable=self.wm_video_path_var, bg=self.BG_INPUT,
                fg=self.TEXT, font=('Consolas', 10), insertbackground=self.ACCENT,
                relief='flat', width=45).pack(side=tk.LEFT, ipady=8, padx=(0, 10))

        tk.Button(input_row, text="浏览文件", bg=self.BG_INPUT, fg=self.TEXT,
                 font=('Microsoft YaHei UI', 9), relief='flat', width=10, height=1,
                 command=self._select_wm_video).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(input_row, text="使用已嵌入视频", bg=self.BORDER, fg=self.ACCENT,
                 font=('Microsoft YaHei UI', 9), relief='flat', width=14, height=1,
                 command=self._use_watermarked).pack(side=tk.LEFT)

        # 视频帧对比
        card_video, content_video = self._create_card(parent, "视频帧对比（保护前 vs 保护后）")
        card_video.pack(fill=tk.X, pady=(0, 10))

        video_cmp_row = tk.Frame(content_video, bg=self.BG_CARD)
        video_cmp_row.pack(pady=5)

        # 原始视频帧
        orig_v_col = tk.Frame(video_cmp_row, bg=self.BG_CARD)
        orig_v_col.pack(side=tk.LEFT, padx=15)
        tk.Label(orig_v_col, text="保护前（原始视频）", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9)).pack(pady=(0, 4))
        ext_orig_border = tk.Frame(orig_v_col, bg=self.ACCENT, padx=2, pady=2)
        ext_orig_border.pack()
        self.ext_orig_frame_label = tk.Label(ext_orig_border, text="无", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                            font=('Microsoft YaHei UI', 9), width=20, height=7)
        self.ext_orig_frame_label.pack()

        tk.Label(video_cmp_row, text="→", bg=self.BG_CARD, fg=self.ACCENT,
                font=('Arial', 20, 'bold')).pack(side=tk.LEFT, padx=10)

        # 含水印视频帧
        wm_v_col = tk.Frame(video_cmp_row, bg=self.BG_CARD)
        wm_v_col.pack(side=tk.LEFT, padx=15)
        tk.Label(wm_v_col, text="保护后（含水印视频）", bg=self.BG_CARD, fg=self.ACCENT2,
                font=('Microsoft YaHei UI', 9)).pack(pady=(0, 4))
        ext_wm_border = tk.Frame(wm_v_col, bg=self.ACCENT2, padx=2, pady=2)
        ext_wm_border.pack()
        self.ext_wm_frame_label = tk.Label(ext_wm_border, text="无", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                          font=('Microsoft YaHei UI', 9), width=20, height=7)
        self.ext_wm_frame_label.pack()

        # PSNR标签
        self.ext_psnr_label_var = tk.StringVar(value="")
        tk.Label(video_cmp_row, textvariable=self.ext_psnr_label_var, bg=self.BG_CARD, fg=self.ACCENT,
                font=('Consolas', 11, 'bold')).pack(side=tk.LEFT, padx=10)

        # 结果对比
        card2, content2 = self._create_card(parent, "提取结果对比")
        card2.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        compare_row = tk.Frame(content2, bg=self.BG_CARD)
        compare_row.pack(pady=10)

        labels_data = [
            ("原始水印", "original_qr_label"),
            ("矫正前", "extracted_before_label"),
            ("矫正后", "extracted_qr_label"),
        ]

        for title, attr in labels_data:
            col = tk.Frame(compare_row, bg=self.BG_CARD)
            col.pack(side=tk.LEFT, padx=25)
            tk.Label(col, text=title, bg=self.BG_CARD, fg=self.TEXT_DIM,
                    font=('Microsoft YaHei UI', 8)).pack()
            img_frame = tk.Frame(col, bg=self.ACCENT, padx=2, pady=2)
            img_frame.pack(pady=8)
            lbl = tk.Label(img_frame, text="无", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                          font=('Microsoft YaHei UI', 9), width=14, height=7)
            lbl.pack()
            setattr(self, attr, lbl)

        # 性能指标
        card3, content3 = self._create_card(parent, "性能指标")
        card3.pack(fill=tk.X, pady=(0, 10))

        metrics_row = tk.Frame(content3, bg=self.BG_CARD)
        metrics_row.pack()

        nc_frame = tk.Frame(metrics_row, bg=self.BG_CARD)
        nc_frame.pack(side=tk.LEFT, padx=40)
        tk.Label(nc_frame, text="归一化相关系数 NC", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 8)).pack()
        self.nc_var = tk.StringVar(value="--")
        tk.Label(nc_frame, textvariable=self.nc_var, bg=self.BG_CARD, fg=self.ACCENT2,
                font=('Consolas', 24, 'bold')).pack()

        psnr_frame = tk.Frame(metrics_row, bg=self.BG_CARD)
        psnr_frame.pack(side=tk.LEFT, padx=40)
        tk.Label(psnr_frame, text="峰值信噪比 PSNR (dB)", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 8)).pack()
        self.psnr_var = tk.StringVar(value="--")
        tk.Label(psnr_frame, textvariable=self.psnr_var, bg=self.BG_CARD, fg=self.ACCENT,
                font=('Consolas', 24, 'bold')).pack()

        status_frame = tk.Frame(metrics_row, bg=self.BG_CARD)
        status_frame.pack(side=tk.LEFT, padx=40)
        tk.Label(status_frame, text="检测状态", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 8)).pack()
        self.result_var = tk.StringVar(value="等待中")
        tk.Label(status_frame, textvariable=self.result_var, bg=self.BG_CARD, fg=self.TEXT,
                font=('Microsoft YaHei UI', 14, 'bold')).pack()

        # 按钮
        btn_row = tk.Frame(parent, bg=self.BG_DARK)
        btn_row.pack(fill=tk.X, pady=10)

        self.extract_btn = self._create_cyber_button(btn_row, "▶ 提取水印", self._extract_watermark, primary=True)
        self.extract_btn.pack(side=tk.LEFT, padx=(0, 15))

        save_btn = self._create_cyber_button(btn_row, "保存结果", self._save_extracted, primary=False)
        save_btn.pack(side=tk.LEFT)

    def _create_attack_tab(self, parent):
        card1, content1 = self._create_card(parent, "攻击类型")
        card1.pack(fill=tk.X, pady=(0, 10))

        self.attack_type_var = tk.StringVar(value="gaussian")

        attacks = [
            ("高斯噪声", "gaussian"),
            ("椒盐噪声", "salt_pepper"),
            ("中值滤波", "median"),
            ("JPEG压缩", "jpeg"),
            ("缩放攻击", "scale"),
        ]

        attack_row = tk.Frame(content1, bg=self.BG_CARD)
        attack_row.pack()

        for text, value in attacks:
            rb = tk.Radiobutton(attack_row, text=text, variable=self.attack_type_var, value=value,
                               bg=self.BG_CARD, fg=self.TEXT, selectcolor=self.BG_INPUT,
                               activebackground=self.BG_CARD, activeforeground=self.ACCENT,
                               font=('Microsoft YaHei UI', 9), indicatoron=0,
                               width=10, height=2,
                               relief='flat', borderwidth=0, cursor='hand2',
                               command=self._update_attack_param)
            rb.pack(side=tk.LEFT, padx=5)

        # 参数
        card2, content2 = self._create_card(parent, "攻击参数")
        card2.pack(fill=tk.X, pady=(0, 10))

        param_row = tk.Frame(content2, bg=self.BG_CARD)
        param_row.pack()

        self.attack_param_label = tk.Label(param_row, text="方差:", bg=self.BG_CARD, fg=self.TEXT_DIM,
                                           font=('Microsoft YaHei UI', 9))
        self.attack_param_label.pack(side=tk.LEFT, padx=(0, 10))

        self.attack_param_var = tk.StringVar(value="0.01")
        tk.Entry(param_row, textvariable=self.attack_param_var, bg=self.BG_INPUT,
                fg=self.ACCENT, font=('Consolas', 11), insertbackground=self.ACCENT,
                relief='flat', width=10).pack(side=tk.LEFT, ipady=5, padx=(0, 15))

        self.attack_param_hint = tk.Label(param_row, text="[0.01 - 0.05]", bg=self.BG_CARD, fg=self.TEXT_DIM,
                                          font=('Consolas', 9))
        self.attack_param_hint.pack(side=tk.LEFT, padx=(0, 30))

        tk.Button(param_row, text="运行全部测试", bg=self.WARNING, fg=self.BG_DARK,
                 font=('Microsoft YaHei UI', 9, 'bold'), relief='flat', width=12, height=1,
                 command=self._run_all_attacks).pack(side=tk.LEFT)

        # 结果
        card3, content3 = self._create_card(parent, "测试结果")
        card3.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        text_frame = tk.Frame(content3, bg=self.BORDER, padx=1, pady=1)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.attack_result_text = tk.Text(text_frame, bg=self.BG_INPUT, fg=self.TEXT,
                                          font=('Consolas', 10), relief='flat',
                                          insertbackground=self.ACCENT)
        self.attack_result_text.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        # 按钮
        btn_row = tk.Frame(parent, bg=self.BG_DARK)
        btn_row.pack(fill=tk.X, pady=10)

        self.attack_btn = self._create_cyber_button(btn_row, "▶ 运行单项测试", self._run_single_attack, primary=True)
        self.attack_btn.pack(side=tk.LEFT, padx=(0, 15))

        export_btn = self._create_cyber_button(btn_row, "导出报告", self._export_report, primary=False)
        export_btn.pack(side=tk.LEFT)

    def _create_advanced_tab(self, parent):
        card1, content1 = self._create_card(parent, "帧间差分检测")
        card1.pack(fill=tk.X, pady=(0, 10))

        detect_row = tk.Frame(content1, bg=self.BG_CARD)
        detect_row.pack()

        tk.Label(detect_row, text="阈值:", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9)).pack(side=tk.LEFT, padx=(0, 10))

        self.diff_threshold_var = tk.StringVar(value="30")
        tk.Entry(detect_row, textvariable=self.diff_threshold_var, bg=self.BG_INPUT,
                fg=self.ACCENT, font=('Consolas', 10), relief='flat', width=8).pack(side=tk.LEFT, ipady=5, padx=(0, 15))

        tk.Button(detect_row, text="检测关键帧", bg=self.ACCENT, fg=self.BG_DARK,
                 font=('Microsoft YaHei UI', 9, 'bold'), relief='flat', width=12, height=1,
                 command=self._detect_keyframes).pack(side=tk.LEFT, padx=(0, 20))

        self.keyframe_info_var = tk.StringVar(value="")
        tk.Label(detect_row, textvariable=self.keyframe_info_var, bg=self.BG_CARD, fg=self.ACCENT2,
                font=('Consolas', 10)).pack(side=tk.LEFT)

        # Arnold置乱
        card2, content2 = self._create_card(parent, "Arnold置乱演示")
        card2.pack(fill=tk.X, pady=(0, 10))

        arnold_row = tk.Frame(content2, bg=self.BG_CARD)
        arnold_row.pack()

        tk.Label(arnold_row, text="迭代次数:", bg=self.BG_CARD, fg=self.TEXT_DIM,
                font=('Microsoft YaHei UI', 9)).pack(side=tk.LEFT, padx=(0, 10))

        self.arnold_iter_var = tk.StringVar(value="1")
        combo = ttk.Combobox(arnold_row, textvariable=self.arnold_iter_var, values=["1","2","3","4","5"],
                            width=5, state='readonly', font=('Consolas', 9))
        combo.pack(side=tk.LEFT, padx=(0, 15))

        tk.Button(arnold_row, text="执行置乱", bg=self.ACCENT, fg=self.BG_DARK,
                 font=('Microsoft YaHei UI', 9, 'bold'), relief='flat', width=10, height=1,
                 command=self._demo_arnold).pack(side=tk.LEFT, padx=(0, 25))

        self.arnold_before_label = tk.Label(arnold_row, text="置乱前", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                           font=('Microsoft YaHei UI', 8), width=10, height=5)
        self.arnold_before_label.pack(side=tk.LEFT, padx=10)

        tk.Label(arnold_row, text="→", bg=self.BG_CARD, fg=self.ACCENT,
                font=('Arial', 16, 'bold')).pack(side=tk.LEFT, padx=5)

        self.arnold_after_label = tk.Label(arnold_row, text="置乱后", bg=self.BG_INPUT, fg=self.TEXT_DIM,
                                          font=('Microsoft YaHei UI', 8), width=10, height=5)
        self.arnold_after_label.pack(side=tk.LEFT, padx=10)

        # 算法说明
        card3, content3 = self._create_card(parent, "算法说明")
        card3.pack(fill=tk.BOTH, expand=True)

        info_text = tk.Text(content3, bg=self.BG_INPUT, fg='#D0D0D0', font=('Microsoft YaHei UI', 9),
                           relief='flat', height=18, padx=12, pady=10, spacing1=2, spacing3=4, wrap=tk.WORD)

        info_text.tag_configure('title', foreground=self.ACCENT, font=('Microsoft YaHei UI', 11, 'bold'))
        info_text.tag_configure('heading', foreground=self.ACCENT2, font=('Microsoft YaHei UI', 9, 'bold'))
        info_text.tag_configure('formula', foreground='#80CBC4', font=('Consolas', 9))
        info_text.tag_configure('body', foreground='#C8C8C8', font=('Microsoft YaHei UI', 9))

        info_text.insert(tk.END, "DWT-DCT-SVD 视频水印版权保护算法\n\n", 'title')

        info_text.insert(tk.END, "1. 嵌入原理\n", 'heading')
        info_text.insert(tk.END, "对视频帧Y通道做Haar小波变换取低频分量，再逐块做DCT和SVD分解，"
                        "通过调整最大奇异值完成水印信息的嵌入。嵌入前使用Arnold变换对水印"
                        "进行像素置乱以提高安全性。嵌入公式：\n", 'body')
        info_text.insert(tk.END, "  S'[0] = S[0] × (1 + α × w)\n\n", 'formula')

        info_text.insert(tk.END, "2. 同步与冗余策略\n", 'heading')
        info_text.insert(tk.END, "二维码被分为4个子图，按嵌入比例稀疏地周期性嵌入。"
                        "每个周期连续嵌入4帧（各一个子图），周期间留有间隔帧不嵌入，"
                        "在保证冗余容错的同时降低对画质的影响。每帧的第一列块用LSB写入"
                        "同步标志和帧号，用于提取时定位水印帧。\n\n", 'body')

        info_text.insert(tk.END, "3. 提取与矫正\n", 'heading')
        info_text.insert(tk.END, "提取时先检测同步标志判断水印帧，若检测失败则按周期回退提取。"
                        "对同一子图的多轮提取结果做像素均值融合并二值化，拼接后对二维码"
                        "的码眼、定时图案和对齐图案做结构性修复，提高解码成功率。\n\n", 'body')

        info_text.insert(tk.END, "4. 性能目标\n", 'heading')
        info_text.insert(tk.END, "透明性：使用 PSNR 衡量嵌入前后画面差异，并结合主观检查\n"
                        "鲁棒性：经高斯噪声、椒盐噪声、中值滤波、JPEG压缩、缩放等"
                        "攻击后仍可提取并识别水印（NC ≥ 0.8）\n", 'body')

        info_text.config(state='disabled')
        info_text.pack(fill=tk.BOTH, expand=True)

    def _update_attack_param(self):
        attack_type = self.attack_type_var.get()
        params = {
            'gaussian': ('方差:', '0.01', '[0.01 - 0.05]'),
            'salt_pepper': ('密度:', '0.01', '[0.01 - 0.05]'),
            'median': ('核大小:', '3', '[3, 5, 7]'),
            'jpeg': ('质量:', '70', '[10 - 90]'),
            'scale': ('缩放比:', '0.5', '[0.5 - 0.75]'),
        }
        label, default, hint = params.get(attack_type, ('参数:', '0.01', ''))
        self.attack_param_label.config(text=label)
        self.attack_param_var.set(default)
        self.attack_param_hint.config(text=hint)

    def _show_video_frame(self, label, video_path, width=220):
        """在label上循环播放视频"""
        self._stop_video(label)

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        delay = max(int(1000 / min(fps, 5)), 150)  # 最高5fps降低CPU占用
        label._cap = cap
        label._video_path = video_path
        label._play_width = width
        label._play_delay = delay
        label._paused = False

        # 记录所有正在播放的label
        if not hasattr(self, '_playing_labels'):
            self._playing_labels = []
        if label not in self._playing_labels:
            self._playing_labels.append(label)

        self._play_next_frame(label)

    def _play_next_frame(self, label):
        """播放下一帧"""
        if not hasattr(label, '_cap') or label._cap is None:
            return
        if getattr(label, '_paused', False):
            return
        ret, frame = label._cap.read()
        if not ret:
            label._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = label._cap.read()
            if not ret:
                return
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = frame_rgb.shape[:2]
        pw = label._play_width
        ph = int(pw * h / w)
        img = Image.fromarray(frame_rgb).resize((pw, ph), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        label.configure(image=photo, text='', width=pw, height=ph)
        label.image = photo
        label._play_id = self.root.after(label._play_delay, lambda: self._play_next_frame(label))

    def _stop_video(self, label):
        """停止单个label的视频播放"""
        if hasattr(label, '_play_id') and label._play_id:
            self.root.after_cancel(label._play_id)
            label._play_id = None
        if hasattr(label, '_cap') and label._cap:
            label._cap.release()
            label._cap = None

    def _pause_all_videos(self):
        """暂停所有视频播放（重操作时调用）"""
        for lbl in getattr(self, '_playing_labels', []):
            lbl._paused = True
            if hasattr(lbl, '_play_id') and lbl._play_id:
                self.root.after_cancel(lbl._play_id)
                lbl._play_id = None

    def _resume_all_videos(self):
        """恢复所有视频播放"""
        for lbl in getattr(self, '_playing_labels', []):
            if hasattr(lbl, '_cap') and lbl._cap is not None:
                lbl._paused = False
                self._play_next_frame(lbl)

    def _select_video(self):
        path = filedialog.askopenfilename(title="选择视频文件",
            filetypes=[("视频文件", "*.mp4 *.avi *.mov *.mkv"), ("所有文件", "*.*")])
        if path:
            self.video_path = path
            self.video_path_var.set(path)
            cap = cv2.VideoCapture(path)
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()
            self.video_info_var.set(f"{w}×{h} | {fps:.1f}fps | {frames}帧")
            self.status_var.set(f"已加载: {os.path.basename(path)}")
            self._show_video_frame(self.orig_frame_label, path)

    def _select_wm_video(self):
        path = filedialog.askopenfilename(title="选择已嵌入水印的视频",
            filetypes=[("视频文件", "*.mp4 *.avi *.mov *.mkv"), ("所有文件", "*.*")])
        if path:
            self.wm_video_path_var.set(path)

    def _use_watermarked(self):
        if self.watermarked_path and os.path.exists(self.watermarked_path):
            self.wm_video_path_var.set(self.watermarked_path)
        else:
            messagebox.showwarning("提示", "请先嵌入水印")

    def _generate_qr(self):
        text = self.watermark_text_var.get().strip()
        if not text:
            messagebox.showwarning("提示", "请输入水印文本")
            return
        qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=2)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        img = img.convert('L').resize((128, 128), Image.Resampling.NEAREST)
        self.watermark = np.array(img)
        cv2.imwrite(os.path.join(self.output_dir, "watermark.png"), self.watermark)
        self._show_image(self.qr_label, self.watermark, size=140)
        self._show_image(self.original_qr_label, self.watermark, size=100)
        h, w = self.watermark.shape
        h2, w2 = h // 2, w // 2
        subs = [self.watermark[0:h2,0:w2], self.watermark[0:h2,w2:w], self.watermark[h2:h,0:w2], self.watermark[h2:h,w2:w]]
        for lbl, sub in zip(self.subimg_labels, subs):
            self._show_image(lbl, sub, size=75)
        self.status_var.set("二维码已生成")

    def _show_image(self, label, img_array, size=100):
        if img_array is None: return
        img = Image.fromarray(img_array)
        img = img.resize((size, size), Image.Resampling.NEAREST)
        photo = ImageTk.PhotoImage(img)
        label.configure(image=photo, text='', width=size, height=size)
        label.image = photo

    def _open_output_dir(self):
        os.makedirs(self.output_dir, exist_ok=True)
        os.startfile(self.output_dir)

    def _on_wm_type_change(self):
        """切换水印类型时更新输入框提示和默认值"""
        wm_type = self.wm_type_var.get()
        if wm_type == "url":
            self.wm_text_label.config(text="网站URL:")
            self.watermark_text_var.set("Open Source Watermark Demo")
            self.wm_hint_var.set("输入网站地址，扫码可直接访问")
        elif wm_type == "miniapp":
            self.wm_text_label.config(text="小程序路径:")
            self.watermark_text_var.set("weixin://dl/business/?appid=wx1234567890abcdef")
            self.wm_hint_var.set("输入小程序AppID链接或页面路径")
        else:
            self.wm_text_label.config(text="水印文本:")
            self.watermark_text_var.set("版权所有 2026")
            self.wm_hint_var.set("")

    def _embed_watermark(self):
        if not self.video_path:
            messagebox.showwarning("提示", "请先选择视频文件")
            return
        if self.watermark is None:
            self._generate_qr()
            if self.watermark is None: return
        self.embed_btn.config(state='disabled')
        self.status_var.set("正在嵌入水印...")
        self.progress_var.set(0)
        self._pause_all_videos()
        self.root.update()

        def thread():
            try:
                alpha = float(self.alpha_var.get())
                embed_ratio = float(self.embed_ratio_var.get())
                block_size = int(self.block_size_var.get())
                self.wm_system = FinalVideoWatermark(alpha=alpha, block_size=block_size, k=4)
                base = os.path.splitext(os.path.basename(self.video_path))[0]
                self.watermarked_path = os.path.join(self.output_dir, f"{base}_watermarked.mp4")
                cap = cv2.VideoCapture(self.video_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                out = cv2.VideoWriter(self.watermarked_path, fourcc, fps, (w, h))
                self.wm_system.preprocess_watermark(self.watermark)
                embed_list = self.wm_system.get_embed_frames(total, embed_ratio=embed_ratio)
                embed_dict = {item[0]: (item[1], item[2]) for item in embed_list}
                idx = embed_count = 0
                while True:
                    ret, frame = cap.read()
                    if not ret: break
                    if idx in embed_dict:
                        sid, rid = embed_dict[idx]
                        frame = self.wm_system.embed_frame(frame, self.watermark, idx, sid)
                        embed_count += 1
                    out.write(frame)
                    idx += 1
                    self.progress_var.set((idx/total)*100)
                    self.root.update_idletasks()
                cap.release()
                out.release()
                self.progress_var.set(100)
                # 计算PSNR并显示保护后帧预览
                cap1 = cv2.VideoCapture(self.video_path)
                cap2 = cv2.VideoCapture(self.watermarked_path)
                psnr_vals = []
                while True:
                    r1, f1 = cap1.read()
                    r2, f2 = cap2.read()
                    if not r1 or not r2:
                        break
                    p = calc_psnr(f1, f2)
                    if p != float('inf'):
                        psnr_vals.append(p)
                cap1.release()
                cap2.release()
                avg_p = np.mean(psnr_vals) if psnr_vals else 0
                wm_path = self.watermarked_path
                self.root.after(0, lambda: self._show_video_frame(self.wm_frame_label, wm_path))
                self.embed_psnr_var.set(f"PSNR\n{avg_p:.2f} dB")
                self.status_var.set(f"嵌入完成！共嵌入 {embed_count} 帧 | PSNR={avg_p:.2f}dB")
                messagebox.showinfo("成功", f"已嵌入 {embed_count} 帧\nPSNR: {avg_p:.2f} dB\n输出: {self.watermarked_path}")
            except Exception as e:
                messagebox.showerror("错误", str(e))
                self.status_var.set("嵌入失败")
            finally:
                self.embed_btn.config(state='normal')
                self.root.after(0, self._resume_all_videos)
        threading.Thread(target=thread, daemon=True).start()

    def _extract_watermark(self):
        video_path = self.wm_video_path_var.get()
        if not video_path:
            messagebox.showwarning("提示", "请选择已嵌入水印的视频")
            return
        if self.wm_system is None:
            messagebox.showwarning("提示", "请先嵌入水印")
            return
        self.extract_btn.config(state='disabled')
        self.status_var.set("正在提取水印...")
        self.progress_var.set(0)
        self._pause_all_videos()
        self.root.update()

        def thread():
            try:
                cap = cv2.VideoCapture(video_path)
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                extracted_subs = {0:[], 1:[], 2:[], 3:[]}
                idx = 0
                sync_count = 0
                fallback_count = 0
                while True:
                    ret, frame = cap.read()
                    if not ret: break
                    # 模块1：优先通过同步标志位检测水印帧
                    is_wm, detected_id = self.wm_system.check_watermark_frame(frame)
                    if is_wm and detected_id in self.wm_system.frame_data:
                        wm = self.wm_system.extract_frame(frame, detected_id)
                        if wm is not None:
                            sid = self.wm_system.frame_data[detected_id].get('subimage_id', detected_id%4)
                            if sid is not None: extracted_subs[sid].append(wm)
                        sync_count += 1
                    elif idx in self.wm_system.frame_data:
                        # 降级回退：同步标志未识别，按周期位置提取
                        wm = self.wm_system.extract_frame(frame, idx)
                        if wm is not None:
                            sid = self.wm_system.frame_data[idx].get('subimage_id', idx%4)
                            if sid is not None: extracted_subs[sid].append(wm)
                        fallback_count += 1
                    idx += 1
                    self.progress_var.set((idx/total)*100)
                    self.root.update_idletasks()
                cap.release()
                h, w = self.watermark.shape[:2]
                h2, w2 = h//2, w//2
                fused = []
                for i in range(4):
                    if extracted_subs[i]:
                        avg = np.mean(np.stack(extracted_subs[i], axis=0).astype(np.float64), axis=0)
                        avg_u8 = np.clip(avg, 0, 255).astype(np.uint8)
                        _, binary = cv2.threshold(avg_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                        fused.append(binary)
                    else:
                        fused.append(np.zeros((h2, w2), dtype=np.uint8))
                before = np.zeros((h, w), dtype=np.uint8)
                before[0:h2, 0:w2] = cv2.resize(fused[0], (w2, h2))
                before[0:h2, w2:w] = cv2.resize(fused[1], (w-w2, h2))
                before[h2:h, 0:w2] = cv2.resize(fused[2], (w2, h-h2))
                before[h2:h, w2:w] = cv2.resize(fused[3], (w-w2, h-h2))
                self.extracted_watermark = self.wm_system.correct_qr_structure(before.copy())
                nc_before = calc_nc(self.watermark, before)
                nc_after = calc_nc(self.watermark, self.extracted_watermark)
                cap1 = cv2.VideoCapture(self.video_path) if self.video_path else None
                cap2 = cv2.VideoCapture(video_path)
                psnr_list = []
                if cap1:
                    while True:
                        r1, f1 = cap1.read()
                        r2, f2 = cap2.read()
                        if not r1 or not r2: break
                        p = calc_psnr(f1, f2)
                        if p != float('inf'): psnr_list.append(p)
                    cap1.release()
                cap2.release()
                avg_psnr = np.mean(psnr_list) if psnr_list else 0
                # 显示视频帧对比（提取页签）调度到主线程
                vp = self.video_path
                vp2 = video_path
                if vp:
                    self.root.after(0, lambda: self._show_video_frame(self.ext_orig_frame_label, vp, width=200))
                self.root.after(50, lambda: self._show_video_frame(self.ext_wm_frame_label, vp2, width=200))
                self.ext_psnr_label_var.set(f"PSNR\n{avg_psnr:.2f} dB" if avg_psnr > 0 else "")
                self._show_image(self.extracted_before_label, before, size=100)
                self._show_image(self.extracted_qr_label, self.extracted_watermark, size=100)
                self.nc_var.set(f"{nc_after:.4f}")
                self.psnr_var.set(f"{avg_psnr:.2f}" if avg_psnr > 0 else "--")
                if nc_after >= 0.95: self.result_var.set("优秀")
                elif nc_after >= 0.8: self.result_var.set("通过")
                else: self.result_var.set("失败")
                self.progress_var.set(100)
                self.status_var.set(f"提取完成 | NC={nc_after:.4f}")
            except Exception as e:
                messagebox.showerror("错误", str(e))
                self.status_var.set("提取失败")
            finally:
                self.extract_btn.config(state='normal')
                self.root.after(100, self._resume_all_videos)
        threading.Thread(target=thread, daemon=True).start()

    def _attack_frame(self, frame, atype, param):
        if atype == 'gaussian':
            return np.clip(frame.astype(float) + np.random.normal(0, param*255, frame.shape), 0, 255).astype(np.uint8)
        elif atype == 'salt_pepper':
            r = frame.copy()
            n = int(param * frame.shape[0] * frame.shape[1])
            c = [np.random.randint(0, i, n) for i in frame.shape[:2]]
            r[c[0], c[1]] = 255
            c = [np.random.randint(0, i, n) for i in frame.shape[:2]]
            r[c[0], c[1]] = 0
            return r
        elif atype == 'median':
            k = int(param)
            return cv2.medianBlur(frame, k if k%2==1 else k+1)
        elif atype == 'jpeg':
            _, e = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, int(param)])
            return cv2.imdecode(e, cv2.IMREAD_COLOR)
        elif atype == 'scale':
            h, w = frame.shape[:2]
            return cv2.resize(cv2.resize(frame, None, fx=param, fy=param), (w, h))
        return frame

    def _run_single_attack(self):
        if self.wm_system is None or self.watermarked_path is None:
            messagebox.showwarning("提示", "请先嵌入水印")
            return
        atype = self.attack_type_var.get()
        try: param = float(self.attack_param_var.get())
        except: messagebox.showwarning("提示", "参数无效"); return
        self.attack_btn.config(state='disabled')
        self.status_var.set("正在运行攻击测试...")
        self.progress_var.set(0)

        def thread():
            try:
                apath = os.path.join(self.output_dir, f"attacked_{atype}.mp4")
                cap = cv2.VideoCapture(self.watermarked_path)
                fps, w, h = cap.get(cv2.CAP_PROP_FPS), int(cap.get(3)), int(cap.get(4))
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                out = cv2.VideoWriter(apath, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                idx = 0
                while True:
                    ret, frame = cap.read()
                    if not ret: break
                    out.write(self._attack_frame(frame, atype, param))
                    idx += 1
                    self.progress_var.set((idx/total)*50)
                    self.root.update_idletasks()
                cap.release(); out.release()
                cap = cv2.VideoCapture(apath)
                esubs = {0:[], 1:[], 2:[], 3:[]}
                idx = 0
                while True:
                    ret, frame = cap.read()
                    if not ret: break
                    # 模块1：同步标志检测 + 降级回退
                    is_wm, detected_id = self.wm_system.check_watermark_frame(frame)
                    if is_wm and detected_id in self.wm_system.frame_data:
                        wm = self.wm_system.extract_frame(frame, detected_id)
                        if wm is not None:
                            sid = self.wm_system.frame_data[detected_id].get('subimage_id', detected_id%4)
                            if sid is not None: esubs[sid].append(wm)
                    elif idx in self.wm_system.frame_data:
                        wm = self.wm_system.extract_frame(frame, idx)
                        if wm is not None:
                            sid = self.wm_system.frame_data[idx].get('subimage_id', idx%4)
                            if sid is not None: esubs[sid].append(wm)
                    idx += 1
                    self.progress_var.set(50 + (idx/total)*50)
                    self.root.update_idletasks()
                cap.release()
                ext = self.wm_system.reconstruct_watermark(esubs)
                nc = calc_nc(self.watermark, ext) if ext is not None else 0
                names = {'gaussian':'高斯噪声', 'salt_pepper':'椒盐噪声', 'median':'中值滤波', 'jpeg':'JPEG压缩', 'scale':'缩放攻击'}
                status = "通过" if nc >= 0.8 else "失败"
                result = f"\n{'─'*45}\n  {names.get(atype, atype)} | 参数={param}\n  NC = {nc:.4f} | {status}\n{'─'*45}\n"
                self.attack_result_text.insert(tk.END, result)
                self.attack_result_text.see(tk.END)
                self.progress_var.set(100)
                self.status_var.set(f"测试完成 | NC={nc:.4f}")
            except Exception as e:
                messagebox.showerror("错误", str(e))
            finally:
                self.attack_btn.config(state='normal')
        threading.Thread(target=thread, daemon=True).start()

    def _run_all_attacks(self):
        if self.wm_system is None or self.watermarked_path is None:
            messagebox.showwarning("提示", "请先嵌入水印")
            return
        self.attack_btn.config(state='disabled')
        self.attack_result_text.delete(1.0, tk.END)
        self.status_var.set("正在运行全部测试...")
        self._pause_all_videos()

        def thread():
            try:
                attacks = [
                    ('gaussian', 0.01), ('gaussian', 0.03), ('gaussian', 0.05),
                    ('salt_pepper', 0.01), ('salt_pepper', 0.03), ('salt_pepper', 0.05),
                    ('median', 3), ('median', 5), ('median', 7),
                    ('jpeg', 90), ('jpeg', 70), ('jpeg', 50), ('jpeg', 30),
                    ('scale', 0.75), ('scale', 0.5),
                ]
                results = []
                total = len(attacks)
                self.attack_result_text.insert(tk.END, "╔" + "═"*43 + "╗\n")
                self.attack_result_text.insert(tk.END, "║          鲁棒性测试报告                    ║\n")
                self.attack_result_text.insert(tk.END, "╠" + "═"*43 + "╣\n")
                for i, (atype, param) in enumerate(attacks):
                    self.status_var.set(f"测试中 {i+1}/{total}...")
                    self.progress_var.set((i/total)*100)
                    self.root.update_idletasks()
                    apath = os.path.join(self.output_dir, f"attacked_{atype}_{param}.mp4")
                    cap = cv2.VideoCapture(self.watermarked_path)
                    fps, w, h = cap.get(cv2.CAP_PROP_FPS), int(cap.get(3)), int(cap.get(4))
                    out = cv2.VideoWriter(apath, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                    while True:
                        ret, frame = cap.read()
                        if not ret: break
                        out.write(self._attack_frame(frame, atype, param))
                    cap.release(); out.release()
                    cap = cv2.VideoCapture(apath)
                    esubs = {0:[], 1:[], 2:[], 3:[]}
                    idx = 0
                    while True:
                        ret, frame = cap.read()
                        if not ret: break
                        # 模块1：同步标志检测 + 降级回退
                        is_wm, detected_id = self.wm_system.check_watermark_frame(frame)
                        if is_wm and detected_id in self.wm_system.frame_data:
                            wm = self.wm_system.extract_frame(frame, detected_id)
                            if wm is not None:
                                sid = self.wm_system.frame_data[detected_id].get('subimage_id', detected_id%4)
                                if sid is not None: esubs[sid].append(wm)
                        elif idx in self.wm_system.frame_data:
                            wm = self.wm_system.extract_frame(frame, idx)
                            if wm is not None:
                                sid = self.wm_system.frame_data[idx].get('subimage_id', idx%4)
                                if sid is not None: esubs[sid].append(wm)
                        idx += 1
                    cap.release()
                    ext = self.wm_system.reconstruct_watermark(esubs)
                    nc = calc_nc(self.watermark, ext) if ext is not None else 0
                    status = "✓" if nc >= 0.95 else "△" if nc >= 0.8 else "✗"
                    results.append((atype, param, nc))
                    name = f"{atype}({param})"
                    self.attack_result_text.insert(tk.END, f"║  {name:20s} NC={nc:.4f}  {status}  ║\n")
                    self.attack_result_text.see(tk.END)
                    self.root.update_idletasks()
                passed = sum(1 for _,_,nc in results if nc >= 0.8)
                excellent = sum(1 for _,_,nc in results if nc >= 0.95)
                self.attack_result_text.insert(tk.END, "╠" + "═"*43 + "╣\n")
                self.attack_result_text.insert(tk.END, f"║  总计: {total}  优秀: {excellent}  通过: {passed}        ║\n")
                self.attack_result_text.insert(tk.END, f"║  通过率: {100*passed/total:.1f}%                          ║\n")
                self.attack_result_text.insert(tk.END, "╚" + "═"*43 + "╝\n")
                self.progress_var.set(100)
                self.status_var.set(f"全部测试完成 | 通过率: {100*passed/total:.1f}%")
            except Exception as e:
                messagebox.showerror("错误", str(e))
            finally:
                self.attack_btn.config(state='normal')
                self.root.after(0, self._resume_all_videos)
        threading.Thread(target=thread, daemon=True).start()

    def _detect_keyframes(self):
        if not self.video_path:
            messagebox.showwarning("提示", "请先选择视频文件")
            return
        try: threshold = float(self.diff_threshold_var.get())
        except: threshold = 30
        self.status_var.set("正在检测关键帧...")
        def thread():
            try:
                wm = FinalVideoWatermark()
                kf = wm.detect_keyframes(self.video_path, threshold)
                cap = cv2.VideoCapture(self.video_path)
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                cap.release()
                self.keyframe_info_var.set(f"{len(kf)}/{total} 帧 ({100*len(kf)/total:.1f}%)")
                self.status_var.set("关键帧检测完成")
            except Exception as e:
                messagebox.showerror("错误", str(e))
        threading.Thread(target=thread, daemon=True).start()

    def _demo_arnold(self):
        if self.watermark is None:
            self._generate_qr()
            if self.watermark is None: return
        try: iters = int(self.arnold_iter_var.get())
        except: iters = 1
        wm = FinalVideoWatermark()
        self._show_image(self.arnold_before_label, self.watermark, size=70)
        scr = wm._arnold_transform(self.watermark, iters)
        self._show_image(self.arnold_after_label, (scr*255).astype(np.uint8) if scr.max()<=1 else scr, size=70)
        self.status_var.set(f"Arnold置乱完成 ({iters}次迭代)")

    def _save_extracted(self):
        if self.extracted_watermark is not None:
            path = filedialog.asksaveasfilename(defaultextension=".png",
                                                title="保存提取的水印",
                                                filetypes=[("PNG图片", "*.png")])
            if path:
                cv2.imwrite(path, self.extracted_watermark)
                messagebox.showinfo("成功", f"已保存: {path}")
        else:
            messagebox.showwarning("提示", "没有可保存的水印")

    def _export_report(self):
        content = self.attack_result_text.get(1.0, tk.END)
        if content.strip():
            path = os.path.join(self.output_dir, "鲁棒性测试报告.txt")
            with open(path, 'w', encoding='utf-8') as f:
                f.write("视频水印鲁棒性测试报告\n")
                f.write("="*45 + "\n\n")
                f.write(content)
            messagebox.showinfo("成功", f"报告已保存: {path}")
        else:
            messagebox.showwarning("提示", "没有可导出的内容")

    def run(self):
        self.root.mainloop()


def launch_gui():
    app = WatermarkGUI()
    app.run()


if __name__ == "__main__":
    launch_gui()
