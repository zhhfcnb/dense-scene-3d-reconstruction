#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://github.com/colmap/colmap/releases/download/3.11.1/gerrard-hall.zip"


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the official COLMAP Gerrard Hall dataset")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    dataset_dir = args.root / "data" / "public" / "gerrard_hall"
    raw_dir = dataset_dir / "raw"
    archive = dataset_dir / "gerrard-hall.zip"
    if len(list(raw_dir.glob("*"))) >= 100:
        print(f"Dataset already present: {raw_dir}")
        return 0
    dataset_dir.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        print(f"Downloading {URL} to {archive}")
        with urllib.request.urlopen(URL) as response, archive.open("wb") as handle:
            shutil.copyfileobj(response, handle)
    extract_dir = dataset_dir / "_extract"
    extract_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as zipped:
        bad = zipped.testzip()
        if bad:
            raise RuntimeError(f"Corrupt archive member: {bad}")
        zipped.extractall(extract_dir)
    image_dirs = [path for path in extract_dir.rglob("images") if path.is_dir()]
    if len(image_dirs) != 1:
        raise RuntimeError(f"Expected one images directory, found {len(image_dirs)}")
    raw_dir.mkdir(parents=True, exist_ok=True)
    for source in image_dirs[0].iterdir():
        if source.is_file():
            shutil.copy2(source, raw_dir / source.name)
    count = len([p for p in raw_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}])
    if count != 100:
        raise RuntimeError(f"Expected 100 images, found {count}")
    print(f"Verified {count} images in {raw_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
