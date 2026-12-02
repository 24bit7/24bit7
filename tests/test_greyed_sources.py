"""
Greyed until its key is right (Ben, 1 Dec 2026, sprint item 8). A source that can't be asked is greyed, with a
note that always shows saying what it needs and where: Tidal without its Client ID and Secret, the AI without a
key, Last.fm without one or once Last.fm has turned it away. It replaces the "(no key yet)" after the name. A
greyed source already ticked stays ticked (builds skip it and say so); a key typed in brings it back.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button


def ticks(s, code):
    return [box for box, c, _label, _purpose in s._source_boxes if c == code and box.winfo_exists()]


def test_a_source_without_its_key_is_greyed_with_a_note(app, ui):
    import settings_gui
    from i18n import t
    s = ui.settings
    s.vars["TIDAL_CLIENT_ID"].set("")
    s.vars["TIDAL_CLIENT_SECRET"].set("")
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    s._refresh_key_marks()
    tidal = ticks(s, "tidal")
    assert tidal
    for box in tidal:
        assert box.instate(["disabled"]) and box.cget("text") == "Tidal", "greyed, its name alone"
        assert box._tooltip.text == t(settings_gui.SOURCE_NEEDS["tidal"]) and box._tooltip.when()
    s.vars["TIDAL_CLIENT_ID"].set("an-id")
    s.vars["TIDAL_CLIENT_SECRET"].set("a-secret")
    s._refresh_key_marks()
    assert all(not box.instate(["disabled"]) and not box._tooltip.when() for box in tidal), "back once it has both"
    assert not ui.errors, ui.errors[0]


def test_a_ticked_source_stays_ticked_while_greyed(app, ui):
    s = ui.settings
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    p = s._button_page
    p.vars["SIMILAR_SOURCES"]["lastfm"].set(True)
    s.vars["LASTFM_API_KEY"].set("")
    s._refresh_key_marks()
    box = next(b for b in ticks(s, "lastfm") if b.cget("variable") == str(p.vars["SIMILAR_SOURCES"]["lastfm"]))
    assert box.instate(["disabled"]) and p.vars["SIMILAR_SOURCES"]["lastfm"].get()
    assert not ui.errors, ui.errors[0]


def test_last_fm_turned_away_is_greyed_until_a_new_key(app, ui):
    import settings_gui
    from i18n import t
    e = app.engine
    e._keep_refusal("pro")
    s = ui.settings
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    s._refresh_key_marks()
    lastfm = ticks(s, "lastfm")
    assert lastfm and all(b.instate(["disabled"]) for b in lastfm)
    assert lastfm[0]._tooltip.text == t(settings_gui.LASTFM_TURNED_AWAY["pro"])
    item = next(i for i in s._source_items("artists", settings_gui.SOURCE_NAMES, "similar") if i[0] == "lastfm")
    assert item[3] == "off" and item[2] == t(settings_gui.LASTFM_TURNED_AWAY["pro"]), "the Source list says so too"
    s.vars["LASTFM_API_KEY"].set("a-new-key")
    s._refresh_key_marks()
    assert not any(b.instate(["disabled"]) for b in lastfm), "a new key gets its chance"
    assert not ui.errors, ui.errors[0]
