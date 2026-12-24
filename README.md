# DWT-DCT-SVD Video Watermark

[简体中文](README.md) | [English](README.en.md)

一个基于 DWT-DCT-SVD 的可复现视频鲁棒水印研究原型。项目将二维码水印嵌入
720p 视频的亮度通道，并提供水印嵌入、攻击模拟、跨进程提取和二维码解码检查。

[Release v0.1.0](https://github.com/gggg413/dwt-dct-svd-video-watermark/releases/tag/v0.1.0) |
[Demo video](https://github.com/gggg413/dwt-dct-svd-video-watermark/releases/download/v0.1.0/v0.1.0-demo.mp4) |
[Good first issues](https://github.com/gggg413/dwt-dct-svd-video-watermark/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) |
[Contributing](CONTRIBUTING.md)

> **项目状态：v0.1.0 研究原型。** 当前方案为非盲水印，提取需要与视频分开保存的
> 加密会话文件和密钥，不能只凭视频完成第三方验证。

## 功能

- Haar DWT、分块 DCT 和 SVD 多级变换嵌入。
- Arnold 置乱、周期性分帧嵌入和多帧融合。
- 对高斯噪声、椒盐噪声、中值滤波、JPEG 压缩和缩放攻击的演示测试。
- 使用 Fernet 认证加密保存跨进程提取所需的非盲侧信息。
- 命令行嵌入/提取、Tkinter GUI 和可复现 720p 演示。
- Windows GitHub Actions 自动化测试。

## 输出示例

![Embedded video frame](docs/assets/watermarked-frame.png)

经 13 项攻击演示后，无攻击场景的提取二维码如下：

![Extracted QR watermark](docs/assets/extracted-watermark.png)

## 环境

- Windows 10/11 64 位
- Python 3.11 及以上
- 依赖版本见 `requirements.txt`

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 命令行使用

### 1. 生成测试视频

```powershell
python examples\generate_demo.py demo_input.mp4 --duration 3 --fps 30
```

### 2. 嵌入水印

```powershell
python -m video_watermark.cli embed demo_input.mp4 marked.mp4 `
  --qr-text "Copyright 2026 gggg413" `
  --session protected.wmsession `
  --key protected.wmkey `
  --watermark-out output\watermark.png
```

### 3. 在新进程中提取

```powershell
python -m video_watermark.cli extract marked.mp4 `
  --session protected.wmsession `
  --key protected.wmkey `
  --output output\extracted.png
```

`.wmsession` 包含原始奇异值、帧位置和二维码结构信息；`.wmkey` 是解密密钥。两者
都不应提交到 Git。缺少正确密钥时将无法解密会话。

## GUI

```powershell
python run_gui.py
```

GUI 适合嵌入、预览和同进程演示。需要关闭程序后再次提取时，请使用上面的 CLI
流程。

## 完整演示

```powershell
python main_720p.py --output-dir benchmark-output
```

该命令创建 150 帧合成 720p 视频，嵌入 40 帧水印，并执行无攻击提取和 13 项攻击。
输出目录包含报告、对比帧、含水印视频、攻击视频和提取二维码。

## 本次基准

2026-12-24 在 Windows、Python 3.14.0 环境中：

- 参数：`alpha=0.1`、`block_size=4`、`embed_ratio=0.25`。
- 平均 PSNR：`38.94 dB`。
- 无攻击提取：`NC=1.0000`，二维码解码为 `Open Source Watermark Demo`。
- 13 项攻击：全部达到 `NC>=0.8`，最低 `NC=0.9698`。
- 同步标记检测在 mp4v 编码后为 0 帧，提取通过已知嵌入位置回退完成。

完整数据与测试边界见 [docs/benchmarks.md](docs/benchmarks.md)。该结果来自合成视频
和同组加密侧信息，不应外推到未测试的真实业务场景。

## 测试

```powershell
python -m pytest
```

测试覆盖评价函数、Fernet 错误密钥拒绝、CLI 嵌入/提取，以及新实例加载加密会话后
提取并解码二维码。

## 已知限制

- 非盲提取依赖会话文件和密钥，不是盲水印。
- 密钥丢失后无法恢复侧信息。
- LSB 同步位在 mp4v 编码后基本失效，目前依赖帧位置回退。
- 当前基准仅覆盖合成 720p 视频和 mp4v。
- 尚未覆盖 1080p/4K、H.264/H.265/AV1、旋转、裁剪和时序编辑。
- GUI 本轮只保证同进程使用，跨进程流程由 CLI 提供。

详见 [docs/limits.md](docs/limits.md) 与 [docs/architecture.md](docs/architecture.md)。

## 项目结构

```text
video_watermark/      核心算法、会话加密、CLI 和 GUI
main_720p.py          720p 全流程演示
examples/             小型测试视频生成器
tests/                pytest 自动化测试
docs/                 架构、基准和限制说明
.github/              Issue/PR 模板与 Windows CI
```

## 参与贡献

欢迎提交可复现的 Bug、文档改进、测试和算法增强。开始前请阅读
[CONTRIBUTING.md](CONTRIBUTING.md)；安全问题请按 [SECURITY.md](SECURITY.md) 处理。
请不要提交密钥、会话文件、私人视频、个人信息或无权公开的素材。

第一次参与可以从
[good first issue](https://github.com/gggg413/dwt-dct-svd-video-watermark/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
中选择一个范围明确的任务。每个 PR 应聚焦一个 Issue，说明测试方法，并保持改动可审查。
维护者以 24-48 小时内回复新 Issue、尽快审查新 PR 为目标。

请通过真实运行、Issue、测试、文档和代码贡献参与项目，不购买或互刷 Star、Fork、PR
或 Contributors。

## 许可证

本项目采用 [Apache License 2.0](LICENSE)。
