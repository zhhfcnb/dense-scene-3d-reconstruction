#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def command_output(command: list[str]) -> str | None:
    try:
        return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    local_openmvs = root / ".tools" / "openmvs" / "DensifyPointCloud"
    disk = shutil.disk_usage(root)
    report = {
        "os": platform.platform(),
        "architecture": platform.machine(),
        "processor": platform.processor() or command_output(["system_profiler", "SPHardwareDataType"]),
        "python": sys.version.splitlines()[0],
        "python_executable": sys.executable,
        "git": command_output(["git", "--version"]),
        "homebrew": command_output(["brew", "--version"]),
        "colmap_path": shutil.which("colmap"),
        "openmvs_densify_path": str(local_openmvs) if local_openmvs.is_file() else shutil.which("DensifyPointCloud"),
        "packages": {
            name: bool(importlib.util.find_spec(module))
            for name, module in {"opencv": "cv2", "open3d": "open3d", "numpy": "numpy", "pillow": "PIL", "pyyaml": "yaml"}.items()
        },
        "disk_total_gib": round(disk.total / 2**30, 2),
        "disk_free_gib": round(disk.free / 2**30, 2),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
