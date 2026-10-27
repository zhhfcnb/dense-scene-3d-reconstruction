# Development Plan

| Milestone | Goal and validation | Status |
|---|---|---|
| M0 | Audit repository/hardware/software; run `scripts/check_environment.py` | PASS |
| M1 | Download and verify 100 Gerrard Hall images; prepare 30 contiguous resized copies; validate every image | PASS |
| M2 | Generate real SIFT and ORB RANSAC-inlier visualizations and statistics | PASS |
| M3 | Run COLMAP CPU feature extraction/matching/mapper; verify registered images and sparse points | PASS |
| M4 | Attempt COLMAP dense on actual environment; on verified backend failure use OpenMVS; verify dense PLY | PASS |
| M5 | Load/filter/export/view dense PLY with Open3D; emit metrics/logs through one main command | PASS |
| M6 | Pause for v0.1 report with evidence and PASS/FAIL/BLOCKED/NOT TESTED statuses | PASS |
| M7 | Add calibration, image-count and feature experiments, demo polish, tests, README, and final AC audit | PASS |

Milestones advance only after their validation runs. A blocker isolated to one component does not stop independent work.
