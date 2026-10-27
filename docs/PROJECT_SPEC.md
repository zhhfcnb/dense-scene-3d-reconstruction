# Project Specification

## Goals

Build and verify a reproducible pipeline from overlapping RGB images to camera poses, sparse reconstruction, dense point cloud, Open3D processing and visualization, metrics, experiments, and a repeatable demo. Validate it first on the official COLMAP Gerrard Hall dataset and later on smartphone images through the same dataset-agnostic interfaces.

## Non-goals

The project will not implement SfM or MVS from scratch. Real-time SLAM, LiDAR/RGB-D input, large model training, mobile apps, cloud services, object classification, mesh generation, and texturing are outside the core v0.1 scope.

## Core Functional Requirements

- Discover and validate JPG/JPEG/PNG batches without modifying originals.
- Report readability, dimensions, brightness, and blur indicators.
- Obtain camera parameters from EXIF/calibration or estimate a supported camera model in COLMAP.
- Demonstrate SIFT and ORB detection, matching, ratio filtering, RANSAC verification, visualization, and statistics.
- Use COLMAP for camera pose estimation, SfM, and sparse reconstruction.
- Use a supported mature MVS implementation for dense reconstruction and emit a dense point cloud.
- Use Open3D to load, measure, downsample, filter, save, and interactively view point clouds.
- Create immutable run directories containing configuration, logs, visualizations, outputs, metrics JSON, and summary CSV.

## Technical Constraints

- Current target is macOS on Apple Silicon; CUDA/NVIDIA must not be assumed.
- Prefer Python, OpenCV, COLMAP, and Open3D. Use OpenMVS if COLMAP dense reconstruction is unavailable on this platform.
- External commands must preserve output logs and fail with actionable errors.
- Paths must be portable and based on `pathlib`, never a user-specific absolute path.

## Dataset Requirements

- Download all 100 original Gerrard Hall images from the official COLMAP source.
- Preserve originals under ignored `data/public/`; create a separate approximately 30-image contiguous smoke subset under ignored `data/processed/` with maximum dimension 1600–2000 pixels.
- Prepare `data/self_collected/simple_scene/` and `complex_scene/` interfaces without claiming they have been tested.

## Experiment Requirements

Record input/registered images, registration rate, sparse/dense points, feature/match/inlier counts, sparse/dense/total runtime, warnings, and errors. After v0.1, compare image counts near 20/40/60/80, scene complexity when phone data exists, and SIFT versus ORB.

## Acceptance Criteria

AC-01 through AC-12 from the requirement document are mandatory. Each is reported as PASS, FAIL, BLOCKED, or NOT TESTED based only on executed evidence. AC-10 remains NOT TESTED until smartphone data is supplied. AC-13 (mesh/texture/classification) is optional.

## Deliverables

Source and configuration, environment/data/decision documentation, official dataset provenance, calibration support/results, feature visualizations, sparse and dense point clouds, Open3D visualization workflow, run logs and metrics, experiment records, reproducible demo, final report, and presentation.
