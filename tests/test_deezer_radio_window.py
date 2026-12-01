"""
Deezer Radio's tick on an Artist Matching config's Sources row (Ben, 1 Dec 2026). It gives songs, not artists, so it
stands alone: ticking it unticks the others, and ticking another source unticks it. Opens the Settings window.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button


def tick_of(ui, p, code):
    """The Sources row's own tick for a source on this page (Drift's Custom Sources repeat the names lower down)."""
    var = str(p.vars["SIMILAR_SOURCES"][code])
    return next(box for box, c, _label, _purpose in ui.settings._source_boxes
                if c == code and box.winfo_exists() and str(box.cget("variable")) == var)


def ticked(p):
    return sorted(code for code, v in p.vars["SIMILAR_SOURCES"].items() if v.get())


def saved(name="Similar Artists"):
    import buttons
    b = next(b for b in buttons.load() if b["name"] == name)
    return sorted(x for x in buttons.configs(b)[0]["settings"].get("SIMILAR_SOURCES", "").split(",") if x)


def test_deezer_radio_is_ticked_alone(app, ui):
    p = pick_button(ui, "Similar Artists")
    assert "deezer_radio" in p.vars["SIMILAR_SOURCES"], "offered on an Artist Matching config"
    assert tick_of(ui, p, "deezer_radio").cget("text") == "Deezer Radio"
    assert len(ticked(p)) > 1 and "deezer_radio" not in ticked(p), "the fake world starts on three sources"
    tick_of(ui, p, "deezer_radio").invoke()
    ui.pump(0.3)
    assert ticked(p) == ["deezer_radio"], "ticking it unticks the others"
    assert saved() == ["deezer_radio"], "and that is what's kept"
    assert str(p.agree_cb.cget("state")) == "disabled", "one source: nothing to agree"
    tick_of(ui, p, "deezer").invoke()
    ui.pump(0.3)
    assert ticked(p) == ["deezer"], "ticking another source unticks Deezer Radio"
    assert saved() == ["deezer"]
    tick_of(ui, p, "listenbrainz").invoke()
    ui.pump(0.3)
    assert ticked(p) == ["deezer", "listenbrainz"], "the others still tick together as before"
    tick_of(ui, p, "deezer_radio").invoke()
    ui.pump(0.3)
    assert ticked(p) == ["deezer_radio"] and saved() == ["deezer_radio"]
    assert not ui.errors, ui.errors[0]


def test_top_tracks_and_track_matching_do_not_offer_it(app, ui):
    import settings_gui
    assert ("deezer_radio", "Deezer Radio") in settings_gui.SIMILAR_SOURCE_NAMES
    for names in (settings_gui.SOURCE_NAMES, settings_gui.TOP_SOURCE_NAMES, settings_gui.TRACK_SOURCE_NAMES,
                  settings_gui.DRIFT_ARTIST_SOURCE_NAMES):
        assert "deezer_radio" not in [code for code, _ in names], "Artist Matching's Sources row only"
    p = pick_button(ui, "Similar Tracks")
    assert "deezer_radio" not in p.vars.get("SIMILAR_TRACK_SOURCES", {}), "Deezer has no radio for a track"
    assert not ui.errors, ui.errors[0]
