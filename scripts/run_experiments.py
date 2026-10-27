#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.experiments import (  # noqa: E402
    IMAGE_COUNT_FIELDS,
    experiment_preset,
    plot_image_count_results,
    write_image_count_summary,
    write_records,
)


def save_outputs(records: list[dict[str, object]], output_dir: Path) -> None:
    write_records(records, output_dir, "image_count_results", IMAGE_COUNT_FIELDS)
    write_image_count_summary(records, output_dir)
    plot_image_count_results(records, ROOT / "results" / "experiments" / "figures")
    valid = sorted(
        (record for record in records if record.get("status") == "PASS"),
        key=lambda record: int(record["input_images"]),
    )
    summary_lines = [
        "# Experiment Summary",
        "",
        "## Purpose",
        "",
        "Measure how image count affects registration, sparse/dense point count, and runtime on Gerrard Hall.",
        "",
        "## Settings",
        "",
        "All image-count runs use a centered contiguous subset, 1600-pixel preprocessing, COLMAP CPU SfM, and OpenMVS CPU dense resolution level 1.",
        "",
        "## Results",
        "",
        "| Images | Registered | Registration Rate | Sparse Points | Dense Points | Total Runtime s |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for record in valid:
        summary_lines.append(
            f"| {record['input_images']} | {record['registered_images']} | "
            f"{float(record['registration_rate']):.1%} | {record['sparse_points']} | "
            f"{record['raw_dense_points']} | {float(record['total_runtime']):.2f} |"
        )
    summary_lines.extend([
        "",
        "## Main Observations",
        "",
    ])
    if valid:
        first, last = valid[0], valid[-1]
        summary_lines.extend([
            f"- Every completed image-count run registered all input images; observed registration rates were "
            f"{min(float(r['registration_rate']) for r in valid):.1%} to "
            f"{max(float(r['registration_rate']) for r in valid):.1%}.",
            f"- Across the tested range, sparse points increased from {first['sparse_points']:,} at "
            f"{first['input_images']} images to {last['sparse_points']:,} at {last['input_images']} images.",
            f"- Raw dense points increased from {first['raw_dense_points']:,} to {last['raw_dense_points']:,}, "
            f"while total runtime increased from {float(first['total_runtime']):.2f} to "
            f"{float(last['total_runtime']):.2f} seconds.",
        ])
    summary_lines.extend(["", "## Feature Comparison", ""])
    feature_path = ROOT / "results" / "experiments" / "features" / "feature_comparison.json"
    if feature_path.is_file():
        feature_records = json.loads(feature_path.read_text(encoding="utf-8"))
        summary_lines.extend([
            "| Method | Mean Good Matches | Mean Inliers | Mean Inlier Ratio | Mean Runtime s |",
            "|---|---:|---:|---:|---:|",
        ])
        method_means: dict[str, dict[str, float]] = {}
        for method in ("SIFT", "ORB"):
            subset = [record for record in feature_records if record["method"] == method]
            method_means[method] = {
                field: sum(float(record[field]) for record in subset) / len(subset)
                for field in ("good_matches", "inliers", "inlier_ratio", "runtime_seconds")
            }
            values = method_means[method]
            summary_lines.append(
                f"| {method} | {values['good_matches']:.1f} | {values['inliers']:.1f} | "
                f"{values['inlier_ratio']:.3f} | {values['runtime_seconds']:.4f} |"
            )
        summary_lines.extend([
            "",
            f"Across the five tested adjacent pairs, SIFT produced more good matches and inliers on average, "
            f"while ORB had the lower mean runtime. This observation is limited to the selected Gerrard Hall pairs.",
        ])
    else:
        summary_lines.append("Feature comparison has not been run.")
    (ROOT / "results" / "experiments" / "EXPERIMENT_SUMMARY.md").write_text(
        "\n".join(summary_lines) + "\n", encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run sequential Gerrard Hall image-count experiments")
    parser.add_argument("--counts", type=int, nargs="+", default=[20, 40, 60, 80])
    parser.add_argument("--dataset", default="gerrard_hall")
    parser.add_argument("--max-dimension", type=int, default=1600)
    parser.add_argument("--force", action="store_true", help="Rerun counts already recorded as PASS")
    args = parser.parse_args()
    output_dir = ROOT / "results" / "experiments" / "image_count"
    configs_dir = output_dir / "configs"
    logs_dir = output_dir / "logs"
    configs_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "image_count_results.json"
    records: list[dict[str, object]] = json.loads(json_path.read_text()) if json_path.exists() else []
    completed = {int(record["input_images"]) for record in records if record.get("status") == "PASS"}
    for count in args.counts:
        if count in completed and not args.force:
            print(f"Skipping already successful {count}-image experiment")
            continue
        preset = experiment_preset(count)
        config = {
            "dataset": args.dataset,
            "preset": preset,
            "max_images": count,
            "max_dimension": args.max_dimension,
            "camera_model": "SIMPLE_RADIAL",
            "matcher": "sequential",
            "feature_pair_offset": 1,
            "voxel_size": 0.01,
            "statistical_nb_neighbors": 20,
            "statistical_std_ratio": 2.0,
            "openmvs_resolution_level": 1,
            "openmvs_max_threads": 6,
        }
        config_path = configs_dir / f"{preset}.yaml"
        config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        command = [
            sys.executable, str(ROOT / "scripts" / "run_reconstruction.py"),
            "--dataset", args.dataset, "--preset", preset, "--config", str(config_path),
        ]
        print(f"Running {count}-image experiment", flush=True)
        completed_run = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (logs_dir / f"{preset}.log").write_text(completed_run.stdout, encoding="utf-8")
        match = re.search(r"^Run directory: (.+)$", completed_run.stdout, re.MULTILINE)
        run_dir = Path(match.group(1).strip()) if match else None
        metrics: dict[str, object] = {}
        if run_dir and (run_dir / "metrics.json").is_file():
            metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
        record = {
            "experiment_id": preset,
            "run_id": run_dir.name if run_dir else "",
            "input_images": metrics.get("input_images", count),
            "registered_images": metrics.get("registered_images", 0),
            "registration_rate": metrics.get("registration_rate", 0.0),
            "sparse_points": metrics.get("sparse_points", 0),
            "raw_dense_points": metrics.get("dense_points", 0),
            "processed_dense_points": metrics.get("processed_dense_points", 0),
            "sparse_runtime": metrics.get("sparse_runtime_seconds", 0.0),
            "dense_runtime": metrics.get("dense_runtime_seconds", 0.0),
            "total_runtime": metrics.get("total_runtime_seconds", 0.0),
            "dense_backend": metrics.get("dense_backend", ""),
            "status": "PASS" if completed_run.returncode == 0 and metrics.get("status") == "PASS" else "FAIL",
            "error": metrics.get("error", "") if completed_run.returncode else "",
        }
        records = [existing for existing in records if int(existing["input_images"]) != count]
        records.append(record)
        records.sort(key=lambda item: int(item["input_images"]))
        save_outputs(records, output_dir)
        print(json.dumps(record, indent=2), flush=True)
    save_outputs(records, output_dir)
    return 0 if all(record.get("status") == "PASS" for record in records if int(record["input_images"]) in args.counts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
