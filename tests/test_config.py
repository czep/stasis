import pytest

from stasis.config import DEFAULTS, StasisError, find_config, load_config


def test_missing_config_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(StasisError, match="No stasis_config.py found"):
        load_config()


def test_defaults_fill_missing_keys(tmp_path, monkeypatch):
    (tmp_path / "stasis_config.py").write_text("SITE = {'title': 'T'}\nPOSTS_PER_PAGE = 3\n")
    monkeypatch.chdir(tmp_path)
    conf = load_config()
    assert conf["POSTS_PER_PAGE"] == 3
    assert conf["DIR_PUBLISH"] == DEFAULTS["DIR_PUBLISH"]
    assert conf["SITE"]["title"] == "T"
    assert conf["SITE"]["rssfeed"] == "feed.xml"  # SITE merged key by key
    assert conf.root == tmp_path.resolve()


def test_config_found_from_subdirectory(tmp_path, monkeypatch):
    (tmp_path / "stasis_config.py").write_text("")
    sub = tmp_path / "posts" / "deep"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    assert find_config() == (tmp_path / "stasis_config.py").resolve()
    assert load_config().dir("DIR_POSTS") == tmp_path.resolve() / "posts"


def test_config_functions_can_use_module_globals(tmp_path, monkeypatch):
    # 0.1.x exec'd the config with separate globals/locals, so this failed there
    (tmp_path / "stasis_config.py").write_text(
        "FMT = '/{}/'\ndef FN_POST_URL(args):\n    return FMT.format(args['slug'])\n"
    )
    monkeypatch.chdir(tmp_path)
    conf = load_config()
    assert conf.post_url({"slug": "x"}) == "/x/"


def test_unknown_setting_warns(tmp_path, monkeypatch, capsys):
    (tmp_path / "stasis_config.py").write_text("POSTS_PER_PAEG = 5\n")
    monkeypatch.chdir(tmp_path)
    load_config()
    assert "POSTS_PER_PAEG" in capsys.readouterr().err


def test_syntax_error_in_config_is_reported(tmp_path, monkeypatch):
    (tmp_path / "stasis_config.py").write_text("SITE = {\n")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(StasisError, match="Error loading"):
        load_config()
