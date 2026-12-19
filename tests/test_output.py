import pytest

from stasis.config import StasisError
from stasis.output import MANIFEST_NAME, check_output_dir, prune, write_if_changed


def test_write_if_changed(tmp_path):
    f = tmp_path / "a" / "b.html"
    assert write_if_changed(f, "x") is True
    mtime = f.stat().st_mtime_ns
    assert write_if_changed(f, "x") is False
    assert f.stat().st_mtime_ns == mtime
    assert write_if_changed(f, "y") is True


def test_prune_removes_unproduced_files(tmp_path):
    out = tmp_path / "_pub"
    keep = out / "index.html"
    stale = out / "old" / "post.html"
    upload = out / "index.html.upload"
    kept_by_pattern = out / "legacy" / "x.html"
    for f in (keep, stale, upload, kept_by_pattern, out / MANIFEST_NAME):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    removed = prune(out, [keep], ["legacy/*"])
    assert set(removed) == {stale, upload}
    assert keep.exists() and kept_by_pattern.exists() and (out / MANIFEST_NAME).exists()
    assert not (out / "old").exists()  # empty dirs removed


@pytest.mark.parametrize("dir_publish", [".", "..", "posts", "static/sub"])
def test_output_dir_may_not_overlap_sources(make_conf, tmp_path, dir_publish):
    conf = make_conf(DIR_PUBLISH=dir_publish)
    with pytest.raises(StasisError):
        check_output_dir(conf.dir("DIR_PUBLISH"), conf)


def test_output_dir_ok(make_conf):
    conf = make_conf()
    check_output_dir(conf.dir("DIR_PUBLISH"), conf)


def test_copy_detects_same_size_edit_within_one_second(tmp_path):
    import os

    from stasis.output import copy_if_changed

    src, dest = tmp_path / "a.css", tmp_path / "out" / "a.css"
    src.write_text("aaaa")
    base = 1_700_000_000 * 10**9
    os.utime(src, ns=(base, base))
    assert copy_if_changed(src, dest) is True
    assert copy_if_changed(src, dest) is False  # unchanged: skipped

    src.write_text("bbbb")  # same size, same whole second
    os.utime(src, ns=(base + 500_000_000, base + 500_000_000))
    assert copy_if_changed(src, dest) is True
    assert dest.read_text() == "bbbb"
