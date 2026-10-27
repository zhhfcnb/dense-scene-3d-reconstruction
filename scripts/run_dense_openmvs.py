#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.core import run_openmvs_dense, write_metrics  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the OpenMVS dense fallback on a COLMAP-undistorted run")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--resolution-level", type=int, default=1)
    parser.add_argument("--max-threads", type=int, default=6)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    dense_dir = run_dir / "dense"
    if not (dense_dir / "sparse" / "cameras.bin").is_file():
        raise ValueError(f"Missing COLMAP-undistorted model in {dense_dir}")
    metrics_path = run_dir / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}
    started = time.perf_counter()
    try:
        metrics.update(run_openmvs_dense(run_dir, args.resolution_level, args.max_threads))
        metrics["warnings"] = [
            "COLMAP PatchMatch Stereo is unavailable because the installed macOS build has no CUDA; OpenMVS CPU fallback was used."
        ]
        metrics["status"] = "PASS"
        metrics.pop("error", None)
    except Exception as exc:
        metrics["status"] = "FAIL"
        metrics["error"] = str(exc)
        raise
    finally:
        metrics["openmvs_total_seconds"] = time.perf_counter() - started
        write_metrics(run_dir, metrics)
        print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
