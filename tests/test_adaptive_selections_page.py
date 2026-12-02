"""
Select From Hits on the playlist page (Ben, 25 Nov 2026, as drawn; a tick called Most Played until then, Use
Adaptive Selections until 23 Nov, Ben, 12 Nov 2026). A click-through, Off, ↓ and ↕, at the end of Radio's
first Playlist Selection sentence; on a playlist's page a drop-down in its Filters row since 2 Dec 2026, ↓ by default; the sentence says what it does ("pick [5] of each
artist's hits, fewer if they have fewer, up to 8 if they have plenty"), the pool's box going while it's on. Saved
into the config like its other settings. Not on Similar Tracks, which picks no artist's top tracks; on Artist's
Top Tracks on a row of its own, off by default.
"""

import pytest

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button

pytestmark = pytest.mark.windows


def setting(name, key):
    import buttons
    b = next(x for x in buttons.load() if x["name"] == name)
    return (b.get("settings") or {}).get(key)


def test_down_by_default_as_a_row_of_filters_the_sentence_unchanged(app, ui):
    """
    Since 2 Dec 2026 (Ben: the rewording made the box jump) it's a drop-down in its Filters row: the sentence keeps
    its words and its boxes, and the numbers it runs are drawn in the Seed colour while it's on.
    """
    import tabs
    s = ui.settings
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    p = s._button_page
    line = p.hit_lines[0]
    assert p.adaptive_tick.get().startswith("↓"), "down by default, as Most Played was on"
    assert line["top"].cget("text") == "of each artist's top" and line["pool"].winfo_manager(), "the sentence as it is"
    teal = tabs.seed_colour("dark" if app.engine.THEME == "dark" else "light")
    assert str(line["pool"].cget("fg")) == teal and str(line["pick_box"].cget("fg")) == teal
    pick_button(ui, "Similar Tracks")
    ui.pump(0.4)
    assert getattr(s._button_page, "adaptive_tick", None) is None, "Similar Tracks picks no artist's top tracks"
    assert not ui.errors, ui.errors[0]


def test_the_drop_down_fits_its_longest_choice(app, ui):
    """Guard (2 Dec 2026, the German shots): the box was thirty characters, and both German choices and the English ↕ are longer."""
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    box = ui.settings._button_page.adaptive_tick
    assert int(str(box.cget("width"))) >= max(len(v) for v in box.cget("values")), box.cget("values")
    assert not ui.errors, ui.errors[0]


def test_radio_has_it_too(app, ui):
    import buttons
    s = ui.settings
    radio, _page = buttons.add_from_choice(("template", "radio"))
    pick_button(ui, radio["name"])
    ui.pump(0.4)
    assert s._button_page.adaptive_tick.cget("text") == "Select From Hits ↓"
    assert not ui.errors, ui.errors[0]


def test_greyed_without_the_listenbrainz_token_saying_why(app, ui):
    """
    Guard (sprint item 6, Ben, 1 Dec 2026: "Grey Select From Hits without a token, yes"): the hits are counted on
    ListenBrainz, so with no token the row's drop-down is greyed and says what it needs in amber, + Add Filter
    offers it greyed, and Radio's click-through is greyed with the same note. A token typed in brings it back.
    """
    import buttons
    import tabs
    from i18n import t
    s = ui.settings
    s.vars["LISTENBRAINZ_TOKEN"].set("")
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    s._refresh_key_marks()   # as a change on the Keys tab does
    ui.pump(0.2)
    p = s._button_page
    assert str(p.adaptive_tick.cget("state")) == "disabled"
    note = [w for w in p.adaptive_tick.master.winfo_children() if isinstance(w, __import__("tkinter").Label)][-1]
    assert note.cget("text") == t(tabs.HITS_NEEDS)
    s.vars["LISTENBRAINZ_TOKEN"].set("a-token")
    s._refresh_key_marks()
    ui.pump(0.2)
    assert str(p.adaptive_tick.cget("state")) == "readonly" and note.cget("text") != t(tabs.HITS_NEEDS)
    s.vars["LISTENBRAINZ_TOKEN"].set("")
    pick_button(ui, "Artist's Top Tracks")
    ui.pump(0.4)
    item = next(i for i in s._filter_items() if i[0] == "hits")
    assert item[3] == "off" and item[2] == t(tabs.HITS_NEEDS), item
    radio, _page = buttons.add_from_choice(("template", "radio"))
    pick_button(ui, radio["name"])
    ui.pump(0.4)
    tick = s._button_page.adaptive_tick
    assert str(tick.cget("state")) == "disabled" and tick._tooltip.text == t(tabs.HITS_NEEDS)
    assert not ui.errors, ui.errors[0]


def test_artists_top_tracks_has_it_off(app, ui):
    """On Artist's Top Tracks (Ben, 23 Nov 2026): off by default, so Top 15 still means fifteen; saved."""
    import tabs
    s = ui.settings
    pick_button(ui, "Artist's Top Tracks")
    ui.pump(0.4)
    assert setting("Artist's Top Tracks", "ADAPTIVE_TOP") in (None, "off")
    assert "hits" not in [c for c, row in s._filter_host["rows"].items() if row["outer"].winfo_manager()]
    s._filter_add("hits")
    ui.pump(0.3)
    assert setting("Artist's Top Tracks", "ADAPTIVE_TOP") == "down"
    teal = tabs.seed_colour("dark" if app.engine.THEME == "dark" else "light")
    assert str(s._button_page.top_count_sb.cget("fg")) == teal, "Limit To is the number it runs"
    assert not ui.errors, ui.errors[0]
