#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.calibration import CalibrationConfig, calibrate_camera_directory  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Calibrate a camera from chessboard images")
    parser.add_argument("--images", type=Path, required=True, help="Directory containing calibration images")
    parser.add_argument("--rows", type=int, required=True, help="Chessboard inner-corner rows")
    parser.add_argument("--columns", type=int, required=True, help="Chessboard inner-corner columns")
    parser.add_argument("--square-size", type=float, required=True, help="Physical chessboard square size")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "calibration")
    parser.add_argument("--min-successful-images", type=int, default=3)
    args = parser.parse_args()
    config = CalibrationConfig(
        rows=args.rows,
        columns=args.columns,
        square_size=args.square_size,
        min_successful_images=args.min_successful_images,
    )
    result = calibrate_camera_directory(args.images.resolve(), args.output.resolve(), config)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
