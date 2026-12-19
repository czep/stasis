"""Loading and validating ``stasis_config.py``.

The configuration file is plain Python. Every UPPERCASE name it defines is a
setting; callables such as ``FN_POST_URL`` are extension points. Every setting
has a default here, so a config written for an older version of stasis keeps
working when new settings are added.
"""

from __future__ import annotations

import copy
import runpy
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_FILE = "stasis_config.py"
BOOTSTRAP_PATH = "bootstrap"


class StasisError(Exception):
    """An error with a message meant for the user, shown without a traceback."""


def default_post_url(args: Mapping[str, Any]) -> str:
    """Default post URL: ``/YYYY/MM/DD/slug/``."""
    d = args["date"]
    return f"/{d:%Y}/{d:%m}/{d:%d}/{args['slug']}/"


DEFAULT_SITE: dict[str, Any] = {
    "title": "",
    "description": "",
    "absolute_url": "",
    "base_url": "",
    "links": [],
    "recent_posts": 10,
    "rssfeed": "feed.xml",
}

DEFAULTS: dict[str, Any] = {
    # local directory setup
    "DIR_PUBLISH": "_pub",
    "DIR_POSTS": "posts",
    "DIR_PAGES": "pages",
    "DIR_DRAFTS": "drafts",
    "DIR_STATIC": "static",
    "DIR_TEMPLATES": "templates",
    "POST_STORE": "post_store.db",  # legacy 0.1.x cache; only removed by `stasis clean`
    "CACHE_DIR": ".stasis",
    # content
    "SITE": DEFAULT_SITE,
    "PANDOC_ARGS": "markdown",
    "EXCERPT_SEPARATOR": "<!--excerpt-->",
    "TOPICS_URL_PREFACE": "topics",
    "POSTS_PER_PAGE": 10,
    "FN_POST_URL": default_post_url,
    # build output: files in DIR_PUBLISH matching these patterns are never pruned
    "KEEP_FILES": [],
    # development server
    "SERVER_PORT": 9988,
    # deployment
    "AWS_PROFILE": None,
    "S3_BUCKET": None,
    "S3_USE_GZIP": True,
    "S3_GZIP_COMPRESSION": 9,
    "S3_GZIP_FILES": ["*.html", "*.css", "*.js", "*.txt"],
    "S3_GZIP_MINSIZE": 1024,
    "IGNORE_ON_SERVER": [],
    "EXCLUDE_FROM_UPLOAD": ["*.DS_Store", "*.upload"],
}


class Config(dict):
    """Settings dict (``conf['KEY']`` as in 0.1.x) plus the site's root directory."""

    def __init__(self, values: Mapping[str, Any], root: Path, path: Path | None = None):
        super().__init__(values)
        self.root = root
        self.path = path

    def dir(self, key: str) -> Path:
        """Resolve a directory setting (e.g. ``DIR_PUBLISH``) against the site root."""
        return self.root / self[key]

    @property
    def post_url(self) -> Callable[[Mapping[str, Any]], str]:
        return self["FN_POST_URL"]


def find_config(start: Path | None = None) -> Path | None:
    """Return the nearest ``stasis_config.py`` in ``start`` or any parent directory."""
    start = (start or Path.cwd()).resolve()
    for d in (start, *start.parents):
        candidate = d / DEFAULT_CONFIG_FILE
        if candidate.is_file():
            return candidate
    return None


def load_config(start: Path | None = None, *, required: bool = True) -> Config:
    """Find and load the site configuration, filling in defaults.

    Raises StasisError if no config file is found and ``required`` is true.
    """
    path = find_config(start)
    if path is None:
        if required:
            raise StasisError(
                f"No {DEFAULT_CONFIG_FILE} found in {Path.cwd()} or any parent directory. "
                "Run this command from inside a stasis site, or create one with `stasis init`."
            )
        return Config(copy.deepcopy(DEFAULTS), Path.cwd().resolve())

    try:
        namespace = runpy.run_path(str(path), run_name="stasis_config")
    except Exception as exc:  # report errors in user config clearly
        raise StasisError(f"Error loading {path}: {type(exc).__name__}: {exc}") from exc

    user = {k: v for k, v in namespace.items() if not k.startswith("__")}
    return Config(merge_defaults(user), path.parent, path)


def merge_defaults(user: Mapping[str, Any]) -> dict[str, Any]:
    """Overlay user settings on the defaults (SITE is merged key by key)."""
    values = copy.deepcopy(DEFAULTS)
    for key, val in user.items():
        if key == "SITE" and isinstance(val, Mapping):
            site = copy.deepcopy(DEFAULT_SITE)
            site.update(copy.deepcopy(dict(val)))
            values["SITE"] = site
        else:
            values[key] = val
    unknown = sorted(k for k in user if k.isupper() and k not in DEFAULTS)
    for key in unknown:
        print(f"Warning: unknown setting {key} in {DEFAULT_CONFIG_FILE} (typo?)", file=sys.stderr)
    return values
