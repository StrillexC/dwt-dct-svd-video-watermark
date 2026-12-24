# Known Limitations

This repository is a research and engineering prototype, not a production
copyright-enforcement system.

- **Non-blind extraction:** a video alone is insufficient. A matching encrypted
  session and key are required.
- **No key recovery:** losing `.wmkey` makes the session unreadable.
- **Legacy synchronization marker:** the LSB marker usually disappears after
  lossy video encoding. Extraction falls back to known frame positions.
- **Limited codec coverage:** current benchmarks use OpenCV `mp4v` output.
- **Limited benchmark media:** the built-in demo is synthetic 720p video, not a
  representative production corpus.
- **NC is a blunt metric:** it is binary pixel agreement and depends on the
  black/white balance of the watermark. QR decoding must also be checked.
- **GUI scope:** the Tkinter interface currently works in the same process as
  embedding. Use the CLI for persisted cross-process extraction.
- **Untested production cases:** 1080p/4K, H.264/H.265/AV1, rotation, cropping,
  temporal edits and multi-key lifecycle need separate validation.
- **Not a legal identity mechanism:** the output does not establish copyright
  ownership by itself.
