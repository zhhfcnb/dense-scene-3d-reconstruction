from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
import threading
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from dense_reconstruction.core import IMAGE_SUFFIXES, discover_images, project_root

ROOT = project_root()
RESULTS = ROOT / "results"
RUNS = RESULTS / "runs"
FRONTEND_DIST = ROOT / "ui" / "frontend" / "dist"
UI_CACHE = RESULTS / "ui_cache"
UPLOADS = ROOT / "data" / "self_collected" / "uploads"
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_BATCH_BYTES = 500 * 1024 * 1024
JOB_LOCK = threading.Lock()
UPLOAD_LOCK = threading.Lock()
UPLOAD_ACTIVE: set[str] = set()
STAGES = ["Preparing images", "Feature extraction", "Feature matching", "Sparse reconstruction", "Dense reconstruction", "Point cloud processing", "Complete"]

DATASETS: dict[str, dict[str, Any]] = {
    "gerrard_hall": {
        "name": "Gerrard Hall",
        "path": ROOT / "data" / "public" / "gerrard_hall" / "raw",
        "source": "Official COLMAP dataset",
        "expected": "data/public/gerrard_hall/raw/",
    },
    "simple_scene": {
        "name": "Self-collected Simple Scene",
        "path": ROOT / "data" / "self_collected" / "simple_scene",
        "source": "Smartphone RGB images",
        "expected": "data/self_collected/simple_scene/",
    },
    "complex_scene": {
        "name": "Self-collected Complex Scene",
        "path": ROOT / "data" / "self_collected" / "complex_scene",
        "source": "Smartphone RGB images",
        "expected": "data/self_collected/complex_scene/",
    },
}


class ReconstructionRequest(BaseModel):
    dataset: Literal["gerrard_hall", "simple_scene", "complex_scene"]
    preset: Literal["smoke", "standard"]
    upload_id: str | None = None


class Job:
    def __init__(self, process: subprocess.Popen[str], log_path: Path) -> None:
        self.process = process
        self.lines: deque[str] = deque(maxlen=500)
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.completed_at: str | None = None
        self.run_id: str | None = None
        self.lock = threading.Lock()
        self.finished = False
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, line: str) -> None:
        with self.lock:
            self.lines.append(line.rstrip())
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(line)
            if line.startswith("Run directory:"):
                self.run_id = Path(line.split(":", 1)[1].strip()).name

    def payload(self, job_id: str) -> dict[str, Any]:
        returncode = self.process.poll()
        status = "RUNNING" if not self.finished else ("PASS" if returncode == 0 else "FAIL")
        with self.lock:
            lines = list(self.lines)
        metrics = read_json(RUNS / self.run_id / "metrics.json", {}) if self.run_id else {}
        if status == "PASS":
            processed = metrics.get("processed_point_cloud")
            if metrics.get("status") != "PASS" or not processed or not (RUNS / self.run_id / processed).is_file():
                status = "FAIL"
        stage = infer_stage(lines, status)
        completed_count = len(STAGES) if status == "PASS" else max(STAGES.index(stage), 0) if stage in STAGES else 0
        return {
            "job_id": job_id,
            "status": status,
            "return_code": returncode,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "run_id": self.run_id,
            "logs": lines,
            "stage": stage,
            "completed_stages": completed_count,
            "total_stages": len(STAGES),
            "error": metrics.get("error") or ("Pipeline stopped before a valid dense result was saved. See the execution log." if status == "FAIL" else None),
        }


JOBS: dict[str, Job] = {}


def read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def safe_run_dir(run_id: str) -> Path:
    if not run_id or Path(run_id).name != run_id or "/" in run_id or "\\" in run_id:
        raise HTTPException(400, "Invalid run ID.")
    run_dir = RUNS / run_id
    if not run_dir.is_dir():
        raise HTTPException(404, f"Run {run_id} was not found.")
    return run_dir


def safe_dataset(dataset_id: str) -> dict[str, Any]:
    dataset = DATASETS.get(dataset_id)
    if dataset is None:
        raise HTTPException(404, f"Dataset {dataset_id} was not found.")
    return dataset


def point_count(path: Path) -> int | None:
    if not path.is_file():
        return None
    try:
        with path.open("rb") as handle:
            for raw_line in handle:
                line = raw_line.decode("ascii", errors="ignore").strip()
                if line.startswith("element vertex "):
                    return int(line.rsplit(" ", 1)[1])
                if line == "end_header":
                    break
    except (OSError, ValueError):
        return None
    return None


def run_artifacts(run_dir: Path, metrics: dict[str, Any]) -> dict[str, Any]:
    def relative(value: str | None, fallback: str) -> Path:
        candidate = Path(value or fallback)
        return candidate if candidate.is_absolute() else run_dir / candidate

    sparse = relative(metrics.get("sparse_point_cloud"), "sparse/sparse.ply")
    raw_dense = relative(metrics.get("dense_point_cloud"), "dense/scene_dense.ply")
    processed = relative(metrics.get("processed_point_cloud"), "dense/scene_dense_processed.ply")
    feature_dir = run_dir / "feature_matching"
    feature_files = sorted(path for path in feature_dir.glob("*.jpg") if path.is_file())
    log_files = sorted((run_dir / "logs").glob("*.log")) if (run_dir / "logs").is_dir() else []
    return {
        "input_samples": [
            {"name": path.name, "url": f"/api/runs/{run_dir.name}/inputs/{index}"}
            for index, path in sample_run_inputs(run_dir)
        ],
        "features": [
            {"name": path.stem, "url": f"/api/runs/{run_dir.name}/files/feature/{path.name}"}
            for path in feature_files
        ],
        "sparse_preview": file_descriptor(run_dir, "sparse_preview", run_dir / "figures" / "sparse_preview.png"),
        "dense_preview": file_descriptor(run_dir, "dense_preview", run_dir / "figures" / "dense_preview.png"),
        "point_clouds": {
            "sparse": cloud_descriptor(run_dir, "sparse", sparse, metrics.get("sparse_points")),
            "raw_dense": cloud_descriptor(run_dir, "raw_dense", raw_dense, metrics.get("dense_points")),
            "processed_dense": cloud_descriptor(
                run_dir, "processed_dense", processed, metrics.get("processed_dense_points")
            ),
        },
        "logs": [{"name": path.name, "url": f"/api/runs/{run_dir.name}/logs/{path.name}"} for path in log_files],
    }


def sample_run_inputs(run_dir: Path) -> list[tuple[int, Path]]:
    # Undistorted copies are owned by this immutable run. Never substitute photos
    # from a mutable processed preset or a different run.
    image_dir = run_dir / "dense" / "images"
    images = discover_images(image_dir) if image_dir.is_dir() else []
    count = min(len(images), 8)
    return [(index, images[index]) for index in sorted({
        round(i * (len(images) - 1) / max(count - 1, 1)) for i in range(count)
    })]


def file_descriptor(run_dir: Path, kind: str, path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return {"name": path.name, "url": f"/api/runs/{run_dir.name}/files/{kind}"}


def cloud_descriptor(run_dir: Path, kind: str, path: Path, count: Any) -> dict[str, Any]:
    exists = path.is_file()
    preview = run_dir / "figures" / f"web_preview_{kind}.ply"
    return {
        "kind": kind,
        "file": path.name,
        "exists": exists,
        "original_points": int(count) if isinstance(count, (int, float)) else point_count(path),
        "size_bytes": path.stat().st_size if exists else None,
        "preview_url": f"/api/runs/{run_dir.name}/point-cloud/{kind}" if exists else None,
        "preview_points": point_count(preview) if preview.is_file() else None,
    }


def summarize_run(run_dir: Path) -> dict[str, Any] | None:
    metrics = read_json(run_dir / "metrics.json")
    if not isinstance(metrics, dict):
        return None
    stamp = run_dir.name[:16]
    try:
        created = datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        created = datetime.fromtimestamp(run_dir.stat().st_mtime, timezone.utc).isoformat()
    return {
        "run_id": run_dir.name,
        "status": metrics.get("status", "UNKNOWN"),
        "dataset": metrics.get("dataset", "unknown"),
        "preset": metrics.get("preset", "unknown"),
        "backend": metrics.get("dense_backend", "Not available"),
        "created_at": created,
        "input_images": metrics.get("input_images", 0),
        "registered_images": metrics.get("registered_images", 0),
    }


def dataset_summary(dataset_id: str, data: dict[str, Any]) -> dict[str, Any]:
    directory: Path = data["path"]
    images = discover_images(directory) if directory.is_dir() else []
    formats = sorted({path.suffix.lower().lstrip(".") for path in images})
    width = height = None
    if images:
        try:
            with Image.open(images[0]) as image:
                width, height = image.size
        except OSError:
            pass
    indexes = []
    if images:
        sample_count = min(8, len(images))
        indexes = sorted({round(index * (len(images) - 1) / max(sample_count - 1, 1)) for index in range(sample_count)})
    return {
        "id": dataset_id,
        "name": data["name"],
        "source": data["source"],
        "expected_directory": data["expected"],
        "available": bool(images),
        "image_count": len(images),
        "sample_resolution": {"width": width, "height": height} if width and height else None,
        "formats": formats,
        "thumbnails": [f"/api/datasets/{dataset_id}/thumbnails/{index}" for index in indexes],
    }


def create_thumbnail(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image = image.convert("RGB")
        image.thumbnail((640, 420), Image.Resampling.LANCZOS)
        image.save(destination, "JPEG", quality=82, optimize=True)


def create_web_preview(source: Path, destination: Path, max_points: int = 200_000) -> tuple[Path, int]:
    source_count = point_count(source)
    if destination.is_file() and destination.stat().st_mtime >= source.stat().st_mtime:
        return destination, point_count(destination) or min(source_count or max_points, max_points)
    import open3d as o3d

    cloud = o3d.io.read_point_cloud(str(source))
    if cloud.is_empty():
        raise RuntimeError(f"Point cloud is empty: {source.name}")
    count = len(cloud.points)
    if count > max_points:
        cloud = cloud.uniform_down_sample(max(1, math.ceil(count / max_points)))
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not o3d.io.write_point_cloud(str(destination), cloud, write_ascii=False, compressed=True):
        raise RuntimeError(f"Could not write Web preview: {destination.name}")
    return destination, len(cloud.points)


def mean_feature_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    for method in ("SIFT", "ORB"):
        selected = [row for row in records if row.get("method") == method]
        if not selected:
            continue
        def mean(field: str) -> float:
            return sum(float(row.get(field, 0)) for row in selected) / len(selected)
        summaries.append({
            "method": method,
            "pairs": len(selected),
            "keypoints": mean("keypoints_a"),
            "good_matches": mean("good_matches"),
            "inliers": mean("inliers"),
            "inlier_ratio": mean("inlier_ratio"),
            "runtime_seconds": mean("runtime_seconds"),
        })
    return summaries


def infer_stage(lines: list[str], status: str) -> str:
    if status == "PASS":
        return "Complete"
    if status == "FAIL":
        return "Failed"
    markers = [line.removeprefix("UI_STAGE: ").strip() for line in lines if line.startswith("UI_STAGE: ")]
    if markers:
        return markers[-1]
    text = "\n".join(lines[-80:]).lower()
    for needle, stage in (
        ("densifypointcloud", "Dense reconstruction"),
        ("image_undistorter", "Dense reconstruction"),
        ("mapper", "Sparse reconstruction"),
        ("matcher", "Feature matching"),
        ("feature_extractor", "Feature extraction"),
    ):
        if needle in text:
            return stage
    return "Preparing images"


def consume_job(job: Job) -> None:
    assert job.process.stdout is not None
    for line in job.process.stdout:
        job.append(line)
    job.process.wait()
    job.completed_at = datetime.now(timezone.utc).isoformat()
    job.finished = True


def upload_directory(upload_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}", upload_id):
        raise HTTPException(400, "Invalid upload session ID.")
    directory = UPLOADS / upload_id
    if not (directory / "session.json").is_file():
        raise HTTPException(404, "Upload session not found. Select the images again.")
    return directory


def upload_summary(directory: Path) -> dict[str, Any]:
    images = discover_images(directory / "images")
    return {"upload_id": directory.name, "image_count": len(images), "size_bytes": sum(p.stat().st_size for p in images)}


def create_app() -> FastAPI:
    app = FastAPI(title="Dense Scene 3D Reconstruction UI", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.post("/api/uploads", status_code=201)
    def create_upload() -> dict[str, Any]:
        upload_id = uuid.uuid4().hex
        directory = UPLOADS / upload_id
        (directory / "images").mkdir(parents=True)
        (directory / "session.json").write_text(json.dumps({"created_at": datetime.now(timezone.utc).isoformat()}))
        return upload_summary(directory)

    @app.post("/api/uploads/{upload_id}/images", status_code=201)
    async def upload_image(upload_id: str, request: Request, filename: str = Query(min_length=1, max_length=180)) -> dict[str, Any]:
        directory = upload_directory(upload_id)
        if Path(filename).name != filename or "\\" in filename or Path(filename).suffix.lower() not in IMAGE_SUFFIXES:
            raise HTTPException(400, "Choose JPG, JPEG or PNG files with simple filenames.")
        with JOB_LOCK:
            with UPLOAD_LOCK:
                if upload_id in UPLOAD_ACTIVE:
                    raise HTTPException(409, "This upload session is busy. Upload one image at a time.")
                if any(job.process.poll() is None for job in JOBS.values()):
                    raise HTTPException(409, "Wait for the active reconstruction before adding images.")
                UPLOAD_ACTIVE.add(upload_id)
        destination = directory / "images" / (f"{len(discover_images(directory / 'images')):04d}_" + filename)
        partial = directory / (uuid.uuid4().hex + ".part")
        try:
            summary = upload_summary(directory)
            if summary["image_count"] >= 120:
                raise HTTPException(413, "A scene can contain at most 120 images.")
            written = 0
            with partial.open("wb") as handle:
                async for chunk in request.stream():
                    written += len(chunk)
                    if written > MAX_IMAGE_BYTES or summary["size_bytes"] + written > MAX_BATCH_BYTES:
                        raise HTTPException(413, "Upload limit: 20 MB per image and 500 MB per scene.")
                    handle.write(chunk)
            try:
                with Image.open(partial) as image:
                    if image.format not in {"JPEG", "PNG"}:
                        raise ValueError("Unsupported image encoding")
                    if image.width * image.height > 60_000_000:
                        raise ValueError("Image exceeds 60 megapixels")
                    image.verify()
            except Exception as exc:
                raise HTTPException(422, f"{filename} is not a valid JPG/PNG image. Export a normal RGB photograph and try again.") from exc
            partial.replace(destination)
            return upload_summary(directory)
        finally:
            partial.unlink(missing_ok=True)
            with UPLOAD_LOCK:
                UPLOAD_ACTIVE.discard(upload_id)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        successful = [summary for path in RUNS.iterdir() if (summary := summarize_run(path)) and summary["status"] == "PASS"] if RUNS.is_dir() else []
        return {
            "status": "ready",
            "successful_runs": len(successful),
            "latest_successful_run": max((row["run_id"] for row in successful), default=None),
            "frontend_build": FRONTEND_DIST.is_dir(),
        }

    @app.get("/api/datasets")
    def datasets() -> list[dict[str, Any]]:
        return [dataset_summary(dataset_id, data) for dataset_id, data in DATASETS.items()]

    @app.get("/api/datasets/{dataset_id}/thumbnails/{index}")
    def dataset_thumbnail(dataset_id: str, index: int) -> FileResponse:
        dataset = safe_dataset(dataset_id)
        images = discover_images(dataset["path"]) if dataset["path"].is_dir() else []
        if index < 0 or index >= len(images):
            raise HTTPException(404, "Dataset thumbnail was not found.")
        destination = UI_CACHE / "thumbnails" / dataset_id / f"{index:04d}.jpg"
        if not destination.is_file() or destination.stat().st_mtime < images[index].stat().st_mtime:
            create_thumbnail(images[index], destination)
        return FileResponse(destination, media_type="image/jpeg")

    @app.get("/api/runs")
    def runs() -> list[dict[str, Any]]:
        if not RUNS.is_dir():
            return []
        summaries = [summary for path in RUNS.iterdir() if (summary := summarize_run(path))]
        return sorted(summaries, key=lambda row: row["run_id"], reverse=True)

    @app.get("/api/runs/{run_id}")
    def run_detail(run_id: str) -> dict[str, Any]:
        run_dir = safe_run_dir(run_id)
        metrics = read_json(run_dir / "metrics.json")
        if not isinstance(metrics, dict):
            raise HTTPException(404, f"Metrics are missing for run {run_id}.")
        return {
            "summary": summarize_run(run_dir),
            "metrics": metrics,
            "artifacts": run_artifacts(run_dir, metrics),
            "config": (run_dir / "config_used.yaml").read_text(encoding="utf-8") if (run_dir / "config_used.yaml").is_file() else None,
        }

    @app.get("/api/runs/{run_id}/files/{kind}")
    def run_file(run_id: str, kind: str) -> FileResponse:
        run_dir = safe_run_dir(run_id)
        mapping = {
            "sparse_preview": run_dir / "figures" / "sparse_preview.png",
            "dense_preview": run_dir / "figures" / "dense_preview.png",
        }
        path = mapping.get(kind)
        if path is None or not path.is_file():
            raise HTTPException(404, f"Artifact {kind} is unavailable for run {run_id}.")
        return FileResponse(path, media_type="image/png")

    @app.get("/api/runs/{run_id}/inputs/{index}")
    def run_input(run_id: str, index: int) -> FileResponse:
        run_dir = safe_run_dir(run_id)
        source = dict(sample_run_inputs(run_dir)).get(index)
        if source is None:
            raise HTTPException(404, "This run's input image sample is unavailable.")
        destination = UI_CACHE / "run_inputs" / run_id / f"{index:04d}.jpg"
        if not destination.is_file() or destination.stat().st_mtime < source.stat().st_mtime:
            create_thumbnail(source, destination)
        return FileResponse(destination, media_type="image/jpeg")

    @app.get("/api/runs/{run_id}/files/feature/{filename}")
    def feature_file(run_id: str, filename: str) -> FileResponse:
        run_dir = safe_run_dir(run_id)
        if Path(filename).name != filename or Path(filename).suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            raise HTTPException(400, "Invalid feature artifact name.")
        path = run_dir / "feature_matching" / filename
        if not path.is_file():
            raise HTTPException(404, "Feature artifact is unavailable.")
        return FileResponse(path)

    @app.get("/api/runs/{run_id}/logs/{filename}")
    def run_log(run_id: str, filename: str) -> FileResponse:
        run_dir = safe_run_dir(run_id)
        if Path(filename).name != filename or Path(filename).suffix != ".log":
            raise HTTPException(400, "Invalid log name.")
        path = run_dir / "logs" / filename
        if not path.is_file():
            raise HTTPException(404, "Log file is unavailable.")
        return FileResponse(path, media_type="text/plain")

    @app.get("/api/runs/{run_id}/point-cloud/{kind}")
    def point_cloud(run_id: str, kind: Literal["sparse", "raw_dense", "processed_dense"]) -> FileResponse:
        run_dir = safe_run_dir(run_id)
        metrics = read_json(run_dir / "metrics.json", {})
        paths = {
            "sparse": run_dir / metrics.get("sparse_point_cloud", "sparse/sparse.ply"),
            "raw_dense": run_dir / metrics.get("dense_point_cloud", "dense/scene_dense.ply"),
            "processed_dense": run_dir / metrics.get("processed_point_cloud", "dense/scene_dense_processed.ply"),
        }
        source = paths[kind]
        if not source.is_file():
            raise HTTPException(404, f"{kind.replace('_', ' ').title()} point cloud is unavailable.")
        destination = run_dir / "figures" / f"web_preview_{kind}.ply"
        try:
            preview, display_count = create_web_preview(source, destination)
        except Exception as exc:
            raise HTTPException(500, f"Could not prepare interactive preview: {exc}") from exc
        return FileResponse(
            preview,
            media_type="application/octet-stream",
            headers={
                "X-Original-Point-Count": str(point_count(source) or ""),
                "X-Preview-Point-Count": str(display_count),
            },
        )

    @app.get("/api/experiments")
    def experiments() -> dict[str, Any]:
        image_count = read_json(RESULTS / "experiments" / "image_count" / "image_count_results.json", [])
        feature_records = read_json(RESULTS / "experiments" / "features" / "feature_comparison.json", [])
        return {
            "image_count": image_count if isinstance(image_count, list) else [],
            "feature_summary": mean_feature_records(feature_records if isinstance(feature_records, list) else []),
            "feature_records": feature_records if isinstance(feature_records, list) else [],
            "figures": [
                {"name": path.stem, "url": f"/api/experiments/figures/{path.name}"}
                for path in sorted((RESULTS / "experiments" / "figures").glob("*.png"))
            ] if (RESULTS / "experiments" / "figures").is_dir() else [],
        }

    @app.get("/api/experiments/figures/{filename}")
    def experiment_figure(filename: str) -> FileResponse:
        if Path(filename).name != filename or Path(filename).suffix.lower() != ".png":
            raise HTTPException(400, "Invalid experiment figure name.")
        path = RESULTS / "experiments" / "figures" / filename
        if not path.is_file():
            raise HTTPException(404, "Experiment figure is unavailable.")
        return FileResponse(path, media_type="image/png")

    @app.get("/api/calibration")
    def calibration() -> dict[str, Any]:
        root = RESULTS / "calibration"
        candidates = sorted(root.glob("**/*validation*.json"), key=lambda path: path.stat().st_mtime, reverse=True) if root.is_dir() else []
        if not candidates:
            candidates = sorted(root.glob("**/*.json"), key=lambda path: path.stat().st_mtime, reverse=True) if root.is_dir() else []
        if not candidates:
            return {"status": "NOT TESTED", "message": "No calibration result is available."}
        data = read_json(candidates[0], {})
        selected_name = data.get("selected_model")
        models = data.get("models", [])
        selected = next((model for model in models if model.get("model") == selected_name), models[0] if models else data)
        source = str(data.get("source_directory", ""))
        is_synthetic = "synthetic" in source.lower()
        return {
            "status": "PASS" if selected else "NOT TESTED",
            "result_file": str(candidates[0].relative_to(ROOT)),
            "source_type": "Synthetic calibration" if is_synthetic else "Real smartphone calibration",
            "tool_status": "Validated",
            "real_smartphone_status": "NOT TESTED" if is_synthetic else "PASS",
            "selected_model": selected_name,
            "camera_matrix": selected.get("camera_matrix"),
            "distortion_coefficients": selected.get("distortion_coefficients"),
            "reprojection_error": selected.get("validation_mean_rmse_px", selected.get("mean_reprojection_error")),
            "training_images": len(data.get("training_images", [])) or selected.get("successful_images"),
            "validation_images": len(data.get("validation_images", [])),
            "failed_images": selected.get("failed_images", []),
            "image_size": selected.get("image_size"),
        }

    @app.post("/api/reconstruction", status_code=202)
    def start_reconstruction(request: ReconstructionRequest) -> dict[str, Any]:
        from dense_reconstruction.core import load_config

        config = ROOT / "config" / f"{request.preset}.yaml"
        if not config.is_file():
            raise HTTPException(409, f"Preset configuration {request.preset} is unavailable.")
        if request.upload_id:
            directory = upload_directory(request.upload_id)
            image_path = directory / "images"
            dataset_name = "uploaded_" + request.upload_id
        else:
            dataset = safe_dataset(request.dataset)
            image_path = dataset["path"]
            dataset_name = request.dataset
        images = discover_images(image_path) if image_path.is_dir() else []
        required = int(load_config(config)["max_images"])
        if len(images) < required:
            raise HTTPException(409, f"This preset needs {required} valid images; {len(images)} are available.")
        with JOB_LOCK:
            if any(job.process.poll() is None for job in JOBS.values()):
                raise HTTPException(409, "A reconstruction is already running. Wait for it to finish before starting another.")
            with UPLOAD_LOCK:
                if UPLOAD_ACTIVE:
                    raise HTTPException(409, "Wait for image uploads to finish before starting reconstruction.")
            job_id = uuid.uuid4().hex
            command = [
                sys.executable, "-u", str(ROOT / "scripts" / "run_reconstruction.py"),
                "--dataset", dataset_name, "--preset", "ui_" + job_id,
                "--config", str(config), "--input-dir", str(image_path),
            ]
            process = subprocess.Popen(
                command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1,
            )
            job = Job(process, UI_CACHE / "jobs" / job_id / "pipeline.log")
            JOBS[job_id] = job
            threading.Thread(target=consume_job, args=(job,), daemon=True).start()
        return {"job_id": job_id, "status": "RUNNING", "stage": "Preparing images", "started_at": job.started_at, "message": "Reconstruction started."}

    @app.get("/api/reconstruction/{job_id}")
    def reconstruction_status(job_id: str) -> dict[str, Any]:
        job = JOBS.get(job_id)
        if job is None:
            raise HTTPException(404, "Reconstruction job was not found in this UI session.")
        return job.payload(job_id)

    if FRONTEND_DIST.is_dir():
        assets = FRONTEND_DIST / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="ui-assets")

        @app.get("/{path:path}", include_in_schema=False)
        def frontend(path: str) -> FileResponse:
            candidate = FRONTEND_DIST / path
            if path and candidate.is_file() and FRONTEND_DIST in candidate.resolve().parents:
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
