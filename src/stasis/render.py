"""Phase 3 of the build: render every page with Jinja2.

Everything is re-rendered on every build (it takes milliseconds), so a change
to a template, the sidebar or prev/next links can never leave stale pages.
Template variable names are the same as in stasis 0.1.x.
"""

from __future__ import annotations

import datetime
import math
from collections.abc import Iterator
from email.utils import format_datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .site import Site


def rfc822(value: datetime.date | datetime.datetime) -> str:
    """Format a date as RFC 822 (for RSS), treating naive values as UTC."""
    if not isinstance(value, datetime.datetime):
        value = datetime.datetime(value.year, value.month, value.day)
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.timezone.utc)
    return format_datetime(value)


class FeedDate(datetime.date):
    """A date that prints as RFC 822, so ``{{ site.timestamp }}`` is valid in an RSS feed."""

    def __str__(self) -> str:
        return rfc822(self)


def make_env(template_dir: Path) -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["rfc822"] = rfc822
    return env


def site_context(site: Site) -> dict[str, Any]:
    """The ``site`` template variable: SITE from the config plus generated data."""
    ctx = dict(site.config["SITE"])
    ctx["base_url"] = site.base_url
    ctx.setdefault("url", ctx.get("absolute_url", ""))  # used by feed.xml
    ctx["posts"] = site.posts
    ctx["topics"] = site.topics
    last = site.posts[-1].date if site.posts else datetime.date.today()
    ctx["timestamp"] = FeedDate(last.year, last.month, last.day)
    return ctx


def render_site(site: Site, env: Environment) -> Iterator[tuple[Path, str]]:
    """Yield ``(output_path, html)`` for every generated file, in 0.1.x write order."""
    ctx = site_context(site)
    yield from render_documents(site.posts, env, ctx)
    yield from render_index_pages(site, env, ctx)
    yield from render_topic_pages(site, env, ctx)
    yield from render_documents(site.pages, env, ctx)
    yield from render_feed(site, env, ctx)


def render_documents(docs, env: Environment, ctx: dict[str, Any]) -> Iterator[tuple[Path, str]]:
    for doc in docs:
        template = env.get_template(f"{doc.layout}.html")
        html = template.render(
            content=doc.content_html, page=doc.page_metadata(), post=doc, site=ctx
        )
        yield doc.output_path, html


def paginate(n_items: int, per_page: int) -> int:
    return max(1, math.ceil(n_items / per_page))


def index_url(page: int) -> str:
    return "/" if page == 1 else f"/page{page}/"


def render_index_pages(
    site: Site, env: Environment, ctx: dict[str, Any]
) -> Iterator[tuple[Path, str]]:
    template = env.get_template("index.html")
    per_page = site.config["POSTS_PER_PAGE"]
    newest_first = list(reversed(site.posts))
    n_pages = paginate(len(newest_first), per_page)
    for page_num in range(1, n_pages + 1):
        posts = newest_first[(page_num - 1) * per_page : page_num * per_page]
        paginator = {
            "page": page_num,
            "n_pages": n_pages,
            "prev_url": index_url(page_num - 1) if page_num > 1 else None,
            "next_url": index_url(page_num + 1) if page_num < n_pages else None,
        }
        page = {"url": index_url(page_num)}
        out = site.out_dir / page["url"].lstrip("/") / "index.html"
        yield out, template.render(posts=posts, site=ctx, page=page, paginator=paginator)


def render_topic_pages(
    site: Site, env: Environment, ctx: dict[str, Any]
) -> Iterator[tuple[Path, str]]:
    template = env.get_template("topic.html")
    prefix = site.config["TOPICS_URL_PREFACE"]
    for topic, posts in site.topics.items():
        page = {"title": topic.title(), "url": f"/{prefix}/{topic}/"}
        html = template.render(topic=topic, posts=list(reversed(posts)), site=ctx, page=page)
        yield site.out_dir / prefix / topic / "index.html", html


def render_feed(site: Site, env: Environment, ctx: dict[str, Any]) -> Iterator[tuple[Path, str]]:
    feed = site.config["SITE"].get("rssfeed")
    if not feed:
        return
    template = env.get_template("feed.xml")
    yield site.out_dir / feed, template.render(site=ctx, page={})
