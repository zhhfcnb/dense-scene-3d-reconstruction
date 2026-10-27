from pathlib import Path
import json
import sys

import cv2
import numpy as np
import pytest

from dense_reconstruction.calibration import (
    CalibrationConfig,
    calibrate_camera_directory,
    calibrate_from_observations,
    chessboard_object_points,
)
from dense_reconstruction.core import (
    discover_images,
    feature_match,
    inspect_image,
    load_config,
    new_run_directory,
    prepare_smoke_dataset,
    process_point_cloud,
    resolve_run_directory,
    run_command,
    validate_images,
)
from dense_reconstruction.experiments import IMAGE_COUNT_FIELDS, experiment_preset, write_records


def write_test_images(directory: Path, count: int) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        image = np.full((24, 32, 3), 40 + index, dtype=np.uint8)
        assert cv2.imwrite(str(directory / f"image_{index:03d}.jpg"), image)


def test_discover_and_validate_image(tmp_path: Path) -> None:
    image = np.full((20, 30, 3), 127, dtype=np.uint8)
    assert cv2.imwrite(str(tmp_path / "b.JPG"), image)
    (tmp_path / "ignore.txt").write_text("x")
    found = discover_images(tmp_path)
    assert [path.name for path in found] == ["b.JPG"]
    record = inspect_image(found[0])
    assert record.readable
    assert (record.width, record.height) == (30, 20)


def test_load_config() -> None:
    config = load_config(Path(__file__).resolve().parents[1] / "config" / "smoke.yaml")
    assert config["max_images"] == 30


def test_unique_run_directories(tmp_path: Path) -> None:
    assert new_run_directory(tmp_path) != new_run_directory(tmp_path)


def test_prepare_smoke_dataset_removes_stale_images(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    output_dir = tmp_path / "processed" / "images"
    write_test_images(raw_dir, 5)
    write_test_images(output_dir, 1)
    (output_dir / "image_999.jpg").write_bytes((output_dir / "image_000.jpg").read_bytes())
    (output_dir / "manifest.json").write_text("{}")

    prepare_smoke_dataset(raw_dir, output_dir, count=3, max_dimension=100)

    assert not (output_dir / "image_999.jpg").exists()
    assert len(discover_images(output_dir)) == 3


def test_manifest_is_outside_colmap_image_directory(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    output_dir = tmp_path / "processed" / "images"
    write_test_images(raw_dir, 4)

    prepare_smoke_dataset(raw_dir, output_dir, count=2, max_dimension=100)

    assert (output_dir.parent / "manifest.json").is_file()
    assert not (output_dir / "manifest.json").exists()
    assert all(path.suffix.lower() in {".jpg", ".jpeg", ".png"} for path in output_dir.iterdir())


def test_processed_image_count_matches_request(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    output_dir = tmp_path / "processed" / "images"
    write_test_images(raw_dir, 8)

    outputs = prepare_smoke_dataset(raw_dir, output_dir, count=4, max_dimension=100)

    assert len(outputs) == 4
    assert len(discover_images(output_dir)) == 4
    assert len(list(output_dir.iterdir())) == 4


def test_empty_dataset_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No JPG/JPEG/PNG"):
        validate_images(tmp_path)


def test_invalid_image_is_reported(tmp_path: Path) -> None:
    broken = tmp_path / "broken.jpg"
    broken.write_text("not an image")
    record = inspect_image(broken)
    assert not record.readable
    assert record.error


def test_invalid_feature_method_is_rejected(tmp_path: Path) -> None:
    rng = np.random.default_rng(42)
    image = rng.integers(0, 256, (120, 160, 3), dtype=np.uint8)
    left, right = tmp_path / "left.jpg", tmp_path / "right.jpg"
    assert cv2.imwrite(str(left), image)
    assert cv2.imwrite(str(right), image)
    with pytest.raises(ValueError, match="Unsupported feature method"):
        feature_match(left, right, "BAD", tmp_path / "matches.jpg")


def test_experiment_image_count_directories_are_isolated(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    write_test_images(raw_dir, 6)
    first = tmp_path / experiment_preset(2) / "images"
    second = tmp_path / experiment_preset(4) / "images"
    prepare_smoke_dataset(raw_dir, first, count=2, max_dimension=100)
    prepare_smoke_dataset(raw_dir, second, count=4, max_dimension=100)
    assert len(discover_images(first)) == 2
    assert len(discover_images(second)) == 4
    assert first.parent != second.parent


def test_experiment_metrics_serialization(tmp_path: Path) -> None:
    record = {field: "" for field in IMAGE_COUNT_FIELDS}
    record.update({"experiment_id": "image_count_020", "input_images": 20, "status": "PASS"})
    write_records([record], tmp_path, "image_count_results", IMAGE_COUNT_FIELDS)
    loaded = json.loads((tmp_path / "image_count_results.json").read_text())
    assert loaded[0]["input_images"] == 20
    assert "experiment_id" in (tmp_path / "image_count_results.csv").read_text()


def test_calibration_config_validation() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        CalibrationConfig(rows=1, columns=9, square_size=0.025).validate()
    with pytest.raises(ValueError, match="positive"):
        CalibrationConfig(rows=6, columns=9, square_size=0).validate()


def test_synthetic_calibration_observations() -> None:
    config = CalibrationConfig(rows=6, columns=9, square_size=0.025)
    object_template = chessboard_object_points(config)
    camera_matrix = np.array([[800.0, 0.0, 320.0], [0.0, 810.0, 240.0], [0.0, 0.0, 1.0]])
    object_sets: list[np.ndarray] = []
    image_sets: list[np.ndarray] = []
    for index in range(6):
        rotation = np.array([0.03 * index, -0.02 * index, 0.01 * index], dtype=np.float64)
        translation = np.array([0.01 * index, -0.005 * index, 0.8 + 0.05 * index], dtype=np.float64)
        projected, _ = cv2.projectPoints(object_template, rotation, translation, camera_matrix, np.zeros(5))
        object_sets.append(object_template.copy())
        image_sets.append(projected.astype(np.float32))
    result = calibrate_from_observations(object_sets, image_sets, (640, 480))
    assert np.asarray(result["camera_matrix"]).shape == (3, 3)
    assert result["mean_reprojection_error"] < 0.01


def test_synthetic_chessboard_directory_calibration(tmp_path: Path) -> None:
    rows, columns, square = 6, 9, 48
    board = np.full(((rows + 1) * square, (columns + 1) * square), 255, dtype=np.uint8)
    for row in range(rows + 1):
        for column in range(columns + 1):
            if (row + column) % 2 == 0:
                cv2.rectangle(
                    board,
                    (column * square, row * square),
                    ((column + 1) * square, (row + 1) * square),
                    0,
                    -1,
                )
    bordered = cv2.copyMakeBorder(board, 35, 35, 35, 35, cv2.BORDER_CONSTANT, value=255)
    source = np.float32([[0, 0], [bordered.shape[1] - 1, 0], [bordered.shape[1] - 1, bordered.shape[0] - 1], [0, bordered.shape[0] - 1]])
    image_dir = tmp_path / "calibration_images"
    image_dir.mkdir()
    destinations = [
        [[45, 45], [590, 55], [575, 430], [60, 420]],
        [[80, 35], [570, 80], [600, 410], [45, 440]],
        [[55, 90], [600, 45], [560, 445], [90, 410]],
        [[105, 55], [545, 35], [610, 425], [40, 400]],
        [[60, 30], [610, 95], [550, 420], [75, 450]],
        [[90, 75], [575, 40], [595, 450], [50, 415]],
    ]
    for index, destination in enumerate(destinations):
        transform = cv2.getPerspectiveTransform(source, np.float32(destination))
        warped = cv2.warpPerspective(bordered, transform, (640, 480), borderValue=200)
        assert cv2.imwrite(str(image_dir / f"calibration_{index:02d}.png"), warped)
    output_dir = tmp_path / "output"
    result = calibrate_camera_directory(
        image_dir,
        output_dir,
        CalibrationConfig(rows=rows, columns=columns, square_size=0.025, min_successful_images=3),
    )
    assert result["successful_image_count"] >= 3
    assert (output_dir / "camera_parameters.json").is_file()
    assert (output_dir / "calibration_summary.json").is_file()


def test_latest_successful_run_resolution(tmp_path: Path) -> None:
    older = tmp_path / "20260101T000000Z"
    newer = tmp_path / "20260102T000000Z"
    older.mkdir()
    newer.mkdir()
    (older / "metrics.json").write_text(json.dumps({"status": "PASS", "dataset": "gerrard_hall"}))
    (newer / "metrics.json").write_text(json.dumps({"status": "FAIL", "dataset": "gerrard_hall"}))
    assert resolve_run_directory(tmp_path, "latest", "gerrard_hall") == older


def test_missing_point_cloud_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="No points loaded"):
        process_point_cloud(tmp_path / "missing.ply", tmp_path / "output.ply")


def test_external_command_failure_is_logged(tmp_path: Path) -> None:
    log_path = tmp_path / "command.log"
    with pytest.raises(RuntimeError, match="Command failed"):
        run_command([sys.executable, "-c", "raise SystemExit(7)"], log_path)
    assert "RETURN_CODE: 7" in log_path.read_text()
