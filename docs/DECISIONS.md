# Technical Decisions

## D001 Core reconstruction engine

COLMAP CLI is the primary SfM integration because it is mature, inspectable, and avoids maintaining duplicate Python/C++ reconstruction paths. OpenCV provides independent feature demonstrations; Open3D provides point-cloud processing and viewing.

## D002 Smoke dataset

The smoke preset selects a centered contiguous block of 30 lexically ordered Gerrard Hall images and creates JPEG copies capped at 1800 pixels. Original files remain unchanged. The exact selection is recorded in a manifest.

## D003 Dense reconstruction backend

The current Apple M4 machine has Metal but no NVIDIA/CUDA. COLMAP 4.2.0 successfully performs CPU features, matching, and SfM, but its actual PatchMatch run aborts with `Dense stereo reconstruction requires CUDA`. The pipeline retains that log, then automatically uses the official OpenMVS 2.4.0 macOS arm64 CPU binary. The v0.1 run produced 560,925 dense points through this fallback.

## D004 Image-count experiment settings

The 20/40/60/80 image experiments use separate processed preset directories, a common 1600-pixel maximum input dimension, OpenMVS resolution level 1, six CPU threads, and identical point-cloud filtering. This favors reproducible course-project runtimes and direct comparison over maximum dense quality. The existing 30-image v0.1.1 baseline is retained but not mixed into the controlled image-count series because it used a different 1800-pixel preprocessing setting.
