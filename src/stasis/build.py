"""``stasis build``: load, convert, render, write."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .cache import Cache
from .config import Config
from .output import (
    CACHE_FILE,
    WriteStats,
    check_cache_dir,
    check_output_dir,
    static_files,
    write_manifest,
    write_outputs,
)
from .pandoc import Pandoc, convert_documents
from .render import make_env, render_site
from .site import DEV, Site, load_site


@dataclass
class BuildResult:
    site: Site
    pandoc_runs: int
    stats: WriteStats
    seconds: float


def build_site(
    conf: Config, *, target: str = DEV, drafts: bool = False, out_dir: Path | None = None
) -> BuildResult:
    start = time.perf_counter()
    out_dir = out_dir or conf.dir("DIR_PUBLISH")
    check_output_dir(out_dir, conf)
    check_cache_dir(conf)

    site = load_site(conf, target=target, drafts=drafts, out_dir=out_dir)

    pandoc = Pandoc(conf["PANDOC_ARGS"], link_prefix=site.base_url)
    with Cache(conf.dir("CACHE_DIR") / CACHE_FILE) as cache:
        runs = convert_documents(site.documents, pandoc, cache)

    env = make_env(conf.dir("DIR_TEMPLATES"))
    generated: dict[Path, str] = {}
    for path, text in render_site(site, env):
        generated[path] = text  # later outputs win, as in 0.1.x

    stats = write_outputs(
        out_dir, static_files(conf.dir("DIR_STATIC"), out_dir), generated, conf["KEEP_FILES"]
    )
    write_manifest(out_dir, target=target, drafts=drafts, version=__version__)
    return BuildResult(site, runs, stats, time.perf_counter() - start)


def build(args, conf: Config) -> None:
    print(f"Building site... target: {args.target}, drafts: {args.drafts}")
    result = build_site(conf, target=args.target, drafts=args.drafts)
    site, stats = result.site, result.stats
    for path in stats.pruned:
        print(f"  pruned {path.relative_to(site.out_dir)}")
    print(
        f"Built {len(site.posts)} posts and {len(site.pages)} pages in {result.seconds:.2f}s: "
        f"{result.pandoc_runs} pandoc runs, {stats.written} files written, "
        f"{stats.unchanged} unchanged, {len(stats.pruned)} pruned."
    )
