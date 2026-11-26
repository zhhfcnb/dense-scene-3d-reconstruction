from __future__ import annotations

from fastapi.testclient import TestClient

from dense_reconstruction.ui.app import create_app


client = TestClient(create_app())


def test_ui_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["successful_runs"] >= 1


def test_ui_discovers_successful_runs() -> None:
    response = client.get("/api/runs")
    assert response.status_code == 200
    runs = response.json()
    assert runs
    assert any(run["status"] == "PASS" for run in runs)
    assert runs == sorted(runs, key=lambda run: run["run_id"], reverse=True)


def test_ui_loads_real_metrics_and_artifacts() -> None:
    runs = client.get("/api/runs").json()
    run_id = next(run["run_id"] for run in runs if run["status"] == "PASS" and run["input_images"] == 80)
    response = client.get(f"/api/runs/{run_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["metrics"]["registered_images"] == 80
    assert payload["metrics"]["dense_points"] == 1_312_626
    assert payload["artifacts"]["point_clouds"]["processed_dense"]["exists"] is True


def test_ui_missing_run_is_clear() -> None:
    response = client.get("/api/runs/not-a-real-run")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_ui_missing_artifact_is_clear() -> None:
    runs = client.get("/api/runs").json()
    run_id = next(run["run_id"] for run in runs if run["status"] == "PASS")
    response = client.get(f"/api/runs/{run_id}/files/unknown-artifact")
    assert response.status_code == 404
    assert "unavailable" in response.json()["detail"].lower()


def test_ui_loads_experiment_records() -> None:
    response = client.get("/api/experiments")
    assert response.status_code == 200
    payload = response.json()
    assert [row["input_images"] for row in payload["image_count"]] == [20, 40, 60, 80]
    assert {row["method"] for row in payload["feature_summary"]} == {"SIFT", "ORB"}


def test_story_samples_belong_to_the_selected_run(tmp_path, monkeypatch) -> None:
    import json
    from PIL import Image
    import dense_reconstruction.ui.app as ui_app

    run_dir = tmp_path / "runs" / "sample-run"
    images = run_dir / "dense" / "images"
    images.mkdir(parents=True)
    for index in range(12):
        Image.new("RGB", (100, 80), (index * 10, 0, 0)).save(images / f"image_{index:02d}.jpg")
    (run_dir / "metrics.json").write_text(json.dumps({"status": "PASS", "input_images": 12}))
    monkeypatch.setattr(ui_app, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(ui_app, "UI_CACHE", tmp_path / "cache")
    test_client = TestClient(ui_app.create_app())
    samples = test_client.get("/api/runs/sample-run").json()["artifacts"]["input_samples"]
    assert len(samples) == 8
    assert samples[0]["name"] == "image_00.jpg"
    assert samples[-1]["name"] == "image_11.jpg"
    original = (images / "image_00.jpg").read_bytes()
    response = test_client.get(samples[0]["url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert (images / "image_00.jpg").read_bytes() == original
    assert test_client.get("/api/runs/sample-run/inputs/999").status_code == 404


def test_story_does_not_substitute_other_dataset_images(tmp_path, monkeypatch) -> None:
    import json
    import dense_reconstruction.ui.app as ui_app

    run_dir = tmp_path / "runs" / "no-images"
    run_dir.mkdir(parents=True)
    (run_dir / "metrics.json").write_text(json.dumps({"status": "PASS", "dataset": "gerrard_hall"}))
    monkeypatch.setattr(ui_app, "RUNS", tmp_path / "runs")
    test_client = TestClient(ui_app.create_app())
    assert test_client.get("/api/runs/no-images").json()["artifacts"]["input_samples"] == []
    assert test_client.get("/api/runs/no-images/inputs/0").status_code == 404
