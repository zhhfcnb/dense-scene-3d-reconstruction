from __future__ import annotations

import csv
import json
import logging
import shutil
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np
import yaml
from PIL import Image, ImageStat

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def discover_images(directory: Path) -> list[Path]:
    return sorted(
        path for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


@dataclass
class ImageRecord:
    path: str
    readable: bool
    width: int = 0
    height: int = 0
    brightness_mean: float = 0.0
    blur_variance: float = 0.0
    error: str | None = None


def inspect_image(path: Path) -> ImageRecord:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            rgb = image.convert("RGB")
            width, height = rgb.size
            brightness = float(ImageStat.Stat(rgb.convert("L")).mean[0])
        gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            raise ValueError("OpenCV could not decode the image")
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        return ImageRecord(str(path), True, width, height, brightness, blur)
    except Exception as exc:  # input validation must report every bad file
        return ImageRecord(str(path), False, error=str(exc))


def validate_images(directory: Path) -> list[ImageRecord]:
    images = discover_images(directory)
    if not images:
        raise ValueError(f"No JPG/JPEG/PNG images found in {directory}")
    records = [inspect_image(path) for path in images]
    bad = [record for record in records if not record.readable]
    if bad:
        raise ValueError(f"{len(bad)} unreadable image(s) found")
    return records


def prepare_smoke_dataset(raw_dir: Path, output_dir: Path, count: int, max_dimension: int) -> list[Path]:
    images = discover_images(raw_dir)
    if len(images) < count:
        raise ValueError(f"Requested {count} images, but only {len(images)} are available")
    # A centered, contiguous block avoids endpoints while preserving capture order/overlap.
    start = max(0, (len(images) - count) // 2)
    selected = images[start:start + count]
    output_dir.parent.mkdir(parents=True, exist_ok=True)

    # This directory is passed directly to COLMAP, so it must contain images only.
    # Refuse to replace a directory containing unknown files rather than deleting them.
    if output_dir.exists():
        unexpected = [
            path for path in output_dir.iterdir()
            if path.is_symlink()
            or not path.is_file()
            or (path.suffix.lower() not in IMAGE_SUFFIXES and path.name != "manifest.json")
        ]
        if unexpected:
            names = ", ".join(path.name for path in unexpected)
            raise RuntimeError(f"Refusing to clean unexpected entries in {output_dir}: {names}")

    staging_dir = Path(tempfile.mkdtemp(prefix=f".{output_dir.name}-", dir=output_dir.parent))
    try:
        for source in selected:
            destination = staging_dir / source.name
            with Image.open(source) as image:
                image = image.convert("RGB")
                scale = min(1.0, max_dimension / max(image.size))
                if scale < 1.0:
                    size = tuple(max(1, round(value * scale)) for value in image.size)
                    image = image.resize(size, Image.Resampling.LANCZOS)
                image.save(destination, quality=92, optimize=True)
        if len(discover_images(staging_dir)) != count or len(list(staging_dir.iterdir())) != count:
            raise RuntimeError(f"Prepared image count does not match requested count {count}")
        if output_dir.exists():
            shutil.rmtree(output_dir)
        staging_dir.replace(output_dir)
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

    outputs = discover_images(output_dir)
    manifest = {
        "source": str(raw_dir),
        "selection": "centered contiguous block in lexical filename order",
        "start_index": start,
        "count": count,
        "max_dimension": max_dimension,
        "files": [path.name for path in outputs],
    }
    (output_dir.parent / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return outputs


def feature_match(image_a: Path, image_b: Path, method: str, output_path: Path) -> dict[str, Any]:
    left = cv2.imread(str(image_a), cv2.IMREAD_COLOR)
    right = cv2.imread(str(image_b), cv2.IMREAD_COLOR)
    if left is None or right is None:
        raise ValueError("Could not read feature-matching input images")
    started = time.perf_counter()
    method = method.upper()
    if method == "SIFT":
        detector = cv2.SIFT_create(nfeatures=8000)
        norm = cv2.NORM_L2
    elif method == "ORB":
        detector = cv2.ORB_create(nfeatures=8000)
        norm = cv2.NORM_HAMMING
    else:
        raise ValueError(f"Unsupported feature method: {method}")
    keypoints_a, descriptors_a = detector.detectAndCompute(left, None)
    keypoints_b, descriptors_b = detector.detectAndCompute(right, None)
    if descriptors_a is None or descriptors_b is None:
        raise ValueError("Feature descriptors could not be computed")
    pairs = cv2.BFMatcher(norm).knnMatch(descriptors_a, descriptors_b, k=2)
    good = [first for first, second in pairs if first.distance < 0.75 * second.distance]
    inlier_mask = np.zeros(len(good), dtype=np.uint8)
    if len(good) >= 8:
        points_a = np.float32([keypoints_a[m.queryIdx].pt for m in good])
        points_b = np.float32([keypoints_b[m.trainIdx].pt for m in good])
        _, mask = cv2.findFundamentalMat(points_a, points_b, cv2.FM_RANSAC, 1.5, 0.999)
        if mask is not None:
            inlier_mask = mask.ravel().astype(np.uint8)
    inliers = [match for match, keep in zip(good, inlier_mask) if keep]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = cv2.drawMatches(
        left, keypoints_a, right, keypoints_b, inliers[:150], None,
        flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS,
    )
    if not cv2.imwrite(str(output_path), rendered):
        raise RuntimeError(f"Failed to write {output_path}")
    elapsed = time.perf_counter() - started
    return {
        "method": method,
        "image_a": image_a.name,
        "image_b": image_b.name,
        "keypoints_a": len(keypoints_a),
        "keypoints_b": len(keypoints_b),
        "raw_matches": len(pairs),
        "filtered_matches": len(good),
        "inliers": len(inliers),
        "inlier_ratio": len(inliers) / len(good) if good else 0.0,
        "runtime_seconds": elapsed,
    }


def new_run_directory(results_root: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = results_root / stamp
    suffix = 1
    while candidate.exists():
        candidate = results_root / f"{stamp}_{suffix:02d}"
        suffix += 1
    for child in ("logs", "feature_matching", "sparse", "dense", "figures"):
        (candidate / child).mkdir(parents=True, exist_ok=True)
    return candidate


def run_command(command: list[str], log_path: Path) -> float:
    started = time.perf_counter()
    completed = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    elapsed = time.perf_counter() - started
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        f"COMMAND: {' '.join(command)}\nRETURN_CODE: {completed.returncode}\n\n{completed.stdout}",
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed ({completed.returncode}); see {log_path}")
    return elapsed


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def write_metrics(run_dir: Path, metrics: dict[str, Any]) -> None:
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    with (run_dir / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        writer.writerows(metrics.items())


def openmvs_binary(name: str) -> Path:
    local = project_root() / ".tools" / "openmvs" / name
    if local.is_file():
        return local
    system = shutil.which(name)
    if system:
        return Path(system)
    raise FileNotFoundError(f"OpenMVS binary not found: {name}")


def process_point_cloud(input_path: Path, output_path: Path, voxel_size: float = 0.01) -> dict[str, Any]:
    import open3d as o3d

    cloud = o3d.io.read_point_cloud(str(input_path))
    if cloud.is_empty():
        raise RuntimeError(f"No points loaded from {input_path}")
    raw_points = len(cloud.points)
    processed = cloud.voxel_down_sample(voxel_size)
    processed, _ = processed.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    if not o3d.io.write_point_cloud(str(output_path), processed):
        raise RuntimeError(f"Failed to write {output_path}")
    bounds = processed.get_axis_aligned_bounding_box()
    return {
        "dense_points": raw_points,
        "processed_dense_points": len(processed.points),
        "bounds_min": bounds.min_bound.tolist(),
        "bounds_max": bounds.max_bound.tolist(),
    }


def run_openmvs_dense(
    run_dir: Path,
    resolution_level: int = 1,
    max_threads: int = 6,
    voxel_size: float = 0.01,
) -> dict[str, Any]:
    dense_dir = run_dir / "dense"
    interface_seconds = run_command([
        str(openmvs_binary("InterfaceCOLMAP")), "--working-folder", str(dense_dir),
        "--input-file", ".", "--output-file", "scene.mvs", "--image-folder", "images",
    ], run_dir / "logs" / "openmvs_interface_colmap.log")
    dense_seconds = run_command([
        str(openmvs_binary("DensifyPointCloud")), "--working-folder", str(dense_dir),
        "--input-file", "scene.mvs", "--output-file", "scene_dense.mvs",
        "--resolution-level", str(resolution_level), "--max-threads", str(max_threads),
    ], run_dir / "logs" / "openmvs_densify.log")
    raw_path = dense_dir / "scene_dense.ply"
    processed_path = dense_dir / "scene_dense_processed.ply"
    print("UI_STAGE: Point cloud processing", flush=True)
    result = process_point_cloud(raw_path, processed_path, voxel_size)
    result.update({
        "openmvs_interface_seconds": interface_seconds,
        "dense_runtime_seconds": dense_seconds,
        "dense_backend": "OpenMVS 2.4.0 CPU",
        "dense_point_cloud": str(raw_path.relative_to(run_dir)),
        "processed_point_cloud": str(processed_path.relative_to(run_dir)),
    })
    return result


def resolve_run_directory(results_root: Path, selector: str, dataset: str | None = None) -> Path:
    if selector != "latest":
        candidate = Path(selector)
        if not candidate.is_absolute():
            candidate = results_root / selector
        candidates = [candidate]
    else:
        candidates = sorted((path for path in results_root.iterdir() if path.is_dir()), reverse=True)
    for candidate in candidates:
        metrics_path = candidate / "metrics.json"
        if not metrics_path.is_file():
            continue
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        if metrics.get("status") != "PASS":
            continue
        if dataset and metrics.get("dataset") != dataset:
            continue
        return candidate
    raise FileNotFoundError(f"No successful run found for selector={selector!r}, dataset={dataset!r}")
