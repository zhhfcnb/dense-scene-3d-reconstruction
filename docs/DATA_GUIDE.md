# Data Guide

## Official smoke dataset

Run `python scripts/download_dataset.py` to download the official 100-image COLMAP Gerrard Hall archive from `https://github.com/colmap/colmap/releases/download/3.11.1/gerrard-hall.zip` into ignored `data/public/gerrard_hall/raw/`. The pipeline creates processed copies under `data/processed/gerrard_hall/smoke/images/`; it never modifies the original images.

## Smartphone datasets

Place one scene per directory, initially `data/self_collected/simple_scene/` or `data/self_collected/complex_scene/`. Use JPG/JPEG/PNG files from the same phone and preferably the same main lens/focal setting. Disable digital zoom, avoid blur and clipped exposure, minimize dynamic objects, choose textured scenes, translate the camera through a continuous path, and keep roughly 60–80% overlap between adjacent views. Do not capture only by rotating from one fixed position.

Smartphone input has not yet been supplied, so reconstruction on these directories is NOT TESTED.

## Smartphone chessboard calibration capture

Print a flat chessboard with known square size. Capture at least 10–15 sharp images with the same phone lens and focus mode used for reconstruction. Move and tilt the board so it covers the center, edges, and corners of the frame; vary distance and orientation while keeping the entire inner-corner pattern visible. Avoid glare, motion blur, digital zoom, and mixed image resolutions. Then run `scripts/calibrate_camera.py` with the inner-corner row/column counts and physical square size.
