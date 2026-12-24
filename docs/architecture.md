# Architecture

## Processing pipeline

The prototype embeds a QR watermark into the Y channel of a video:

1. Convert each BGR frame to YUV and take the luminance channel.
2. Apply one-level Haar DWT and work in the LL sub-band.
3. Split the LL sub-band into `block_size x block_size` blocks.
4. Use the first block column for a legacy LSB synchronization marker.
5. On the remaining blocks, apply 2-D DCT and SVD.
6. Modify the largest singular value with `S'[0] = S[0] * (1 + alpha * w)`.
7. Invert SVD, DCT, DWT and color conversion.

Extraction reverses the transform and reconstructs the four QR quadrants from
multiple embedded frames. QR finder, timing and alignment pixels are restored
from encrypted side information.

## Modules

- `video_watermark/final_watermark.py`: transform pipeline, video embedding,
  extraction and QR reconstruction.
- `video_watermark/session.py`: encrypted persistence of non-blind extraction
  information using Fernet authenticated encryption.
- `video_watermark/cli.py`: cross-process `embed` and `extract` commands.
- `video_watermark/gui.py`: Tkinter desktop interface for an in-process demo.
- `video_watermark/attacks.py`: reusable attack simulation helpers.
- `main_720p.py`: reproducible end-to-end benchmark and attack demo.

## Session model

The scheme is non-blind. Extraction requires:

- The watermarked or attacked video.
- The encrypted `.wmsession` file created during embedding.
- The matching `.wmkey` file.

The session contains frame metadata, original singular values, QR structure
information and a copy of the original watermark. It is not embedded in the
video. Do not publish either the session or key for a protected production
video. Losing the key makes the session unrecoverable.

## Why an encrypted sidecar exists

The original graduation-project implementation kept this information only in a
Python object. Closing the application made extraction impossible. The
sidecar makes the prototype usable across processes and machines that share
the required secret. It does not turn the algorithm into a blind watermarking
scheme.
