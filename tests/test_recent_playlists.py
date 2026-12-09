"""
Recent Playlists (sprint item 9, agreed as drawn 9 Dec 2026). A build is saved in JRiver's "24bit7 Recent" folder,
which keeps the last so many of 24bit7's own, so JRemote or Panel on a phone can play it. 24bit7 deletes only what it
saved there itself, and only while it's still in the folder. Names: the Name Starts With box, then Date, Time and
Seed as ticked. Nothing here opens a window.
"""
import time

import pytest


@pytest.fixture
def recent(app):
    import recent as module
    return module


WHEN = time.strptime("2026-12-09 10:05", "%Y-%m-%d %H:%M")


def folder(app):
    return [p for p in app.jriver.playlists if p["Path"].startswith("24bit7 Recent\\")]


def keys(app, n):
    return [r["Key"] for r in app.jriver.tracks[:n]]


def test_the_name_follows_the_box_and_the_ticks(recent):
    assert recent.name_for("Air", WHEN) == "24bit7: 2026-12-09 10:05 Air"
    assert recent.name_for("Air", WHEN, date=False) == "24bit7: 10:05 Air"
    assert recent.name_for("Air", WHEN, clock=False, with_seed=False) == "24bit7: 2026-12-09"
    assert recent.name_for("Air", WHEN, prefix="Jo") == "Jo: 2026-12-09 10:05 Air"
    assert recent.name_for("Air", WHEN, prefix="", date=False, clock=False) == "Air"
    assert recent.name_for("Air", WHEN, prefix="", date=False, clock=False, with_seed=False) == "24bit7"
    assert recent.name_for("AC\\DC", WHEN, prefix="", date=False, clock=False) == "AC-DC", "no folder made by a name"


def test_saved_in_the_folder_with_its_tracks(app, recent):
    r = app.Lines()
    name = recent.save(keys(app, 4), "Air", report=r)
    saved = folder(app)
    assert len(saved) == 1 and saved[0]["Name"] == name and saved[0]["keys"] == keys(app, 4)
    assert r.has("under Playlists > 24bit7 Recent"), r.text()


def test_only_the_last_so_many_are_kept(app, recent):
    app.set_env(RECENT_KEEP="3", RECENT_TIME="0", RECENT_DATE="0")
    names = [recent.save(keys(app, 2), f"Seed {n}", report=app.Lines()) for n in range(5)]
    assert [p["Name"] for p in folder(app)] == names[2:], "the oldest two were taken out"


def test_infinity_never_deletes(app, recent):
    app.set_env(RECENT_KEEP="inf", RECENT_TIME="0", RECENT_DATE="0")
    for n in range(14):
        recent.save(keys(app, 1), f"Seed {n}", report=app.Lines())
    assert len(folder(app)) == 14


def test_one_moved_out_of_the_folder_or_made_by_hand_is_never_deleted(app, recent):
    app.set_env(RECENT_KEEP="1", RECENT_TIME="0", RECENT_DATE="0")
    app.jriver.add_playlist("900", "Mine", "24bit7 Recent\\Mine", "Playlist", keys(app, 1))
    first = recent.save(keys(app, 1), "First", report=app.Lines())
    moved = next(p for p in app.jriver.playlists if p["Name"] == first)
    moved["Path"] = "Keepers\\" + first
    recent.save(keys(app, 1), "Second", report=app.Lines())
    recent.save(keys(app, 1), "Third", report=app.Lines())
    names = {p["Name"] for p in app.jriver.playlists}
    assert {"Mine", first, "24bit7: Third"} <= names, names
    assert "24bit7: Second" not in names


def test_two_builds_with_one_name_share_a_playlist(app, recent):
    app.set_env(RECENT_KEEP="12", RECENT_TIME="0", RECENT_DATE="0", RECENT_SEED="0")
    recent.save(keys(app, 3), "Air", report=app.Lines())
    recent.save(keys(app, 2), "Kora", report=app.Lines())
    saved = folder(app)
    assert len(saved) == 1 and saved[0]["Name"] == "24bit7" and saved[0]["keys"] == keys(app, 2)
    assert len(recent.kept()) == 1


def test_a_build_notes_what_it_sent(app):
    e = app.engine
    e.BUILD_SENT = []
    e.create_similar_playlist(report=app.Lines(), seed_info=e.typed_seed_info("The Beatles", "Here Comes The Sun"))
    z = app.jriver.zone("Speakers")
    assert e.BUILD_SENT and e.BUILD_SENT == [str(k) for k in z.playlist], "every track sent, in the order sent"


def test_save_only_plays_nothing_and_keeps_the_tracks(app):
    e = app.engine
    z = app.jriver.zone("Speakers")
    before = list(z.playlist)
    e.BUILD_SENT, e.SAVE_ONLY = [], True
    try:
        e.create_similar_playlist(report=app.Lines(), seed_info=e.typed_seed_info("The Beatles", "Here Comes The Sun"))
    finally:
        e.SAVE_ONLY = False
    assert z.playlist == before and not e.SENT_ANY, "nothing went to the zone"
    assert len(e.BUILD_SENT) > 5


def test_a_non_stop_round_is_not_the_build(app):
    e = app.engine
    e.BUILD_SENT, e.NONSTOP_APPEND = [], True
    try:
        e.note_sent(["1", "2"])
    finally:
        e.NONSTOP_APPEND = False
    assert e.BUILD_SENT == []
