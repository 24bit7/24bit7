"""
The Playlist Settings tab after Ben saw 1.30.0 on his own set-up (3 Nov 2026): the left column and the
page each scroll as one piece, header included; Take a Tour, A- A+ and the Simple / Advanced pill share
one row; the Preview is half its first size, "Preview:" to its left, its text two points under the page's; the corners are square again; the text is the
note's size, with A- and A+ moving every Settings screen; Consensus and Moderator sit under the configs.
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button, walk

import tabs


def ancestors(w):
    while w is not None:
        yield w
        w = w.master


def heads(page):
    """The section titles down the page, in order."""
    return [w.cget("text") for w in walk(page) if isinstance(w, tk.Label) and str(w.cget("font")) == "S24.heading"]


def test_the_column_and_the_page_scroll_as_one_with_square_corners(app, ui):
    pick_button(ui, "Similar Artists")
    s = ui.settings
    ui.pump(0.3)
    page = s._button_inner
    assert isinstance(page.master, tk.Canvas), "the page is in a scrolling canvas"
    for w in (s._name_box, s._preview, s._size_labels["smaller"]):
        assert page in ancestors(w), "the header scrolls with the page"
    column = next(w for w in ancestors(s._button_list) if isinstance(w, tk.Canvas))
    devices = next(w for w in ancestors(s._device_rows_box) if isinstance(w, tk.Canvas))
    assert column is not page.master and devices is not column, \
        "Your Playlist Buttons scrolls apart from the page; the Devices box has its own column on Devices (5 Nov 2026)"
    assert column.winfo_width() >= s._button_list.master.winfo_reqwidth(), "the column asks for the width its content needs"
    assert not [w for w in walk(s) if getattr(w, "corner_tile", False)] and not hasattr(tabs, "corner_tiles")
    assert not ui.errors, ui.errors[0]


def test_the_size_buttons_sit_top_right_beside_a_small_preview(app, ui):
    """Ben, 3 Nov 2026: A- A+ on one row at the top right, the Preview small beside them. The Simple | Advanced pill
    and Take a Tour sat with them until 1 Dec 2026."""
    import settings_gui
    pick_button(ui, "Similar Artists")
    s = ui.settings
    ui.pump(0.3)
    row = [s._size_labels["smaller"], s._size_labels["larger"]]
    ys = [w.winfo_rooty() for w in row]
    assert max(ys) - min(ys) <= settings_gui.scaled(s, 8), ys
    xs = [w.winfo_rootx() for w in row]
    assert xs == sorted(xs), "A-, then A+"
    preview = s._preview
    assert row[0].winfo_rootx() > preview.winfo_rootx() + preview.winfo_width(), "to the right of the Preview"
    assert not hasattr(s, "_mode_labels") and not hasattr(s, "_tour_button"), "no pill and no tour box"
    frame = s._preview_frame
    import tkinter as tk
    import tkinter.font as tkfont
    say = next(w for w in frame.winfo_children() if isinstance(w, tk.Label))
    assert say.cget("text") == "Preview:" and say.winfo_rootx() < preview.winfo_rootx(), "Preview: then the picture"
    assert abs(say.winfo_rooty() - preview.winfo_rooty()) <= settings_gui.scaled(s, 8), "on the same row"
    half = settings_gui.scaled(frame, 190 * 0.5)
    assert half <= int(preview.cget("width")) <= half + settings_gui.scaled(frame, 40), "half the first draft's width"
    fonts = {preview.itemcget(i, "font") for i in preview.find_all() if preview.type(i) == "text"}
    assert fonts <= {"S24.tiny", "S24.tinybold"}, fonts
    body = tkfont.nametofont("S24.body", root=s).cget("size")
    assert tkfont.nametofont("S24.tiny", root=s).cget("size") == body - 2, "two points under the page, so A- A+ moves it"
    assert not ui.errors, ui.errors[0]


def test_the_sources_ticks_are_the_settings_size(app, ui):
    import tkinter.font as tkfont
    pick_button(ui, "Similar Artists")
    s = ui.settings
    ui.pump(0.3)
    style = ttk.Style(s)
    for name in ("Big.TCheckbutton", "AI.Big.TCheckbutton"):
        assert str(style.lookup(name, "font")) == "S24.body", name
    lastfm = next(w for w in walk(s._button_inner) if isinstance(w, ttk.Checkbutton) and w.cget("text") == "Last.fm")
    assert str(style.lookup(str(lastfm.cget("style")), "font")) == "S24.body"
    assert tkfont.nametofont("S24.body", root=s).cget("size") == 8
    assert not ui.errors, ui.errors[0]


def test_a_minus_and_a_plus_set_the_text_size_of_every_settings_screen(app, ui):
    import settings_gui
    pick_button(ui, "Similar Artists")
    s = ui.settings
    ui.pump(0.3)
    body = tkfont.nametofont("S24.body", root=s)
    assert body.cget("size") == 8 and s._text_size == 8 and "SETTINGS_FONT_SIZE" not in settings_gui.read_env()
    assert str(s._button_rows[0][1]._font) == "S24.body", "the list rows"
    assert str(s._name_box.cget("font")) == "S24.body", "the Name box"
    tick = next(w for w in walk(s._button_inner) if isinstance(w, ttk.Checkbutton) and "Big" not in str(w.cget("style")))
    assert str(tick.cget("style")) == "S24.TCheckbutton"
    assert "Playlist Selection" in heads(s._button_inner), "section titles in the heading font"
    s._size_labels["larger"].event_generate("<Button-1>")
    ui.pump(0.6)
    assert body.cget("size") == 9 and settings_gui.read_env()["SETTINGS_FONT_SIZE"] == "9"
    assert tkfont.nametofont("S24.heading", root=s).cget("size") == 10
    assert s._text_size == 9 and str(s._button_rows[0][1]._font) == "S24.body", "the rows are rebuilt in the named font"
    s._text_size_step(-1)
    ui.pump(0.4)
    assert body.cget("size") == 8 and settings_gui.read_env()["SETTINGS_FONT_SIZE"] == "8"
    for _ in range(4):
        s._text_size_step(-1)
        ui.pump(0.3)
    assert body.cget("size") == tabs.SETTINGS_FONT_MIN == 6, "the floor"
    s._text_size_step(2)
    ui.pump(0.4)
    assert settings_gui.read_env()["SETTINGS_FONT_SIZE"] == "8"
    assert not ui.errors, ui.errors[0]


def test_the_page_reads_source_selection_filters_finished_then_more_options(app, ui):
    """1 Dec 2026: Consensus and the Moderator were sections under the configs; they're rows of Filters now."""
    import buttons
    import settings_gui
    pick_button(ui, "Similar Artists")
    s = ui.settings
    ui.pump(0.3)
    on_show = lambda: [w.cget("text") for w in sorted(   # the section titles on show, top to bottom
        (w for w in walk(s._button_inner) if isinstance(w, tk.Label) and str(w.cget("font")) == "S24.heading"
         and w.winfo_ismapped()), key=lambda w: w.winfo_rooty())]
    assert on_show() == ["Source", "Playlist Selection", "Filters", "The Finished Playlist", "More Options"], on_show()
    s._more_show(True)
    ui.pump(0.2)
    assert on_show() == ["Source", "Playlist Selection", "Filters", "The Finished Playlist", "More Options"], \
        "More Options holds plain rows, no sections of its own (Ben, 2 Dec 2026)"
    rows = [w.section_title for w in sorted(
        (w for w in walk(s._button_inner) if getattr(w, "section_title", None) in settings_gui.MORE_SECTIONS
         and w.winfo_ismapped()), key=lambda w: w.winfo_rooty())]
    assert rows == ["Shortcut", "Hidden Tracks", "If All Else Fails", "Run After Building"], rows
    assert "Review Mode uses the same settings" in [w.cget("text") for w in walk(s._button_inner)
                                                     if isinstance(w, ttk.Checkbutton) and w.winfo_ismapped()]
    s._more_show(False)
    # two matching sources: still one Consensus and one Moderator, the playlist's, as rows of Filters
    p = pick_button(ui, "Similar Tracks")
    s._config_add(p.button, "artists")
    ui.pump(0.5)
    titles = on_show()
    assert not [t_ for t_ in titles if t_.startswith(("Consensus", "Moderator"))], titles
    assert list(s._filter_host["rows"]).count("consensus") == 1 and "moderator" in s._filter_host["rows"]
    s._filter_add("consensus")
    ui.pump(0.3)
    b = buttons.get(p.button["id"])
    assert b["settings"]["INNER_CIRCLE_TRACKS"] == "1" and b["configs"][0]["settings"]["INNER_CIRCLE_ARTISTS"] == "1", \
        "set on the playlist, it reaches both sources"
    assert not ui.errors, ui.errors[0]
