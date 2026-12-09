"""
24bit7 test suite - fixtures.

Each test gets its own copy of 24bit7 in a temporary folder, with its own .env
and empty 24bit7.db, freshly imported, so nothing one test does can leak into
the next, and your real settings and database are never opened.
"""

import importlib
import importlib.machinery
import importlib.util
import os
import shutil
import socket
import sys
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fakes  # noqa: E402

APP_MODULES = ["i18n", "engine", "library", "deepcuts", "voice", "saved_playlists", "nonstop", "playmix", "overrides", "mode", "tour", "filters", "genres", "buttons", "devices", "buildlog", "blend", "embellish", "radio", "stack", "phone",
               "hidden", "console_query", "ai_usage", "support_gui", "window_chrome", "hotkeys", "tray", "tabs", "mix_gui", "review_gui", "profiles", "ai_dialog", "discover_stats", "artists_gui", "discover_gui", "devices_gui", "settings_gui", "gui", "source_info", "reset", "recent", "remote", "remote_page"]

BASE_ENV = {
    "JRIVER_HOST": fakes.JRIVER_HOST, "JRIVER_USER": "", "JRIVER_PASS": "",
    "LASTFM_API_KEY": "test-lastfm", "LISTENBRAINZ_TOKEN": "test-lb", "DISCOGS_TOKEN": "",
    "ANTHROPIC_API_KEY": "test-anthropic",
    "SIMILAR_SOURCES": "lastfm,deezer,listenbrainz", "TOP_TRACK_SOURCES": "lastfm",
    "SIMILAR_MIN_AGREEMENT": "1", "SIMILAR_TRACK_SOURCES": "lastfm,listenbrainz",
    "SIMILAR_TRACK_MIN_AGREEMENT": "1", "SIMILAR_ARTIST_LIMIT": "20", "SIMILAR_ARTIST_TRACK_COUNT": "30",
    "SIMILAR_TRACK_COUNT": "30", "SIMILAR_TRACK_PER_ARTIST": "3", "TOP_TRACKS_COUNT": "10",
    "VIBE_TRACK_COUNT": "20", "AI_MODERATOR": "0", "MODERATOR_WARNED": "1",
    "OUTPUT_TARGET": "jriver", "DEFAULT_ZONE": "Speakers", "FOLLOW_ACTIVE_ZONE": "0",
    "VOICE_ENABLED": "1", "VOICE_KEY": "test-voice-key", "START_IN_TRAY": "0", "CLOSE_TO_TRAY": "0",
    "CONSOLE_MODE": "advanced", "CACHE_DAYS": "30", "THEME": "dark",
}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def write_env(path, values):
    with open(path, "w", encoding="utf-8") as f:
        for k, v in values.items():
            f.write(f"{k}={v}\n")


class Lines(list):
    """A report function that keeps every line, for checking what the console would show."""
    def __call__(self, line=""):
        self.append(str(line))

    def text(self):
        return "\n".join(self)

    def has(self, fragment):
        return any(fragment in line for line in self)


@pytest.fixture
def app(tmp_path, monkeypatch):
    saved_environ = dict(os.environ)   # engine.load_settings() writes .env into os.environ; put it all back after
    folder = tmp_path / "24bit7"
    folder.mkdir()
    for name in os.listdir(REPO):
        if name.endswith((".py", ".pyw", ".ico", ".md")) and not name.startswith("apply_") \
                and name != "builtin_keys.py":   # build.bat's packed key: tests never use a real one
            shutil.copy2(os.path.join(REPO, name), folder / name)
    shutil.copytree(os.path.join(REPO, "alexa"), folder / "alexa")
    shutil.copytree(os.path.join(REPO, "locale"), folder / "locale")
    shutil.copytree(os.path.join(REPO, "multiroom"), folder / "multiroom",   # gui.pyw imports multiroom.link
                    ignore=shutil.ignore_patterns("__pycache__"))
    (folder / "docs").mkdir()
    for name in ("MANUAL.md", "MANUAL.de.md"):   # Console Query's reference (8 Nov 2026)
        shutil.copy2(os.path.join(REPO, "docs", name), folder / "docs" / name)
    env = dict(BASE_ENV, VOICE_PORT=str(free_port()))
    write_env(folder / ".env", env)

    for mod in APP_MODULES + ["builtin_keys"]:
        sys.modules.pop(mod, None)
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.chdir(folder)
    for k in list(os.environ):
        if k in env or k.startswith(("SKIP_", "DRIFT_", "NONSTOP", "RUN_AFTER", "AI_", "SIMILAR_", "TOP_", "SWITCH_", "CACHE_")):
            monkeypatch.delenv(k, raising=False)

    jriver = fakes.FakeJRiver()
    web = fakes.FakeWeb(jriver)
    ai = fakes.FakeAI(web)
    yt = fakes.FakeYTMusic(web)
    fakes.install(monkeypatch, jriver, web)
    # Nothing a test does may open the Tidal app or a browser: what would open is kept instead
    opened = []
    import webbrowser
    monkeypatch.setattr(webbrowser, "open", lambda url, *a, **k: opened.append(url) or True)
    monkeypatch.setattr(os, "startfile", lambda url, *a, **k: opened.append(url), raising=False)
    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", ai.Client)
    import ytmusicapi
    monkeypatch.setattr(ytmusicapi, "YTMusic", lambda *a, **k: yt)

    engine = importlib.import_module("engine")
    monkeypatch.setattr(engine, "MUSICBRAINZ_INTERVAL", 0)
    # Hidden Tracks' scans and watcher run on threads of their own; in the fake world they wait to be run by hand
    # (hidden.run_queue, hidden.step), so no build's closers are scanned behind a test's back
    monkeypatch.setattr(engine.hidden, "THREADS", False)
    tray = importlib.import_module("tray")   # Start with Windows: never the real registry
    startup = {"command": None}
    monkeypatch.setattr(tray, "startup_command", lambda: startup["command"])
    monkeypatch.setattr(tray, "set_startup",
                        lambda on: startup.update(command=tray.launch_command() if on else None))
    printed = Lines()
    engine.OUTPUT_HOOK = printed
    engine.jriver_crash_records = lambda seconds: []   # Windows' own log is the real PC's: never read in the fake world
    library = importlib.import_module("library")
    voice = importlib.import_module("voice")
    # The fake world starts on the flat row the tests were written against (the standard four with Artist + Guests
    # and Consensus between them), not the nested arrangement 24bit7 ships since 2 Nov 2026, which
    # tests/test_shipped_layout.py covers with the real arrange_shipped (kept on ns.arrange_shipped).
    buttons_mod = importlib.import_module("buttons")
    arrange_shipped = buttons_mod.arrange_shipped
    monkeypatch.setattr(buttons_mod, "arrange_shipped", lambda items: items)
    # Artist + Guests is no longer shipped (1 Dec 2026), but the fake world still makes it: its tests were written
    # against it as the playlist with two sources. tests/test_shipped_layout.py and test_retired.py cover the real list.
    retired = set(buttons_mod.RETIRED)
    monkeypatch.setattr(buttons_mod, "RETIRED", set())
    saved_playlists = importlib.import_module("saved_playlists")
    # The fake world plays a playlist asked for by voice as saved, which its tests were written against (many
    # write part of a row and take the rest from the default). A fresh install shuffles since 10 Nov 2026: the
    # real default is kept on ns.voice_default_row, and tests/test_embellish_settings.py runs with it.
    voice_default_row = dict(saved_playlists.DEFAULT_ROW)
    monkeypatch.setattr(saved_playlists, "DEFAULT_ROW", dict(voice_default_row, shuffle="0"))
    # Leaving Last.fm (sprint item 3) has been and gone in the fake world, so the window's start-up thread finds it
    # done and touches nothing; tests/test_leave_lastfm.py clears the mark to run it
    engine.db().execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, 'kept')", (buttons_mod.LASTFM_LEFT_KEY,))
    engine.db().commit()

    def set_env(**values):
        env.update({k: str(v) for k, v in values.items()})
        write_env(folder / ".env", env)
        os.utime(folder / ".env", None)
        for k in values:
            os.environ.pop(k, None)
        engine.load_settings()

    ns = SimpleNamespace(folder=folder, env=env, set_env=set_env, engine=engine, library=library, voice=voice,
                         saved_playlists=saved_playlists, jriver=jriver, web=web, ai=ai, yt=yt, printed=printed, opened=opened,
                         Lines=Lines, arrange_shipped=arrange_shipped, voice_default_row=voice_default_row, retired=retired)
    yield ns
    try:
        voice.stop()
    except Exception:
        pass
    try:
        library.stop()
    except Exception:
        pass
    if engine._db is not None:
        engine._db.close()
    os.environ.clear()
    os.environ.update(saved_environ)


def load_gui(folder):
    """Imports gui.pyw (no .py extension) as the module 'gui'."""
    loader = importlib.machinery.SourceFileLoader("gui", str(folder / "gui.pyw"))
    spec = importlib.util.spec_from_loader("gui", loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gui"] = mod
    loader.exec_module(mod)
    mod.FALL_MS = 0   # the console draws at once in tests; tests/test_waterfall.py turns the waterfall on
    return mod


# --- "windows": tests that open real windows ---------------------------------------
# build.bat quick runs everything else (python -m pytest -m "not windows"), so a small
# release needs no one keeping off the mouse. Found by what the test file does, not by
# a list, so a new window test is left out of quick builds without anyone remembering to.

import re as _re

_OPENS_WINDOWS = _re.compile(r"tk\.Tk\(|\bTk\(\)|Toplevel|load_gui|SettingsTab|from test_gui import")
_window_files = {}


def _opens_windows(path):
    if path not in _window_files:
        try:
            with open(path, encoding="utf-8") as f:
                _window_files[path] = bool(_OPENS_WINDOWS.search(f.read()))
        except OSError:
            _window_files[path] = False
    return _window_files[path]


def pytest_configure(config):
    config.addinivalue_line("markers", "windows: opens real windows (left out of build.bat quick)")
    # a test that times the real clock tightly is marked timing and runs in its own pass after the other windowless
    # tests (14 Nov 2026, when those ran six at a time; since 17 Nov every pass runs one test at a time, since the
    # fanless media PC overheated, but the timing pass stays apart so nothing else is loading the PC beside it)
    config.addinivalue_line("markers", "timing: times the real clock tightly (run on its own, not side by side)")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "ui" in getattr(item, "fixturenames", ()) or _opens_windows(str(item.fspath)):
            item.add_marker(pytest.mark.windows)
