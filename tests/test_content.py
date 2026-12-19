import datetime
from pathlib import Path

import pytest

from stasis.config import StasisError
from stasis.content import (
    PAGE,
    POST,
    load_document,
    make_slug,
    output_path_for,
    parse_date,
    parse_topics,
)


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_parse_date_sources():
    p = Path("2020-01-02-hello.md")
    assert parse_date(datetime.date(2021, 3, 4), p) == datetime.date(2021, 3, 4)
    assert parse_date(datetime.datetime(2021, 3, 4, 5, 6), p) == datetime.date(2021, 3, 4)
    assert parse_date("2021-03-04", p) == datetime.date(2021, 3, 4)
    assert parse_date(None, p) == datetime.date(2020, 1, 2)
    assert parse_date("garbage", Path("nodate.md")) == datetime.date.today()


def test_slug_and_topics():
    assert make_slug(Path("2020-01-02-hello-world.md")) == "hello-world"
    assert make_slug(Path("undated-draft.md")) == "undated-draft"
    assert parse_topics("linux  data") == ["linux", "data"]
    assert parse_topics(["linux", "data"]) == ["linux", "data"]
    assert parse_topics(None) == []


def test_output_path_for(tmp_path):
    assert output_path_for("/about/", tmp_path) == tmp_path / "about" / "index.html"
    assert output_path_for("/20/x.html", tmp_path) == tmp_path / "20" / "x.html"
    assert output_path_for("/", tmp_path) == tmp_path / "index.html"
    with pytest.raises(StasisError):
        output_path_for("/../escape.html", tmp_path)


def test_load_post_with_excerpt(tmp_path, make_conf):
    conf = make_conf()
    path = write(
        tmp_path / "posts" / "2020-05-06-my-post.md",
        "---\nlayout: post\ntitle: My Post\ntopics: a b\n---\nIntro\n<!--excerpt-->\nRest\n",
    )
    doc = load_document(path, POST, conf, tmp_path / "_pub")
    assert doc.url == "/2020/05/06/my-post/"
    assert doc.output_path == tmp_path / "_pub" / "2020" / "05" / "06" / "my-post" / "index.html"
    assert doc.excerpt_text.strip() == "Intro"
    assert doc.content_text.strip() == "Rest"
    assert doc.topics == ["a", "b"]
    assert doc.title == "My Post"


def test_fn_post_url_gets_legacy_and_new_args(tmp_path, make_conf):
    seen = {}

    def fn(args):
        seen.update(args)
        return "/{}/{}.html".format(
            args["meta"]["date"].strftime("%y"), args["input_path"].stem[11:]
        )

    conf = make_conf(FN_POST_URL=fn)
    path = write(
        tmp_path / "posts" / "2021-05-07-obfuscate.md",
        "---\nlayout: post\ntitle: T\ndate: 2021-05-07\n---\nx\n",
    )
    doc = load_document(path, POST, conf, tmp_path / "_pub")
    assert doc.url == "/21/obfuscate.html"
    assert set(seen) >= {"meta", "input_path", "date", "slug", "kind"}


def test_fn_post_url_failure_names_the_file(tmp_path, make_conf):
    conf = make_conf(FN_POST_URL=lambda args: args["meta"]["date"])
    path = write(tmp_path / "posts" / "x.md", "---\ntitle: T\n---\nx\n")
    with pytest.raises(StasisError, match="x.md: FN_POST_URL failed"):
        load_document(path, POST, conf, tmp_path / "_pub")


def test_page_requires_path(tmp_path, make_conf):
    path = write(tmp_path / "pages" / "about.md", "---\nlayout: page\ntitle: About\n---\nx\n")
    with pytest.raises(StasisError, match="path"):
        load_document(path, PAGE, make_conf(), tmp_path / "_pub")


def test_layout_defaults_to_kind(tmp_path, make_conf):
    path = write(tmp_path / "pages" / "a.md", "---\ntitle: A\npath: /a/\n---\nx\n")
    assert load_document(path, PAGE, make_conf(), tmp_path / "_pub").layout == "page"


def test_output_path_rejects_symlink_escape(tmp_path):
    out = tmp_path / "_pub"
    out.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (out / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(StasisError, match="outside the publish directory"):
        output_path_for("/link/x.html", out)


def test_output_path_checks_resolved_location(tmp_path, monkeypatch):
    # Simulate host path rules that see more than the POSIX check does (as Windows
    # does with "\\" and drive letters): the resolved path must stay under out_dir.
    out = tmp_path / "_pub"
    real_resolve = Path.resolve

    def fake_resolve(self, strict=False):
        if self.name.endswith("escape.html"):
            return tmp_path / "escape.html"
        return real_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", fake_resolve)
    with pytest.raises(StasisError, match="outside the publish directory"):
        output_path_for("/..\\escape.html", out)
