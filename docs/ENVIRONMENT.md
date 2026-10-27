# Environment Audit

Audit date: 2026-09-29

| Item | Observed value | Status |
|---|---|---|
| OS | macOS 26.0.1 build 25A362 | PASS |
| Architecture | arm64 Apple Silicon | PASS |
| Computer | MacBook Air Mac16,13 | PASS |
| CPU | Apple M4, 10 cores (4 performance, 6 efficiency) | PASS |
| RAM | 16 GB | PASS |
| GPU | Apple M4 integrated GPU, 10 cores, Metal; no NVIDIA/CUDA | PASS |
| System Python | 3.9.6 at `/usr/bin/python3` | PASS |
| Homebrew Python | 3.12.13 | PASS |
| Git | 2.52.0 | PASS |
| Homebrew | 7.0.7 after package index update | PASS |
| COLMAP | 4.2.0 Homebrew build, CPU SfM works, compiled without GPU support | PASS |
| OpenCV Python | 4.14.0 in project `.venv` | PASS |
| Open3D Python | 0.19.0 in project `.venv` | PASS |
| OpenMVS | Official v2.4.0 macOS arm64 binary, SHA-256 verified | PASS |
| Disk | 460 GiB total, about 239 GiB free | PASS |
| Build tools | Apple clang 17; Command Line Tools available | PASS |

Run `python scripts/check_environment.py` (or `.venv/bin/python scripts/check_environment.py` after setup) for a machine-readable current snapshot. This file will be updated after dependency installation and verification.

The Homebrew Python 3.12 installation failed `ensurepip` because its `pyexpat` expected a newer symbol than macOS supplied. The project therefore uses a uv-managed Python 3.12.13 environment and does not modify the broken global interpreter.
