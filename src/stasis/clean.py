"""``stasis clean``: empty the publish directory and delete caches."""

from __future__ import annotations

import shutil

from .config import Config
from .output import CACHE_FILE, check_cache_dir, check_output_dir, post_store_files

# SQLite may leave these next to the cache file
_SQLITE_SUFFIXES = ("", "-journal", "-wal", "-shm")


def clean(args, conf: Config) -> None:
    out_dir = conf.dir("DIR_PUBLISH")
    check_output_dir(out_dir, conf)
    check_cache_dir(conf)
    store_files = post_store_files(conf)  # validated before anything is deleted
    print(f"Cleaning {out_dir} and caches...")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    # Delete only the files stasis creates, never the directory's other contents.
    cache_dir = conf.dir("CACHE_DIR")
    for suffix in _SQLITE_SUFFIXES:
        (cache_dir / (CACHE_FILE + suffix)).unlink(missing_ok=True)
    if cache_dir.is_dir() and not any(cache_dir.iterdir()):
        cache_dir.rmdir()

    for path in store_files:
        path.unlink(missing_ok=True)
