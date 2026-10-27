#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import open3d as o3d

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.core import resolve_run_directory  # noqa: E402


def ensure_preview(point_cloud: Path, preview: Path) -> None:
    if preview.is_file():
        return
    completed = subprocess.run([
        sys.executable, str(ROOT / "scripts" / "render_pointcloud_preview.py"),
        str(point_cloud), str(preview),
    ], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if completed.returncode != 0:
        raise RuntimeError(f"Preview generation failed:\n{completed.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Show an existing successful reconstruction run")
    parser.add_argument("--dataset", default="gerrard_hall")
    parser.add_argument("--run", default="latest", help="Run ID, run directory, or latest")
    parser.add_argument("--no-gui", action="store_true")
    args = parser.parse_args()
    run_dir = resolve_run_directory(ROOT / "results" / "runs", args.run, args.dataset)
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    sparse_cloud = run_dir / metrics.get("sparse_point_cloud", "sparse/sparse.ply")
    dense_cloud = run_dir / metrics.get("processed_point_cloud", "dense/scene_dense_processed.ply")
    if not sparse_cloud.is_file():
        raise FileNotFoundError(f"Missing sparse point cloud: {sparse_cloud}")
    if not dense_cloud.is_file():
        raise FileNotFoundError(f"Missing processed dense point cloud: {dense_cloud}")
    feature_images = sorted((run_dir / "feature_matching").glob("*.jpg"))
    if not feature_images:
        raise FileNotFoundError(f"No feature visualizations found in {run_dir / 'feature_matching'}")
    sparse_preview = run_dir / "figures" / "sparse_preview.png"
    dense_preview = run_dir / "figures" / "dense_preview.png"
    ensure_preview(sparse_cloud, sparse_preview)
    ensure_preview(dense_cloud, dense_preview)
    cloud = o3d.io.read_point_cloud(str(dense_cloud))
    if cloud.is_empty():
        raise RuntimeError(f"Open3D loaded an empty cloud: {dense_cloud}")
    summary = {
        "run_id": run_dir.name,
        "dataset": metrics.get("dataset"),
        "input_images": metrics.get("input_images"),
        "registered_images": metrics.get("registered_images"),
        "registration_rate": metrics.get("registration_rate"),
        "sparse_points": metrics.get("sparse_points"),
        "dense_points": metrics.get("dense_points"),
        "processed_dense_points": len(cloud.points),
        "dense_backend": metrics.get("dense_backend"),
        "total_runtime_seconds": metrics.get("total_runtime_seconds"),
        "feature_visualizations": [str(path) for path in feature_images],
        "sparse_preview": str(sparse_preview),
        "dense_preview": str(dense_preview),
        "processed_dense_point_cloud": str(dense_cloud),
    }
    print(json.dumps(summary, indent=2))
    if args.no_gui:
        return 0
    if sys.platform == "darwin":
        for path in [feature_images[0], sparse_preview, dense_preview]:
            subprocess.Popen(["open", str(path)])
    o3d.visualization.draw_geometries([cloud], window_name=f"Dense Reconstruction {run_dir.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
