#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the local reconstruction demonstration UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()

    frontend = ROOT / "ui" / "frontend"
    dist = frontend / "dist" / "index.html"
    source_mtime = max((path.stat().st_mtime for path in (frontend / "src").rglob("*") if path.is_file()), default=0)
    should_build = args.rebuild or not dist.is_file() or dist.stat().st_mtime < source_mtime
    if should_build:
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("npm is required to build the UI. Install Node.js, then run this command again.")
        if not (frontend / "node_modules").is_dir():
            raise RuntimeError("Frontend dependencies are missing. Run 'npm install' in ui/frontend first.")
        print("Building frontend…", flush=True)
        subprocess.run([npm, "run", "build"], cwd=frontend, check=True)

    url = f"http://{args.host}:{args.port}"
    print("\nDense Scene 3D Reconstruction UI")
    print(url)
    print("Press Ctrl+C to stop.\n", flush=True)
    if not args.no_browser:
        webbrowser.open(url)

    import uvicorn
    uvicorn.run("dense_reconstruction.ui.app:app", host=args.host, port=args.port, app_dir=str(ROOT / "src"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
