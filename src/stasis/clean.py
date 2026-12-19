"""``stasis clean``: empty the publish directory and delete caches."""

from __future__ import annotations

import shutil

from .config import Config
from .output import check_output_dir

# shelve/dbm backends add different suffixes to the 0.1.x POST_STORE file
_DBM_SUFFIXES = ("", ".db", ".dat", ".dir", ".bak")


def clean(args, conf: Config) -> None:
    out_dir = conf.dir("DIR_PUBLISH")
    check_output_dir(out_dir, conf)
    print(f"Cleaning {out_dir} and caches...")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    cache_dir = conf.dir("CACHE_DIR")
    if cache_dir.is_dir() and cache_dir.resolve() != conf.root.resolve():
        shutil.rmtree(cache_dir)

    store = conf.dir("POST_STORE")
    for suffix in _DBM_SUFFIXES:
        store.with_name(store.name + suffix).unlink(missing_ok=True)
