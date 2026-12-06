"""
Tidal picks the artist whose songs you own, and keeps the answer (Ben, 6 Dec 2026: "So we need to have a fix for
Tidal as well?", "I think we should also store the Tidal ID's as well"). Tidal's search gives several artists for a
common name and 24bit7 took the first: Pitch Black's similar artists were a hip-hop group's. Now, as with Deezer,
where more than one artist has the name the one with clearly the most top tracks in your library wins, owned albums
second; with no clear winner, or nothing owned, it's Tidal's first hit as before. The id is kept once found.
"""


def on(app):
    import library
    app.set_env(TIDAL_CLIENT_ID="test-id", TIDAL_CLIENT_SECRET="test-secret")
    library.ensure_loaded()


def owned_artist(app):
    return next(a for a in app.web.lib_artists if len(app.web.top_tracks(a)) >= 4 and a in app.web.artists)


def searches(app):
    return len([c for c in app.web.calls if c[0] == "tidal" and c[1] == "/v2/searchResults"])


def namesake(app, artist, **more):
    """A stranger of the same name, found first by Tidal's search. Returns the id of the fake's own artist."""
    app.web.tidal_namesakes[artist] = [dict({"first": True, "top": ["Rakim's Song", "Another Hip-Hop Track"],
                                             "similar": ["Afu-Ra", "Group Home"]}, **more)]
    return app.web._tidal_id("artists", artist)


def test_the_later_artist_whose_songs_you_own_beats_the_first_hit(app):
    on(app)
    artist = owned_artist(app)
    own = namesake(app, artist)
    assert app.engine.tidal_artist_id(artist) == own
    assert "Afu-Ra" not in app.engine.tidal_similar(artist)
    assert app.engine.tidal_top_tracks(artist, limit=3) == app.web.top_tracks(artist)[:3]


def test_with_nothing_owned_it_is_tidals_first_hit(app):
    on(app)
    artist = next(a for a in app.web.artists if app.web.top_tracks(a)[:1] == [f"{a} Hit 1"])   # not in the library
    own = namesake(app, artist)
    first = app.engine.tidal_artist_id(artist)
    assert first != own and app.web._tidal_namesake(first) is not None


def test_a_lead_of_one_song_is_not_clear_so_the_first_hit_stands(app):
    on(app)
    artist = owned_artist(app)
    mine = app.web.top_tracks(artist)
    app.web.top_tracks = lambda a, f=app.web.top_tracks: (mine[:2] if a == artist else f(a))
    own = namesake(app, artist, top=mine[:1])   # two owned against one, and the same albums either side
    albums = sorted({r["Album"] for r in app.jriver.tracks if r["Album Artist (auto)"] == artist})
    app.web.tidal_namesakes[artist][0]["albums"] = albums
    assert app.engine.tidal_artist_id(artist) != own


def test_owned_albums_decide_when_songs_dont(app):
    on(app)
    artist = owned_artist(app)
    albums = sorted({r["Album"] for r in app.jriver.tracks if r["Album Artist (auto)"] == artist and r.get("Album")})
    if len(albums) < 2:
        import pytest
        pytest.skip("the fake artist has one album")
    app.web.top_tracks = lambda a, f=app.web.top_tracks: ([] if a == artist else f(a))   # no top tracks either side
    own = namesake(app, artist, top=[], albums=["Somebody Else's Album"])
    assert app.engine.tidal_artist_id(artist) == own


def test_the_id_is_asked_for_once(app):
    on(app)
    artist = owned_artist(app)
    own = namesake(app, artist)
    assert app.engine.tidal_artist_id(artist) == own
    before, calls = searches(app), len(app.web.calls)
    assert app.engine.tidal_artist_id(artist) == own
    assert searches(app) == before and len(app.web.calls) == calls, "kept: Tidal isn't asked again"
    assert app.engine.cache_get("Tidal", "artist_id", app.engine.artist_key(artist)) == [own]


def test_one_artist_of_the_name_needs_no_extra_calls_and_is_kept(app):
    on(app)
    artist = owned_artist(app)
    own = app.web._tidal_id("artists", artist)
    assert app.engine.tidal_artist_id(artist) == own
    assert not [c for c in app.web.calls if c[0] == "tidal" and "/relationships/" in c[1]]
    before = searches(app)
    app.engine.tidal_similar(artist)
    assert searches(app) == before


def test_without_the_library_the_first_hit_is_used_and_not_kept(app):
    import library
    on(app)
    artist = owned_artist(app)
    own = namesake(app, artist)
    loaded, library._loaded_at = library._loaded_at, 0.0
    try:
        assert app.engine.tidal_artist_id(artist) != own
    finally:
        library._loaded_at = loaded
    assert app.engine.tidal_artist_id(artist) == own, "decided properly once the library is there"


def test_an_artist_tidal_doesnt_know_is_not_kept(app):
    on(app)
    assert app.engine.tidal_artist_id("Nobody Tidal Knows") is None
    assert app.engine.cache_get("Tidal", "artist_id", app.engine.artist_key("Nobody Tidal Knows")) is None


def test_tidals_kept_lists_are_cleared_once_at_the_upgrade(app):
    e = app.engine
    con = e.db()
    con.execute("DELETE FROM meta WHERE key=?", (e.TIDAL_PAGES_KEY,))
    e.cache_put("Tidal", "similar", "pitch black|20", ["Afu-Ra"])
    e.cache_put("Tidal", "top_tracks", "pitch black|10", ["Rakim's Song"])
    e.cache_put("Tidal", "track_id", "air|la femme d'argent", ["1234"])
    e.cache_put("Deezer", "similar", "pitch black|20", ["Kora"])
    con.commit()
    e._db = None
    e.db()
    assert e.cache_get("Tidal", "similar", "pitch black|20") is None
    assert e.cache_get("Tidal", "top_tracks", "pitch black|10") is None
    assert e.cache_get("Tidal", "track_id", "air|la femme d'argent") == ["1234"], "a track's id never hung on the artist"
    assert e.cache_get("Deezer", "similar", "pitch black|20") == ["Kora"], "only Tidal's"
    e.cache_put("Tidal", "similar", "pitch black|20", ["Salmonella Dub"])
    e._db = None
    e.db()
    assert e.cache_get("Tidal", "similar", "pitch black|20") == ["Salmonella Dub"], "once only"
