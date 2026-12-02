"""
Leaving Last.fm (Ben, 1 Dec 2026, sprint item 3). From 1 Dec 2026 Last.fm's API answers only keys on a Pro account.
Once, at start-up, the key is tried. A key Last.fm still takes leaves everything as it is. Refused, or no key: a
config whose own kind asked Last.fm alone becomes the shipped tabs for its kind (its Limit To shared out as
shipped), Last.fm elsewhere alone is replaced (Deezer for top tracks, ListenBrainz for artists, ListenBrainz and
YouTube for tracks), beside other sources it's unticked and Must agree comes down; said once.
"""

import pytest


@pytest.fixture
def b(app):
    import buttons
    app.engine.db().execute("DELETE FROM meta WHERE key=?", (buttons.LASTFM_LEFT_KEY,))   # the fake world marks it done
    return buttons


def by_name(b, name):
    return next(x for x in b.load() if x["name"] == name)


def sources(b, button, key="SIMILAR_SOURCES"):
    return [(c["settings"].get(key), c["settings"].get("SIMILAR_ARTIST_TRACK_COUNT")) for c in b.configs(button)]


def lastfm_everywhere(app, b):
    """The standard Artist Matching on Last.fm alone at 40, Track Matching on Last.fm beside ListenBrainz with two
    to agree, Top Tracks on Last.fm alone, and .env's shared settings on Last.fm alone."""
    items = b.load()
    for x in items:
        if x.get("standard") == "artists":
            x["settings"].update(SIMILAR_SOURCES="lastfm", SIMILAR_ARTIST_TRACK_COUNT="40", SIMILAR_MIN_AGREEMENT="1")
        if x.get("standard") == "tracks":
            x["settings"].update(SIMILAR_TRACK_SOURCES="lastfm,listenbrainz", SIMILAR_TRACK_MIN_AGREEMENT="2")
        if x.get("standard") == "top":
            x["settings"].update(TOP_TRACK_SOURCES="lastfm")
    b.save(items)
    app.set_env(SIMILAR_SOURCES="lastfm", TOP_TRACK_SOURCES="lastfm")


def test_refused_moves_every_playlist_to_free_sources_and_says_so_once(app, b):
    lastfm_everywhere(app, b)
    app.web.lastfm_refuses = 33
    lines = []
    names = b.leave_lastfm(report=lines.append)
    artists, tracks, top = b.standard("artists"), b.standard("tracks"), b.standard("top")
    assert sources(b, artists) == [("deezer_radio", "50"), ("listenbrainz", "16")], "the shipped tabs, 40 shared as 42 to 12, Deezer Radio at most 50"
    assert [c["settings"]["SIMILAR_TRACK_SOURCES"] for c in b.configs(tracks)] == ["listenbrainz"]
    assert tracks["settings"]["SIMILAR_TRACK_MIN_AGREEMENT"] == "1", "two must agree, one source left"
    assert top["settings"]["TOP_TRACK_SOURCES"] == "deezer"
    assert {artists["name"], tracks["name"], top["name"]} <= set(names)
    assert len([x for x in lines if "Last.fm now answers only keys on a Pro account" in x]) == 1, lines
    assert app.engine.SIMILAR_SOURCES == ["listenbrainz"] and app.engine.TOP_TRACK_SOURCES == ["deezer"], ".env too"
    lines.clear()
    assert b.leave_lastfm(report=lines.append) is None and not lines, "once"


def test_no_key_is_the_same_as_refused(app, b):
    lastfm_everywhere(app, b)
    app.set_env(LASTFM_API_KEY="")
    app.engine.load_settings()
    b.leave_lastfm(report=lambda *_: None)
    assert sources(b, b.standard("artists"))[0][0] == "deezer_radio"
    assert not [c for c in app.web.calls if c[0] == "lastfm"], "nothing to ask without a key"


def test_a_key_last_fm_takes_is_left_alone(app, b):
    lastfm_everywhere(app, b)
    lines = []
    assert b.leave_lastfm(report=lines.append) == []
    assert sources(b, b.standard("artists")) == [("lastfm", "40")]
    assert not lines
    assert b.leave_lastfm(report=lines.append) is None, "decided: not asked again"


def test_no_answer_is_asked_again_next_start(app, b):
    lastfm_everywhere(app, b)
    app.web.down.add("lastfm")
    assert b.leave_lastfm(report=lambda *_: None) is None
    assert sources(b, b.standard("artists")) == [("lastfm", "40")]
    app.web.down.discard("lastfm")
    app.web.lastfm_refuses = 33
    assert b.leave_lastfm(report=lambda *_: None)


def test_a_device_playlist_and_radio_and_drift_move_too(app, b):
    import devices
    app.voice._hear_device("amzn1.ask.device.ECHO")
    own = devices.own_for("amzn1.ask.device.ECHO", "tracks_like")
    items = b.load()
    for x in items:
        if x["id"] == own["id"]:
            x["settings"].update(SIMILAR_TRACK_SOURCES="lastfm", SIMILAR_TRACK_COUNT="30")
            x["configs"] = []
            x["mix"] = b.tidy_mix(None, 1)
        if x.get("standard") == "artists":
            x["settings"].update(SIMILAR_SOURCES="deezer", DRIFT_ARTISTS_ARTIST_SOURCES="lastfm",
                                 DRIFT_ARTISTS_ARTIST_AGREE="1")
    radio, _page = b.add_from_choice(("template", "radio"))
    for x in items + [radio]:
        if x.get("made") == "radio":
            x.setdefault("settings", {})["SIMILAR_SOURCES"] = "lastfm,deezer"
    b.save([x for x in items if x["id"] != radio["id"]] + [radio])
    app.web.lastfm_refuses = 33
    b.leave_lastfm(report=lambda *_: None)
    own = b.get(own["id"])
    assert [(c["settings"]["SIMILAR_TRACK_SOURCES"], c["settings"]["SIMILAR_TRACK_COUNT"]) for c in b.configs(own)] == \
        [("listenbrainz", "15"), ("youtube", "15")]
    assert b.standard("artists")["settings"]["DRIFT_ARTISTS_ARTIST_SOURCES"] == "listenbrainz"
    assert b.get(radio["id"])["settings"]["SIMILAR_SOURCES"] == "deezer"


def test_the_filters_and_other_settings_come_along(app, b):
    items = b.load()
    for x in items:
        if x.get("standard") == "artists":
            x["settings"].update(SIMILAR_SOURCES="lastfm", DEEP_CUTS_ARTISTS="spaced", TRACKS_PER_ARTIST_PICK="2")
            x["filters"] = ["main", "f1"]
    b.save(items)
    app.web.lastfm_refuses = 33
    b.leave_lastfm(report=lambda *_: None)
    cfgs = b.configs(b.standard("artists"))
    assert all(c["filters"] == ["main", "f1"] for c in cfgs)
    assert all(c["settings"]["TRACKS_PER_ARTIST_PICK"] == "2" for c in cfgs)
    assert cfgs[0]["settings"]["DEEP_CUTS_ARTISTS"] == "spaced"


def test_consensus_gets_one_source_not_the_stack(app, b):
    """Found in a dry run on the house copy: Consensus asks a circle one source, and Deezer Radio can't do it."""
    items = b.load()
    consensus = next(x for x in items if x.get("made") == "inner_circle")
    consensus["settings"].update(SIMILAR_SOURCES="lastfm", INNER_CIRCLE_ARTISTS="1")
    b.save(items)
    app.web.lastfm_refuses = 33
    names = b.leave_lastfm(report=lambda *_: None)
    assert [c["settings"]["SIMILAR_SOURCES"] for c in b.configs(b.get(consensus["id"]))] == ["listenbrainz"]
    assert consensus["name"] in names


def test_drifts_own_sources_change_quietly_unless_custom(app, b):
    """Drift's own sources only run while set to Custom, so a playlist isn't named for them otherwise."""
    items = b.load()
    for x in items:
        if x.get("standard") == "artists":
            x["settings"].update(SIMILAR_SOURCES="deezer", DRIFT_ARTISTS_ARTIST_SOURCES="lastfm",
                                 DRIFT_ARTISTS_SOURCES_MODE="same")
        if x.get("standard") == "tracks":
            x["settings"].update(SIMILAR_TRACK_SOURCES="youtube", DRIFT_TRACKS_TRACK_SOURCES="lastfm,youtube",
                                 DRIFT_TRACKS_SOURCES_MODE="custom")
    b.save(items)
    app.web.lastfm_refuses = 33
    names = b.leave_lastfm(report=lambda *_: None)
    assert b.standard("artists")["settings"]["DRIFT_ARTISTS_ARTIST_SOURCES"] == "listenbrainz", "changed all the same"
    assert b.standard("artists")["name"] not in names
    assert b.standard("tracks")["name"] in names