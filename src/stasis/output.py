"""Phase 4 of the build: write files to the publish directory.

Files are only written when their bytes change, so mtimes stay meaningful.
Files the build did not produce are pruned (stale posts, leftover ``*.upload``
files from 0.1.x deploys), except those matching ``KEEP_FILES``.
"""

from __future__ import annotations

import datetime
import fnmatch
import json
import shutil
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config, StasisError

MANIFEST_NAME = ".stasis-build.json"
CACHE_FILE = "cache.sqlite"
SOURCE_DIRS = ("DIR_POSTS", "DIR_PAGES", "DIR_DRAFTS", "DIR_STATIC", "DIR_TEMPLATES")


@dataclass
class WriteStats:
    written: int = 0
    unchanged: int = 0
    pruned: list[Path] = field(default_factory=list)


def _overlaps(a: Path, b: Path) -> bool:
    """True if resolved paths ``a`` and ``b`` are the same or one contains the other."""
    return a == b or a in b.parents or b in a.parents


def _check_dir(path: Path, conf: Config, label: str, keys: tuple[str, ...]) -> None:
    resolved = path.resolve()
    root = conf.root.resolve()
    if resolved == root or resolved in root.parents:
        raise StasisError(
            f"{label} {resolved} must not be the site root {root} or one of its parents"
        )
    for key in keys:
        other = conf.dir(key).resolve()
        if _overlaps(resolved, other):
            raise StasisError(f"{label} {resolved} overlaps {key} ({other})")


def check_output_dir(out_dir: Path, conf: Config) -> None:
    """Refuse to write into (or prune) a directory that holds site sources."""
    _check_dir(out_dir, conf, "Publish directory", SOURCE_DIRS)


def check_cache_dir(conf: Config) -> None:
    """Refuse a CACHE_DIR that overlaps the site sources or the publish directory.

    Inside the publish directory the cache would be pruned and deployed; overlapping a
    source directory would mix it with content.
    """
    _check_dir(conf.dir("CACHE_DIR"), conf, "Cache directory", (*SOURCE_DIRS, "DIR_PUBLISH"))


# shelve/dbm backends add different suffixes to the 0.1.x POST_STORE file
POST_STORE_SUFFIXES = ("", ".db", ".dat", ".dir", ".bak")


def post_store_files(conf: Config) -> list[Path]:
    """The legacy 0.1.x POST_STORE files that ``clean`` may delete, after safety checks.

    Each candidate must not be the site root (or a parent), lie inside or equal a source
    directory or the publish directory, be the config file, or be an existing directory.
    """
    store = conf.dir("POST_STORE")
    if not store.name:
        raise StasisError(f"POST_STORE {conf['POST_STORE']!r} must name a file")
    config_file = conf.path.resolve() if conf.path else None
    files = []
    for suffix in POST_STORE_SUFFIXES:
        candidate = store.with_name(store.name + suffix)
        _check_dir(candidate, conf, "POST_STORE file", (*SOURCE_DIRS, "DIR_PUBLISH"))
        resolved = candidate.resolve()
        if resolved == config_file:
            raise StasisError(f"POST_STORE file {resolved} is the site's config file")
        if candidate.is_dir():
            raise StasisError(f"POST_STORE file {resolved} is a directory")
        files.append(candidate)
    return files


def write_if_changed(path: Path, data: str | bytes) -> bool:
    """Write ``data`` to ``path`` unless the file already has those bytes."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    try:
        if path.read_bytes() == raw:
            return False
    except FileNotFoundError:
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return True


def static_files(static_dir: Path, out_dir: Path) -> dict[Path, Path]:
    """Map destination -> source for every file under ``static_dir`` (hidden files included)."""
    if not static_dir.is_dir():
        return {}
    return {
        out_dir / src.relative_to(static_dir): src for src in static_dir.rglob("*") if src.is_file()
    }


def copy_if_changed(src: Path, dest: Path) -> bool:
    """Copy (with mtime) unless ``dest`` already has the same size and exact mtime.

    copy2 preserves the nanosecond mtime, so an unchanged file matches exactly. On a
    filesystem with coarser timestamps the worst case is a redundant copy, never a skipped one.
    """
    s = src.stat()
    try:
        d = dest.stat()
        if d.st_size == s.st_size and d.st_mtime_ns == s.st_mtime_ns:
            return False
    except FileNotFoundError:
        dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    return True


def prune(out_dir: Path, produced: Iterable[Path], keep_patterns: list[str]) -> list[Path]:
    """Delete files under ``out_dir`` not in ``produced`` (or matching ``keep_patterns``)."""
    keep = {p.resolve() for p in produced}
    removed: list[Path] = []
    for path in sorted(out_dir.rglob("*"), reverse=True):  # children before parents
        rel = path.relative_to(out_dir).as_posix()
        if path.is_dir() and not path.is_symlink():
            if not any(path.iterdir()):
                path.rmdir()
            continue
        if path.resolve() in keep or rel == MANIFEST_NAME:
            continue
        if any(fnmatch.fnmatch(rel, pat) for pat in keep_patterns):
            continue
        path.unlink()
        removed.append(path)
    return removed


def write_manifest(out_dir: Path, *, target: str, drafts: bool, version: str) -> None:
    manifest = {
        "generator": "stasis",
        "version": version,
        "target": target,
        "drafts": drafts,
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    write_if_changed(out_dir / MANIFEST_NAME, json.dumps(manifest, indent=2) + "\n")


def read_manifest(out_dir: Path) -> dict | None:
    try:
        return json.loads((out_dir / MANIFEST_NAME).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def write_outputs(
    out_dir: Path, static: dict[Path, Path], generated: dict[Path, str], keep_patterns: list[str]
) -> WriteStats:
    """Copy static files, write generated files (which win over static ones), then prune."""
    stats = WriteStats()
    out_dir.mkdir(parents=True, exist_ok=True)
    for dest, src in static.items():
        if dest in generated:
            continue
        changed = copy_if_changed(src, dest)
        stats.written += changed
        stats.unchanged += not changed
    for dest, text in generated.items():
        changed = write_if_changed(dest, text)
        stats.written += changed
        stats.unchanged += not changed
    stats.pruned = prune(out_dir, [*static, *generated], keep_patterns)
    return stats
