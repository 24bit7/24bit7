"""
What a device's voice phrases run (Ben, 2 Dec 2026, "Yes, as drawn", mockups/device_use.html version 3).
A device's phrases are its slots: Music like, Songs by, Tracks like this and Genre. Each uses one of three
things: its Own Settings (a playlist marked with the device's id, never on the Play tab, made from how
24bit7 ships the phrase's kind, with Reset to Default), one of your playlists as it is, or another
device's Own Settings for the same phrase, with no chains. Before this a phrase ran the device's own
playlist, a playlist chosen with Copy Settings From, or the standard playlist of its kind; the upgrade
turns those into Own Settings and Use, so nothing changes what plays.
"""

import json

ECHO = "amzn1.ask.device.ECHO"
DOT = "amzn1.ask.device.DOT"
SONOS = "amzn1.ask.device.SONOS"


def hear(app, device_id=ECHO, name="Kitchen Echo", zone="Kitchen"):
    v = app.voice
    v._hear_device(device_id)
    v.update_device(device_id, name=name, zone=zone)


def by_name(buttons, name):
    return next(b for b in buttons.load() if b["name"] == name)


def test_a_new_device_runs_its_own_settings_made_from_the_shipped_defaults(app):
    import buttons
    import devices
    hear(app)
    assert [label for _p, label in devices.PHRASES] == ["Music like", "Songs by", "Tracks like this", "Genre"], "as spoken"
    assert [(phrase, use, shown) for phrase, _l, use, shown in devices.rows(ECHO)] == [
        ("music_like", devices.OWN, "Own Settings"), ("songs_by", devices.OWN, "Own Settings"),
        ("tracks_like", devices.OWN, "Own Settings"), ("play_something", devices.OWN, "Own Settings")]
    assert buttons.of_device(ECHO) == [], "nothing made until a phrase needs it"
    row = [b["name"] for b in buttons.shown()]
    own = devices.playlist_for(ECHO, "music_like")
    assert own["device"] == ECHO and own["kind"] == "artists" and own["name"] == "Kitchen Echo: Music like"
    assert own["settings"] == buttons.ship(dict(own))["settings"], "how 24bit7 ships the kind, not the standard's"
    assert devices.playlist_for(ECHO, "more_artists")["id"] == own["id"], "the intents that mean the phrase too"
    assert [b["name"] for b in buttons.shown()] == row, "never on the Play tab"
    assert devices.playlist_for(ECHO, "play_something")["kind"] == "vibe"
    assert devices.name_of(ECHO) == "Kitchen Echo" and devices.name_of("nobody") == "Device"


def test_with_no_device_to_say_whose_the_phrase_runs_the_standard_and_makes_nothing(app):
    import buttons
    import devices
    assert devices.playlist_for("", "songs_by")["standard"] == "top"
    assert devices.playlist_for("unknown device", "songs_by")["standard"] == "top"
    assert all(not b.get("device") for b in buttons.load()), "no Own Settings for a stranger"


def test_use_runs_one_of_your_playlists_as_it_is_and_says_where_it_is_used(app):
    import buttons
    import devices
    hear(app)
    consensus = by_name(buttons, "Consensus")
    assert devices.set_use(ECHO, "songs_by", consensus["id"])
    assert devices.playlist_for(ECHO, "songs_by")["id"] == consensus["id"], "any kind, for any phrase"
    assert buttons.of_device(ECHO) == [], "no copy made"
    row = next(r for r in devices.rows(ECHO) if r[0] == "songs_by")
    assert row[2:] == (consensus["id"], "Consensus")
    assert devices.used_by(consensus["id"]) == [ECHO] and devices.uses_of(consensus["id"]) == [(ECHO, "songs_by")]
    assert devices.used_line(consensus["id"]) == 'Used by Kitchen Echo for "Songs by".'
    assert devices.going_line(consensus["id"]) == ' Kitchen Echo\'s "Songs by" goes back to its Own Settings.'
    assert devices.set_use(ECHO, "music_like", consensus["id"])
    assert devices.going_line(consensus["id"]).endswith("go back to their Own Settings.")
    # refused: a device's own, Radio, a phrase that isn't one
    own = devices.own_for(ECHO, "tracks_like")
    assert not devices.set_use(ECHO, "genre_x", consensus["id"])
    assert not devices.set_use(ECHO, "tracks_like", own["id"])
    radio = next((b for b in buttons.load() if buttons.is_radio(b)), None)
    if radio is not None:
        assert not devices.set_use(ECHO, "tracks_like", radio["id"])
    # a used playlist deleted: the phrase goes back to its Own Settings
    buttons.remove(consensus["id"])
    assert devices.use_of(ECHO, "songs_by") == devices.OWN
    assert devices.playlist_for(ECHO, "songs_by")["device"] == ECHO
    assert devices.set_use(ECHO, "songs_by", devices.OWN) and devices.use_of(ECHO, "songs_by") == devices.OWN


def test_another_devices_settings_with_no_chains(app):
    import devices
    hear(app)
    hear(app, SONOS, "Sonos", "Sonos")
    hear(app, DOT, "Echo Dot", "Bedroom")
    sonos_own = devices.own_for(SONOS, "music_like")
    assert devices.set_use(ECHO, "music_like", "@" + SONOS)
    assert devices.playlist_for(ECHO, "music_like")["id"] == sonos_own["id"]
    assert next(r for r in devices.rows(ECHO) if r[0] == "music_like")[3] == "Sonos settings"
    assert devices.followers(SONOS, "music_like") == [ECHO]
    assert not devices.can_follow(ECHO, "music_like", ECHO), "not itself"
    assert not devices.set_use(DOT, "music_like", "@" + ECHO), "the Echo follows the Sonos: no chains"
    assert not devices.set_use(SONOS, "music_like", "@" + DOT), "something follows the Sonos, so it can't follow"
    assert devices.set_use(SONOS, "songs_by", "@" + DOT), "another phrase is free"
    devices.forget(SONOS)
    assert devices.use_of(ECHO, "music_like") == devices.OWN, "its follower goes back to its Own Settings"
    assert SONOS not in devices.load()


def test_reset_to_default_puts_the_own_settings_back_as_shipped(app):
    import buttons
    import devices
    hear(app)
    own = devices.own_for(ECHO, "music_like")
    buttons.set_config_kind(own["id"], 0, "tracks")
    items = buttons.load()
    next(b for b in items if b["id"] == own["id"])["subtitle"] = "Mine"
    buttons.save(items)
    changed = buttons.get(own["id"])
    assert changed["kind"] == "tracks" and changed["subtitle"] == "Mine"
    back = devices.reset_own(ECHO, "music_like")
    assert back["id"] == own["id"] and back["name"] == "Kitchen Echo: Music like", "same playlist, same name"
    assert back["kind"] == "artists" and back["subtitle"] == "" and len(back["configs"]) == 0, "Deezer Radio alone, as shipped (1.46.1)"
    assert back["settings"] == buttons.ship(dict(back))["settings"]
    assert devices.own_for(ECHO, "music_like")["id"] == own["id"]


def test_a_renamed_device_renames_its_own_settings(app):
    import devices
    hear(app)
    own = devices.own_for(ECHO, "tracks_like")
    app.voice.update_device(ECHO, name="Kitchen")
    devices.rename_own(ECHO)
    import buttons
    assert buttons.get(own["id"])["name"] == "Kitchen: Tracks like this"


def test_forget_takes_the_devices_own_settings_with_it(app):
    import buttons
    import devices
    hear(app)
    devices.own_for(ECHO, "music_like")
    devices.own_for(ECHO, "play_something")
    assert len(buttons.of_device(ECHO)) == 2
    devices.forget(ECHO)
    assert buttons.of_device(ECHO) == [] and ECHO not in devices.load()
    assert buttons.standard("vibe") is not None, "only the device's own went"


def test_the_upgrade_keeps_what_every_phrase_ran(app):
    """
    A record from before Use: a phrase that ran the device's own playlist uses its Own Settings, renamed for
    the phrase; one linked with Copy Settings From uses that playlist; one with no choice ran the standard,
    and uses it now. A device heard but never set up ran the standards too.
    """
    import buttons
    import devices
    hear(app)
    hear(app, DOT, "Echo Dot", "Bedroom")
    consensus = by_name(buttons, "Consensus")
    old_own = buttons.blank("Kitchen Echo Similar Tracks", "tracks")
    old_own["device"] = ECHO
    items = buttons.load()
    items.append(old_own)
    buttons.save(items)
    con = app.engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (devices.META_KEY, json.dumps(
        {ECHO: {"buttons": {"tracks_like": old_own["id"], "songs_by": consensus["id"]}}})))
    con.execute("DELETE FROM meta WHERE key=?", (devices.USE_KEY,))
    con.commit()
    data = devices.load()
    echo, dot = data[ECHO]["use"], data[DOT]["use"]
    assert echo["tracks_like"] == devices.OWN and buttons.get(old_own["id"])["name"] == "Kitchen Echo: Tracks like this"
    assert devices.playlist_for(ECHO, "tracks_like")["id"] == old_own["id"]
    assert echo["songs_by"] == consensus["id"]
    assert echo["music_like"] == buttons.standard("artists")["id"]
    assert echo["play_something"] == buttons.standard("vibe")["id"]
    assert dot == {phrase: buttons.standard(kind)["id"] for phrase, kind in devices.PHRASE_KINDS.items()}
    assert data[ECHO]["buttons"]["songs_by"] is None, "only the device's own is kept as its own"
    # once only: a choice made since stays
    devices.set_use(DOT, "music_like", devices.OWN)
    assert devices.load()[DOT]["use"]["music_like"] == devices.OWN


def test_the_upgrade_points_only_at_playlists_in_the_list_it_saves(app, monkeypatch):
    """
    2 Dec 2026: on the Dev copy's first start after the upgrade, every phrase that ran a standard came out
    pointing at playlists that weren't there (the house copy's standards' ids), so the devices fell back to Own
    Settings. Cause not found; the upgrade now takes the standards from the same list it saves, not a second read.
    """
    import buttons
    import devices
    hear(app)
    buttons.load()   # a fresh install's first load marks the upgrade done: clear it after
    con = app.engine.db()
    con.execute("DELETE FROM meta WHERE key=?", (devices.USE_KEY,))
    con.commit()
    monkeypatch.setattr(buttons, "standard", lambda kind: {"id": "ghost-" + kind, "kind": kind})
    use = devices.load()[ECHO]["use"]
    ids = {b["id"] for b in buttons.load()}
    assert all(v in ids for v in use.values()), use
    monkeypatch.undo()
    assert use["music_like"] == buttons.standard("artists")["id"]


def test_an_older_profile_put_back_is_upgraded_too(app):
    import buttons
    import devices
    hear(app)
    assert devices.use_of(ECHO, "music_like") == devices.OWN
    con = app.engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (devices.META_KEY, json.dumps(
        {ECHO: {"buttons": {}}})))
    con.commit()
    assert devices.load()[ECHO]["use"]["music_like"] == buttons.standard("artists")["id"]


def test_a_standard_playlists_kind_changes_and_it_becomes_an_ordinary_playlist(app):
    """Ben, 2 Dec 2026: Kind changes on every playlist, and changing it clears the Source to choose again."""
    import buttons
    similar = buttons.standard("artists")
    changed = buttons.set_config_kind(similar["id"], 0, "tracks", source="")
    assert changed["kind"] == "tracks" and changed["standard"] == ""
    assert not buttons.source_chosen({"kind": changed["kind"], "settings": changed["settings"]})
    top = buttons.standard("top")
    gone = buttons.remove_config(top["id"], 0)
    assert gone["standard"] == "" and gone["kind"] is None, "its own source can go: a blank slate"
