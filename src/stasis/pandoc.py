"""Phase 2 of the build: convert Markdown to HTML with Pandoc, through the cache."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .cache import Cache, cache_key
from .config import StasisError
from .content import Document

FILTERS_DIR = Path(__file__).parent / "filters"
FIXLINKS = FILTERS_DIR / "fixlinks.lua"
WORDCOUNT = FILTERS_DIR / "wordcount.lua"


class PandocError(StasisError):
    pass


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Job:
    doc: Document
    field: str  # 'content_html', 'excerpt_html' or 'wordcount'
    text: str


class Pandoc:
    def __init__(self, from_format: str, link_prefix: str, executable: str = "pandoc"):
        self.from_format = from_format
        self.link_prefix = link_prefix
        self.executable = executable

    @cached_property
    def version(self) -> str:
        try:
            res = subprocess.run(
                [self.executable, "--version"], capture_output=True, text=True, check=True
            )
        except FileNotFoundError:
            raise PandocError(
                "pandoc was not found on your PATH. Install it from https://pandoc.org/installing.html"
            ) from None
        return res.stdout.splitlines()[0].strip()

    @cached_property
    def _filter_hashes(self) -> tuple[str, str]:
        return _file_hash(FIXLINKS), _file_hash(WORDCOUNT)

    def _run(
        self, cmd: list[str], text: str, source: Path, env: dict[str, str] | None = None
    ) -> str:
        res = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, env=env)
        stderr = res.stderr.decode("utf-8", errors="replace").strip()
        if res.returncode != 0:
            raise PandocError(f"{source}: pandoc failed (exit {res.returncode}):\n{stderr}")
        if stderr:
            print(f"{source}: pandoc: {stderr}", file=sys.stderr)
        return res.stdout.decode("utf-8")

    def to_html(self, text: str, source: Path) -> str:
        cmd = [
            self.executable,
            "--from",
            self.from_format,
            "--to",
            "html",
            f"--lua-filter={FIXLINKS}",
        ]
        env = {**os.environ, "LINK_PREFIX": self.link_prefix}
        return self._run(cmd, text, source, env)

    def wordcount(self, text: str, source: Path) -> int:
        cmd = [self.executable, "--from", "markdown", f"--lua-filter={WORDCOUNT}"]
        out = self._run(cmd, text, source)
        try:
            return int(out.strip())
        except ValueError:
            raise PandocError(f"{source}: unexpected word count output {out!r}") from None

    def key(self, job: Job) -> str:
        if job.field == "wordcount":
            return cache_key("wordcount", job.text, self.version, self._filter_hashes[1])
        return cache_key(
            "html",
            job.text,
            self.from_format,
            self.version,
            self._filter_hashes[0],
            self.link_prefix,
        )

    def run_job(self, job: Job) -> str:
        if job.field == "wordcount":
            return str(self.wordcount(job.text, job.doc.input_path))
        return self.to_html(job.text, job.doc.input_path)


def jobs_for(doc: Document) -> list[Job]:
    jobs = [Job(doc, "content_html", doc.content_text), Job(doc, "wordcount", doc.body)]
    if doc.excerpt_text is not None:
        jobs.append(Job(doc, "excerpt_html", doc.excerpt_text))
    return jobs


def _assign(job: Job, value: str) -> None:
    setattr(job.doc, job.field, int(value) if job.field == "wordcount" else value)


def convert_documents(
    docs: list[Document], pandoc: Pandoc, cache: Cache, max_workers: int | None = None
) -> int:
    """Fill in HTML and word counts for ``docs``. Returns the number of Pandoc runs."""
    pending: list[tuple[Job, str]] = []
    for doc in docs:
        for job in jobs_for(doc):
            key = pandoc.key(job)
            cached = cache.get(key)
            if cached is None:
                pending.append((job, key))
            else:
                _assign(job, cached)

    if pending:
        workers = max_workers or min(8, os.cpu_count() or 1)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda item: pandoc.run_job(item[0]), pending))
        for (job, key), value in zip(pending, results, strict=True):
            cache.put(key, value)
            _assign(job, value)
    return len(pending)
