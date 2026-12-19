import shutil
from pathlib import Path

import pytest

from stasis.config import Config, merge_defaults

BOOTSTRAP = Path(__file__).parent.parent / "src" / "stasis" / "bootstrap"

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


@pytest.fixture
def make_conf(tmp_path):
    """Build a Config rooted at tmp_path from user settings."""

    def _make(**user):
        return Config(merge_defaults(user), tmp_path)

    return _make


@pytest.fixture
def bootstrap_site(tmp_path, monkeypatch):
    """A fresh copy of the starter site; cwd is set to it."""
    site = tmp_path / "site"
    shutil.copytree(BOOTSTRAP, site, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.chdir(site)
    return site
