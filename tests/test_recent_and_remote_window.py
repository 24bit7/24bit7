"""
Settings > Other's Recent Playlists and Phone Remote boxes (sprint items 9 and 10, as drawn 9 Dec 2026), and Save
Every Build saving a Play tab build in JRiver's "24bit7 Recent" folder as it finishes. Opens real windows.
"""
import socket

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import page_named


def folder(app):
    return [p for p in app.jriver.playlists if p["Path"].startswith("24bit7 Recent\\")]


def test_recent_playlists_box_saves_and_names(app, ui):
    s = ui.settings
    page_named(ui, "Other")
    ui.pump(0.2)
    assert s.vars["RECENT_KEEP"].get() == "12" and not s.vars["RECENT_EVERY"].get()
    assert s.recent_example.cget("text").startswith("A build from Air would be called: 24bit7: ")
    s.vars["RECENT_PREFIX"].set("")
    s.vars["RECENT_DATE"].set(False)
    s.vars["RECENT_TIME"].set(False)
    s._recent_changed()
    assert s.recent_example.cget("text").endswith(": Air")
    s.vars["RECENT_KEEP"].set("∞")
    s._save()
    env = (app.folder / ".env").read_text(encoding="utf-8")
    assert "RECENT_KEEP=inf" in env and "RECENT_PREFIX=\n" in env.replace("\r\n", "\n")
    assert not ui.errors, ui.errors[0]


def test_phone_remote_switched_on_makes_a_code_and_listens(app, ui, monkeypatch):
    import remote
    s = ui.settings
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    monkeypatch.setenv("REMOTE_PORT", str(port))
    page_named(ui, "Other")
    ui.pump(0.2)
    assert not s._remote_rows.winfo_children(), "off to start: no address or code shown"
    s.vars["REMOTE_ON"].set("On")
    s._remote_changed()
    ui.pump(0.2)
    try:
        assert len(remote.code()) == 4 and remote.code().isdigit()
        assert remote.running()
        assert s._remote_qr is not None, "the QR code is drawn"
        env = (app.folder / ".env").read_text(encoding="utf-8")
        assert "REMOTE_ON=1" in env and f"REMOTE_CODE={remote.code()}" in env
        s.vars["REMOTE_ON"].set("Off")
        s._remote_changed()
        assert not remote.running() and not s._remote_rows.winfo_children()
    finally:
        remote.stop()
    assert not ui.errors, ui.errors[0]


def test_save_every_build_keeps_a_play_tab_build(app, ui):
    app.set_env(RECENT_EVERY="1", RECENT_TIME="0", RECENT_DATE="0")
    seed = app.engine.typed_seed_info("The Beatles", "Here Comes The Sun")
    ui.play._run_job(lambda: app.engine.create_similar_playlist(report=ui.play.report, seed_info=seed),
                     needs_playing=False)
    ui.pump(until=lambda: folder(app), timeout=30)
    saved = folder(app)
    assert len(saved) == 1 and saved[0]["Name"] == "24bit7: Here Comes The Sun", saved
    assert saved[0]["keys"] == [str(k) for k in app.jriver.zone("Speakers").playlist]
    assert not ui.errors, ui.errors[0]


def test_off_saves_nothing(app, ui):
    seed = app.engine.typed_seed_info("The Beatles", "Here Comes The Sun")
    ui.play._run_job(lambda: app.engine.create_similar_playlist(report=ui.play.report, seed_info=seed),
                     needs_playing=False)
    ui.pump(until=lambda: not ui.play.running, timeout=30)
    ui.pump(0.5)
    assert not folder(app)
