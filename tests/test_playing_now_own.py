"""
Each playlist's own Playing Now figures (Ben, 3 Dec 2026: "I didn't realise it was universal, I don't think it
should be"). They were one set in .env, shown only on the standard playlist's page, so a copy had no Playing Now
line. Now they're kept in each source of each playlist, a build reads its playlist's, .env's old set stands in
where a playlist has none, and the upgrade copies that set into every playlist once so no build changes.
"""

import json


def test_a_build_reads_its_playlists_figures_over_env(app):
    e = app.engine
    app.set_env(PN_SAMPLE_ARTISTS="6", PN_SAMPLE_TRACKS="6")
    e.use_profile({"PN_SAMPLE_ARTISTS": "2", "PN_SAMPLE_TRACKS": "3", "PN_SIMILAR_ARTIST_TRACK_LIMIT": "0"})
    try:
        figs = e.playing_now_artist_figures()
        assert figs["PN_SAMPLE_ARTISTS"] == 2 and figs["PN_SIMILAR_ARTIST_TRACK_LIMIT"] is False
        assert e.playing_now_track_figures()["PN_SAMPLE_TRACKS"] == 3
    finally:
        e.use_profile(None)
    assert e.playing_now_artist_figures()["PN_SAMPLE_ARTISTS"] == 6, "a playlist with none: .env's set"


def test_they_belong_to_each_kind(app):
    import buttons
    for key in ("PN_SAMPLE_ARTISTS", "PN_ARTISTS_PER_SAMPLE", "PN_SIMILAR_ARTIST_TRACK_LIMIT"):
        assert key in buttons.KIND_KEYS["artists"] and key in app.engine.PROFILE_KEYS["playlist"], key
    for key in ("PN_SAMPLE_TRACKS", "PN_TRACKS_PER_SAMPLE", "PN_SIMILAR_TRACK_PER_ARTIST"):
        assert key in buttons.KIND_KEYS["tracks"] and key in app.engine.PROFILE_KEYS["playlist"], key


def test_a_copy_keeps_its_own(app):
    import buttons
    std = buttons.standard("artists")
    buttons.set_settings(std["id"], {"PN_ARTISTS_PER_SAMPLE": "9"})
    copy = buttons.duplicate(std["id"])
    assert copy["settings"]["PN_ARTISTS_PER_SAMPLE"] == "9"


def test_the_upgrade_copies_envs_set_into_every_playlist_once(app):
    import buttons
    con = app.engine.db()
    items = buttons.load()
    mine = buttons.add("Sunday", "artists")
    items = buttons.load()
    for b in items:
        for s in [b.get("settings") or {}] + [c.get("settings") or {} for c in b.get("configs") or []]:
            for key in list(s):
                if key.startswith("PN_"):
                    del s[key]
    phone = next((b for b in items if b["kind"] == "artists"), None)
    phone = dict(phone, id="phone1", name="Phone", device="d1", settings={})
    items.append(phone)
    buttons.save(items)
    con.execute("DELETE FROM meta WHERE key=?", (buttons.PN_OWN_KEY,))
    con.commit()
    app.set_env(PN_SAMPLE_ARTISTS="7", PN_TRACKS_PER_SAMPLE="4")
    buttons.load()
    by = {b["id"]: b for b in buttons.load()}
    assert by[mine["id"]]["settings"]["PN_SAMPLE_ARTISTS"] == "7", "a playlist of your own gets the set it used"
    tracks = buttons.standard("tracks")
    assert all(c["settings"]["PN_TRACKS_PER_SAMPLE"] == "4" for c in buttons.configs(tracks)), "every source of a stack"
    assert "PN_SAMPLE_ARTISTS" not in by["phone1"]["settings"], "a device's playlist never seeds from Playing Now"
    buttons.set_settings(mine["id"], {"PN_SAMPLE_ARTISTS": "2"})
    app.set_env(PN_SAMPLE_ARTISTS="9")
    buttons.load()
    assert buttons.get(mine["id"])["settings"]["PN_SAMPLE_ARTISTS"] == "2", "once only"


def test_shipped_track_matching_tabs_take_half_each(app):
    import buttons
    b = buttons.blank("Tracks", "tracks")
    buttons.ship_tracks(b)
    assert [c["settings"]["PN_TRACKS_PER_SAMPLE"] for c in buttons.configs(b)] == ["3", "3"]
