"""
Honest refusal (Ben, 1 Dec 2026, sprint item 4). From 1 Dec 2026 Last.fm's API answers only keys on a Pro account
(error 33). Every Last.fm call goes through engine.lastfm(): a refusal (33, or a bad key) is said once a build as one
Problem line and Last.fm isn't asked again that build; "artist not found" stays an empty answer; nothing is cached as
empty; the lines that would blame the library name Last.fm; the start-up line says it; Test My Sources leaves it out.
"""

import pytest


@pytest.fixture
def said(app, monkeypatch):
    lines = []
    monkeypatch.setattr(app.engine, "OUTPUT_HOOK", lines.append)
    return lines


def seed(app):
    return app.engine.typed_seed_info("The Beatles", "Here Comes The Sun")


def lastfm_calls(app):
    return [c for c in app.web.calls if c[0] == "lastfm"]


def lastfm_only(app, **more):
    app.set_env(LASTFM_API_KEY="mine", SIMILAR_SOURCES="lastfm", TOP_TRACK_SOURCES="lastfm",
                SIMILAR_MIN_AGREEMENT="1", **more)


def test_a_pro_refusal_is_said_once_and_last_fm_is_asked_once_a_build(app, said):
    lastfm_only(app)
    app.web.lastfm_refuses = 33
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app))
    text = "\n".join(said) + "\n" + r.text()
    assert text.count("Last.fm turned the key away: since December 2026") == 1, text
    assert len(lastfm_calls(app)) == 1, "asked once, not once an artist"
    assert "Last.fm returned no similar artists" not in text, "not blamed as an empty answer"
    assert app.engine.cache_get("Last.fm", "similar", "the beatles|20") is None
    assert not [k for k in [r[0] for r in app.engine.db().execute(
        "SELECT key FROM cache WHERE source='Last.fm'")]], "nothing kept as empty"
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=seed(app))
    assert len(lastfm_calls(app)) == 2, "the next build asks again, once"


def test_if_all_else_fails_names_last_fm_not_the_library(app, said):
    lastfm_only(app, IF_ALL_ELSE_FAILS_ARTISTS="0")
    app.web.lastfm_refuses = 33
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=app.engine.typed_seed_info("The Beatles"))
    text = r.text() + "\n".join(said)
    assert "because Last.fm turned the key away" in text, text
    assert "nothing suggested is in your library" not in text


def test_a_bad_key_says_so(app, said):
    lastfm_only(app)
    app.web.lastfm_refuses = 10
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=seed(app))
    assert any("as it isn't a valid key" in x for x in said), said


def test_artist_not_found_is_an_empty_answer_not_a_refusal(app, said):
    lastfm_only(app)
    app.web.lastfm_refuses = 6   # "The artist you supplied could not be found"
    assert app.engine.lastfm_similar("Nobody At All") == []
    assert app.engine.LASTFM_REFUSED is None and not app.engine.lastfm_refused()
    assert not [x for x in said if "turned the key away" in x]


def test_the_start_up_line_says_it_and_an_answer_clears_it(app, said):
    lastfm_only(app)
    app.web.lastfm_refuses = 33
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=seed(app))
    lines = []
    app.engine.say_failing_sources(report=lines.append)
    assert any("Last.fm turned your key away in your last build" in x for x in lines), lines
    app.web.lastfm_refuses = None
    app.engine.LASTFM_REFUSED = None
    assert app.engine.lastfm_similar("The Beatles")
    lines = []
    app.engine.say_failing_sources(report=lines.append)
    assert not [x for x in lines if "Last.fm" in x], lines


def test_test_my_sources_leaves_last_fm_out_when_refused(app, said):
    import source_test
    lastfm_only(app)
    app.web.lastfm_refuses = 33
    source_test.check_lastfm()
    assert "lastfm" not in [c for c, _ in source_test.sources_to_test()["artists"]]
    assert any("turned the key away" in x for x in said)
    app.web.lastfm_refuses = None
    source_test.check_lastfm()
    assert "lastfm" in [c for c, _ in source_test.sources_to_test()["artists"]], "asked afresh each test"


def test_radio_doesnt_ask_last_fm_for_genres(app, said):
    """Radio's genres come from MusicBrainz since 2 Dec 2026, so a refused key leaves them whole."""
    import radio
    lastfm_only(app)
    app.web.lastfm_refuses = 33
    cache = radio.artist_tags([("the beatles", "The Beatles"), ("queen", "Queen")], app.Lines(), cache={})
    assert cache["the beatles"] and cache["queen"]
    assert not lastfm_calls(app)


def test_radios_empty_tags_are_cleared_once(app):
    import json
    e = app.engine
    con = e.db()
    con.execute("DELETE FROM meta WHERE key='radio_tags_empties_cleared'")
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('radio_tags', ?)",
                (json.dumps({"queen": [["rock", 100]], "kora": []}),))
    con.commit()
    e._db = None
    tags = json.loads(e.db().execute("SELECT value FROM meta WHERE key='radio_tags'").fetchone()[0])
    assert tags == {"queen": [["rock", 100]]}
