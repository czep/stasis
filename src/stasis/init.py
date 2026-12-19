"""``stasis init``: copy the starter site into an empty directory."""

from __future__ import annotations

import shutil
from pathlib import Path

from .config import BOOTSTRAP_PATH, StasisError


def init(args, conf) -> None:
    target = Path.cwd()
    print("Initializing new static site...")
    print(f"Target directory: {target}")
    if any(target.iterdir()):
        raise StasisError("Ensure target directory is empty before initializing!")
    bootstrap = Path(__file__).parent / BOOTSTRAP_PATH
    shutil.copytree(
        bootstrap,
        target,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )
