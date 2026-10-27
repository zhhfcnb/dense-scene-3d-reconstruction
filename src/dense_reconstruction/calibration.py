from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .core import discover_images


@dataclass(frozen=True)
class CalibrationConfig:
    rows: int
    columns: int
    square_size: float
    min_successful_images: int = 3
    max_figures: int = 12

    def validate(self) -> None:
        if self.rows < 2 or self.columns < 2:
            raise ValueError("Chessboard rows and columns must both be at least 2 inner corners")
        if self.square_size <= 0:
            raise ValueError("Square size must be positive")
        if self.min_successful_images < 3:
            raise ValueError("At least 3 successful calibration images are required")
        if self.max_figures < 0:
            raise ValueError("max_figures cannot be negative")


def chessboard_object_points(config: CalibrationConfig) -> np.ndarray:
    config.validate()
    points = np.zeros((config.rows * config.columns, 3), dtype=np.float32)
    points[:, :2] = np.mgrid[0:config.columns, 0:config.rows].T.reshape(-1, 2)
    points[:, :2] *= config.square_size
    return points


def calibrate_from_observations(
    object_points: list[np.ndarray],
    image_points: list[np.ndarray],
    image_size: tuple[int, int],
) -> dict[str, Any]:
    if len(object_points) != len(image_points) or len(object_points) < 3:
        raise ValueError("Calibration requires at least 3 paired object/image observations")
    rms, camera_matrix, distortion, rotations, translations = cv2.calibrateCamera(
        object_points, image_points, image_size, None, None
    )
    errors: list[float] = []
    for object_set, image_set, rotation, translation in zip(object_points, image_points, rotations, translations):
        projected, _ = cv2.projectPoints(object_set, rotation, translation, camera_matrix, distortion)
        errors.append(float(cv2.norm(image_set, projected, cv2.NORM_L2) / len(projected)))
    return {
        "camera_matrix": camera_matrix.tolist(),
        "distortion_coefficients": distortion.ravel().tolist(),
        "image_size": [int(image_size[0]), int(image_size[1])],
        "rms_calibration_error": float(rms),
        "mean_reprojection_error": float(np.mean(errors)),
        "per_image_reprojection_error": errors,
    }


def calibrate_camera_directory(
    image_dir: Path,
    output_dir: Path,
    config: CalibrationConfig,
) -> dict[str, Any]:
    config.validate()
    images = discover_images(image_dir)
    if not images:
        raise ValueError(f"No calibration images found in {image_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    figures_dir = output_dir / "figures"
    figures_dir.mkdir(exist_ok=True)
    template = chessboard_object_points(config)
    object_points: list[np.ndarray] = []
    image_points: list[np.ndarray] = []
    successful: list[str] = []
    failed: list[str] = []
    image_size: tuple[int, int] | None = None
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.001)
    for path in images:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            failed.append(path.name)
            continue
        current_size = (image.shape[1], image.shape[0])
        if image_size is None:
            image_size = current_size
        elif current_size != image_size:
            failed.append(path.name)
            continue
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCorners(
            gray,
            (config.columns, config.rows),
            cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE,
        )
        if not found:
            failed.append(path.name)
            continue
        refined = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
        object_points.append(template.copy())
        image_points.append(refined)
        successful.append(path.name)
        if len(successful) <= config.max_figures:
            annotated = image.copy()
            cv2.drawChessboardCorners(annotated, (config.columns, config.rows), refined, True)
            cv2.imwrite(str(figures_dir / f"{path.stem}_corners.jpg"), annotated)
    if len(successful) < config.min_successful_images or image_size is None:
        raise RuntimeError(
            f"Only {len(successful)} calibration images succeeded; "
            f"at least {config.min_successful_images} are required"
        )
    result = calibrate_from_observations(object_points, image_points, image_size)
    result["chessboard"] = {
        "rows": config.rows,
        "columns": config.columns,
        "square_size": config.square_size,
    }
    parameters = {
        key: result[key]
        for key in (
            "camera_matrix", "distortion_coefficients", "image_size", "chessboard",
            "rms_calibration_error", "mean_reprojection_error",
        )
    }
    summary = {
        "input_image_count": len(images),
        "successful_image_count": len(successful),
        "failed_image_count": len(failed),
        "successful_images": successful,
        "failed_images": failed,
        "per_image_reprojection_error": result["per_image_reprojection_error"],
    }
    (output_dir / "camera_parameters.json").write_text(json.dumps(parameters, indent=2), encoding="utf-8")
    (output_dir / "calibration_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {**parameters, **summary}
