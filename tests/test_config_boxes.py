"""
Each config is a box (Ben, 2 Nov 2026): a bordered frame with its header, Sources across in one row,
Must agree on its own row and Playlist Selection. Filters were at the end of each box, each config's own,
until 1 Dec 2026: a playlist's library filters are one list for all its sources, in one strip under the boxes.
"""

import tkinter as tk
from tkinter import ttk

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button, walk, labels


def test_each_config_is_a_bordered_box_with_sources_across_and_the_playlist_has_one_filters_strip(app, ui):
    import buttons
    import filters
    from tabs import PALETTE
    f = filters.blank("Stereo")
    filters.save(filters.load() + [f])
    pick_button(ui, "Artist + Guests")
    s = ui.settings
    ui.pump(0.3)
    assert sorted(s._button_filter_rows) == [0], "one Filters strip for the playlist, whatever its configs"
    strip = s._button_filter_rows[0]
    boxes = [w for w in walk(s._button_inner) if isinstance(w, tk.Frame) and int(w.cget("highlightthickness")) >= 1
             and str(w.cget("highlightbackground")) == PALETTE["button_fg"] and w.winfo_manager() == "grid"
             and w.master is s._button_inner]
    assert len(boxes) == 2, "a bordered box per config"
    assert strip.winfo_rooty() > max(b.winfo_rooty() + b.winfo_height() for b in boxes) - 2, "under the configs' boxes"
    assert not [w for w in walk(strip) if isinstance(w, ttk.Checkbutton)], "on the Main Filter: no ticks"
    strip.use_main.set("No")   # filters of its own, which start as the Main Filter's
    strip.choice.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    ticks = {w.cget("text"): w for w in walk(s._button_filter_rows[0]) if isinstance(w, ttk.Checkbutton)}
    assert sorted(ticks) == sorted(["Stereo", "Skipped Tracks   (off)", "Long Tracks   (off)"]), list(ticks)
    assert ticks["Skipped Tracks   (off)"].instate(["selected"]) and not ticks["Stereo"].instate(["selected"])
    ticks["Stereo"].invoke()
    ui.pump(0.3)
    guests = next(b for b in buttons.load() if b["name"] == "Artist + Guests")
    hosts, their_guests = buttons.configs(guests)
    assert not buttons.uses_main(hosts) and not buttons.uses_main(their_guests), "the playlist's own ticks, for both sources"
    assert set(hosts["filters"]) == set(their_guests["filters"]) == {f["id"], *filters.main_ids()}, \
        "its own ticks, the Main Filter's among them"
    assert filters.used_by(f["id"]) == ["Artist + Guests"]
    # the sources read across: every tick of the first config's Sources on one line
    pick_button(ui, "Similar Artists")
    page = ui.settings._button_inner
    NAMES = ("Last.fm", "Deezer", "YouTube", "Tidal")
    def name(w):   # "Tidal  (no key yet)" in the fake world, which has no Tidal key
        return str(w.cget("text")).split("  ")[0]
    ticks = [w for w in walk(page) if isinstance(w, ttk.Checkbutton) and name(w) in NAMES]
    strips = {}   # each tick sits in its own line frame, and the lines of one strip are packed side by side in one frame
    for t_ in ticks:
        strips.setdefault(t_.master.master, set()).add(name(t_))
    top = min(strips, key=lambda f: f.winfo_rooty())   # the Sources strip; Drift's Custom Sources repeat the names lower down
    assert strips[top] == {"Last.fm", "Deezer", "YouTube", "Tidal"}, "one row"
    ys = {int(line.place_info()["y"]) for line in top.winfo_children() if line.winfo_manager() == "place"}
    assert 1 <= len(ys) < len(top.winfo_children()), "the lines read across, wrapping only when the room runs out"
    texts = labels(page)
    assert "Must agree" in texts and "Playlist Selection" in texts
    assert not ui.errors, ui.errors[0]
