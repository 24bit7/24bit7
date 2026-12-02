"""
"At most N by one artist" counts across the whole source stack (Ben, 2 Dec 2026: "Yes, count across the whole
stack"). Before it each tab counted on its own, so two Track Matching tabs at three an artist could give one artist
six. While a later source builds, engine.STACK_PER holds what the earlier sources gave each artist, and every
build starts its count from there.
"""

QUIET = dict(DRIFT_ARTISTS="0", DRIFT_TRACKS="0", SKIP_PLAYED_ARTISTS="0", SKIP_PLAYED_TRACKS="0", SKIP_PLAYED_TOP="0",
             AI_MODERATOR="off", TOP_TRACKS_COUNT="3", TOP_TRACKS_ORDER="popular", SIMILAR_TRACK_COUNT="12",
             SIMILAR_TRACK_PER_ARTIST="3", SIMILAR_TRACK_VARIETY="no", ADAPTIVE_ARTISTS="off")


def seed(app, artist="The Beatles", title="Something"):
    return app.engine.typed_seed_info(artist, title)


def sent(app):
    return list(app.jriver.zone("Speakers").playlist)


def artists_of(app, keys):
    return [app.engine.artist_key(app.jriver.by_key[str(k)]["Artist"]) for k in keys]


def test_a_later_source_starts_from_what_the_earlier_ones_gave(app, monkeypatch):
    import buttons
    e = app.engine
    app.set_env(**QUIET)
    buttons.load()
    b = buttons.add("Pair", "top")
    b = buttons.get(buttons.add_config(b["id"], "tracks")["id"])
    seen = []
    monkeypatch.setattr(e, "create_similar_tracks_playlist",
                        lambda report=print, seed_info=None, **k: seen.append(e.stack_per()))
    buttons.run(b, report=app.Lines(), seed_info=seed(app))
    assert seen and list(seen[0]) == [e.artist_key("The Beatles")], seen
    assert seen[0][e.artist_key("The Beatles")] == len(sent(app)) == 3, "the top tracks, all the seed artist's"
    assert e.STACK_PER is None, "alone again once the stack is built"


def test_track_matching_leaves_out_an_artist_the_stack_has_given_enough(app):
    e = app.engine
    app.set_env(**QUIET)
    r = app.Lines()
    e.create_similar_tracks_playlist(report=r, seed_info=seed(app))
    first = artists_of(app, sent(app))
    assert first, r.text()
    busiest = max(set(first), key=first.count)
    e.STACK_PER = {busiest: 3}
    try:
        r2 = app.Lines()
        e.create_similar_tracks_playlist(report=r2, seed_info=seed(app))
    finally:
        e.STACK_PER = None
    again = artists_of(app, sent(app))
    assert again and busiest not in again, (busiest, first, again, r2.text())


def test_artist_matching_picks_fewer_of_an_artist_the_stack_has_already_given(app, monkeypatch):
    e = app.engine
    app.set_env(**QUIET)
    monkeypatch.setattr(e, "select_from_hits", lambda artist, names, pick, report, exclude_track=None: (names, pick, False))
    full, _ = e.pick_top_tracks_for_artist("The Beatles", None, ["seed"], report=app.Lines(), consider=5, pick=3)
    assert len(full) == 3, full
    e.STACK_PER = {e.artist_key("The Beatles"): 2}
    try:
        fewer, _ = e.pick_top_tracks_for_artist("The Beatles", None, ["seed"], report=app.Lines(), consider=5, pick=3)
        e.STACK_PER = {e.artist_key("The Beatles"): 3}
        none, _ = e.pick_top_tracks_for_artist("The Beatles", None, ["seed"], report=app.Lines(), consider=5, pick=3)
    finally:
        e.STACK_PER = None
    assert len(fewer) == 1 and none == [], (fewer, none)
