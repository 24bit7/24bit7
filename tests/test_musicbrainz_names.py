"""
MusicBrainz finds the right artist (Ben, 5 Dec 2026). Until then 24bit7 took MusicBrainz's first hit for a name
without reading it, and kept it for good: "Beck" was Rufus Beck, an audiobook reader, so Select From Hits offered
Harry Potter chapters; "Belly" was Lead Belly, "Whitney" Whitney Houston. Of 1,159 of Ben's Rock/Pop artists, 28
were a stranger and 34 nobody ("Florence & The Machine" is "Florence + the Machine" there, "The Small Faces" is
"Small Faces", "Haircut 100" an alias). Now an artist you own is found by one of your songs; anyone else by name,
and only an artist of that name is taken.
"""
import json


def searches(app):
    return [c for c in app.web.calls if c[0] == "musicbrainz" and c[1].startswith("/ws/2/artist")]


def owned_artist(app):
    return next(a for a in app.web.lib_artists if "," not in a and "&" not in a and len(app.web.top_tracks(a)) >= 4)


def test_a_stranger_ahead_of_the_artist_is_never_taken(app):
    app.web.mb["harry nilsson"] = [{"id": "mbid:reader", "name": "Rufus Harry Nilsson"}]
    assert app.engine.musicbrainz_artist_id("Harry Nilsson") == "mbid:harry nilsson"


def test_nobody_of_that_name_is_nobody_and_is_kept_as_that(app):
    e = app.engine
    app.web.mb["belly"] = [{"id": "mbid:lead belly", "name": "Lead Belly"}]
    assert e.musicbrainz_artist_id("Belly") is None
    assert "Belly" in e._mbid_confirmed_misses and e._mbid_pending[e.mbid_key("Belly")] is None
    before = len(searches(app))
    assert e.musicbrainz_artist_id("Belly") is None and len(searches(app)) == before, "not asked twice"


def test_a_library_spelling_is_asked_as_the_world_spells_it(app):
    e = app.engine
    assert e.musicbrainz_artist_id("Kinks, The") == "mbid:the kinks"
    sent = json.dumps([c[2] for c in app.web.calls])
    assert "The Kinks" in sent and "Kinks, The" not in sent
    before = len(app.web.calls)
    assert e.musicbrainz_artist_id("The Kinks") == "mbid:the kinks" and len(app.web.calls) == before, "one ID for both"


def test_and_plus_and_ampersand_are_one_name(app):
    app.web.mb["florence & the machine"] = [{"id": "mbid:florist", "name": "Florence"},
                                            {"id": "mbid:fatm", "name": "Florence + the Machine"}]
    assert app.engine.musicbrainz_artist_id("Florence & The Machine") == "mbid:fatm"
    assert app.engine._mb_fold("Florence and the Machine") == app.engine._mb_fold("Florence + The Machine")
    assert app.engine._mb_fold("T.Rex") == app.engine._mb_fold("T. Rex")
    assert app.engine._mb_fold("Dexy's Midnight Runners") == app.engine._mb_fold("Dexys Midnight Runners")


def test_the_band_without_its_the_beats_small_groups_with_one(app):
    """"The Eagles" is three small groups on MusicBrainz, and the band is "Eagles": the most listened to wins."""
    app.web.mb["the eagles"] = [{"id": "mbid:uk", "name": "The Eagles", "listens": 895},
                                {"id": "mbid:doowop", "name": "The Eagles", "listens": 2347},
                                {"id": "mbid:band", "name": "Eagles", "listens": 6600931}]
    assert app.engine.musicbrainz_artist_id("Eagles, The") == "mbid:band"


def test_an_alias_finds_it_when_one_artist_answers_to_it(app):
    app.web.mb["haircut one hundred"] = [{"id": "mbid:h100", "name": "Haircut One Hundred", "aliases": ["Haircut 100"]}]
    assert app.engine.musicbrainz_artist_id("Haircut 100") == "mbid:h100"
    assert len(searches(app)) == 2, "the name, then the alias"


def test_a_sort_name_finds_it(app):
    app.web.mb["rufus wainwright"] = [{"id": "mbid:rufus", "name": "Rufus Wainwright", "sort-name": "Wainwright, Rufus"}]
    assert app.engine.musicbrainz_artist_id("Wainwright, Rufus") == "mbid:rufus"


def test_an_alias_two_artists_answer_to_is_nobody(app):
    """A first name is an alias of many: "Whitney" was Joan Whitney's and Whitney Houston's."""
    app.web.mb["joan whitney"] = [{"id": "mbid:joan", "name": "Joan Whitney", "aliases": ["Whitney"]}]
    app.web.mb["whitney houston"] = [{"id": "mbid:houston", "name": "Whitney Houston", "aliases": ["Whitney"]}]
    assert app.engine.musicbrainz_artist_id("Whitney") is None


def test_a_joint_credit_nobody_answers_to_is_its_first_named_act(app):
    assert app.engine.musicbrainz_artist_id("Queen & David Bowie") == "mbid:queen"
    assert app.engine.musicbrainz_artist_id("Nobody Here & Someone Else") is None


def test_an_artist_you_own_is_found_by_one_of_your_songs(app):
    """LUMP had fewer listens than a German act called Lump, and "Girls" wasn't in MusicBrainz's first 25 hits."""
    import library
    library.ensure_loaded()
    artist = owned_artist(app)
    app.web.mb[artist.lower()] = [{"id": "mbid:namesake", "name": artist, "listens": 99999}]
    app.web.song_ids[artist.lower()] = "mbid:the one you own"
    assert app.engine.musicbrainz_artist_id(artist) == "mbid:the one you own"
    assert not searches(app), "no waiting on MusicBrainz's one a second"
    asked = [c[2] for c in app.web.calls if c[1] == "/acr-lookup/json"]
    assert asked and asked[0]["recording_name"] in app.web.top_tracks(artist)


def test_a_song_credited_to_someone_else_settles_nothing(app, monkeypatch):
    import library
    library.ensure_loaded()
    artist = owned_artist(app)
    real = app.web.handle

    def other_credit(method, url, params, body):
        resp = real(method, url, params, body)
        if url.endswith("/acr-lookup/json"):
            return type(resp)(data=[dict(row, artist_credit_name="Somebody Else") for row in resp.json()])
        return resp
    monkeypatch.setattr(app.web, "handle", other_credit)
    assert app.engine.musicbrainz_artist_id(artist) == "mbid:" + artist.lower(), "by name, as for anyone else"
    assert len(searches(app)) == 1


def namesakes(app, monkeypatch, artist, mine_albums):
    import library
    library.ensure_loaded()
    monkeypatch.setattr(library, "artist_songs", lambda *a, **k: [])   # no song settles it
    app.web.unknown_to_musicbrainz.add(artist)
    app.web.mb[artist.lower()] = [
        {"id": "mbid:big", "name": artist, "listens": 50000, "albums": ["Somebody Else's Album"]},
        {"id": "mbid:mine", "name": artist, "listens": 10, "albums": mine_albums}]


def test_of_several_of_one_name_the_one_whose_albums_you_own(app, monkeypatch):
    artist = owned_artist(app)
    albums = sorted({r["Album"] for r in app.jriver.tracks if r["Album Artist (auto)"] == artist})
    namesakes(app, monkeypatch, artist, albums[:1])
    assert app.engine.musicbrainz_artist_id(artist) == "mbid:mine", "the only one with an album of yours"


def test_with_no_album_of_yours_the_most_listened_to(app, monkeypatch):
    artist = owned_artist(app)
    namesakes(app, monkeypatch, artist, ["Not Yours Either"])
    assert app.engine.musicbrainz_artist_id(artist) == "mbid:big"


def test_radios_genres_ask_by_the_same_rule(app):
    import radio
    app.web.mb["the kinks"] = [{"id": "mbid:who the bitch", "name": "Kinks The Glitter"}]
    got = radio.fetch_tags([("kinks, the", "Kinks, The")], {})
    assert dict(got["kinks, the"]).get("classic rock") == 100, got


def test_the_old_ids_and_what_was_kept_under_them_go_once(app):
    import radio
    e = app.engine
    con = e.db()
    con.execute("DELETE FROM meta WHERE key=?", (e.MB_NAMES_KEY,))
    e.cache_put("MusicBrainz", "mbid", "beck", "mbid:rufus beck")
    e.cache_put("MusicBrainz", "mbid", "queen", "mbid:queen")
    e.cache_put("ListenBrainz", "hits", "beck", [["Kapitel 7", 128]])
    e.cache_put("ListenBrainz (All time)", "similar", "beck|20", ["Joanne K. Rowling"])
    e.cache_put("Last.fm", "hits", "beck", [["Loser", 9000]])
    radio._set_meta(radio.TAGS_KEY, {"beck": [["audiobook", 100]], "queen": [["rock", 100]], "ivy": [],
                                     "portishead": [["trip-hop", 100]]})
    con.commit()
    e._db = None
    e.db()
    assert e.cache_get("MusicBrainz", "mbid", "beck") is None and e.cache_get("MusicBrainz", "mbid", "queen") is None
    assert e.cache_get("ListenBrainz", "hits", "beck") is None
    assert e.cache_get("ListenBrainz (All time)", "similar", "beck|20") is None
    assert e.cache_get("Last.fm", "hits", "beck") == [["Loser", 9000]], "only what hung on a MusicBrainz ID"
    kept = radio._meta(radio.TAGS_KEY, {})
    assert "ivy" not in kept, "no genres may have been a stranger or nobody: asked again"
    assert set(kept) == {"beck", "queen", "portishead"}, "the rest wait to be checked by name"
    assert radio.check_kept_names() == ["beck"], "its ID was Rufus Beck's"
    kept = radio._meta(radio.TAGS_KEY, {})
    assert set(kept) == {"queen", "portishead"}, "Queen's ID was Queen's; Portishead's genres were Last.fm's"
    assert radio.check_kept_names() == [] and not radio._meta(e.MB_RADIO_CHECK_KEY, None)
    e.cache_put("MusicBrainz", "mbid", "beck", "mbid:beck")
    e._db = None
    e.db()
    assert e.cache_get("MusicBrainz", "mbid", "beck") == "mbid:beck", "once only"


def test_an_unanswered_check_waits_for_next_time(app):
    import radio
    e = app.engine
    radio._set_meta(radio.TAGS_KEY, {"beck": [["audiobook", 100]]})
    radio._set_meta(e.MB_RADIO_CHECK_KEY, {"beck": "mbid:rufus beck"})
    app.web.down.add("listenbrainz")
    assert radio.check_kept_names() == [] and "beck" in radio._meta(radio.TAGS_KEY, {})
    app.web.down.discard("listenbrainz")
    assert radio.check_kept_names() == ["beck"]
