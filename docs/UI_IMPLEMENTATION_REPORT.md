# Local Demo UI Implementation Report

## 2026-11-24 interactive input-to-result workflow

The interface retains English Story Stage and linked comparison, with a shared instrument-style blue palette, subtle spatial grid, corner guides, XYZ axes and optional 3D ground grid. New controls operate on real data; there are no fake training or reconstruction results.

The Reconstruction workspace now provides:

- **Load a saved result**: loads existing metadata and processed PLY without rerunning reconstruction.
- **Reconstruct a local dataset**: invokes the existing pipeline on an allowlisted local dataset.
- **Select your photographs**: accepts JPG/JPEG/PNG files from the browser, displays local thumbnail samples, uploads copies to a unique ignored session, validates encoded images, then starts the real pipeline.
- **Processing**: follows flushed stage events from the real pipeline. Shows completed-stage count, elapsed time and logs, with no invented percentage/ETA. Browser refresh reconnects to the current in-memory job.
- **Explore**: a successful run automatically opens its processed dense cloud with rotation, panning, zoom, reset, grid toggle and display point-size controls.

Limits: 120 files per scene, 20 MB per image, 500 MB per scene; Smoke needs at least 30 images and Standard at least 60. The selected preset uses a contiguous subset of the requested size. The server accepts one active reconstruction at a time, and each UI job has an isolated processed preset directory. Uploaded bytes and original datasets are not modified. Temporary incomplete uploads are removed on validation failure.

### Actual full workflow validation

The browser file picker selected 30 existing processed Gerrard Hall photographs (approximately 19.7 MB). The UI uploaded all 30, started a new run, showed actual feature/sparse/dense stages, recovered the same job after browser refresh, and automatically displayed the final interactive PLY.

| Metric | Observed result |
|---|---:|
| Run ID | `20261124T204444Z` |
| Input / registered | 30 / 30 |
| Sparse points | 23,272 |
| Raw dense points | 547,271 |
| Processed dense points | 387,923 |
| Browser preview points | 193,962 |
| Total reconstruction runtime | 140.6354 seconds |
| Dense backend | OpenMVS 2.4.0 CPU fallback |
| Browser console errors/warnings | None observed |

This validates uploading existing public RGB photographs; it is not evidence of a new smartphone scene test. The original photogrammetry algorithms and parameters were preserved; pipeline changes only add run/stage stdout events.

Python verification: **32 passed**, with one upstream TestClient deprecation warning. Frontend camera-link tests: **4 passed**. Lint, TypeScript checking and production build: **PASS**. New Python tests cover upload isolation/byte preservation, unsafe paths, invalid image encoding, size limits, partial-file cleanup, insufficient-image rejection and real stage event interpretation.

Evidence is saved under `results/ui_review/flow-progress.jpg` and `results/ui_review/flow-result.jpg`. Full logs are in the run's `logs/` plus `results/ui_cache/jobs/d4bf9af9035f4e648a1eb540c4b9b5e0/pipeline.log`.

Known limitations: scene reconstruction produces a point cloud, not a guaranteed complete textured mesh; quality depends on the submitted views. Live job handles remain in server memory, so a server restart does not preserve live monitoring. The UI reports an expired job rather than silently replaying a different run. No cloud account, external service, new database or multipart dependency was introduced.

## Demo Day revision verification

The approved Story Stage + Comparison Lab direction is implemented in English with a single shared dark palette and typography. The default homepage now has six interactive evidence chapters; presentation mode uses the same component and preserves the current chapter when entering or leaving it. Existing reconstruction, experiments, calibration and standalone viewer routes remain available.

### New interaction evidence

- Input samples are clickable and come only from the selected run's saved undistorted image copies. Missing run images are not replaced with unrelated dataset samples.
- SIFT/ORB images and statistics switch together.
- Sparse, raw dense and processed dense chapters load the actual PLY previews.
- Comparison shares the same world center, radius and camera pose between the two clouds. Real pointer dragging, keyboard rotation, keyboard panning, keyboard zoom, reset and viewpoint presets were exercised in the browser. Peer camera poses matched after each linked movement.
- Point-size adjustment is display-only. Original and displayed point counts are separately labelled.
- Experiment selections display the existing experiment JSON and never launch computation.
- Incomplete historical runs show a clear unavailable-comparison message.

### Verification results

| Check | Actual result |
|---|---|
| Python tests | PASS — 25 passed, one upstream TestClient deprecation warning |
| Frontend camera-link tests | PASS — 4 passed using Node native test runner |
| Frontend lint | PASS |
| Frontend TypeScript | PASS |
| Production build | PASS |
| Real browser story flow | PASS — input selection, all six chapters, SIFT/ORB, raw/processed and experiments |
| Real browser linked geometry | PASS — matching camera state after rotation, zoom, pan and reset |
| Presentation entry/exit | PASS — current chapter retained |
| Historical run switch | PASS — tested 30-image, 80-image and incomplete historical runs |
| Responsive browser checks | PASS — 1440×900, 1920×1080 and 500×900 without horizontal overflow |
| Browser console | PASS — no errors or warnings observed |
| Fullscreen API and forced WebGL failure | NOT TESTED in this revision; controls and fallback retained |
| Physical projector | NOT TESTED |

Screenshots: `results/ui_review/story-input.jpg` and `results/ui_review/story-comparison.jpg`. Generated previews remain under ignored results directories. The core reconstruction scripts and algorithms were not changed or rerun for this UI work.

Main additions: `StoryStage.tsx`, `cameraLink.ts`, `story.css`, camera-link tests, and run-specific image sampling in the FastAPI adapter. `PointCloudViewer.tsx` now supports common framing, linked poses, display-size changes, exact displayed counts, cancellable loading and disposal of stale resources.

The sections below retain the original implementation snapshot and its earlier validation scope.

## Architecture

The UI adds a presentation layer without changing reconstruction algorithms:

```text
React + TypeScript + Vite
        ↓ JSON / PNG / streamed PLY
FastAPI filesystem adapter
        ↓ safe argument-list subprocess call
Existing scripts/run_reconstruction.py
        ↓
COLMAP SfM + OpenMVS dense + Open3D processing
```

FastAPI reads existing run directories, metrics, experiments, calibration evidence, previews, logs, and point clouds. Reconstruction requests use allowlisted dataset and preset values and invoke the existing Python entry point without shell command construction. No database was added.

## Skills used

- `frontend-design`: produced `docs/UI_DESIGN_PLAN.md`, established the reconstruction-observatory direction, and kept the point cloud as the primary visual instead of using a generic KPI dashboard.
- `vercel-react-best-practices`: installed in project scope and applied to parallel initial fetching, component boundaries, lazy loading of Three.js, resource cleanup, and minimal state management.
- `web-design-guidelines`: used for the final semantic, keyboard, focus, image, responsive, motion, and empty-state audit recorded in `docs/UI_AUDIT.md`.

## Main files added

- `ui/frontend/` — React, TypeScript, Vite, Three.js UI and production build.
- `src/dense_reconstruction/ui/app.py` — FastAPI adapter and safe reconstruction job runner.
- `scripts/run_ui.py` — one-command production launcher.
- `tests/test_ui.py` — backend discovery and error-state tests.
- `config/standard.yaml` — 60-image standard UI preset.
- `docs/UI_DESIGN_PLAN.md`, `docs/UI_AUDIT.md` — design and audit records.

## How to start

From the project root:

```bash
source .venv/bin/activate
python scripts/run_ui.py
```

Open `http://127.0.0.1:8000`. No internet connection is required after dependencies are installed.

## Pages delivered

- Dashboard with selected run, real metrics, dataset samples, pipeline evidence, feature evidence, and interactive processed dense point cloud.
- Reconstruction with dataset/preset controls, safety confirmation, live stages/logs, selected-run artifacts, and saved command logs.
- 3D Viewer with Sparse, Raw Dense, and Processed Dense modes.
- Experiments with real 20/40/60/80 image-count plots and SIFT/ORB comparison.
- Calibration with the current real smartphone camera matrix, distortion coefficients, validation error, and evidence path.
- Demo Mode with the complete seven-stage presentation story.

## Point-cloud viewer

Three.js `PLYLoader` and `OrbitControls` provide rotate, pan, zoom, reset, fullscreen, and keyboard rotate/zoom controls. Original PLY files are never changed. FastAPI creates cached binary preview PLY files under the ignored run `figures/` directory.

For run `20260929T173615Z`:

- Processed original: 476,329 points; Web preview: 158,777 points, approximately 7.7 MB.
- Raw dense original: 1,312,626 points; Web preview: 187,518 points, approximately 9.1 MB.
- Sparse preview was also generated and loaded successfully.

If WebGL initialization or PLY loading fails, the viewer displays the run's generated PNG preview with an explicit message.

## Tests

- Python: `23 passed`; one dependency deprecation warning from FastAPI/Starlette TestClient.
- Frontend lint: PASS.
- Frontend typecheck: PASS.
- Frontend production build: PASS.
- Frontend unit tests: NOT ADDED; the small UI received real production browser validation instead.

## Browser validation

The production application was launched through `python scripts/run_ui.py --no-browser` and inspected in a real local browser. Verified:

- Dashboard and live processed point cloud.
- Historical run change from 80 images to 30 images with synchronized metrics/artifacts.
- Reconstruction safety dialog without starting a reconstruction.
- Missing smartphone dataset empty state and disabled run action.
- Processed Dense, Raw Dense, and Sparse PLY modes.
- Keyboard point-cloud rotate/zoom controls.
- Image-count charts and four real experiment rows.
- SIFT/ORB summaries and Demo Mode toggle.
- Real smartphone calibration evidence.
- Missing sparse preview state on an older run.
- Browser console contained no errors or warnings.

## UI acceptance criteria

| Criterion | Status | Evidence |
|---|---|---|
| UI-01 | PASS | Production UI started with `python scripts/run_ui.py`. |
| UI-02 | PASS | Eight successful historical runs were discovered. |
| UI-03 | PASS | Browser switched between 80-image and 30-image runs. |
| UI-04 | PASS | Metrics matched the selected run JSON. |
| UI-05 | PASS | SIFT and ORB images/statistics displayed and toggled. |
| UI-06 | PASS | Sparse PNG and interactive Sparse PLY displayed. |
| UI-07 | PASS | Dense PNG and dense PLY outputs displayed. |
| UI-08 | PASS | Dense point cloud rotated/zoomed through Three.js. |
| UI-09 | PASS | Independent ≤200k-point preview strategy verified. |
| UI-10 | PASS | Real 20/40/60/80 image-count records plotted. |
| UI-11 | PASS | Real SIFT/ORB means displayed. |
| UI-12 | PASS | Real smartphone calibration result displayed. |
| UI-13 | PASS | Seven-stage Demo Mode verified in browser. |
| UI-14 | PASS | Missing smartphone data showed a usable empty state. |
| UI-15 | PASS | `pytest`: 23 passed. |
| UI-16 | PASS | Lint, typecheck, and production build passed. |
| UI-17 | PASS | Production pages and error/empty states received browser validation. |

## Known limitations

- Active reconstruction job state is held in memory; restarting the UI loses only live progress state, not generated run outputs.
- The first load of a new large PLY can take a few seconds while its cached Web preview is generated.
- Smartphone reconstruction remains unavailable until actual scene images are placed in the documented directories. The calibration result is real, but it is not a scene reconstruction dataset.
- The browser validation used the available local browser viewport; the responsive layout was also observed at a narrower 1024-pixel-wide window, but separate physical projector hardware was not tested.
- The FastAPI test suite emits one upstream TestClient deprecation warning; tests still pass.
