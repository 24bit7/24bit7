"""
A playlist is a stack of sources (Ben, 1 Dec 2026: "This isn't a config stack, it's a source stack", then "Yes,
whole stack"). Each source keeps its own Kind, Source and Playlist Selection; everything else is the playlist's, one
set for every source, kept under each config's own kind's keys so a config still builds from its own settings.
A playlist from before is made to agree with itself, and where that changes what it builds the console says so
once. Nothing here opens a window.
"""

import json


def stack(app, *kinds):
    import buttons
    buttons.load()
    b = buttons.add("Pair", kinds[0])
    for kind in kinds[1:]:
        b = buttons.add_config(b["id"], kind)
    return buttons.get(b["id"])


def settings_of(b):
    import buttons
    return [c["settings"] for c in buttons.configs(b)]


def store(app, items):
    import buttons
    con = app.engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (buttons.META_KEY, json.dumps(items)))
    con.commit()


def test_a_filter_is_written_to_every_source_that_has_it(app):
    import buttons
    b = stack(app, "top", "artists", "tracks")
    b = buttons.set_whole(b["id"], {"MATCH_TEMPO_{G}": "strict", "SKIP_PLAYED_{G}": "1", "SKIP_PLAYED_{G}_DAYS": "7"})
    top, artists, tracks = settings_of(b)
    assert artists["MATCH_TEMPO_ARTISTS"] == "strict" and tracks["MATCH_TEMPO_TRACKS"] == "strict"
    assert "MATCH_TEMPO_TOP" not in top, "Top Tracks has no Match Tempo: it's passed by"
    assert [s[k] for s, k in ((top, "SKIP_PLAYED_TOP"), (artists, "SKIP_PLAYED_ARTISTS"), (tracks, "SKIP_PLAYED_TRACKS"))] \
        == ["1", "1", "1"]
    assert tracks["SKIP_PLAYED_TRACKS_DAYS"] == "7"
    assert buttons.whole_values(b)["MATCH_TEMPO_{G}"] == "strict"


def test_a_source_added_takes_the_playlists_filters(app):
    import buttons
    import filters
    f = filters.blank("Stereo")
    filters.save(filters.load() + [f])
    b = stack(app, "artists")
    buttons.set_settings(b["id"], dict(b["settings"], MATCH_TEMPO_ARTISTS="prefer", INNER_CIRCLE_ARTISTS="1",
                                      INNER_CIRCLE_ARTISTS_SIZE="4", SKIP_PLAYED_ARTISTS="1", SKIP_PLAYED_ARTISTS_DAYS="3"))
    buttons.set_stack_filters(b["id"], [f["id"]])
    b = buttons.add_config(b["id"], "tracks")
    tracks = b["configs"][0]
    assert tracks["settings"]["MATCH_TEMPO_TRACKS"] == "prefer"
    assert tracks["settings"]["INNER_CIRCLE_TRACKS"] == "1" and tracks["settings"]["INNER_CIRCLE_TRACKS_SIZE"] == "4"
    assert tracks["settings"]["SKIP_PLAYED_TRACKS"] == "1" and tracks["settings"]["SKIP_PLAYED_TRACKS_DAYS"] == "3"
    assert tracks["filters"] == [f["id"]], "and its library filters"
    b = buttons.set_stack_filters(b["id"], [buttons.MAIN_FILTER])
    assert [c["filters"] for c in buttons.configs(b)] == [[buttons.MAIN_FILTER]] * 2, "one list for every source"


def test_a_playlist_from_before_is_made_to_agree_and_said_once(app):
    import buttons
    items = buttons.load()
    old = buttons.blank("Old Pair", "top")
    old.pop("stack")   # saved before the source stack: no mark
    old["settings"] = dict(buttons.standard("top")["settings"], SKIP_PLAYED_TOP="0")
    old["filters"] = [buttons.MAIN_FILTER]
    base_a, base_t = buttons.standard("artists")["settings"], buttons.standard("tracks")["settings"]
    old["configs"] = [
        {"kind": "artists", "filters": ["own-tick"],
         "settings": dict(base_a, MATCH_TEMPO_ARTISTS="off", SKIP_PLAYED_ARTISTS="1", AI_MODERATOR_ARTISTS="off")},
        {"kind": "tracks", "filters": [buttons.MAIN_FILTER],
         "settings": dict(base_t, MATCH_TEMPO_TRACKS="strict", SKIP_PLAYED_TRACKS="1", AI_MODERATOR_TRACKS="balanced")}]
    old["mix"] = {"combine": "alternate", "pattern": [2, 1, 1], "drift_from": 1, "continue_as": 2}
    plain = buttons.blank("Old Plain", "artists")
    plain.pop("stack")
    plain["settings"] = dict(base_a)
    store(app, items + [old, plain])
    del app.printed[:]
    b = buttons.get(old["id"])
    top, artists, tracks = settings_of(b)
    assert artists["MATCH_TEMPO_ARTISTS"] == "strict", "each ran its own until now: the first source with it on gives it"
    assert artists["AI_MODERATOR_ARTISTS"] == "balanced" and tracks["AI_MODERATOR_TRACKS"] == "balanced"
    assert artists["SKIP_PLAYED_ARTISTS"] == "0" and tracks["SKIP_PLAYED_TRACKS"] == "0", \
        "the first config's already applied to every config at build time, so it still does"
    assert [c["filters"] for c in buttons.configs(b)] == [[buttons.MAIN_FILTER]] * 3, "the first source's library filters"
    assert b["mix"] == {"combine": "shuffle", "pattern": [1, 1, 1], "drift_from": 1, "continue_as": 2}
    assert b["stack"] == "1" and buttons.get(plain["id"])["stack"] == "1"
    said = [line for line in app.printed if "shuffled together now" in line]
    assert len(said) == 1 and "Old Pair" in said[0] and "Old Plain" not in said[0], app.printed.text()
    del app.printed[:]
    buttons.load()
    assert not app.printed.has("shuffled together now"), "said once"


def test_a_stack_that_already_agreed_is_marked_without_a_word(app):
    import buttons
    items = buttons.load()
    old = buttons.blank("Quiet Pair", "artists")
    old.pop("stack")
    old["settings"] = dict(buttons.standard("artists")["settings"])
    old["configs"] = [{"kind": "artists", "settings": dict(old["settings"]), "filters": list(old["filters"])}]
    store(app, items + [old])
    del app.printed[:]
    assert buttons.get(old["id"])["stack"] == "1"
    assert not app.printed.has("shuffled together now"), app.printed.text()


def test_deep_cuts_stays_off_at_the_upgrade_when_the_first_source_has_none(app):
    """Until 1 Dec 2026 Artist's Top Tracks first meant no Deep Cuts for the playlist, so the upgrade keeps it so."""
    import buttons
    b = stack(app, "top", "artists")
    buttons.set_config_settings(b["id"], 1, dict(b["configs"][0]["settings"], DEEP_CUTS_ARTISTS="deep"))
    b = buttons.get(b["id"])
    assert buttons.whole_values(b)["DEEP_CUTS_{G}"] == "off"
    b = stack(app, "artists", "tracks")
    b = buttons.set_whole(b["id"], {"DEEP_CUTS_{G}": "deep", "DEEP_CUTS_{G}_SHARE": "30"})
    assert [s.get(k) for s, k in zip(settings_of(b), ("DEEP_CUTS_ARTISTS", "DEEP_CUTS_TRACKS"))] == ["deep", "deep"]
    assert b["configs"][0]["settings"]["DEEP_CUTS_TRACKS_SHARE"] == "30"


def test_a_family_belongs_to_the_first_source_that_has_it(app):
    """The page draws a filter once, from its owner; a save by another source's page never puts the old value back."""
    import buttons
    b = stack(app, "top", "artists", "tracks")
    cfgs = buttons.configs(b)
    assert buttons.stack_owner(cfgs, "MATCH_TEMPO_{G}") == 1, "Top Tracks has no Match Tempo"
    assert buttons.stack_owner(cfgs, "SKIP_PLAYED_{G}") == 0 and buttons.stack_owner(cfgs, "DEEP_CUTS_{G}") == 1
    assert "MATCH_TEMPO_TRACKS" in buttons.not_owned(b, 2) and "MATCH_TEMPO_ARTISTS" not in buttons.not_owned(b, 1)
    assert {"SKIP_PLAYED_ARTISTS", "SKIP_PLAYED_ARTISTS_DAYS"} <= buttons.not_owned(b, 1)
    buttons.set_config_settings(b["id"], 1, dict(cfgs[1]["settings"], MATCH_TEMPO_ARTISTS="strict", DEEP_CUTS_ARTISTS="spaced"))
    b = buttons.spread(b["id"])
    assert b["configs"][1]["settings"]["MATCH_TEMPO_TRACKS"] == "strict"
    assert b["configs"][1]["settings"]["DEEP_CUTS_TRACKS"] == "spaced"
    assert buttons.stack_settings(buttons.configs(b), "tracks")["MATCH_TEMPO_TRACKS"] == "strict"
    assert "MATCH_TEMPO_TOP" not in buttons.stack_settings(buttons.configs(b), "top")


def test_a_stack_builds_every_source_under_the_first_sources_library_filters(app, monkeypatch):
    import buttons
    e = app.engine
    seen = []
    monkeypatch.setattr(e, buttons.BUILDERS["artists"], lambda report=print, seed_info=None, **k: seen.append(list(e.FILTER_IDS or [])))
    monkeypatch.setattr(e, buttons.BUILDERS["tracks"], lambda report=print, seed_info=None, **k: seen.append(list(e.FILTER_IDS or [])))
    monkeypatch.setattr(e, "combine_finish", lambda *a, **k: None)
    import filters
    f = filters.blank("Stereo")
    filters.save(filters.load() + [f])
    b = stack(app, "artists", "tracks")
    buttons.set_filters(b["id"], [f["id"]], 0)   # as an older page could leave it: the second source on the Main Filter
    buttons.run(buttons.get(b["id"]), report=app.Lines(), seed_info=app.engine.typed_seed_info("The Beatles", "Something"))
    assert len(seen) == 2 and seen[0] == seen[1] and f["id"] in seen[0], seen


def test_a_source_added_from_the_page_starts_blank_and_builds_honestly(app):
    """Ben, 2 Dec 2026: Kind and Source start blank. Until one is chosen, a build uses the fallback and says why."""
    import buttons
    b = stack(app, "artists")
    b = buttons.add_config(b["id"], "tracks", blank_source=True)
    new = buttons.configs(b)[1]
    assert new["settings"]["SIMILAR_TRACK_SOURCES"] == "" and not buttons.source_chosen(new)
    assert buttons.source_chosen(buttons.configs(b)[0])
    del app.printed[:]
    used = app.engine.sources_from_settings([], "SIMILAR_TRACK_SOURCES")
    assert len(used) == 1 and app.printed.has("a source still to choose"), app.printed.text()


def test_a_kind_changed_keeps_a_source_that_suits_and_the_playlists_filters(app):
    """Changing a source's Kind starts its settings again, but the playlist's one set of filters stays."""
    import buttons
    b = stack(app, "artists", "tracks")
    b = buttons.set_whole(b["id"], {"SKIP_PLAYED_{G}": "1", "SKIP_PLAYED_{G}_DAYS": "9", "MATCH_TEMPO_{G}": "strict"})
    index = next(i for i, c in enumerate(buttons.configs(b)) if c["kind"] == "tracks")
    b = buttons.set_config_kind(b["id"], index, "artists", source="listenbrainz")
    changed = buttons.configs(b)[index]
    assert changed["kind"] == "artists" and changed["settings"]["SIMILAR_SOURCES"] == "listenbrainz"
    assert changed["settings"]["SKIP_PLAYED_ARTISTS_DAYS"] == "9", "the filters are the playlist's, not the source's"
    assert changed["settings"]["MATCH_TEMPO_ARTISTS"] == "strict"
    b = buttons.set_config_kind(b["id"], index, "top", source="")
    assert not buttons.source_chosen(buttons.configs(b)[index]), "a Source that doesn't suit the new Kind goes blank"
