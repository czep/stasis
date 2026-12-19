"""Phase 1 of the build: discover and load every document, then link them.

No Pandoc runs here, so the whole site's structure (URLs, prev/next, topics)
is known before any Markdown is converted.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .content import PAGE, POST, Document, load_document

DEV = "dev"
PROD = "prod"


@dataclass(eq=False)
class Site:
    config: Config
    target: str
    drafts: bool
    out_dir: Path
    posts: list[Document] = field(default_factory=list)  # oldest first
    pages: list[Document] = field(default_factory=list)
    topics: dict[str, list[Document]] = field(default_factory=dict)  # oldest first
    url_index: dict[str, str] = field(default_factory=dict)  # source stem -> URL

    @property
    def documents(self) -> list[Document]:
        return [*self.posts, *self.pages]

    @property
    def base_url(self) -> str:
        """Prefix for internal links: '' in dev, SITE['absolute_url'] in prod (as in 0.1.x)."""
        site = self.config["SITE"]
        return site.get("absolute_url", "") if self.target == PROD else site.get("base_url", "")


def _markdown_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return [p for p in directory.glob("**/*.md") if p.is_file()]


def load_site(
    conf: Config, *, target: str = DEV, drafts: bool = False, out_dir: Path | None = None
) -> Site:
    out_dir = out_dir or conf.dir("DIR_PUBLISH")
    site = Site(conf, target, drafts, out_dir)

    post_paths = [(p, False) for p in _markdown_files(conf.dir("DIR_POSTS"))]
    if drafts:
        post_paths += [(p, True) for p in _markdown_files(conf.dir("DIR_DRAFTS"))]
    post_paths.sort(key=lambda item: item[0].name)  # chronological by YYYY-MM-DD- filename

    site.posts = [
        load_document(path, POST, conf, out_dir, is_draft=is_draft) for path, is_draft in post_paths
    ]
    site.pages = [
        load_document(path, PAGE, conf, out_dir)
        for path in sorted(_markdown_files(conf.dir("DIR_PAGES")))
    ]

    link_posts(site.posts)
    site.topics = group_topics(site.posts)
    site.url_index = {doc.stem: doc.url for doc in site.documents}
    warn_on_duplicate_outputs(site.documents)
    return site


def link_posts(posts: list[Document]) -> None:
    """Set prev_post (older) and next_post (newer) as {'url', 'title'} dicts."""
    for i, post in enumerate(posts):
        post.prev_post = post.next_post = None
        if i > 0:
            post.prev_post = {"url": posts[i - 1].url, "title": posts[i - 1].title}
        if i < len(posts) - 1:
            post.next_post = {"url": posts[i + 1].url, "title": posts[i + 1].title}


def group_topics(posts: list[Document]) -> dict[str, list[Document]]:
    """Topic -> posts (oldest first), topics in order of first appearance."""
    topics: dict[str, list[Document]] = {}
    for post in posts:
        for topic in post.topics:
            topics.setdefault(topic, []).append(post)
    return topics


def warn_on_duplicate_outputs(docs: list[Document]) -> None:
    seen: dict[Path, Document] = {}
    for doc in docs:
        other = seen.get(doc.output_path)
        if other is not None:
            print(
                f"Warning: {doc.input_path} and {other.input_path} both write to {doc.url}; "
                f"the later one wins",
                file=sys.stderr,
            )
        seen[doc.output_path] = doc
