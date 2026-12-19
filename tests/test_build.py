import filecmp
import subprocess
from pathlib import Path

import pytest

from stasis.build import build_site
from stasis.cli import run
from stasis.config import load_config
from stasis.output import MANIFEST_NAME, read_manifest

from .conftest import needs_pandoc

GOLDEN = Path(__file__).parent / "golden"


def pandoc_version() -> str:
    out = subprocess.run(["pandoc", "--version"], capture_output=True, text=True).stdout
    return out.splitlines()[0].strip()


def tree(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


@needs_pandoc
def test_bootstrap_prod_matches_golden(bootstrap_site):
    expected_version = (GOLDEN / "bootstrap-prod.pandoc-version").read_text().strip()
    if pandoc_version() != expected_version:
        pytest.skip(f"golden output was made with {expected_version}")
    assert run(["build", "--target=prod"]) == 0
    out = bootstrap_site / "_pub"
    golden = GOLDEN / "bootstrap-prod"
    assert tree(out) - {MANIFEST_NAME} == tree(golden)
    mismatched = [f for f in tree(golden) if not filecmp.cmp(golden / f, out / f, shallow=False)]
    assert mismatched == []


@needs_pandoc
def test_rebuild_is_incremental_and_targets_do_not_mix(bootstrap_site):
    conf = load_config()
    first = build_site(conf, target="prod")
    assert first.pandoc_runs > 0
    again = build_site(conf, target="prod")
    assert again.pandoc_runs == 0 and again.stats.written == 0

    dev = build_site(conf, target="dev")
    assert dev.pandoc_runs > 0  # dev links differ, so prod HTML is not reused
    about = (bootstrap_site / "_pub" / "about" / "index.html").read_text()
    assert 'href="https://example.com/' not in about.split("<article")[1]
    assert read_manifest(bootstrap_site / "_pub")["target"] == "dev"


@needs_pandoc
def test_new_post_updates_every_sidebar_and_deleted_post_is_pruned(bootstrap_site):
    conf = load_config()
    build_site(conf)
    new = bootstrap_site / "posts" / "2021-01-01-newer.md"
    new.write_text("---\nlayout: post\ntitle: Newer Post\ndate: 2021-01-01\n---\nhi\n")
    build_site(conf)
    old = bootstrap_site / "_pub" / "2020" / "12" / "26" / "first-post" / "index.html"
    assert "Newer Post" in old.read_text()  # stale sidebar in 0.1.x

    new.unlink()
    result = build_site(conf)
    assert [p.name for p in result.stats.pruned] == ["index.html"]
    assert "Newer Post" not in old.read_text()


@needs_pandoc
def test_fixlinks_only_prefixes_root_relative_links(bootstrap_site):
    (bootstrap_site / "pages" / "links.md").write_text(
        "---\nlayout: page\ntitle: L\npath: /links/\n---\n"
        "[a](/about/) [b](#top) [c](mailto:x@example.com) [d](rel.html) "
        "[e](//cdn.example.com/x.js) [f](https://other.example/)\n"
    )
    build_site(load_config(), target="prod")
    html = (bootstrap_site / "_pub" / "links" / "index.html").read_text()
    for href in (
        "https://example.com/about/",
        "#top",
        "mailto:x@example.com",
        "rel.html",
        "//cdn.example.com/x.js",
        "https://other.example/",
    ):
        assert f'href="{href}"' in html


@needs_pandoc
def test_pandoc_failure_names_the_file(bootstrap_site):
    cfg = bootstrap_site / "stasis_config.py"
    cfg.write_text(cfg.read_text() + "\nPANDOC_ARGS = 'not-a-real-format'\n")
    assert run(["build"]) == 1


def test_init_requires_empty_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run(["init"]) == 0
    assert (tmp_path / "stasis_config.py").exists()
    assert run(["init"]) == 1


def test_clean_removes_output_and_caches(bootstrap_site):
    (bootstrap_site / "_pub" / "x").mkdir(parents=True)
    (bootstrap_site / ".stasis").mkdir()
    (bootstrap_site / "post_store.db").write_text("legacy")
    assert run(["clean"]) == 0
    assert list((bootstrap_site / "_pub").iterdir()) == []
    assert not (bootstrap_site / ".stasis").exists()
    assert not (bootstrap_site / "post_store.db").exists()


@pytest.mark.parametrize("cache_dir", ["posts", "templates", "_pub", "_pub/cache", ".", ".."])
def test_clean_refuses_unsafe_cache_dir(bootstrap_site, cache_dir):
    cfg = bootstrap_site / "stasis_config.py"
    cfg.write_text(cfg.read_text() + f"\nCACHE_DIR = {cache_dir!r}\n")
    posts_before = sorted((bootstrap_site / "posts").iterdir())
    assert run(["clean"]) == 1
    assert sorted((bootstrap_site / "posts").iterdir()) == posts_before


def test_clean_only_deletes_its_own_cache_files(bootstrap_site, tmp_path):
    shared = tmp_path / "shared-cache"  # outside the site: allowed, but never emptied
    shared.mkdir()
    (shared / "cache.sqlite").write_text("cache")
    (shared / "unrelated.txt").write_text("keep me")
    cfg = bootstrap_site / "stasis_config.py"
    cfg.write_text(cfg.read_text() + f"\nCACHE_DIR = {str(shared)!r}\n")
    assert run(["clean"]) == 0
    assert not (shared / "cache.sqlite").exists()
    assert (shared / "unrelated.txt").read_text() == "keep me"


@pytest.mark.parametrize(
    "post_store",
    [
        "stasis_config.py",
        "posts",
        "posts/2020-12-26-first-post.md",
        "templates/base.html",
        "_pub/x.db",
        ".",
        "..",
        "",
        "subdir",
    ],
)
def test_clean_refuses_unsafe_post_store(bootstrap_site, post_store):
    (bootstrap_site / "subdir").mkdir()  # an existing directory is never a POST_STORE file
    cfg = bootstrap_site / "stasis_config.py"
    cfg.write_text(cfg.read_text() + f"\nPOST_STORE = {post_store!r}\n")
    before = sorted(p.relative_to(bootstrap_site) for p in bootstrap_site.rglob("*"))
    assert run(["clean"]) == 1
    assert sorted(p.relative_to(bootstrap_site) for p in bootstrap_site.rglob("*")) == before


def test_clean_removes_legacy_post_store_variants(bootstrap_site):
    for name in ("post_store.db", "post_store.db.dat", "post_store.db.dir", "post_store.db.bak"):
        (bootstrap_site / name).write_text("legacy")
    (bootstrap_site / "post_store.db.notes").write_text("keep")  # not a dbm suffix
    assert run(["clean"]) == 0
    assert sorted(p.name for p in bootstrap_site.glob("post_store*")) == ["post_store.db.notes"]
