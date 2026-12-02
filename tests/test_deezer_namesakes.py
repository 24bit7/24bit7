"""
Deezer picks the page whose songs you own (Ben, 1 Dec 2026, "let's go with your recommendation"). Deezer's search
gives several pages for a common name, and the most fans was a namesake for Pitch Black (a hip-hop group over the
NZ duo), Naomi and Kora. Now, where more than one page has the name, the page with clearly the most of its top songs
in your library wins, owned albums second; with no clear winner, or nothing owned, the fan count decides as before.
"""


def setup(app, artist, namesake_top=(), namesake_albums=()):
    import library
    library.ensure_loaded()
    app.engine._deezer_id_cache.clear()
    app.web.namesakes[artist] = [{"id": 900000001, "fans": 1797, "top": list(namesake_top),
                                  "albums": list(namesake_albums), "related": ["Afu-Ra", "Group Home"]}]
    return abs(hash(artist.lower())) % 10**8   # the fake's own page, which holds the library's songs


def owned_artist(app):
    return next(a for a in app.web.lib_artists if len(app.web.top_tracks(a)) >= 4)


def test_the_smaller_page_whose_songs_you_own_beats_a_bigger_namesake(app):
    artist = owned_artist(app)
    own = setup(app, artist, namesake_top=["Rakim's Song", "Another Hip-Hop Track"])
    assert app.engine.deezer_artist_id(artist) == own
    assert app.engine.deezer_similar(artist) and "Afu-Ra" not in app.engine.deezer_similar(artist)


def test_with_nothing_owned_the_fan_count_decides(app):
    artist = "Pitch Black"   # not in the fake library
    setup(app, artist)
    assert app.engine.deezer_artist_id(artist) == 900000001


def test_a_lead_of_one_song_is_not_clear_so_the_fan_count_decides(app):
    artist = owned_artist(app)
    mine = app.web.top_tracks(artist)
    app.web.top_tracks = lambda a, f=app.web.top_tracks: (mine[:2] if a == artist else f(a))
    setup(app, artist, namesake_top=mine[:1])   # two owned against one
    assert app.engine.deezer_artist_id(artist) == 900000001


def test_owned_albums_decide_when_songs_dont(app):
    import library
    artist = owned_artist(app)
    albums = sorted({r["Album"] for r in app.jriver.tracks if r["Album Artist (auto)"] == artist})
    app.web.top_tracks = lambda a, f=app.web.top_tracks: ([] if a == artist else f(a))   # no top songs either side
    own = setup(app, artist)
    app.web.discography[artist] = [(a, "2001-01-01", "album", []) for a in albums] + \
                                  [(f"Spare {n}", "2001-01-01", "album", []) for n in range(2)]
    if len(albums) < 2:   # the fake artist needs two albums to lead by two
        app.web.discography[artist] += [(albums[0], "2002-01-01", "album", [])]
        assert len({library.norm(a) for a in albums}) >= 1
    assert app.engine.deezer_artist_id(artist) == own


def test_the_answer_is_kept_and_not_worked_out_again(app):
    artist = owned_artist(app)
    own = setup(app, artist, namesake_top=["Rakim's Song"])
    assert app.engine.deezer_artist_id(artist) == own
    app.engine._deezer_id_cache.clear()
    before = len([c for c in app.web.calls if c[1].endswith("/top")])
    assert app.engine.deezer_artist_id(artist) == own
    assert len([c for c in app.web.calls if c[1].endswith("/top")]) == before, "no second look at the pages"


def test_only_one_page_needs_no_extra_calls(app):
    import library
    library.ensure_loaded()
    artist = owned_artist(app)
    app.engine._deezer_id_cache.clear()
    app.engine.deezer_artist_id(artist)
    assert not [c for c in app.web.calls if c[1].endswith(("/top", "/albums"))]
    assert [c for c in app.web.calls if c[1] == "/search/artist"][-1][2]["limit"] == 25


def test_deezers_kept_lists_are_cleared_once_at_the_upgrade(app):
    e = app.engine
    con = e.db()
    con.execute("DELETE FROM meta WHERE key=?", (e.DEEZER_PAGES_KEY,))
    e.cache_put("Deezer", "similar", "pitch black|20", ["Afu-Ra"])
    e.cache_put("Deezer", "top_tracks", "pitch black", ["Rakim's Song"])
    e.cache_put("Last.fm", "similar", "pitch black|20", ["Kora"])
    con.commit()
    e._db = None
    e.db()
    assert e.cache_get("Deezer", "similar", "pitch black|20") is None
    assert e.cache_get("Deezer", "top_tracks", "pitch black") is None
    assert e.cache_get("Last.fm", "similar", "pitch black|20") == ["Kora"], "only Deezer's"
    e.cache_put("Deezer", "similar", "pitch black|20", ["Salmonella Dub"])
    e._db = None
    e.db()
    assert e.cache_get("Deezer", "similar", "pitch black|20") == ["Salmonella Dub"], "once only"
