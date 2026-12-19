"""The content model: one ``Document`` per Markdown source file.

Loading a document is cheap (no Pandoc): it reads front matter and works out
the date, slug, URL and output path. HTML is filled in later by the convert
step. Templates see the same attribute names as stasis 0.1.x (``post.title``,
``post.url``, ``post.excerpt_html`` ...) plus a few aliases.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import frontmatter

from .config import Config, StasisError

POST = "post"
PAGE = "page"

_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")


@dataclass(eq=False)
class Document:
    input_path: Path
    kind: str  # POST or PAGE
    meta: dict[str, Any]
    layout: str
    title: str
    date: datetime.date
    slug: str
    url: str
    output_path: Path
    topics: list[str]
    content_text: str  # Markdown after the excerpt separator (or all of it)
    excerpt_text: str | None  # Markdown before the excerpt separator, if any
    body: str  # all Markdown after the front matter (used for the word count)
    is_draft: bool = False
    content_html: str | None = None
    excerpt_html: str | None = None
    wordcount: int = 0
    prev_post: dict[str, str] | None = None
    next_post: dict[str, str] | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    ### aliases for templates
    @property
    def excerpt(self) -> str:
        return self.excerpt_html or ""

    @property
    def content(self) -> str | None:
        return self.content_html

    @property
    def stem(self) -> str:
        return self.input_path.stem

    def page_metadata(self) -> dict[str, Any]:
        """The ``page`` variable passed to the post/page template (0.1.x shape)."""
        return {"title": self.title, "excerpt": self.excerpt, "url": self.url}

    def __str__(self) -> str:
        if self.kind == PAGE:
            return f"Page at {self.url}: {self.title}"
        return f"Post on {self.date.isoformat()}: {self.title}"


def parse_date(value: Any, input_path: Path) -> datetime.date:
    """Front matter ``date``, else a ``YYYY-MM-DD`` filename prefix, else today."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    for candidate in (value, input_path.stem[:10]):
        if candidate is None:
            continue
        try:
            return datetime.date.fromisoformat(str(candidate))
        except ValueError:
            pass
    return datetime.date.today()


def make_slug(input_path: Path) -> str:
    """The filename stem without a leading ``YYYY-MM-DD-`` date."""
    return _DATE_PREFIX.sub("", input_path.stem)


def parse_topics(value: Any) -> list[str]:
    """Topics as a space-separated string (0.1.x) or a YAML list."""
    if not value:
        return []
    if isinstance(value, str):
        return value.split()
    return [str(t) for t in value]


def output_path_for(url: str, out_dir: Path) -> Path:
    """Map a URL to a file under ``out_dir``; URLs ending in ``/`` get ``index.html``."""
    path = url.lstrip("/")
    if path == "" or path.endswith("/"):
        path += "index.html"
    rel = PurePosixPath(path)
    error = StasisError(f"URL {url!r} would write outside the publish directory")
    if rel.is_absolute() or ".." in rel.parts:
        raise error
    candidate = out_dir.joinpath(*rel.parts)
    # Host path rules can differ from the POSIX check above (on Windows, "\\" is a
    # separator and "D:" changes drive), and symlinks can point anywhere, so check the
    # real location too.
    if not candidate.resolve().is_relative_to(out_dir.resolve()):
        raise error
    return candidate


def load_document(
    path: Path, kind: str, conf: Config, out_dir: Path, *, is_draft: bool = False
) -> Document:
    """Read one Markdown file and compute everything except its HTML."""
    try:
        post = frontmatter.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise StasisError(f"{path}: could not read front matter: {exc}") from exc
    meta = dict(post.metadata)
    body = post.content

    date = parse_date(meta.get("date"), path)
    slug = make_slug(path)

    if kind == PAGE:
        if "path" not in meta:
            raise StasisError(f"{path}: pages need a 'path' in front matter, e.g. path: /about/")
        url = str(meta["path"])
    else:
        args = {"meta": meta, "input_path": path, "date": date, "slug": slug, "kind": kind}
        try:
            url = conf.post_url(args)
        except Exception as exc:
            raise StasisError(f"{path}: FN_POST_URL failed: {type(exc).__name__}: {exc}") from exc

    excerpt_text, content_text = None, body
    parts = body.split(conf["EXCERPT_SEPARATOR"], maxsplit=1)
    if len(parts) == 2:
        excerpt_text, content_text = parts

    return Document(
        input_path=path,
        kind=kind,
        meta=meta,
        layout=str(meta.get("layout", kind)),
        title=str(meta.get("title", "")),
        date=date,
        slug=slug,
        url=url,
        output_path=output_path_for(url, out_dir),
        topics=parse_topics(meta.get("topics")),
        content_text=content_text,
        excerpt_text=excerpt_text,
        body=body,
        is_draft=is_draft,
    )
