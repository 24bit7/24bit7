"""
The library first (Ben, 3 Dec 2026, from a Massive Attack build that took four minutes). Before any source is
asked about a similar artist, the library is: an artist you own whose songs all fail the build's checks (Same
Genre, Match Tempo's Strict, the filters, Skip Tracks Played) is left out with one line, and Deezer, MusicBrainz
and ListenBrainz are never asked about them. An artist you own nothing by is still asked about (Discover's
Missing Artists learns from those). And a build just after start-up waits for the library read under way
rather than starting a second one beside it.
"""

import threading
import time

SEED = ("The Beatles", "Here Comes The Sun")


def _owned_suggestion(app):
    """A similar artist of the seed's that the library has songs by."""
    import library
    library.load()
    similar, _ = app.engine.blended_similar_artists(SEED[0], limit=20)
    me = app.engine.artist_key(SEED[0])
    return next(a for a, _ in similar if app.engine.artist_key(a) != me and library.artist_track_keys(a))


def _tag(app, other_artist):
    """Everything Trip-Hop, but every song by other_artist Rock/Pop."""
    import library
    want = library.artist_track_keys(other_artist)
    for k, row in app.jriver.by_key.items():
        row["Genre"] = "Rock/Pop" if str(k) in want else "Trip-Hop"
    library.load()


def _build(app, **env):
    app.set_env(**env)
    app.engine.load_settings()
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=app.engine.typed_seed_info(*SEED))
    return r


def test_an_artist_whose_songs_all_fail_same_genre_is_never_asked_about(app):
    other = _owned_suggestion(app)
    _tag(app, other)
    before = len(app.web.calls)
    r = _build(app, SAME_GENRE_ARTISTS="genre", SIMILAR_ARTIST_LIMIT="20")
    assert r.has(f"Left out before asking: {other}"), r.text()
    assert not r.has(f"  {other} ("), "no per-artist lookup line"
    asked = [c for c in app.web.calls[before:] if other.lower() in str(c).lower()]
    assert not asked, asked


def test_with_same_genre_off_nothing_is_left_out_before_asking(app):
    other = _owned_suggestion(app)
    _tag(app, other)
    r = _build(app, SAME_GENRE_ARTISTS="off", SIMILAR_ARTIST_LIMIT="20")
    assert not r.has("Left out before asking"), r.text()


def test_an_artist_you_own_nothing_by_is_still_asked_about(app):
    import library
    library.load()
    played = app.engine.PlayedFilter("artists", report=app.Lines(), filters=True)
    assert library.artist_track_keys("Nobody Anyone Has Heard Of") == set()
    assert app.engine.filtered_out("Nobody Anyone Has Heard Of", played) is False


def test_the_quiet_check_counts_nothing(app):
    other = _owned_suggestion(app)
    _tag(app, other)
    import library
    app.set_env(SAME_GENRE_ARTISTS="genre")
    app.engine.load_settings()
    seed_key = app.jriver.key_of(*SEED)
    g = app.engine.GenreMatch("artists", [seed_key], app.Lines())
    played = app.engine.PlayedFilter("artists", report=app.Lines(), filters=True)
    assert app.engine.filtered_out(other, played) is True
    assert not g.other and not g.untagged, "left-out counts are only for songs a build turned down"
    app.engine._genre_here.match = None


def test_artist_track_keys_follows_the_song_matchers_rules(app):
    import library
    row = next(iter(app.jriver.by_key.values()))
    row["Artist"] = "Beatles, The"
    library.load()
    assert str(row["Key"]) in library.artist_track_keys("The Beatles"), "'Beatles, The' is The Beatles"


def test_a_build_waits_for_the_read_under_way_rather_than_reading_again(app, monkeypatch):
    import library
    reads = []
    real = library._read_tracks

    def slow():
        reads.append(1)
        time.sleep(0.5)
        return real()
    monkeypatch.setattr(library, "_read_tracks", slow)
    monkeypatch.setattr(library, "_loaded_at", 0.0)
    start = threading.Thread(target=library.load)
    start.start()
    time.sleep(0.1)
    library.ensure_loaded()
    start.join()
    assert len(reads) == 1, reads
