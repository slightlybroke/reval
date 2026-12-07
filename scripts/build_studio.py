"""Build Reval Studio frontend and sync compiled assets into the Python package."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    studio_dir = root / "apps" / "studio"
    dist_dir = studio_dir / "dist"
    pkg_dist = root / "packages" / "core" / "src" / "reval" / "_studio_dist"

    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        print("npm not found on PATH; cannot build Reval Studio.", file=sys.stderr)
        return 1

    subprocess.run([npm, "run", "build"], cwd=studio_dir, check=True)
    if pkg_dist.exists():
        shutil.rmtree(pkg_dist)
    shutil.copytree(dist_dir, pkg_dist)
    print(f"Synced Studio bundle from {dist_dir} to {pkg_dist}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
