"""
Track Matching as shipped (Ben, 2 Dec 2026, "Yes, make that the default", then "there should be no difference
between track matching and artist matching, it's just how they're configured"): ListenBrainz and YouTube, neither
needing a key, a tab each (a source stack), fifteen apiece so thirty in all, the per-artist limit counting across
both. Before it a fresh install asked Last.fm and YouTube with two to agree, and Last.fm's API now needs Pro.
"""


def env_lines(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line and not line.startswith("#"))


def tabs_of(b):
    import buttons
    return [(c["kind"], c["settings"].get("SIMILAR_TRACK_SOURCES"), c["settings"].get("SIMILAR_TRACK_COUNT"),
             c["settings"].get("SIMILAR_TRACK_MIN_AGREEMENT")) for c in buttons.configs(b)]


SHIPPED = [("tracks", "listenbrainz", "15", "1"), ("tracks", "youtube", "15", "1")]


def test_a_fresh_env_matches_tracks_on_listenbrainz_with_no_agreement_needed(app):
    shipped = env_lines(app.engine.DEFAULT_ENV)
    assert shipped["SIMILAR_TRACK_SOURCES"] == "listenbrainz", "YouTube comes as a tab of its own"
    assert shipped["SIMILAR_TRACK_MIN_AGREEMENT"] == "1"
    assert all(app.engine.source_has_key(code) for code in ("listenbrainz", "youtube")), "no key needed"


def test_a_missing_setting_reads_as_shipped(app, monkeypatch):
    engine = app.engine
    monkeypatch.delenv("SIMILAR_TRACK_SOURCES", raising=False)
    monkeypatch.delenv("SIMILAR_TRACK_MIN_AGREEMENT", raising=False)
    monkeypatch.setattr(engine, "load_dotenv", lambda *a, **k: None, raising=False)
    engine.load_settings()
    try:
        assert engine.SIMILAR_TRACK_SOURCES == ["listenbrainz"]
        assert engine.SIMILAR_TRACK_MIN_AGREEMENT == 1
    finally:
        monkeypatch.undo()
        engine.load_settings()


def test_a_fresh_installs_track_matching_is_two_tabs_one_source_each(app):
    import buttons
    tracks = next(b for b in app.arrange_shipped(buttons.standard_buttons(env_lines(app.engine.DEFAULT_ENV)))
                  if b.get("standard") == "tracks")
    assert tabs_of(tracks) == SHIPPED
    assert buttons.tidy_mix(tracks["mix"], 2)["combine"] == "shuffle"


def test_restore_default_playlists_puts_back_the_two_tabs(app):
    import buttons
    buttons.remove(buttons.standard("tracks")["id"])
    buttons.restore_standard()
    assert tabs_of(buttons.standard("tracks")) == SHIPPED


def test_a_devices_tracks_like_this_and_its_reset_are_the_two_tabs(app):
    import buttons
    import devices
    app.voice._hear_device("amzn1.ask.device.ECHO")
    own = devices.own_for("amzn1.ask.device.ECHO", "tracks_like")
    assert tabs_of(own) == SHIPPED
    buttons.set_config_kind(own["id"], 0, "artists")
    assert tabs_of(devices.reset_own("amzn1.ask.device.ECHO", "tracks_like")) == SHIPPED
    assert [c["settings"]["SIMILAR_SOURCES"] for c in buttons.configs(
        devices.own_for("amzn1.ask.device.ECHO", "music_like"))] == ["deezer_radio", "listenbrainz"], \
        "Artist Matching: its own two tabs (test_shipped_artist_matching)"
