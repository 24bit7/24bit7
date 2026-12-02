"""
The page's sections used to open when their thing was on and close when it was off (Ben, 2 Nov 2026; revised
6 Nov). Since 2 Dec 2026 a playlist's page has none of that: "More options has collapsible rows, we don't want
that anymore". More Options is one fold of plain rows, and If It Comes Up Short and When This Playlist Ends show
their own rows only while they're on, so nothing has to be opened to be switched on.
"""

import tkinter as tk

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button, walk


def section_boxes(page):
    """{title: the section's box} for every section on the page that folds."""
    out = {}
    for w in walk(page):
        if isinstance(w, tk.Frame) and hasattr(w, "is_open") and w.master.winfo_children():
            head = w.master.winfo_children()[0]
            titles = [c.cget("text") for c in head.winfo_children() if isinstance(c, tk.Label) and c.cget("text") not in ("▾", "▸")]
            if titles:
                out[titles[0]] = w
    return out


def test_a_playlists_page_has_no_folding_sections_and_more_options_is_plain_rows(app, ui):
    import buttons
    artists = buttons.standard("artists")
    buttons.set_settings(artists["id"], dict(artists["settings"], DRIFT_ARTISTS="0", SKIP_LONG_CLOSERS_ARTISTS="1",
                                             IF_ALL_ELSE_FAILS_ARTISTS="0", RUN_AFTER_ARTISTS="0"))
    pick_button(ui, "Similar Artists")
    s = ui.settings
    s._button_fill_page()
    s._more_show(True)
    ui.pump(0.4)
    assert section_boxes(s._button_inner) == {}, "no section of a playlist's page folds"
    rows = {w.section_title for w in walk(s._button_inner) if getattr(w, "section_title", None) in
            ("Shortcut", "Hidden Tracks", "If All Else Fails", "Run After Building") and w.winfo_ismapped()}
    assert rows == {"Shortcut", "Hidden Tracks", "If All Else Fails", "Run After Building"}, rows
    s._more_show(False)
    ui.pump(0.2)
    assert not [w for w in walk(s._button_inner) if getattr(w, "section_title", None) == "Hidden Tracks" and w.winfo_ismapped()]
    assert s._more_open is False
    assert not ui.errors, ui.errors[0]


def test_drift_and_non_stop_show_their_rows_only_while_on(app, ui):
    """Drift is If It Comes Up Short in The Finished Playlist (Ben, 2 Dec 2026), Leave It Short when off."""
    import buttons
    artists = buttons.standard("artists")
    buttons.set_settings(artists["id"], dict(artists["settings"], DRIFT_ARTISTS="0", NONSTOP_ARTISTS="0"))
    pick_button(ui, "Similar Artists")
    s = ui.settings
    s._button_fill_page()
    ui.pump(0.4)
    p = s._button_page
    labels = [w.cget("text") for w in walk(s._finished["drift"]) if isinstance(w, tk.Label) and w.winfo_ismapped()]
    assert "If It Comes Up Short" in labels and "Drift using" not in labels, labels
    mode = p.drift_modes["artists"]
    assert mode.get() == "Leave It Short"
    cb = next(w for w in walk(s._finished["drift"]) if hasattr(w, "current") and w.get() == "Leave It Short")
    cb.set("Drift: Spread")
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    labels = [w.cget("text") for w in walk(s._finished["drift"]) if isinstance(w, tk.Label) and w.winfo_ismapped()]
    assert "Drift using" in labels, labels
    assert buttons.get(artists["id"])["settings"]["DRIFT_ARTISTS"] == "1"
    assert buttons.get(artists["id"])["settings"]["DRIFT_ARTISTS_FROM"] == "spread"
    shown = lambda: [w.cget("text") for w in walk(s._finished["ends"]) if isinstance(w, tk.Label) and w.winfo_ismapped()]
    assert "Play using" not in shown(), "Stop: nothing under When This Playlist Ends"
    p.ends_choice.set("Non-stop: Wander")
    p.ends_choice.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert "Play using" in shown(), shown()
    assert not ui.errors, ui.errors[0]
