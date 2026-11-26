from __future__ import annotations

import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import dense_reconstruction.ui.app as ui


@pytest.fixture
def upload_client(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(ui, "JOBS", {})
    return TestClient(ui.create_app())


def jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (30, 20), "blue").save(buffer, "JPEG")
    return buffer.getvalue()


def test_uploaded_images_preserve_bytes_and_are_isolated(upload_client):
    a = upload_client.post("/api/uploads").json()["upload_id"]
    b = upload_client.post("/api/uploads").json()["upload_id"]
    assert a != b
    original = jpeg()
    response = upload_client.post(f"/api/uploads/{a}/images", params={"filename": "capture.JPG"}, content=original)
    assert response.status_code == 201
    assert response.json()["image_count"] == 1
    assert response.json()["size_bytes"] == len(original)
    uploaded = next((ui.UPLOADS / a / "images").iterdir())
    assert uploaded.read_bytes() == original
    assert list((ui.UPLOADS / b / "images").iterdir()) == []


@pytest.mark.parametrize("name,body,status", [("../escape.jpg", b"x", 400), ("bad.HEIC", b"x", 400), ("bad.jpg", b"not an image", 422)])
def test_upload_rejects_unsafe_names_and_invalid_images(upload_client, name, body, status):
    batch = upload_client.post("/api/uploads").json()["upload_id"]
    response = upload_client.post(f"/api/uploads/{batch}/images", params={"filename": name}, content=body)
    assert response.status_code == status
    assert list((ui.UPLOADS / batch / "images").iterdir()) == []
    assert list((ui.UPLOADS / batch).glob("*.part")) == []


def test_upload_size_limit_does_not_leave_partial_files(upload_client, monkeypatch):
    monkeypatch.setattr(ui, "MAX_IMAGE_BYTES", 20)
    batch = upload_client.post("/api/uploads").json()["upload_id"]
    assert upload_client.post(f"/api/uploads/{batch}/images?filename=large.jpg", content=jpeg()).status_code == 413
    assert list((ui.UPLOADS / batch / "images").iterdir()) == []
    assert list((ui.UPLOADS / batch).glob("*.part")) == []


def test_missing_upload_and_insufficient_images_never_start_a_job(upload_client):
    batch = upload_client.post("/api/uploads").json()["upload_id"]
    response = upload_client.post("/api/reconstruction", json={"dataset": "gerrard_hall", "preset": "smoke", "upload_id": batch})
    assert response.status_code == 409
    assert "30 valid images" in response.json()["detail"]
    assert ui.JOBS == {}
    assert upload_client.post("/api/uploads/not-a-session/images?filename=one.jpg", content=jpeg()).status_code == 400


def test_stage_events_override_heuristic_and_job_needs_verified_dense_output(tmp_path, monkeypatch):
    class Process:
        def poll(self):
            return 0

    monkeypatch.setattr(ui, "RUNS", tmp_path / "runs")
    run = ui.RUNS / "run-test"
    run.mkdir(parents=True)
    job = ui.Job(Process(), tmp_path / "logs" / "pipeline.log")
    job.append(f"Run directory: {run}\n")
    job.append("UI_STAGE: Dense reconstruction\n")
    running = job.payload("test-job")
    assert running["status"] == "RUNNING"
    assert running["stage"] == "Dense reconstruction"
    assert running["completed_stages"] == 4
    job.finished = True
    assert job.payload("test-job")["status"] == "FAIL"
    (run / "metrics.json").write_text(json.dumps({"status": "PASS", "processed_point_cloud": "dense.ply"}))
    (run / "dense.ply").touch()
    assert job.payload("test-job")["status"] == "PASS"
    assert "UI_STAGE: Dense reconstruction" in job.log_path.read_text()
