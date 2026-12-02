"""
Artist Matching as shipped: Deezer Radio alone, Limit To forty-two, needing no key (Ben, 2 Dec 2026, 21:26:
"Deezer Radio alone at 42"). 1.46.0 stacked a ListenBrainz tab of twelve under it, which lets the big names in (the
Arctic Monkeys test); 1.46.1 takes that tab off once where it's still exactly as shipped. Before 1.46.0 a fresh
install asked Last.fm alone, and Last.fm's API now needs Pro. The setting on its own (Radio, Embellish, a new
playlist) is ListenBrainz. Radio and Consensus need artists, not songs, so they never take Deezer Radio from it.
"""

from test_shipped_track_matching import env_lines


def tabs_of(b):
    import buttons
    return [(c["kind"], c["settings"].get("SIMILAR_SOURCES"), c["settings"].get("SIMILAR_ARTIST_TRACK_COUNT"),
             c["settings"].get("SIMILAR_MIN_AGREEMENT"))
            for c in buttons.configs(b)]


SHIPPED = [("artists", "deezer_radio", "42", "1")]


def test_a_fresh_env_asks_listenbrainz_with_no_key(app):
    shipped = env_lines(app.engine.DEFAULT_ENV)
    assert shipped["SIMILAR_SOURCES"] == "listenbrainz", "Deezer Radio comes as a tab of its own"
    assert all(app.engine.source_has_key(code) for code in ("listenbrainz", "deezer"))


def test_a_missing_top_tracks_setting_reads_as_deezer_not_last_fm(app, monkeypatch):
    """Artist's Top Tracks ships on Deezer; with the line missing from .env it still read Last.fm (2 Dec 2026)."""
    engine = app.engine
    monkeypatch.delenv("TOP_TRACK_SOURCES", raising=False)
    monkeypatch.setattr(engine, "load_dotenv", lambda *a, **k: None, raising=False)
    engine.load_settings()
    try:
        assert engine.TOP_TRACK_SOURCES == ["deezer"]
    finally:
        monkeypatch.undo()


def test_a_missing_setting_reads_as_listenbrainz_not_last_fm(app, monkeypatch):
    engine = app.engine
    monkeypatch.delenv("SIMILAR_SOURCES", raising=False)
    monkeypatch.setattr(engine, "load_dotenv", lambda *a, **k: None, raising=False)
    engine.load_settings()
    try:
        assert engine.SIMILAR_SOURCES == ["listenbrainz"]
    finally:
        monkeypatch.undo()
        engine.load_settings()


def fresh(app):
    import buttons
    return app.arrange_shipped(buttons.standard_buttons(env_lines(app.engine.DEFAULT_ENV)))


def test_a_fresh_installs_artist_matching_is_deezer_radio_then_listenbrainz(app):
    import buttons
    artists = next(b for b in fresh(app) if b.get("standard") == "artists")
    assert tabs_of(artists) == SHIPPED
    assert buttons.tidy_mix(artists["mix"], 2)["combine"] == "shuffle"


def test_radio_and_consensus_never_take_deezer_radio(app):
    items = fresh(app)
    radio = next(b for b in items if b.get("made") == "radio")
    assert radio["settings"]["SIMILAR_SOURCES"] == "listenbrainz", radio["settings"]
    import buttons
    consensus = buttons.ready_made_button("inner_circle", {"artists": next(b for b in items if b.get("standard") == "artists")})
    assert consensus["settings"]["SIMILAR_SOURCES"] == "listenbrainz"


def test_someone_elses_own_sources_from_before_stay(app):
    import buttons
    env = dict(env_lines(app.engine.DEFAULT_ENV), SIMILAR_SOURCES="deezer,tidal", SIMILAR_MIN_AGREEMENT="2")
    artists = next(b for b in app.arrange_shipped(buttons.standard_buttons(env)) if b.get("standard") == "artists")
    assert [x[1] for x in tabs_of(artists)] == ["deezer,tidal"], tabs_of(artists)


def test_restore_default_playlists_puts_back_the_two_tabs(app):
    import buttons
    buttons.remove(buttons.standard("artists")["id"])
    buttons.restore_standard()
    assert tabs_of(buttons.standard("artists")) == SHIPPED


def test_a_devices_music_like_and_its_reset_are_the_two_tabs(app):
    import buttons
    import devices
    app.voice._hear_device("amzn1.ask.device.ECHO")
    assert tabs_of(devices.own_for("amzn1.ask.device.ECHO", "music_like")) == SHIPPED
    own = devices.own_for("amzn1.ask.device.ECHO", "music_like")
    buttons.set_config_kind(own["id"], 0, "tracks")
    assert tabs_of(devices.reset_own("amzn1.ask.device.ECHO", "music_like")) == SHIPPED


def as_146(app):
    """The standard Similar Artists as 1.46.0 shipped it: Deezer Radio 42, then the same settings on ListenBrainz 12."""
    import buttons
    items = buttons.load()
    artists = next(b for b in items if b.get("standard") == "artists")
    artists["settings"].update(SIMILAR_SOURCES="deezer_radio", SIMILAR_ARTIST_TRACK_COUNT="42",
                               SIMILAR_MIN_AGREEMENT="1", SIMILAR_ARTIST_TRACK_LIMIT="1")
    artists["configs"] = [{"kind": "artists", "filters": list(artists.get("filters") or []),
                           "settings": dict(artists["settings"], SIMILAR_SOURCES="listenbrainz",
                                            SIMILAR_ARTIST_TRACK_COUNT="12")}]
    artists["mix"] = buttons.tidy_mix(artists.get("mix"), 2)
    buttons.save(items)
    app.engine.db().execute("DELETE FROM meta WHERE key=?", (buttons.RADIO_ALONE_KEY,))
    return artists["id"]


def test_a_146_stack_as_shipped_keeps_deezer_radio_alone_once(app, capsys):
    """Guard (1.46.1, Ben, 2 Dec 2026, 21:25: "I wanted to ship Deezer on its own for Similar Artists")."""
    import buttons
    sid = as_146(app)
    capsys.readouterr()
    assert tabs_of(buttons.get(sid)) == SHIPPED
    assert "ListenBrainz tab 24bit7 added has gone" in capsys.readouterr().out
    buttons.load()
    assert "ListenBrainz tab" not in capsys.readouterr().out, "once"


def test_a_stack_the_listener_changed_stays(app):
    import buttons
    sid = as_146(app)
    items = buttons._stored()
    b = next(x for x in items if x["id"] == sid)
    b["configs"][0]["settings"]["TRACKS_PER_ARTIST_PICK"] = "4"   # their own figure on the ListenBrainz tab
    buttons.save(items)
    assert [x[1] for x in tabs_of(buttons.get(sid))] == ["deezer_radio", "listenbrainz"]


def test_the_shipped_stack_builds_from_both(app):
    """One build of Similar Artists as shipped: Deezer Radio's songs alone, nothing twice, ListenBrainz not asked."""
    import buttons
    import library
    library.load()
    artists = buttons.standard("artists")
    buttons.ship_artists(artists)
    items = [artists if b["id"] == artists["id"] else b for b in buttons.load()]
    buttons.save(items)
    r = app.Lines()
    buttons.run(buttons.get(artists["id"]), report=r, seed_info=app.engine.typed_seed_info("The Beatles", "Here Comes The Sun"))
    sent = app.jriver.zone("Speakers").playlist
    assert sent and len(sent) == len(set(sent)), r.text()
    assert [c for c in app.web.calls if c[0] == "deezer" and c[1].endswith("/radio")], "Deezer Radio was asked"
    assert not [c for c in app.web.calls if c[0] == "listenbrainz" and "similar-artists" in c[1]], "no ListenBrainz tab"
