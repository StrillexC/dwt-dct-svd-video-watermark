# Benchmark Notes

## Current reproducible run

- Date: 2026-12-24
- Operating system: Windows
- Python: 3.14.0
- Media: synthetic 1280x720, 30 fps, 150 frames
- Codec: OpenCV `mp4v`
- Parameters: `alpha=0.1`, `block_size=4`, `embed_ratio=0.25`
- Embedded frames: 40
- Extraction model: non-blind, using the original session metadata for the same run

## Transparency and no-attack extraction

| Metric | Result |
|---|---:|
| Average PSNR | 38.94 dB |
| No-attack NC | 1.0000 |
| Synchronization markers detected | 0 |
| Fallback-extracted frames | 40 |
| QR decoded | `Open Source Watermark Demo` |

## Attack results

| Attack | NC | Pass (`NC >= 0.8`) |
|---|---:|---|
| Gaussian noise sigma=0.01 | 1.0000 | Yes |
| Gaussian noise sigma=0.03 | 1.0000 | Yes |
| Gaussian noise sigma=0.05 | 0.9999 | Yes |
| Salt and pepper 1% | 0.9988 | Yes |
| Salt and pepper 3% | 0.9896 | Yes |
| Salt and pepper 5% | 0.9698 | Yes |
| Median filter 3x3 | 1.0000 | Yes |
| Median filter 5x5 | 0.9999 | Yes |
| JPEG Q=90 | 1.0000 | Yes |
| JPEG Q=50 | 0.9998 | Yes |
| JPEG Q=30 | 1.0000 | Yes |
| Scale 75% | 1.0000 | Yes |
| Scale 50% | 0.9998 | Yes |

## Interpretation

- NC in this project is binary pixel agreement, not a balanced correlation
  coefficient. Its value depends on the watermark's black/white balance.
- Passing NC alone does not prove usability. The extracted QR code must also be
  detected and decoded.
- The embedded result depends on non-blind side information. It must not be
  presented as extraction from video alone.
- This run is a regression demo, not a representative benchmark over real
  videos, encoders or attack combinations.
