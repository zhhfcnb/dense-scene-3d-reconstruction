from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "dense-reconstruction-matplotlib"))

import matplotlib.pyplot as plt
import numpy as np

IMAGE_COUNT_FIELDS = [
    "experiment_id", "run_id", "input_images", "registered_images", "registration_rate",
    "sparse_points", "raw_dense_points", "processed_dense_points", "sparse_runtime",
    "dense_runtime", "total_runtime", "dense_backend", "status", "error",
]

FEATURE_FIELDS = [
    "method", "image_pair", "keypoints_a", "keypoints_b", "raw_matches",
    "good_matches", "inliers", "inlier_ratio", "runtime_seconds", "visualization",
]


def experiment_preset(image_count: int) -> str:
    if image_count <= 0:
        raise ValueError("Image count must be positive")
    return f"image_count_{image_count:03d}"


def write_records(records: list[dict[str, Any]], output_dir: Path, stem: str, fields: list[str]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"{stem}.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    with (output_dir / f"{stem}.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def write_image_count_summary(records: list[dict[str, Any]], output_dir: Path) -> None:
    lines = [
        "# Image Count Experiment Summary",
        "",
        "All rows use the same preprocessing and dense settings. Values come directly from saved run metrics.",
        "",
        "| Images | Registered | Rate | Sparse Points | Dense Points | Total Time s | Status |",
        "|---:|---:|---:|---:|---:|---:|---|",
    ]
    for record in records:
        lines.append(
            f"| {record.get('input_images', '')} | {record.get('registered_images', '')} | "
            f"{float(record.get('registration_rate', 0)):.1%} | {record.get('sparse_points', '')} | "
            f"{record.get('raw_dense_points', '')} | {float(record.get('total_runtime', 0)):.2f} | "
            f"{record.get('status', '')} |"
        )
    (output_dir / "image_count_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_image_count_results(records: list[dict[str, Any]], figures_dir: Path) -> list[Path]:
    valid = sorted((r for r in records if r.get("status") == "PASS"), key=lambda r: r["input_images"])
    if not valid:
        return []
    figures_dir.mkdir(parents=True, exist_ok=True)
    counts = np.array([r["input_images"] for r in valid])
    outputs: list[Path] = []

    fig, axis = plt.subplots(figsize=(7, 4.5))
    axis.plot(counts, [r["registered_images"] for r in valid], "o-", label="Registered images")
    axis.set_xlabel("Input images")
    axis.set_ylabel("Registered images")
    rate_axis = axis.twinx()
    rate_axis.plot(counts, [100 * r["registration_rate"] for r in valid], "s--", color="#d95f02", label="Registration rate")
    rate_axis.set_ylabel("Registration rate (%)")
    rate_axis.set_ylim(0, 105)
    axis.set_title("Image Count vs Registration")
    axis.grid(alpha=0.25)
    fig.tight_layout()
    path = figures_dir / "image_count_registration.png"
    fig.savefig(path, dpi=180)
    plt.close(fig)
    outputs.append(path)

    for field, ylabel, filename in (
        ("sparse_points", "Sparse points", "image_count_sparse_points.png"),
        ("raw_dense_points", "Dense points", "image_count_dense_points.png"),
        ("total_runtime", "Total runtime (seconds)", "image_count_total_runtime.png"),
    ):
        fig, axis = plt.subplots(figsize=(7, 4.5))
        axis.plot(counts, [r[field] for r in valid], "o-", color="#1b6ca8")
        axis.set_xlabel("Input images")
        axis.set_ylabel(ylabel)
        axis.set_title(f"Image Count vs {ylabel}")
        axis.grid(alpha=0.25)
        fig.tight_layout()
        path = figures_dir / filename
        fig.savefig(path, dpi=180)
        plt.close(fig)
        outputs.append(path)
    return outputs


def plot_feature_results(records: list[dict[str, Any]], figures_dir: Path) -> list[Path]:
    if not records:
        return []
    figures_dir.mkdir(parents=True, exist_ok=True)
    methods = sorted({record["method"] for record in records})
    means = {
        method: {
            field: float(np.mean([record[field] for record in records if record["method"] == method]))
            for field in ("good_matches", "inliers", "runtime_seconds")
        }
        for method in methods
    }
    x = np.arange(len(methods))
    fig, axis = plt.subplots(figsize=(7, 4.5))
    width = 0.36
    axis.bar(x - width / 2, [means[m]["good_matches"] for m in methods], width, label="Good matches")
    axis.bar(x + width / 2, [means[m]["inliers"] for m in methods], width, label="RANSAC inliers")
    axis.set_xticks(x, methods)
    axis.set_ylabel("Mean count per pair")
    axis.set_title("SIFT vs ORB Matches and Inliers")
    axis.legend()
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    matches_path = figures_dir / "feature_matches_inliers.png"
    fig.savefig(matches_path, dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7, 4.5))
    axis.bar(methods, [means[m]["runtime_seconds"] for m in methods], color=["#1b6ca8", "#d95f02"][:len(methods)])
    axis.set_ylabel("Mean runtime per pair (seconds)")
    axis.set_title("SIFT vs ORB Runtime")
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    runtime_path = figures_dir / "feature_runtime.png"
    fig.savefig(runtime_path, dpi=180)
    plt.close(fig)
    return [matches_path, runtime_path]
