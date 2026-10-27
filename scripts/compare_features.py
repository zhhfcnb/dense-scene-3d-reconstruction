#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.core import discover_images, feature_match  # noqa: E402
from dense_reconstruction.experiments import FEATURE_FIELDS, plot_feature_results, write_records  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a repeatable SIFT versus ORB comparison")
    parser.add_argument(
        "--images",
        type=Path,
        default=ROOT / "data" / "processed" / "gerrard_hall" / "smoke" / "images",
    )
    parser.add_argument("--pairs", type=int, default=5)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "experiments" / "features")
    args = parser.parse_args()
    images = discover_images(args.images.resolve())
    if len(images) < 2:
        raise ValueError("At least two images are required for feature comparison")
    pair_count = min(args.pairs, len(images) - 1)
    starts = sorted(set(np.linspace(0, len(images) - 2, pair_count, dtype=int).tolist()))
    output_dir = args.output.resolve()
    matches_dir = output_dir / "matches"
    records: list[dict[str, object]] = []
    for index in starts:
        left, right = images[index], images[index + 1]
        pair_name = f"{left.stem}__{right.stem}"
        for method in ("SIFT", "ORB"):
            visualization = matches_dir / f"{pair_name}_{method.lower()}.jpg"
            stats = feature_match(left, right, method, visualization)
            records.append({
                "method": method,
                "image_pair": f"{left.name} | {right.name}",
                "keypoints_a": stats["keypoints_a"],
                "keypoints_b": stats["keypoints_b"],
                "raw_matches": stats["raw_matches"],
                "good_matches": stats["filtered_matches"],
                "inliers": stats["inliers"],
                "inlier_ratio": stats["inlier_ratio"],
                "runtime_seconds": stats["runtime_seconds"],
                "visualization": str(visualization.relative_to(output_dir)),
            })
    write_records(records, output_dir, "feature_comparison", FEATURE_FIELDS)
    figures = plot_feature_results(records, ROOT / "results" / "experiments" / "figures")
    lines = [
        "# SIFT vs ORB Feature Comparison",
        "",
        f"Compared {len(starts)} adjacent overlapping Gerrard Hall image pairs.",
        "",
        "| Method | Mean Good Matches | Mean Inliers | Mean Inlier Ratio | Mean Runtime s |",
        "|---|---:|---:|---:|---:|",
    ]
    for method in ("SIFT", "ORB"):
        subset = [record for record in records if record["method"] == method]
        lines.append(
            f"| {method} | {np.mean([r['good_matches'] for r in subset]):.1f} | "
            f"{np.mean([r['inliers'] for r in subset]):.1f} | "
            f"{np.mean([r['inlier_ratio'] for r in subset]):.3f} | "
            f"{np.mean([r['runtime_seconds'] for r in subset]):.4f} |"
        )
    (output_dir / "feature_comparison_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"records": len(records), "figures": [str(path) for path in figures]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
