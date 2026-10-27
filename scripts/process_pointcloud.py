#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

import open3d as o3d


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect, filter, save, and optionally view a point cloud")
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--voxel-size", type=float, default=0.01)
    parser.add_argument("--view", action="store_true")
    args = parser.parse_args()
    cloud = o3d.io.read_point_cloud(str(args.input))
    if cloud.is_empty():
        raise ValueError(f"No points loaded from {args.input}")
    raw_points = len(cloud.points)
    processed = cloud.voxel_down_sample(args.voxel_size)
    processed, _ = processed.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    output = args.output or args.input.with_name(args.input.stem + "_processed.ply")
    if not o3d.io.write_point_cloud(str(output), processed):
        raise RuntimeError(f"Failed to write {output}")
    bounds = processed.get_axis_aligned_bounding_box()
    print(json.dumps({
        "input": str(args.input), "output": str(output), "raw_points": raw_points,
        "processed_points": len(processed.points), "bounds_min": bounds.min_bound.tolist(),
        "bounds_max": bounds.max_bound.tolist(),
    }, indent=2))
    if args.view:
        o3d.visualization.draw_geometries([processed], window_name="Dense Scene Reconstruction")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
