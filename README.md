# Dense Scene 3D Reconstruction and Modeling

A reproducible RGB-image pipeline using OpenCV for validation and feature experiments, COLMAP for camera estimation and sparse SfM, OpenMVS for CPU dense reconstruction on macOS, and Open3D for point-cloud processing and visualization.

## Quick Start

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
source .venv/bin/activate
python scripts/check_environment.py
python scripts/download_dataset.py
python scripts/run_reconstruction.py --dataset gerrard_hall --preset smoke
python scripts/run_demo.py --dataset gerrard_hall --run latest --no-gui
```

COLMAP must be available on `PATH`. OpenMVS is used as the CPU dense-reconstruction backend when the installed COLMAP build has no supported GPU backend. Place OpenMVS executables in `.tools/openmvs/` or make them available on `PATH`; `.tools/` is intentionally excluded from version control.

## Repository Layout

```text
config/   Reproducible pipeline presets
docs/     Project specification, decisions, and data-collection guidance
scripts/  Command-line entry points
src/      Reusable reconstruction, calibration, and experiment modules
tests/    Automated unit and synthetic calibration tests
data/     Local datasets and generated subsets (large data are ignored)
results/  Reconstruction and experiment outputs (ignored)
```

Large datasets, downloaded binaries, virtual environments, generated reports, and reconstruction outputs are deliberately not stored in Git. They can be recreated with the commands below.

## Environment and Tests

```bash
python scripts/check_environment.py
pytest -q
```

## Dataset Download

```bash
python scripts/download_dataset.py
```

Original data is stored under ignored `data/public/`; processed copies and manifests are separate under `data/processed/`.

## Smoke and Full Reconstruction

```bash
python scripts/run_reconstruction.py --dataset gerrard_hall --preset smoke
```

The same entry point supports another image directory:

```bash
python scripts/run_reconstruction.py \
  --dataset simple_scene \
  --input-dir data/self_collected/simple_scene \
  --config config/smoke.yaml
```

Adjust image count and resolution through a YAML configuration rather than editing the pipeline.

## Camera Calibration

```bash
python scripts/calibrate_camera.py \
  --images data/calibration \
  --rows 6 \
  --columns 9 \
  --square-size 0.025
```

Outputs are written to `results/calibration/`. Rows and columns are chessboard inner-corner counts; square size uses any consistent physical unit.

## SIFT vs ORB

```bash
python scripts/compare_features.py --pairs 5
```

Results are written to `results/experiments/features/` and report-ready charts to `results/experiments/figures/`.

## Image-count Experiments

Run sequentially; completed PASS counts are reused unless `--force` is supplied:

```bash
python scripts/run_experiments.py --counts 20
python scripts/run_experiments.py --counts 40
python scripts/run_experiments.py --counts 60
python scripts/run_experiments.py --counts 80
```

Aggregated CSV, JSON, Markdown, and figures are under `results/experiments/`.

## Demo

Use an existing successful run; the demo never reruns reconstruction:

```bash
python scripts/run_demo.py --dataset gerrard_hall --run latest --no-gui
python scripts/run_demo.py --dataset gerrard_hall --run latest
```

The default mode opens report images and the Open3D interactive viewer. `--no-gui` validates and prints all artifacts for automated environments.

## Local Web UI

For the full input-to-result demo, click **Create a reconstruction** on the Story stage homepage. Choose **Load a saved result** for an immediate precomputed demo, **Reconstruct a local dataset** for a real public/collected-scene run, or **Select your photographs** to upload one scene. Confirm the real run, watch stage events and elapsed time, and the processed point cloud opens automatically after success. Smoke uses 30 images; Standard uses 60. Uploads accept JPG/JPEG/PNG with limits of 120 files, 20 MB per file and 500 MB per scene.

Start the complete local presentation UI with one command:

```bash
python scripts/run_ui.py
```

On a fresh clone, first install frontend dependencies with `npm ci` in `ui/frontend/` (Node.js 22.18+ or 24+). The launcher builds the UI automatically when needed. See [ui/README.md](ui/README.md) for setup and validation details. Datasets and saved reconstruction results are not included in Git.

The launcher serves the production React build and FastAPI adapter at `http://127.0.0.1:8000`. The Dashboard, historical Run selector, Three.js point-cloud viewer, experiments, calibration evidence, reconstruction controls, and full-screen Demo Mode all read the existing project outputs. No reconstruction starts automatically.

The default **Story stage** now provides six English chapters: Input images → Feature matching → Sparse structure → Dense surface → Compare in 3D → Experiments. Click **Present this story** for a clean Demo Day layout. In **Compare in 3D**, drag either model to rotate both, right-drag to pan both, and scroll to zoom both. Shared view presets reset or reposition both cameras. The point-size slider changes the display only; original PLY files and recorded metrics remain intact. The run selector is available inside presentation mode.

## View Results

Each run is saved under `results/runs/<run_id>/`. To interactively rotate, zoom, and pan the verified processed point cloud:

```bash
python scripts/process_pointcloud.py results/runs/<run_id>/dense/scene_dense_processed.ply --view
```

The official Gerrard Hall data and reconstruction outputs are ignored by Git. See `docs/DATA_GUIDE.md` for smartphone capture guidance and `docs/DECISIONS.md` for the macOS dense-backend decision.
