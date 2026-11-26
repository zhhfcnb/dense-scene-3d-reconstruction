#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dense_reconstruction.core import (  # noqa: E402
    feature_match,
    load_config,
    new_run_directory,
    prepare_smoke_dataset,
    process_point_cloud,
    run_openmvs_dense,
    run_command,
    validate_images,
    write_metrics,
)


def parse_colmap_model(run_dir: Path) -> tuple[int, int]:
    converter = shutil.which("colmap")
    if not converter:
        return 0, 0
    text_dir = run_dir / "sparse" / "text"
    text_dir.mkdir(parents=True, exist_ok=True)
    run_command([
        converter, "model_converter", "--input_path", str(run_dir / "sparse" / "0"),
        "--output_path", str(text_dir), "--output_type", "TXT",
    ], run_dir / "logs" / "model_converter.log")
    run_command([
        converter, "model_converter", "--input_path", str(run_dir / "sparse" / "0"),
        "--output_path", str(run_dir / "sparse" / "sparse.ply"), "--output_type", "PLY",
    ], run_dir / "logs" / "model_converter_ply.log")
    images_file = text_dir / "images.txt"
    points_file = text_dir / "points3D.txt"
    registered = sum(1 for line in images_file.read_text().splitlines() if line and not line.startswith("#")) // 2
    sparse_points = sum(1 for line in points_file.read_text().splitlines() if line and not line.startswith("#"))
    return registered, sparse_points


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the v0.1 reconstruction smoke test")
    parser.add_argument("--dataset", default="gerrard_hall")
    parser.add_argument("--preset", default="smoke")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "smoke.yaml")
    parser.add_argument("--input-dir", type=Path, help="Optional raw-image directory for public or self-collected data")
    parser.add_argument("--skip-dense", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config)
    raw_dir = args.input_dir.resolve() if args.input_dir else ROOT / "data" / "public" / args.dataset / "raw"
    smoke_dir = ROOT / "data" / "processed" / args.dataset / args.preset / "images"
    run_dir = new_run_directory(ROOT / "results" / "runs")
    print(f"Run directory: {run_dir}", flush=True)
    (run_dir / "config_used.yaml").write_text(args.config.read_text(), encoding="utf-8")
    metrics = {
        "dataset": args.dataset,
        "preset": args.preset,
        "max_dimension": int(config["max_dimension"]),
        "status": "RUNNING",
    }
    total_started = time.perf_counter()
    try:
        print("UI_STAGE: Preparing images", flush=True)
        images = prepare_smoke_dataset(raw_dir, smoke_dir, int(config["max_images"]), int(config["max_dimension"]))
        records = validate_images(smoke_dir)
        metrics["input_images"] = len(records)
        pair_offset = int(config.get("feature_pair_offset", 1))
        for method in ("SIFT", "ORB"):
            stats = feature_match(images[0], images[pair_offset], method, run_dir / "feature_matching" / f"{method.lower()}_inliers.jpg")
            metrics[f"{method.lower()}_feature_stats"] = stats
        colmap = shutil.which("colmap")
        if not colmap:
            raise RuntimeError("COLMAP is not installed or not on PATH")
        database = run_dir / "database.db"
        print("UI_STAGE: Feature extraction", flush=True)
        metrics["feature_extraction_seconds"] = run_command([
            colmap, "feature_extractor", "--database_path", str(database), "--image_path", str(smoke_dir),
            "--ImageReader.camera_model", str(config["camera_model"]), "--ImageReader.single_camera", "1",
            "--FeatureExtraction.use_gpu", "0",
        ], run_dir / "logs" / "colmap_feature_extractor.log")
        matcher = "sequential_matcher" if config.get("matcher") == "sequential" else "exhaustive_matcher"
        print("UI_STAGE: Feature matching", flush=True)
        metrics["matching_seconds"] = run_command([
            colmap, matcher, "--database_path", str(database), "--FeatureMatching.use_gpu", "0",
        ], run_dir / "logs" / "colmap_matcher.log")
        sparse_dir = run_dir / "sparse"
        print("UI_STAGE: Sparse reconstruction", flush=True)
        metrics["sparse_runtime_seconds"] = run_command([
            colmap, "mapper", "--database_path", str(database), "--image_path", str(smoke_dir),
            "--output_path", str(sparse_dir),
        ], run_dir / "logs" / "colmap_mapper.log")
        if not (sparse_dir / "0").exists():
            raise RuntimeError("COLMAP mapper produced no sparse model")
        registered, sparse_points = parse_colmap_model(run_dir)
        metrics.update({
            "registered_images": registered,
            "registration_rate": registered / len(records),
            "sparse_points": sparse_points,
        })
        metrics["sparse_point_cloud"] = "sparse/sparse.ply"
        if not args.skip_dense:
            print("UI_STAGE: Dense reconstruction", flush=True)
            dense_dir = run_dir / "dense"
            metrics["undistort_seconds"] = run_command([
                colmap, "image_undistorter", "--image_path", str(smoke_dir),
                "--input_path", str(sparse_dir / "0"), "--output_path", str(dense_dir),
                "--output_type", "COLMAP", "--max_image_size", str(config["max_dimension"]),
            ], run_dir / "logs" / "colmap_image_undistorter.log")
            try:
                metrics["dense_runtime_seconds"] = run_command([
                    colmap, "patch_match_stereo", "--workspace_path", str(dense_dir),
                    "--workspace_format", "COLMAP", "--PatchMatchStereo.max_image_size", str(config["max_dimension"]),
                ], run_dir / "logs" / "colmap_patch_match_stereo.log")
                fused = dense_dir / "fused.ply"
                metrics["fusion_seconds"] = run_command([
                    colmap, "stereo_fusion", "--workspace_path", str(dense_dir),
                    "--workspace_format", "COLMAP", "--input_type", "geometric", "--output_path", str(fused),
                ], run_dir / "logs" / "colmap_stereo_fusion.log")
                processed = dense_dir / "fused_processed.ply"
                print("UI_STAGE: Point cloud processing", flush=True)
                metrics.update(process_point_cloud(fused, processed, float(config["voxel_size"])))
                metrics.update({
                    "dense_backend": "COLMAP",
                    "dense_point_cloud": "dense/fused.ply",
                    "processed_point_cloud": "dense/fused_processed.ply",
                })
            except RuntimeError as colmap_dense_error:
                metrics["warnings"] = [
                    f"COLMAP dense failed ({colmap_dense_error}); OpenMVS CPU fallback was used."
                ]
                metrics.update(run_openmvs_dense(
                    run_dir,
                    resolution_level=int(config.get("openmvs_resolution_level", 1)),
                    max_threads=int(config.get("openmvs_max_threads", 6)),
                    voxel_size=float(config["voxel_size"]),
                ))
        metrics["status"] = "PASS"
        print("UI_STAGE: Complete", flush=True)
    except Exception as exc:
        metrics["status"] = "FAIL"
        metrics["error"] = str(exc)
        raise
    finally:
        metrics["total_runtime_seconds"] = time.perf_counter() - total_started
        write_metrics(run_dir, metrics)
        print(f"Run directory: {run_dir}")
        print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
