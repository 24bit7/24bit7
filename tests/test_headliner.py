"""
Artist + Guests (30 Oct 2026; two configs since stage C, 31 Oct): the seed artist's top tracks with tracks from
close similar artists. It wove two hosts to one guest until 1 Dec 2026, when a playlist became a stack of sources
shuffled together and Combine went; it still builds as two sources, the hosts never repeated among the guests.
Honest when guests run short: the hosts carry on alone.
"""

QUIET = dict(DRIFT_ARTISTS="0", SKIP_PLAYED_ARTISTS="0", SKIP_PLAYED_TOP="0", AI_MODERATOR="off",
             SKIP_LONG_CLOSERS_ARTISTS="0", SKIP_LONG_CLOSERS_TOP="0", TOP_TRACKS_COUNT="6", TOP_TRACKS_ORDER="popular")


def seed(app, artist):
    return app.engine.typed_seed_info(artist, "")


def artist_of(title):
    return title.split(" - ", 1)[0]


def headliner(app):
    import buttons
    h = next(b for b in buttons.load() if b["name"] == "Artist + Guests")
    buttons.set_settings(h["id"], dict(h["settings"], TOP_TRACKS_COUNT="6"))   # shipped at twelve; these count hosts in sixes
    return buttons.get(h["id"])


def test_weave_alternates_appends_or_shuffles(app):
    e = app.engine
    hosts, guests = ["h1", "h2", "h3", "h4", "h5", "h6"], ["g1", "g2", "g3"]
    assert e.weave([hosts, guests], "alternate", [2, 1]) == ["h1", "h2", "g1", "h3", "h4", "g2", "h5", "h6", "g3"]
    assert e.weave([["h1", "h2", "h3", "h4"], ["g1"]], "alternate", [2, 1]) == ["h1", "h2", "g1", "h3", "h4"]
    assert e.weave([hosts, guests], "append") == hosts + guests
    assert sorted(e.weave([hosts, guests], "shuffle")) == sorted(hosts + guests)


def test_headliner_shuffles_its_hosts_and_guests_together(app):
    app.set_env(**QUIET)
    import buttons
    r = app.Lines()
    buttons.run(headliner(app), report=r, seed_info=seed(app, "The Beatles"))
    titles = app.jriver.titles("Speakers")
    assert len(titles) == 11, (titles, r.text())   # six hosts, five guests
    assert sum(artist_of(tt) == "The Beatles" for tt in titles) == 6, titles
    guests = [artist_of(tt) for tt in titles if artist_of(tt) != "The Beatles"]
    assert len(set(guests)) == 5, guests
    assert r.has("Mix: shuffled together.") and not r.has("alternating"), r.text()


def test_the_guests_never_add_a_host_song(app, monkeypatch):
    """
    Select From Hits picks an artist's songs at random from their hits (25 Nov 2026), and the guests' config
    picked one of the seed artist's own too: a hit outside the hosts' top six came in as a seventh Beatles
    song, and the build of 1.44.0 stopped on it. The guests are other artists, so the seed is left out.
    Here the Beatles' hits come seventh first, so the seed's pick is always one the hosts didn't play; the
    guests' hits stay biggest first.
    """
    app.set_env(**QUIET)
    import buttons
    e = app.engine

    def shuffle(items):
        if "Come Together" in items:
            items[:] = items[6:] + items[:6]
    monkeypatch.setattr(e.random, "shuffle", shuffle)
    monkeypatch.setattr(e.random, "sample", lambda names, n: list(names)[:n])
    r = app.Lines()
    buttons.run(headliner(app), report=r, seed_info=seed(app, "The Beatles"))
    titles = app.jriver.titles("Speakers")
    assert sum(artist_of(tt) == "The Beatles" for tt in titles) == 6, titles
    assert len(titles) == 11, (titles, r.text())


def test_headliner_carries_on_alone_when_guests_run_short(app, monkeypatch):
    app.set_env(**QUIET)
    import buttons
    e = app.engine
    monkeypatch.setattr(e, "blended_similar_artists", lambda *a, **k: ([("Queen", ["Last.fm"])], "Last.fm"))
    # Queen's one pick is random among her top tracks, and the fake sources name one nobody owns: picked, Queen
    # gives nothing and the test saw six tracks, about one run in four (it stopped the 1.33.0 build, 10 Nov 2026).
    # The pick isn't what this test is about, so it takes the first.
    monkeypatch.setattr(e.random, "sample", lambda names, n: list(names)[:n])
    # Since Select From Hits (25 Nov 2026) the pick is shuffled, not sampled, so the same one run in four came back
    # (it failed three GitHub runs in a row on 1 Dec 2026). No shuffle here: Queen's pick is her first hit.
    monkeypatch.setattr(e.random, "shuffle", lambda items: None)
    r = app.Lines()
    buttons.run(headliner(app), report=r, seed_info=seed(app, "The Beatles"))
    titles = app.jriver.titles("Speakers")
    assert len(titles) == 7 and [artist_of(tt) for tt in titles].count("Queen") == 1, titles
    assert [artist_of(tt) for tt in titles].count("The Beatles") == 6, titles
    assert r.has("Similar artists in your library: 1 of 5"), r.text()


def test_headliner_with_no_guests_at_all(app, monkeypatch):
    app.set_env(**QUIET)
    import buttons
    e = app.engine
    monkeypatch.setattr(e, "blended_similar_artists", lambda *a, **k: ([], "none"))
    r = app.Lines()
    buttons.run(headliner(app), report=r, seed_info=seed(app, "The Beatles"))
    titles = app.jriver.titles("Speakers")
    assert len(titles) == 6 and all(artist_of(tt) == "The Beatles" for tt in titles), titles
    assert not r.has("Mix:"), "one config's tracks: nothing to weave"
