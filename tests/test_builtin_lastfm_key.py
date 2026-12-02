"""
A release carries no Last.fm key (Ben, 1 Dec 2026, 16:06). From 1.21.0 build.bat packed Ben's key into every
release (builtin_keys.py); from 1 Dec 2026 Last.fm's API only answers keys on a Pro account, and Ben won't pay
for one. Last.fm still works for anyone who enters a key of their own on a Pro account.
"""

import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_build_bat_packs_no_key():
    with open(os.path.join(REPO, "build.bat"), encoding="utf-8") as f:
        text = f.read()
    assert "LASTFM_API_KEY" not in text, "build.bat reads no key from .env"
    assert "Set-Content -Path 'builtin_keys.py'" not in text
    assert "--hidden-import builtin_keys" not in text
    assert 'del "builtin_keys.py"' in text.split("python -m PyInstaller")[0], "a stray one is cleared before packing"


def test_the_engine_has_no_built_in_key(app):
    assert not hasattr(app.engine, "BUILTIN_LASTFM_KEY") and not hasattr(app.engine, "_builtin_key")
    (app.folder / "builtin_keys.py").write_text('LASTFM_API_KEY = "packed123"\n', encoding="utf-8")
    app.set_env(LASTFM_API_KEY="")
    assert app.engine.LASTFM_KEY == "", "a leftover file is never read"
    assert not app.engine.source_has_key("lastfm")


def test_the_users_own_key_is_used(app):
    app.set_env(LASTFM_API_KEY="mine")
    assert app.engine.LASTFM_KEY == "mine"


def test_a_stray_key_file_never_goes_in_git():
    with open(os.path.join(REPO, ".gitignore"), encoding="utf-8") as f:
        assert "builtin_keys.py" in f.read().split()
