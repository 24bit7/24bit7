"""
Deezer Radio as an Artist Matching source (Ben, 1 Dec 2026: "Yes, build step one"). Last.fm's API went behind Pro
that day, and Deezer's related artists stop at twenty; its artist radio gives songs, about a hundred each time it's
asked. Ticked on its own, a build takes those songs as they come: no artist list, no top tracks, at most so many by
one artist. Nothing here opens a window.
"""

import re


def seed(app, artist, title):
    return app.engine.typed_seed_info(artist, title)


def radio_only(app, **more):
    app.set_env(SIMILAR_SOURCES="deezer_radio", **more)


def asked(app):
    """How many times an artist's radio was asked."""
    return sum(1 for c in app.web.calls if c[0] == "deezer" and c[1].endswith("/radio"))


def owned_pairs(app, artists, each):
    """(artist as the sources name it, title) for `each` owned songs by each of these library artists."""
    import fakes
    out = []
    for tagged in artists:
        titles = [r["Name"] for r in app.jriver.tracks if r["Album Artist (auto)"] == tagged][:each]
        out += [(fakes.SOURCE_NAME.get(tagged, tagged), x) for x in titles]
    return out


def build(app, artist="The Beatles", title="Here Comes The Sun"):
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, artist, title))
    return r


def test_deezer_radio_alone_builds_from_its_songs(app):
    """The guard: without Deezer Radio the name is an unknown source and the build falls back to Last.fm."""
    radio_only(app)
    r = build(app)
    assert r.has("Deezer Radio is the only source ticked"), r.text()
    assert r.has("Done:"), r.text()
    titles = app.jriver.titles("Speakers")
    assert titles[0] == "The Beatles - Here Comes The Sun", "the searched track opens the playlist"
    assert len(titles) > 5 and len(set(titles)) == len(titles), "a playlist, and no track twice"
    assert 2 <= asked(app) <= 4, "asked at least twice, at most four times"
    services = {c[0] for c in app.web.calls}
    assert "lastfm" not in services and "listenbrainz" not in services, "no other source is asked"
    assert not [c for c in app.web.calls if c[0] == "deezer" and c[1].endswith(("/related", "/top"))], \
        "no artist list and no top tracks: the radio's songs as they come"
    assert not app.printed.has("unknown source"), app.printed.text()


def test_at_most_so_many_by_one_artist_the_seed_included(app):
    radio_only(app, TRACKS_PER_ARTIST_PICK="1")
    r = build(app)
    assert r.has("at most 1 by one artist"), r.text()
    artists = [x.split(" - ")[0] for x in app.jriver.titles("Speakers")]
    assert len(artists) > 3 and len(set(artists)) == len(artists), f"one song an artist: {artists}"
    assert artists.count("The Beatles") == 1, "the searched track is the seed artist's one"


def test_asks_twice_when_there_is_plenty_and_four_times_when_there_is_not(app):
    radio_only(app, SIMILAR_ARTIST_TRACK_COUNT="5", TRACKS_PER_ARTIST_PICK="3")
    lib = [a for a in app.web.lib_artists if a != "The Beatles"]
    app.web.radio["The Beatles"] = [owned_pairs(app, lib, 3)]   # thirty or so owned songs each time: plenty for five
    r = build(app)
    assert asked(app) == 2, r.text()
    assert r.has("from asking 2 times"), r.text()
    assert len(app.jriver.zone("Speakers").playlist) == 5, r.text()


def test_asks_again_while_the_songs_owned_give_no_choice(app):
    radio_only(app, SIMILAR_ARTIST_TRACK_COUNT="20")
    app.web.radio["The Beatles"] = [owned_pairs(app, ["Queen"], 3) + [("The Move", "Blackberry Way")]]
    r = build(app)
    assert asked(app) == 4, "three owned songs can't fill twenty, so it asks up to four times\n" + r.text()
    assert r.has("Not in library: The Move - Blackberry Way"), r.text()
    titles = app.jriver.titles("Speakers")
    assert sum(1 for x in titles if x.startswith("Queen - ")) == 3, titles


def test_a_song_named_more_often_is_looked_at_first(app):
    e = app.engine
    heard = [("Queen", "Bohemian Rhapsody"), ("The Hollies", "Bus Stop"), ("Pink Floyd", "Echoes"),
             ("Pink Floyd", "Echoes"), ("The Hollies", "Bus Stop"), ("Pink Floyd", "Echoes")]
    assert e._radio_ranked(heard) == [("Pink Floyd", "Echoes"), ("The Hollies", "Bus Stop"), ("Queen", "Bohemian Rhapsody")]


def test_the_track_that_seeds_is_not_offered_back(app):
    radio_only(app, SIMILAR_ARTIST_TRACK_COUNT="10")
    app.web.radio["The Beatles"] = [[("The Beatles", "Here Comes The Sun"), ("The Beatles", "Here Comes the Sun (Remastered)")]
                                    + owned_pairs(app, ["Queen", "The Hollies"], 3)]
    r = build(app)
    titles = app.jriver.titles("Speakers")
    assert titles.count("The Beatles - Here Comes The Sun") == 1, titles
    assert not r.has("In library: The Beatles - Here Comes The Sun"), "the seed's own track isn't looked up as a find"


def test_every_song_checked_is_logged_to_discover_hit_or_miss(app):
    radio_only(app, SIMILAR_ARTIST_TRACK_COUNT="10")
    app.web.radio["The Beatles"] = [owned_pairs(app, ["Queen"], 2) + [("Harry Nilsson", "Without You")]]
    build(app)
    db = app.engine.db()
    mode, sources = db.execute("SELECT mode, sources FROM sessions ORDER BY id DESC LIMIT 1").fetchone()
    assert (mode, sources) == ("similar", "Deezer Radio"), "an Artist Matching session, found by Deezer Radio"
    rows = db.execute("SELECT artist, track, sources, found FROM discoveries WHERE sources = 'Deezer Radio'").fetchall()
    assert ("Harry Nilsson", "Without You", "Deezer Radio", 0) in rows, rows
    assert sum(1 for row in rows if row[0] == "Queen" and row[3] == 1) == 2, rows


def test_no_radio_says_so_and_ends_plainly(app):
    radio_only(app)
    app.web.radio["The Beatles"] = []
    r = build(app)
    assert asked(app) == 1, "nothing came back, so asking again won't help"
    assert r.has("Note: Deezer Radio has no songs for The Beatles."), r.text()


def test_deezer_down_is_said(app):
    radio_only(app)
    app.web.down.add("deezer")
    r = build(app)
    assert app.printed.has("Deezer didn't answer"), app.printed.text()
    assert "Deezer Radio" in app.engine.SOURCE_TROUBLE or "Deezer" in app.engine.SOURCE_TROUBLE
    assert not r.has("Traceback")


def test_no_limit_takes_what_the_first_askings_give(app):
    radio_only(app, SIMILAR_ARTIST_TRACK_LIMIT="0")
    r = build(app)
    assert r.has("no limit on total tracks"), r.text()
    assert asked(app) == 2, "with no number to reach, the first two askings do"
    assert r.has("Done:"), r.text()


def test_beside_other_sources_it_gives_its_artists(app):
    """Ticked with another source (by hand, or in a Drift round) it joins the blend as a list of artists."""
    e = app.engine
    app.web.radio["The Beatles"] = [[("Queen", "a"), ("Pink Floyd", "b"), ("Pink Floyd", "c"), ("The Beatles", "d"),
                                     ("The Hollies", "e"), ("Pink Floyd", "f"), ("The Hollies", "g")]]
    assert e.deezer_radio_similar("The Beatles")[:3] == ["Pink Floyd", "The Hollies", "Queen"], \
        "most songs first, the seed artist left out"
    app.set_env(SIMILAR_SOURCES="deezer,deezer_radio")
    assert not e.deezer_radio_only()
    r = build(app)
    assert r.has("Done:") and not r.has("Deezer Radio is the only source ticked"), r.text()
    assert re.search(r"Similar artists from .*Deezer Radio", r.text()), r.text()


def test_test_my_sources_still_reads_only_the_artist_sources(app):
    """Deezer Radio gives songs, so it isn't scored against the sources that give artists."""
    assert app.engine.DEEZER_RADIO not in app.engine.PROVIDERS
    assert app.engine.DEEZER_RADIO in app.engine.SONG_SOURCES


def test_a_deezer_radio_build_is_asked_for_fifty_tracks_at_most(app):
    """B6 (Ben, 1 Dec 2026, 20:31): the page's box stops at fifty, and a number saved over it builds as fifty."""
    radio_only(app, SIMILAR_ARTIST_TRACK_COUNT="80")
    r = build(app)
    assert app.engine.DEEZER_RADIO_MOST == 50
    assert r.has("(target 50 tracks)"), r.text()
    assert not r.has("target 80"), r.text()
