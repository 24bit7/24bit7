"""
Reset to Factory Settings and Restore From a Reset (Ben, 3 Dec 2026, "perfect", mockups/factory_reset.html
version 4). A reset saves a profile (2026-12-03-backup), moves the .env and database into
backups\\before-reset-<date>, starts afresh as a first install and copies back the parts ticked: Keys and
Connections, Devices, Zones, Multiroom and Start-up, Keyboard Shortcuts, Language and Theme, Cache and Radio's
Genres. Restore brings any part back from that copy, Playlists, Radio's edits, Hidden Tracks and Discover included.
Both happen at the next start (reset.apply_pending), as loading a profile does.
"""
import json
import os
import sqlite3
from datetime import datetime

ECHO = "amzn1.ask.device.ECHO"


def lived_in(app):
    """A 24bit7 that has been used: a playlist of your own, shortcuts, a device, a cache, history, a hidden track."""
    import buttons
    import tray
    app.set_env(THEME="dark", HOTKEY_SHUFFLE_ARTIST="Ctrl+Alt+1", MULTIROOM_ENABLED="1", HIDDEN_ZONES="Kitchen",
                UI_LANGUAGE="de")
    mine = buttons.add("Mine", "artists")
    items = buttons.load()
    for b in items:
        if b["id"] == mine["id"]:
            b["shortcut"] = "Ctrl+Alt+M"
        if b.get("standard") == "artists":
            b["shortcut"] = "Ctrl+Alt+S"
    buttons.save(items)
    app.voice._hear_device(ECHO)
    app.voice.update_device(ECHO, name="Kitchen Echo", zone="Kitchen")
    import devices
    devices.set_use(ECHO, "songs_by", mine["id"])
    app.engine.cache_put("Deezer", "similar", "air|20", ["Zero 7", "Moby"])
    con = app.engine.db()
    con.execute("UPDATE voice_devices SET sources=? WHERE device_id=?", ('{"AI_MODERATOR": "1"}', ECHO))
    con.execute("INSERT INTO sessions (started_at, mode, seed_artist) VALUES ('2026-12-02 20:00', 'similar', 'Air')")
    import hidden
    hidden._table().execute("INSERT INTO hidden_tracks (key, seconds, state) VALUES ('123', 30, 'cut')")
    con.commit()
    tray.set_startup(True)
    return mine


def env(app):
    from settings_gui import read_env
    return read_env()


def names(buttons):
    return [b["name"] for b in buttons.load()]


def count(app, table):
    return app.engine.db().execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_a_reset_keeps_what_is_ticked_and_starts_the_rest_afresh(app):
    import buttons
    import devices
    import profiles
    import reset
    import tray
    lived_in(app)
    today = datetime.now().strftime("%Y-%m-%d")
    profile = reset.queue_reset(["keys", "devices", "cache"])
    assert profile == f"{today}-backup" and profiles.exists(profile)
    assert not profiles.in_switch(profile), "Switch Profiles never lands on it"
    assert os.path.isfile(reset.PENDING)
    app.engine.FIRST_RUN = False
    line = reset.apply_pending()   # the next start
    assert not os.path.isfile(reset.PENDING), "once only"
    assert profile in line and "before-reset-" + today in line, line
    folder = os.path.join(reset.BACKUPS, "before-reset-" + today)
    assert os.path.isfile(os.path.join(folder, ".env")) and os.path.isfile(os.path.join(folder, "24bit7.db"))
    assert app.engine.FIRST_RUN, "a first start: the welcome shows"
    now = env(app)
    assert now["LASTFM_API_KEY"] == "test-lastfm" and now["VOICE_KEY"] == "test-voice-key", "keys kept"
    assert now.get("THEME") == "light" and now.get("UI_LANGUAGE", "") in ("", "en"), now
    assert "HOTKEY_SHUFFLE_ARTIST" not in now and now.get("MULTIROOM_ENABLED", "0") in ("", "0"), now
    assert app.engine.THEME == "light", "the running settings read afresh"
    assert "Mine" not in names(buttons) and buttons.standard("artists") is not None, "the shipped playlists"
    assert not buttons.standard("artists").get("shortcut"), "shortcuts weren't kept"
    assert app.engine.cache_get("Deezer", "similar", "air|20"), "cache kept"
    assert [d[1] for d in app.voice.devices()] == ["Kitchen Echo"], "devices kept"
    assert devices.use_of(ECHO, "songs_by") == devices.OWN, "its Use went with the playlists"
    legacy = app.engine.db().execute("SELECT sources FROM voice_devices").fetchone()[0]
    assert legacy is None, "pre-1.30 device settings never carried: they'd become playlists again"
    assert count(app, "sessions") == 0 and count(app, "hidden_tracks") == 0, "history and hidden tracks start afresh"
    assert tray.startup_command() is None, "Start with Windows goes with Zones, Multiroom and Start-up"


def test_shortcuts_kept_stay_on_the_shipped_playlists_that_come_back(app):
    import buttons
    import reset
    lived_in(app)
    reset.queue_reset(["shortcuts", "look"])
    reset.apply_pending()
    assert buttons.standard("artists")["shortcut"] == "Ctrl+Alt+S", "a remote's button still works"
    assert env(app)["HOTKEY_SHUFFLE_ARTIST"] == "Ctrl+Alt+1" and env(app)["THEME"] == "dark"
    assert "Mine" not in names(buttons)


def test_reset_everything_then_restore_brings_it_all_back(app):
    import buttons
    import devices
    import reset
    import tray
    mine = lived_in(app)
    reset.queue_reset([])
    reset.apply_pending()
    assert "Mine" not in names(buttons) and not app.voice.devices()
    assert env(app).get("LASTFM_API_KEY", "") == "" and app.engine.cache_get("Deezer", "similar", "air|20") is None
    [(folder, manifest)] = reset.resets()
    assert manifest["startup"] is True and reset.label(manifest).endswith(manifest["at"][-5:])
    reset.queue_restore(folder, reset.PARTS)
    line = reset.apply_pending()
    assert "Restored" in line and "before-restore-" in line, line
    assert "Mine" in names(buttons) and buttons.get(mine["id"])["shortcut"] == "Ctrl+Alt+M"
    assert devices.use_of(ECHO, "songs_by") == mine["id"], "the device's Use back with the playlists"
    now = env(app)
    assert now["LASTFM_API_KEY"] == "test-lastfm" and now["THEME"] == "dark" and now["HIDDEN_ZONES"] == "Kitchen"
    assert app.engine.cache_get("Deezer", "similar", "air|20")
    assert count(app, "sessions") == 1 and count(app, "hidden_tracks") == 1
    assert tray.startup_command() is not None, "Start with Windows as it was"


def test_restore_brings_back_only_what_is_ticked(app):
    import buttons
    import reset
    lived_in(app)
    reset.queue_reset(["keys"])
    reset.apply_pending()
    buttons.add("New Since", "tracks")
    [(folder, _m)] = reset.resets()
    reset.queue_restore(folder, ["history", "look"])
    reset.apply_pending()
    assert count(app, "sessions") == 1 and env(app)["THEME"] == "dark"
    assert "New Since" in names(buttons) and "Mine" not in names(buttons), "playlists left as they are now"
    assert count(app, "hidden_tracks") == 0


def test_every_setting_belongs_to_one_part(app):
    import reset
    import settings_gui
    assert all(reset.env_part(k) == "keys" for k in settings_gui.KEY_FIELDS)
    assert reset.env_part("MULTIROOM_LEADER") == "zones" and reset.env_part("HOTKEY_PROFILE_DJ") == "shortcuts"
    assert reset.env_part("UI_LANGUAGE") == "look" and reset.env_part("SIMILAR_SOURCES") == "playlists"
    assert reset.meta_part("radio_tags") == "cache" and reset.meta_part("radio_names") == "radio"
    assert reset.meta_part("buttons") == "playlists" and reset.meta_part("copy_devices") == "devices"
    assert set(reset.NAMES) == set(reset.PARTS)


def test_a_second_reset_the_same_day_gets_its_own_names(app):
    import profiles
    import reset
    lived_in(app)
    first = reset.queue_reset([])
    reset.apply_pending()
    second = reset.queue_reset([])
    reset.apply_pending()
    assert second == first + "-2" and profiles.exists(first) and profiles.exists(second)
    assert len(reset.resets()) == 2
