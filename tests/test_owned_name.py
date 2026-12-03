"""
The console names your copy, not the source's title (Ben, 3 Dec 2026). Deezer named Morcheeba's "Cooler Heads
(Daedelus Remix)" and the line said so, though the copy queued was the album's; Ben read it as a remix creeping
in. Where the source named another version, the line gives your title and its album; the same title stays as
the source gave it.
"""


def test_a_version_the_source_named_reads_as_your_copy(app):
    import library
    key = app.jriver.key_of("The Beatles", "Here Comes The Sun")
    library.load()
    row = library.track_row(key)
    line = app.engine.owned_name("Here Comes The Sun (Daedelus Remix)", key)
    assert line == f"{row['Name']}, from {row['Album']}", line


def test_the_same_title_stays_as_the_source_gave_it(app):
    key = app.jriver.key_of("The Beatles", "Here Comes The Sun")
    assert app.engine.owned_name("here comes the sun", key) == "here comes the sun"
    assert app.engine.owned_name("Something Else", None) == "Something Else", "not found: as given"


def test_artist_matching_prints_your_copy(app, monkeypatch):
    import library
    library.load()
    real = app.engine.find_jriver_key_by_track

    def renamed(artist, title):   # every source title comes back as a remix of what you own
        key = real(artist, title.replace(" (Club Remix)", ""))
        return key
    monkeypatch.setattr(app.engine, "find_jriver_key_by_track", renamed)
    real_top = app.engine.blended_top_tracks

    def top(artist, limit=10):
        found, label = real_top(artist, limit)
        return [(title + " (Club Remix)", by) for title, by in found], label
    monkeypatch.setattr(app.engine, "blended_top_tracks", top)
    app.set_env(ADAPTIVE_ARTISTS="off")   # the sources' top tracks, not the hits
    app.engine.load_settings()
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=app.engine.typed_seed_info("The Beatles", "Here Comes The Sun"))
    found = [line for line in r if line.strip().startswith("In library:")]
    assert found, r.text()
    assert not any("(Club Remix)" in line for line in found), found
    assert all(", from " in line for line in found), found
