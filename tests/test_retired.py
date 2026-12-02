"""
Simple and Advanced, and Artist + Guests as a shipped playlist, retired on 1 Dec 2026. A playlist's page shows just
what it uses, so there's no mode. A listener who was on Simple had the advanced sections off in every build: at
the upgrade they're written into each playlist as off, so it builds as it did. Nothing here opens a window.
"""

import json


def was_on(app, mode_value):
    """Playlists as saved by a copy of 24bit7 that was on this mode."""
    import buttons
    import playmix
    items = buttons.load()
    data = playmix.load()
    data["mode"] = mode_value
    playmix._save(data)
    return items


def store(app, items):
    import buttons
    con = app.engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (buttons.META_KEY, json.dumps(items)))
    con.commit()


def test_a_simple_listeners_playlists_build_as_they_did(app):
    import buttons
    import playmix
    items = was_on(app, "simple")
    artists = next(b for b in items if b.get("standard") == "artists")
    artists["settings"].update(DRIFT_ARTISTS="1", DEEP_CUTS_ARTISTS="spaced", NONSTOP_ARTISTS="1", AI_MODERATOR_ARTISTS="balanced",
                               SKIP_LONG_CLOSERS_ARTISTS="1", IF_ALL_ELSE_FAILS_ARTISTS="1", RUN_AFTER_ARTISTS="1",
                               MATCH_TEMPO_ARTISTS="strict", SKIP_PLAYED_ARTISTS="1")
    artists["shortcut"] = "Ctrl+Alt+1"
    consensus = next(b for b in items if b.get("made") == "inner_circle")
    consensus["settings"].update(DRIFT_ARTISTS="1")
    guests = next(b for b in items if b["name"] == "Artist + Guests")
    guests["settings"].update(NONSTOP_TOP="1")
    store(app, items)
    del app.printed[:]
    after = {b["id"]: b for b in buttons.load()}
    s = after[artists["id"]]["settings"]
    assert [s[k] for k in ("DRIFT_ARTISTS", "DEEP_CUTS_ARTISTS", "NONSTOP_ARTISTS", "AI_MODERATOR_ARTISTS",
                           "SKIP_LONG_CLOSERS_ARTISTS", "IF_ALL_ELSE_FAILS_ARTISTS", "RUN_AFTER_ARTISTS")] \
        == ["0", "off", "0", "off", "0", "0", "0"], "what Simple kept off is off in the playlist now"
    assert s["MATCH_TEMPO_ARTISTS"] == "prefer", "Strict built as Prefer in Simple"
    assert s["SKIP_PLAYED_ARTISTS"] == "1", "Simple never touched Skip Tracks Played"
    assert after[artists["id"]]["shortcut"] == "", "Simple didn't listen for shortcuts"
    assert after[consensus["id"]]["settings"]["DRIFT_ARTISTS"] == "1", "Consensus needed Advanced: it didn't build, so it's left"
    assert after[guests["id"]]["settings"]["NONSTOP_TOP"] == "1", "two sources: the same"
    assert playmix.load()["mode"] == "retired"
    said = [line for line in app.printed if "Simple and Advanced have gone" in line]
    assert len(said) == 1, app.printed.text()
    del app.printed[:]
    buttons.load()
    assert not app.printed.has("Simple and Advanced"), "said once"


def test_an_advanced_listener_and_a_fresh_install_are_left_alone(app):
    import buttons
    import playmix
    items = was_on(app, "advanced")
    artists = next(b for b in items if b.get("standard") == "artists")
    artists["settings"].update(DRIFT_ARTISTS="1", MATCH_TEMPO_ARTISTS="strict")
    artists["shortcut"] = "Ctrl+Alt+1"
    store(app, items)
    del app.printed[:]
    b = buttons.get(artists["id"])
    assert b["settings"]["DRIFT_ARTISTS"] == "1" and b["settings"]["MATCH_TEMPO_ARTISTS"] == "strict"
    assert b["shortcut"] == "Ctrl+Alt+1" and playmix.load()["mode"] == "retired"
    assert not app.printed.has("Simple and Advanced"), app.printed.text()


def test_a_fresh_install_is_never_treated_as_simple(app):
    import buttons
    import playmix
    del app.printed[:]
    items = buttons.load()   # the first load ever makes the playlists
    assert playmix.load()["mode"] == "retired" and not app.printed.has("Simple and Advanced")
    hidden = [b["settings"].get("SKIP_LONG_CLOSERS_ARTISTS") for b in items if b.get("standard") == "artists"]
    assert hidden and hidden[0] not in ("0", "off"), "Hidden Tracks ships on, and stays on"


def test_nothing_reads_a_mode_any_more(app, monkeypatch):
    import buttons
    import mode
    for gone in ("is_simple", "current", "set_current", "layer", "needs_advanced", "uses_advanced", "turns_off"):
        assert not hasattr(mode, gone), gone
    guests = next(b for b in buttons.load() if b["name"] == "Artist + Guests")
    buttons.set_shortcut(guests["id"], "Ctrl+Alt+9")
    assert [b["id"] for b in buttons.with_shortcuts()] == [guests["id"]]
    r = app.Lines()
    buttons.run(buttons.get(guests["id"]), report=r, seed_info=app.engine.typed_seed_info("The Beatles", ""))
    assert r.has("Done:") and not r.has("needs Advanced"), r.text()


def test_artist_and_guests_is_no_longer_shipped_restored_or_offered(app, monkeypatch):
    import buttons
    assert app.retired == {"headliner"}, "what 24bit7 itself retires (the fake world still makes it for its tests)"
    monkeypatch.setattr(buttons, "RETIRED", set(app.retired))
    monkeypatch.setattr(buttons, "arrange_shipped", app.arrange_shipped)
    buttons.upgrade()
    names = [b["name"] for b in buttons.load()]
    assert "Artist + Guests" not in names and "Consensus" in names, names
    assert "Artist + Guests" not in buttons.missing_shipped()
    assert not [b for b in buttons.restore_standard() if b.get("made") == "headliner"]
    assert "headliner" not in [k for keys in buttons.SHIPPED_UNDER.values() for k in keys]
    # 2 Dec 2026 (Ben: "Artist + Guests needs to go"): a set-up that still has the shipped one loses it, said once;
    # one renamed is still the shipped one; a playlist of the listener's own with that name is theirs
    monkeypatch.setattr(buttons, "RETIRED", {"headliner"})
    mine = buttons.blank("Artist + Guests", "artists")
    shipped = buttons.blank("My Guests", "top")
    shipped["made"] = "headliner"
    parent = next(b for b in buttons.load() if b.get("standard") == "top")
    shipped["parent"] = parent["id"]
    store(app, buttons.load() + [mine, shipped])
    con = app.engine.db()
    items = json.loads(con.execute("SELECT value FROM meta WHERE key = ?", (buttons.META_KEY,)).fetchone()[0])
    for b in items:
        if b["id"] == parent["id"]:
            b["default"] = shipped["id"]
    store(app, items)
    del app.printed[:]
    left = buttons.load()
    assert shipped["id"] not in [b["id"] for b in left] and mine["id"] in [b["id"] for b in left]
    assert next(b for b in left if b["id"] == parent["id"])["default"] == "", "its parent no longer points at it"
    assert len([x for x in app.printed if "My Guests has gone" in x]) == 1, app.printed.text()
    del app.printed[:]
    buttons.load()
    assert not app.printed.has("has gone"), "said once"
    monkeypatch.setattr(buttons, "RETIRED", set(app.retired))
    # one saved by the dev build of 30 Oct 2026 is still read as two sources
    old = buttons.blank("Old Guests", "top")
    old["settings"] = {"TOP_TRACKS_COUNT": "8", "TOP_GUESTS": "third"}
    store(app, buttons.load() + [old])
    assert [c["kind"] for c in buttons.configs(buttons.get(old["id"]))] == ["top", "artists"]
