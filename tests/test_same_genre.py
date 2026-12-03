"""
Same Genre and Genre Families (Ben, 3 Dec 2026). The filter keeps a build to the seed's own Genre tag, or to that
and the genres in its families. It goes by each song's own tag; a song with no tag is left out and counted apart.
A genre can be in several families, and families don't chain. No seed genre: a line saying so, and nothing left
out. Families are kept in the database and travel in a profile.
"""

SEED = ("The Beatles", "Here Comes The Sun")


def tag_genres(app):
    """The seed is Trip-Hop; the others by key: Trip-Hop, Downtempo, Rock/Pop, or untagged."""
    seed_key = app.jriver.key_of(*SEED)
    for k, row in app.jriver.by_key.items():
        n = int(k) % 4
        row["Genre"] = "Trip-Hop" if k == seed_key else (
            "Trip-Hop" if n == 0 else "Downtempo; Chillout" if n == 1 else "Rock/Pop" if n == 2 else "")
    import library
    library.load()
    return seed_key


def build(app, kind="artists", **env):
    app.set_env(**env)
    app.engine.load_settings()
    r = app.Lines()
    seed = app.engine.typed_seed_info(*SEED)
    if kind == "artists":
        app.engine.create_similar_playlist(report=r, seed_info=seed)
    else:
        app.engine.create_similar_tracks_playlist(report=r, seed_info=seed)
    return r, app.jriver.zone("Speakers").playlist


def test_only_the_seeds_genre_keeps_to_it_and_says_what_went(app):
    seed_key = tag_genres(app)
    r, sent = build(app, SAME_GENRE_ARTISTS="genre")
    assert r.has("Same Genre: Trip-Hop only."), r.text()
    rows = app.jriver.by_key
    others = [k for k in sent if k != seed_key]
    assert others, r.text()
    assert all(rows[k]["Genre"] == "Trip-Hop" for k in others), [rows[k]["Genre"] for k in others]
    assert r.has("Same Genre left out"), r.text()


def test_off_leaves_every_genre_in(app):
    tag_genres(app)
    r, sent = build(app, SAME_GENRE_ARTISTS="off")
    assert not r.has("Same Genre"), r.text()
    assert {app.jriver.by_key[k]["Genre"] for k in sent} - {"Trip-Hop"}, "other genres play with it off"


def test_family_widens_it_and_a_song_with_two_genres_counts(app):
    import genres
    seed_key = tag_genres(app)
    genres.save([genres.new("Chill", ["Trip-Hop", "Downtempo", "Lounge"])])
    r, sent = build(app, kind="tracks", SAME_GENRE_TRACKS="family")
    assert r.has("Same Genre: Trip-Hop, and its family Chill (Downtempo, Lounge)."), r.text()
    kept = {app.jriver.by_key[k]["Genre"] for k in sent if k != seed_key}
    assert kept and kept <= {"Trip-Hop", "Downtempo; Chillout"}, kept


def test_family_with_no_family_yet_says_so(app):
    tag_genres(app)
    r, _ = build(app, SAME_GENRE_ARTISTS="family")
    assert r.has("Same Genre: Trip-Hop only, as it's in no Genre Family yet."), r.text()


def test_no_seed_genre_means_not_in_effect(app):
    tag_genres(app)
    app.jriver.by_key[app.jriver.key_of(*SEED)]["Genre"] = ""
    import library
    library.load()
    r, sent = build(app, SAME_GENRE_ARTISTS="genre")
    assert r.has("Note: Same Genre isn't in effect, as the seed track has no Genre tag."), r.text()
    assert {app.jriver.by_key[k]["Genre"] for k in sent} & {"Rock/Pop"}, "nothing left out"


def test_several_families_and_no_chaining(app):
    import genres
    items = [genres.new("Chill", ["Trip-Hop", "Downtempo"]), genres.new("Ambient", ["Downtempo", "Ambient"])]
    keep, used = genres.allowed(["trip-hop"], "family", items)
    assert keep == {"trip-hop", "downtempo"}, "Ambient is Downtempo's family, not Trip-Hop's"
    keep, used = genres.allowed(["Downtempo"], "family", items)
    assert keep == {"downtempo", "trip-hop", "ambient"} and [f["name"] for f in used] == ["Chill", "Ambient"]
    assert genres.allowed(["Trip-Hop"], "genre", items)[0] == {"trip-hop"}


def test_families_are_kept_and_in_a_profile(app):
    import genres
    import profiles
    genres.save([genres.new(" Heavy ", ["Industrial", "Grunge", "grunge"])])
    assert genres.load()[0]["name"] == "Heavy" and genres.load()[0]["genres"] == ["Industrial", "Grunge"]
    assert "genre_families" in profiles.META_KEYS


def test_library_genres_counts_each_of_a_tracks_genres(app):
    import genres
    tag_genres(app)
    counts = dict(genres.library_genres())
    assert counts["Trip-Hop"] >= 1 and counts["Downtempo"] == counts["Chillout"] >= 1
    assert "" not in counts


def test_a_stack_shares_it(app):
    import buttons
    assert ("SAME_GENRE_{G}", [], "on") in buttons.STACK_FAMILIES
    assert "SAME_GENRE_ARTISTS" in buttons.KIND_KEYS["artists"] and "SAME_GENRE_TRACKS" in buttons.KIND_KEYS["tracks"]
