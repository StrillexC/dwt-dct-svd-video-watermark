# DWT-DCT-SVD Video Watermark

[English](README.en.md) | [简体中文](README.md)

A reproducible research prototype for robust video watermarking with
DWT-DCT-SVD. The project embeds a QR-code watermark into the luminance channel
of 720p video and provides embedding, attack simulation, cross-process
extraction, and QR decoding checks.

[Release v0.1.0](https://github.com/gggg413/dwt-dct-svd-video-watermark/releases/tag/v0.1.0) |
[Demo video](https://github.com/gggg413/dwt-dct-svd-video-watermark/releases/download/v0.1.0/v0.1.0-demo.mp4) |
[Good first issues](https://github.com/gggg413/dwt-dct-svd-video-watermark/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) |
[Contributing](CONTRIBUTING.md)

> **Status: v0.1.0 research prototype.** This is a non-blind watermarking
> scheme. Extraction requires an encrypted session file and matching key stored
> separately from the video. The video alone is not sufficient for third-party
> verification.

## Features

- Multi-stage embedding with Haar DWT, block DCT, and SVD.
- Arnold scrambling, periodic frame embedding, and multi-frame fusion.
- Straight-through attack demos for Gaussian noise, salt-and-pepper noise,
  median filtering, JPEG compression, and scaling.
- Fernet authenticated encryption for the side information required by
  cross-process non-blind extraction.
- Command-line embedding and extraction, a Tkinter GUI, and a reproducible
  720p demo.
- Automated tests on Windows with GitHub Actions.

## Example Outputs

![Embedded video frame](docs/assets/watermarked-frame.png)

After the 13-case attack demo, the no-attack extracted QR watermark is:

![Extracted QR watermark](docs/assets/extracted-watermark.png)

## Requirements

- Windows 10/11 64-bit
- Python 3.11 or newer
- Dependency versions are listed in `requirements.txt`

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Command-Line Usage

### 1. Generate a test video

```powershell
python examples\generate_demo.py demo_input.mp4 --duration 3 --fps 30
```

### 2. Embed a watermark

```powershell
python -m video_watermark.cli embed demo_input.mp4 marked.mp4 `
  --qr-text "Copyright 2026 gggg413" `
  --session protected.wmsession `
  --key protected.wmkey `
  --watermark-out output\watermark.png
```

### 3. Extract in a new process

```powershell
python -m video_watermark.cli extract marked.mp4 `
  --session protected.wmsession `
  --key protected.wmkey `
  --output output\extracted.png
```

The `.wmsession` file contains original singular values, frame positions, and QR
structure information. The `.wmkey` file is the decryption key. Do not commit
either file to Git. Extraction fails when the matching key is unavailable.

## GUI

```powershell
python run_gui.py
```

The GUI is intended for embedding, previewing, and in-process demonstrations.
Use the CLI workflow above when extraction must continue after the application
is closed.

## Full Demo

```powershell
python main_720p.py --output-dir benchmark-output
```

The command creates a synthetic 150-frame 720p video, embeds 40 frames, performs
no-attack extraction, and runs 13 simulated attacks. The output directory
contains the report, comparison frames, watermarked video, attacked videos, and
extracted QR image.

## Current Benchmark

Verified on Windows with Python 3.14.0 on 2026-12-24:

- Parameters: `alpha=0.1`, `block_size=4`, `embed_ratio=0.25`.
- Average PSNR: `38.94 dB`.
- No-attack extraction: `NC=1.0000`; QR decoding returned
  `Open Source Watermark Demo`.
- All 13 attacks reached `NC>=0.8`; the minimum was `NC=0.9698`.
- The synchronization marker was detected in 0 frames after mp4v encoding;
  extraction used the known embedding-position fallback.

See [docs/benchmarks.md](docs/benchmarks.md) for full data and test boundaries.
These results use synthetic video and the same encrypted side information. Do
not extrapolate them to untested production scenarios.

## Tests

```powershell
python -m pytest
```

Tests cover metric functions, rejection of an incorrect Fernet key, CLI
embedding and extraction, and loading an encrypted session in a fresh instance
to extract and decode the QR watermark.

## Known Limitations

- Extraction is non-blind and requires the session file and key.
- Losing the key makes the side information unrecoverable.
- The LSB synchronization field is generally destroyed by mp4v encoding, so the
  current implementation relies on frame-position fallback.
- The current benchmark covers only synthetic 720p video and mp4v.
- 1080p/4K, H.264/H.265/AV1, rotation, cropping, and temporal edits are not
  covered yet.
- The GUI currently guarantees in-process use; persistent extraction is
  provided by the CLI.

See [docs/limits.md](docs/limits.md) and
[docs/architecture.md](docs/architecture.md) for details.

## Repository Layout

```text
video_watermark/      Core algorithm, encrypted sessions, CLI, and GUI
main_720p.py          Full 720p demonstration
examples/             Small test-video generator
tests/                Automated pytest suite
docs/                 Architecture, benchmark, and limitation notes
.github/              Issue/PR templates and Windows CI
```

## Contributing

Reproducible bug reports, documentation improvements, tests, and algorithm
enhancements are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before
starting. Report security issues according to [SECURITY.md](SECURITY.md).
Never submit keys, session files, private videos, personal information, or
material you are not authorized to publish.

New contributors can start with a focused task from the
[good first issues](https://github.com/gggg413/dwt-dct-svd-video-watermark/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).
Keep each pull request focused on one issue, explain how it was tested, and
keep the change easy to review. The maintainer targets a response to new issues
within 24-48 hours and reviews new pull requests as soon as possible.

Please contribute through real usage, issues, tests, documentation, and code.
Do not buy or exchange Stars, Forks, pull requests, or Contributors.

## License

This project is licensed under the [Apache License 2.0](LICENSE).
