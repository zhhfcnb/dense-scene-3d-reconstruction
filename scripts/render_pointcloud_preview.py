#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "dense-reconstruction-matplotlib"))

import matplotlib.pyplot as plt
import numpy as np
import open3d as o3d


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a deterministic static point-cloud preview")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-points", type=int, default=100000)
    args = parser.parse_args()
    cloud = o3d.io.read_point_cloud(str(args.input))
    if cloud.is_empty():
        raise ValueError(f"No points loaded from {args.input}")
    points = np.asarray(cloud.points)
    colors = np.asarray(cloud.colors)
    if len(points) > args.max_points:
        indices = np.linspace(0, len(points) - 1, args.max_points, dtype=int)
        points = points[indices]
        colors = colors[indices] if len(colors) else colors
    display_colors = colors if len(colors) == len(points) else np.full((len(points), 3), 0.25)
    fig = plt.figure(figsize=(12, 6), constrained_layout=True, facecolor="#101418")
    for position, elevation, azimuth, title in (
        (121, 18, -72, "Perspective view"),
        (122, 70, -90, "Top view"),
    ):
        axis = fig.add_subplot(position, projection="3d")
        axis.set_facecolor("#101418")
        axis.scatter(points[:, 0], points[:, 1], points[:, 2], c=display_colors, s=0.16, linewidths=0)
        axis.view_init(elev=elevation, azim=azimuth)
        axis.set_title(title, color="white")
        axis.set_axis_off()
        axis.set_box_aspect(np.ptp(points, axis=0))
    fig.suptitle(f"{args.input.name} — {len(cloud.points):,} points", color="white")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
