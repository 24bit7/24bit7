"""
The page's sections are open when their thing is on and closed when it's off (Ben, 2 Nov 2026). Revised
6 Nov: the header opens and closes a section either way, and one opened while off closes by itself at the
next click outside it if nothing in it was switched on. Sources and Playlist Selection are always on, so
always open.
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


def test_sections_open_when_on_and_closed_when_off(app, ui):
    """Since 1 Dec 2026 the folding sections are the five in More Options; Consensus, the Moderator and Deep Cuts
    are rows of Filters, and Non-stop is The Finished Playlist's When This Playlist Ends."""
    import buttons
    artists = buttons.standard("artists")
    buttons.set_settings(artists["id"], dict(artists["settings"], DRIFT_ARTISTS="0", SKIP_LONG_CLOSERS_ARTISTS="1",
                                             IF_ALL_ELSE_FAILS_ARTISTS="0", RUN_AFTER_ARTISTS="0"))
    pick_button(ui, "Similar Artists")
    s = ui.settings
    s._button_fill_page()   # built afresh from the settings just saved (the page is kept when the pick doesn't change)
    s._more_show(True)
    ui.pump(0.4)
    boxes = section_boxes(s._button_inner)
    state = {title: box.is_open() for title, box in boxes.items()}
    assert sorted(state) == ["Drift", "Hidden Tracks", "If All Else Fails", "Run After Building", "Shortcut"], sorted(state)
    assert state["Drift"] is False and state["If All Else Fails"] is False
    assert state["Run After Building"] is False and state["Shortcut"] is False and state["Hidden Tracks"] is True
    assert not boxes["Drift"].winfo_manager(), "a closed section shows only its header"
    # click a closed header: it opens so the thing can be switched on
    head = boxes["Drift"].master.winfo_children()[0]
    head.event_generate("<Button-1>")
    ui.pump(0.2)
    assert boxes["Drift"].is_open() and boxes["Drift"].winfo_manager()
    # switched on, a section stays open after the save
    p = s._button_page
    p.vars["IF_ALL_ELSE_FAILS_ARTISTS"].set(True)
    p.save()
    ui.pump(0.3)
    assert boxes["If All Else Fails"].is_open() is True
    buttons.set_shortcut(artists["id"], "Ctrl+Alt+5")
    s._buttons_changed()
    ui.pump(0.2)
    assert boxes["Shortcut"].is_open() is True, "a shortcut set opens the section"
    assert not ui.errors, ui.errors[0]


def test_a_section_opened_while_off_closes_at_a_click_elsewhere_and_any_header_folds(app, ui):
    """Ben, 6 Nov 2026: opening a section with nothing switched on left it open with no way to close it."""
    import buttons
    artists = buttons.standard("artists")
    buttons.set_settings(artists["id"], dict(artists["settings"], DRIFT_ARTISTS="0", IF_ALL_ELSE_FAILS_ARTISTS="0",
                                             SKIP_LONG_CLOSERS_ARTISTS="1"))
    pick_button(ui, "Similar Artists")
    s = ui.settings
    s._button_fill_page()
    s._more_show(True)
    ui.pump(0.4)
    boxes = section_boxes(s._button_inner)
    drift, fallback, hidden = boxes["Drift"], boxes["If All Else Fails"], boxes["Hidden Tracks"]
    head = lambda box: box.master.winfo_children()[0]
    assert drift.is_open() is False
    head(drift).event_generate("<Button-1>")
    ui.pump(0.2)
    assert drift.is_open() is True, "opened to look"
    head(drift).event_generate("<Button-1>")
    ui.pump(0.2)
    assert drift.is_open() is False, "its header closes it again"
    head(drift).event_generate("<Button-1>")
    ui.pump(0.2)
    s._name_box.event_generate("<Button-1>")   # a click on another setting
    ui.pump(0.2)
    assert drift.is_open() is False, "nothing switched on: it closes by itself"
    head(drift).event_generate("<Button-1>")
    ui.pump(0.2)
    head(fallback).event_generate("<Button-1>")   # opening another section counts as a click elsewhere
    ui.pump(0.2)
    assert drift.is_open() is False and fallback.is_open() is True
    page = s._button_page
    page.vars["IF_ALL_ELSE_FAILS_ARTISTS"].set(True)   # switched on inside: it stays open after a click elsewhere
    s._name_box.event_generate("<Button-1>")
    ui.pump(0.2)
    assert fallback.is_open() is True
    assert hidden.is_open() is True
    head(hidden).event_generate("<Button-1>")
    ui.pump(0.2)
    assert hidden.is_open() is False, "a section that's on folds too"
    page.save()
    ui.pump(0.3)
    assert hidden.is_open() is False, "and stays folded after a save"
    head(hidden).event_generate("<Button-1>")
    ui.pump(0.2)
    assert hidden.is_open() is True
    assert s._more_open is True, "More Options itself stays as it was left"
    assert not ui.errors, ui.errors[0]
