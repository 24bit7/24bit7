"""
A playlist's Filters section (Ben, 1 Dec 2026: "+ Add Filter", then "Yes, whole stack"). One set of filters for all
its sources: Adaptive Selections (Select From Hits), Match Tempo, Deep Cuts, Skip Tracks Played, Consensus and the
Moderator. Each is a row while it's on, with Remove at its right; + Add Filter lists the rest, each with a line
saying what it does, and switches one on with its usual setting. Opens the Settings window.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button


def shown(s):
    """The filters whose rows show, in the order they read."""
    rows = s._filter_host["rows"]
    on = [code for code in rows if rows[code]["outer"].winfo_manager()]
    return sorted(on, key=lambda code: int(rows[code]["outer"].grid_info()["row"]))


def offered(s):
    return {code: (name, line, how) for code, name, line, how in s._filter_items()}


def settings_of(name):
    import buttons
    b = next(x for x in buttons.load() if x["name"] == name)
    return [c["settings"] for c in buttons.configs(b)]


def test_a_filter_is_a_row_while_it_is_on_and_add_filter_lists_the_rest(app, ui):
    import buttons
    b = buttons.add("Plain", "artists")
    buttons.set_settings(b["id"], dict(b["settings"], ADAPTIVE_ARTISTS="off", MATCH_TEMPO_ARTISTS="off", DEEP_CUTS_ARTISTS="off",
                                      SKIP_PLAYED_ARTISTS="0", INNER_CIRCLE_ARTISTS="0", AI_MODERATOR_ARTISTS="off",
                                      SAME_GENRE_ARTISTS="off", SIMILAR_SOURCES="deezer"))
    pick_button(ui, "Plain")
    s = ui.settings
    ui.pump(0.3)
    assert shown(s) == [], "nothing on: no rows, just the Use Global Filters line and + Add Filter"
    assert s._filter_host["add"].cget("text") == "+ Add Filter"
    items = offered(s)
    assert list(items) == ["hits", "tempo", "genre", "deep", "skip", "consensus", "moderator"],         "Variety is Track Matching's: not offered at all where Artist Matching already varies (2 Dec 2026)"
    assert items["tempo"] == ("Match Tempo", "Keep near the tempo of the seed.", "")
    assert items["hits"][0] == "Adaptive Selections" and items["moderator"][2] == "ai"
    s._filter_add("tempo")
    ui.pump(0.3)
    assert shown(s) == ["tempo"] and settings_of("Plain")[0]["MATCH_TEMPO_ARTISTS"] == "prefer", "on, with its usual setting"
    assert "tempo" not in offered(s), "what's on isn't offered"
    row = s._filter_host["rows"]["tempo"]
    assert row["name"].cget("text") == "Match Tempo" and row["remove"].cget("text") == "Remove"
    cb = s._button_page.tempo_choice
    assert list(cb.cget("values")) == ["Prefer", "Strict"] and cb.get() == "Prefer", "being there is being on: no Off"
    cb.set("Strict")
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert settings_of("Plain")[0]["MATCH_TEMPO_ARTISTS"] == "strict"
    for code, key, value in (("hits", "ADAPTIVE_ARTISTS", "down"), ("deep", "DEEP_CUTS_ARTISTS", "spaced"),
                             ("skip", "SKIP_PLAYED_ARTISTS", "1"), ("consensus", "INNER_CIRCLE_ARTISTS", "1"),
                             ("moderator", "AI_MODERATOR_ARTISTS", "balanced"), ("genre", "SAME_GENRE_ARTISTS", "family")):
        s._filter_add(code)
        ui.pump(0.3)
        assert settings_of("Plain")[0][key] == value, code
    assert shown(s) == ["hits", "tempo", "genre", "deep", "skip", "consensus", "moderator"], "in one fixed order"
    assert offered(s) == {} or not [c for c, (_n, _l, how) in offered(s).items() if how != "off"]
    s._filter_remove("tempo")
    s._filter_remove("consensus")
    s._filter_remove("genre")
    ui.pump(0.3)
    assert shown(s) == ["hits", "deep", "skip", "moderator"]
    assert settings_of("Plain")[0]["MATCH_TEMPO_ARTISTS"] == "off" and settings_of("Plain")[0]["INNER_CIRCLE_ARTISTS"] == "0"
    pick_button(ui, "Plain")   # the page built again reads what's saved
    ui.pump(0.3)
    assert shown(ui.settings) == ["hits", "deep", "skip", "moderator"]
    assert not ui.errors, ui.errors[0]


def test_a_stacks_filter_reaches_every_source_and_says_which_it_passes_by(app, ui):
    import buttons
    b = buttons.add("Stack", "artists")
    buttons.set_settings(b["id"], dict(b["settings"], SIMILAR_SOURCES="deezer", MATCH_TEMPO_ARTISTS="off", ADAPTIVE_ARTISTS="off",
                                      INNER_CIRCLE_ARTISTS="0", SKIP_PLAYED_ARTISTS="0"))
    made = buttons.add_config(b["id"], "artists")
    buttons.set_config_settings(b["id"], 1, dict(made["configs"][0]["settings"], SIMILAR_SOURCES="deezer_radio"))
    made = buttons.add_config(b["id"], "tracks")
    pick_button(ui, "Stack")
    s = ui.settings
    ui.pump(0.3)
    for code in ("tempo", "hits", "skip"):
        s._filter_add(code)
        ui.pump(0.3)
    first, radio, tracks = settings_of("Stack")
    assert first["MATCH_TEMPO_ARTISTS"] == radio["MATCH_TEMPO_ARTISTS"] == tracks["MATCH_TEMPO_TRACKS"] == "prefer"
    assert first["SKIP_PLAYED_ARTISTS"] == radio["SKIP_PLAYED_ARTISTS"] == tracks["SKIP_PLAYED_TRACKS"] == "1"
    assert first["ADAPTIVE_ARTISTS"] == radio["ADAPTIVE_ARTISTS"] == "down" and "ADAPTIVE_TRACKS" not in tracks
    rows = s._filter_host["rows"]
    assert rows["tempo"]["note"].cget("text") == "", "Match Tempo suits all three"
    assert "variety" in offered(s), "a Track Matching source is in the stack"
    s._filter_add("variety")
    ui.pump(0.3)
    assert rows["variety"]["note"].cget("text") == "", "never Not applied: the other sources vary already"
    note = rows["hits"]["note"].cget("text")
    assert note.startswith("Not applied to ") and "Deezer Radio" in note and "Track Matching" in note, note
    assert len([code for code in rows]) == len(set(rows)), "one row a filter, whatever the number of sources"
    s._filter_remove("tempo")
    ui.pump(0.3)
    first, radio, tracks = settings_of("Stack")
    assert first["MATCH_TEMPO_ARTISTS"] == radio["MATCH_TEMPO_ARTISTS"] == tracks["MATCH_TEMPO_TRACKS"] == "off"
    assert not ui.errors, ui.errors[0]


def test_a_filter_no_source_can_use_is_not_there(app, ui):
    """
    Guard (Ben, 2 Dec 2026, 23:26: "Hide Adaptive Selections when the only source is Deezer Radio"). A filter none
    of the playlist's sources can use is neither a row (even while its setting is on) nor in + Add Filter's list;
    its setting is kept, so a source that can use it brings the row back.
    """
    import buttons
    b = buttons.add("Tops", "top")
    pick_button(ui, "Tops")
    s = ui.settings
    ui.pump(0.3)
    items = offered(s)
    for code in ("tempo", "deep", "consensus", "moderator"):
        assert code not in items, (code, items.get(code))
    assert items["skip"][2] == "" and items.get("hits", ("", "", ""))[2] in ("", ), "Top Tracks has Skip Tracks Played and Select From Hits"
    b = buttons.add("Radio Alone", "artists")
    buttons.set_settings(b["id"], dict(b["settings"], SIMILAR_SOURCES="deezer_radio", ADAPTIVE_ARTISTS="down",
                                      INNER_CIRCLE_ARTISTS="0"))
    pick_button(ui, "Radio Alone")
    s = ui.settings
    ui.pump(0.3)
    assert "hits" not in shown(s), "on, but Deezer Radio alone can't use it: no row"
    items = offered(s)
    assert "hits" not in items and "consensus" not in items and items["tempo"][2] == "", "Deezer Radio keeps Match Tempo"
    assert settings_of("Radio Alone")[0]["ADAPTIVE_ARTISTS"] == "down", "kept"
    made = buttons.add_config(b["id"], "artists")
    buttons.set_config_settings(b["id"], 1, dict(made["configs"][0]["settings"], SIMILAR_SOURCES="deezer"))
    pick_button(ui, "Tops")   # the page built afresh, as adding or changing a source redraws it
    ui.pump(0.3)
    pick_button(ui, "Radio Alone")
    ui.pump(0.3)
    assert "hits" in shown(ui.settings), "a source that can use it brings the row back"
    assert not ui.errors, ui.errors[0]


def test_adaptive_selections_is_a_drop_down_that_colours_the_numbers_it_runs(app, ui):
    """
    Ben, 2 Dec 2026: the sentence never changes (rewording it made the box jump), so Adaptive Selections is a
    drop-down in its row and the numbers it runs turn the Seed colour while it's on. Remove sits right after it.
    """
    import buttons
    import tabs
    b = buttons.add("Hits", "artists")
    buttons.set_settings(b["id"], dict(b["settings"], ADAPTIVE_ARTISTS="off", SIMILAR_SOURCES="deezer"))
    pick_button(ui, "Hits")
    s = ui.settings
    ui.pump(0.3)
    p = s._button_page
    pick = p.seed_boxes["current"]["TRACKS_PER_ARTIST_PICK"]
    words = lambda: [w.cget("text") for w in pick.master.winfo_children() if w.winfo_class() == "Label"]
    before = words()
    assert str(pick.cget("fg")) != tabs.seed_colour("dark" if app.engine.THEME == "dark" else "light")
    s._filter_add("hits")
    ui.pump(0.3)
    teal = tabs.seed_colour("dark" if app.engine.THEME == "dark" else "light")
    assert str(pick.cget("fg")) == teal and str(p.seed_boxes["current"]["TRACKS_PER_ARTIST_POOL"].cget("fg")) == teal
    assert words() == before, "the sentence's words stay as they are"
    cb = p.adaptive_tick
    assert cb.winfo_class() == "TCombobox" and cb.get().startswith("↓")
    cb.set(list(cb.cget("values"))[1])
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert settings_of("Hits")[0]["ADAPTIVE_ARTISTS"] == "both"
    row = s._filter_host["rows"]["hits"]
    assert int(row["remove"].grid_info()["column"]) == 2, "Remove straight after the filter's controls"
    s._filter_remove("hits")
    ui.pump(0.3)
    assert str(pick.cget("fg")) != teal and settings_of("Hits")[0]["ADAPTIVE_ARTISTS"] == "off"
    assert not ui.errors, ui.errors[0]


def test_track_matching_has_variety_as_a_filter_and_order_in_the_finished_playlist(app, ui):
    import buttons
    b = buttons.add("Like This", "tracks")
    buttons.set_settings(b["id"], dict(b["settings"], SIMILAR_TRACK_VARIETY="no"))
    pick_button(ui, "Like This")
    s = ui.settings
    ui.pump(0.3)
    assert "variety" not in shown(s) and offered(s)["variety"][2] == ""
    s._filter_add("variety")
    ui.pump(0.3)
    assert "variety" in shown(s)
    assert settings_of("Like This")[0]["SIMILAR_TRACK_VARIETY"] == "yes"
    s._filter_remove("variety")
    ui.pump(0.3)
    assert settings_of("Like This")[0]["SIMILAR_TRACK_VARIETY"] == "no"
    order = s._finished["order"]
    labels = [w.cget("text") for w in order.winfo_children() if w.winfo_class() == "Label"]
    assert "Order" in labels, labels
    assert not ui.errors, ui.errors[0]
