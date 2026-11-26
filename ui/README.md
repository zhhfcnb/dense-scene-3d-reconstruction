# Local Demo UI

The UI is a React and TypeScript presentation layer over the existing Python reconstruction project. FastAPI reads the current filesystem results and launches the existing `scripts/run_reconstruction.py` entry point; it does not implement SfM, MVS, or point-cloud processing.

## Recommended start

For a fresh clone, install the Python project dependencies following the root README, then install the frontend dependencies with Node.js 22.18+ or 24+:

```bash
cd ui/frontend
npm ci
cd ../..
```

From the project root:

```bash
source .venv/bin/activate
python scripts/run_ui.py
```

Open `http://127.0.0.1:8000`. The launcher builds the frontend when the production build is missing or its source is newer. Dependencies and generated frontend builds are excluded from Git.

Datasets and reconstruction results are also excluded from Git. A fresh clone will show empty states until a real reconstruction has completed; follow the root README to download Gerrard Hall and run the pipeline.

## Development

Run the API and Vite server separately only while developing:

```bash
uvicorn dense_reconstruction.ui.app:app --app-dir src --reload
cd ui/frontend
npm run dev
```

The final presentation version uses the one-command launcher above and does not require an internet connection.

## Demo Day walkthrough

For the input → processing → 3D result workflow, choose **Create a reconstruction** or the **Reconstruction** navigation item. A saved result loads immediately; a local dataset or uploaded scene runs the actual pipeline. Local uploads are stored separately under ignored `data/self_collected/uploads/<session>/images/`. Prepare at least 30 sharp overlapping JPG/PNG images for Smoke, or 60 for Standard. The UI displays actual pipeline stages rather than estimated time percentages. Keep the local server running during reconstruction; a page refresh reconnects to the same job.

1. Select a successful run in Story stage.
2. Click **Present this story**. The current chapter is preserved.
3. Use the chapter buttons to show input samples, SIFT/ORB evidence, sparse geometry, and raw/processed dense geometry.
4. Open **Compare in 3D** for synchronized rotation, pan, zoom, reset, and viewpoint presets. The two clouds share a world center and scale.
5. Open **Experiments** and select an existing image-count result.

All presentation text is English. Input thumbnails are sampled only from image copies saved with the selected run. If a result or image is missing, the interface says so rather than substituting a different run. PLY preview counts are displayed separately from original point counts.

## Validation

```bash
pytest -q
cd ui/frontend
npm run lint
npm run typecheck
npm run build
npm test
```

Camera-link unit tests use Node.js native TypeScript stripping (Node 22.18+ or 24+).

Several tests in `tests/test_ui.py` verify existing local reconstruction and experiment records, including the recorded 80-image run. They require those ignored results to be present; they do not generate reconstruction data automatically.
