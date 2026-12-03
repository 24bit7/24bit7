"""
Settings > Other > Reset (Ben, 3 Dec 2026, "perfect"): Reset to Factory Settings opens a window with a tick per
part of this PC's set-up, all ticked, Keep All of These and Reset Everything, and an amber line naming the profile
saved first; Reset and Restart queues the reset and restarts. Restore From a Reset is greyed until there's been a
reset, then lists the resets and every part. Opens real windows.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import page_named


def test_reset_window_ticks_and_queues_the_reset(app, ui):
    import json
    import reset
    s = ui.settings
    page_named(ui, "Other")
    assert str(s.restore_button.cget("state")) == "disabled", "nothing to restore yet"
    restarts = []
    s.winfo_toplevel().bind("<<Restart24bit7>>", lambda e: restarts.append(1))
    win = s._open_reset()
    ui.pump(0.2)
    assert list(win.ticks) == reset.PC_PARTS and all(v.get() for v in win.ticks.values())
    assert "-backup" in win.warn.cget("text") and win.go.cget("text") == "Reset and Restart"
    for v in win.ticks.values():
        v.set(False)
    ui.pump(0.1)
    assert win.go.cget("text") == "Reset Everything and Restart"
    assert win.warn.cget("text").startswith("Everything goes.")
    win.ticks["keys"].set(True)
    win.ticks["cache"].set(True)
    win.go_ahead()
    ui.pump(0.2)
    with open(reset.PENDING, encoding="utf-8") as fh:
        pending = json.load(fh)
    assert pending["action"] == "reset" and sorted(pending["parts"]) == ["cache", "keys"]
    assert restarts, "24bit7 restarts to do it"
    assert not ui.errors, ui.errors[0]


def test_restore_window_lists_the_resets_and_every_part(app, ui):
    import json
    import reset
    reset.queue_reset([])
    reset.apply_pending()
    s = ui.settings
    s.winfo_toplevel().bind("<<Restart24bit7>>", lambda e: None)
    win = s._open_restore()
    ui.pump(0.2)
    assert list(win.ticks) == reset.PARTS and all(v.get() for v in win.ticks.values())
    assert "10 of 10 parts come back" in win.warn.cget("text")
    for v in win.ticks.values():
        v.set(False)
    ui.pump(0.1)
    assert win.go.instate(["disabled"]) and "Tick at least one" in win.warn.cget("text")
    win.ticks["playlists"].set(True)
    win.go_ahead()
    with open(reset.PENDING, encoding="utf-8") as fh:
        pending = json.load(fh)
    assert pending == {"action": "restore", "parts": ["playlists"], "from": reset.resets()[0][0]}
    assert not ui.errors, ui.errors[0]
