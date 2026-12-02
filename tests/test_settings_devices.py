"""
The Devices box (Ben, 2 Nov 2026), on a Devices tab of its own since 5 Nov 2026, with the same page as
Playlist Settings: a tab per Alexa device; Plays to, Remove and Enable Switch To; four phrase rows, each
saying what the phrase uses. Since 2 Dec 2026 ("Yes, as drawn"): a row opens the device's page, "Use: [Own
Settings]" on its first row with Reset to Default beside it; Use on one of your playlists or another device's
settings hides the page. The Zones section stays under Other and Voice Commands keeps the switch timing.
"""

import tkinter as tk

from test_gui import ui, KITCHEN, LOUNGE  # noqa: F401  (the GUI fixture)
from test_settings_buttons import walk, labels, settings_pane, tab_titles, page_named


def box_page(ui, device_id=KITCHEN):
    page_named(ui, "Devices")
    s = ui.settings
    s._buttons_refresh()
    s._device_pick(device_id)
    ui.pump(0.3)
    return s


def row_texts(s):
    return [row.text for _phrase, row, _use, _shown in s._device_rows]


def test_the_box_lists_the_devices_as_tabs_each_phrase_on_its_own_settings(app, ui):
    s = box_page(ui)
    titles = tab_titles(settings_pane(ui))
    assert "Playlist Settings" in titles and "Devices" in titles and "Zones" not in titles
    assert titles.index("Devices") == titles.index("Playlist Settings") + 1, "Devices straight after Playlist Settings"
    tabs_ = [w.cget("text") for w in walk(s._device_tabs) if isinstance(w, tk.Label)]
    assert set(tabs_) == {"Kitchen Echo", "Lounge Dot"}
    assert row_texts(s) == ["Music like: Own Settings", "Songs by: Own Settings", "Tracks like this: Own Settings",
                            "Genre: Own Settings"], "every device starts on its Own Settings (Ben, 2 Dec 2026)"
    texts = labels(s._device_head)
    assert "Plays to" in texts and "Remove" in texts and "Enable Switch To" in texts
    assert not any(x.startswith("Last heard") for x in texts), "Last heard went (Ben, 3 Nov 2026)"
    outer = labels(s._buttons_outer)
    assert "Your Playlist Buttons" in outer and "Devices" not in outer, "the Devices box left Playlist Settings"
    own = labels(s._devices_outer)
    assert "Devices" in own and "Your Playlist Buttons" not in own
    assert not any("Restore Default" in x for x in own), "Restore Default Device Playlists went (2 Dec 2026)"
    assert not ui.errors, ui.errors[0]


def test_use_picks_own_settings_a_playlist_or_another_device_with_no_chains(app, ui):
    """
    Ben, 2 Dec 2026 ("Yes, as drawn", mockups/device_use.html version 3): a row opens the device's page, headed
    "Kitchen Echo: Songs by", with "Use: [Own Settings]" where Copy Settings From was and Reset to Default beside
    it. No Name, Title in Menu or Preview. Use on a playlist or another device hides the settings and says what
    runs; the device's own are kept behind. Another device is offered only where it wouldn't make a chain.
    """
    import buttons
    import devices
    s = box_page(ui)
    s._device_rows[1][1].event_generate("<Button-1>")   # Songs by
    ui.pump(0.4)
    own = devices.own_for(KITCHEN, "songs_by")
    assert s._from_device == (KITCHEN, "songs_by") and s._button_id == own["id"], "its Own Settings, made when opened"
    assert own["name"] == "Kitchen Echo: Songs by" and own["kind"] == "top"
    assert [row.chosen for _p, row, _u, _s in s._device_rows] == [False, True, False, False], "the clicked row is outlined"
    strip = labels(s._device_strip)
    assert "Kitchen Echo: Songs by" in strip and "Use" in strip and "Reset to Default" in strip, strip
    assert s._device_use_button.cget("text").startswith("Own Settings")
    assert s._button_page is not None, "its settings show below"
    assert not s._name_box.winfo_ismapped(), "no Name or Title in Menu on a device's page"
    assert s._preview is None and s._preview_frame is None, "no Preview on a device's page"
    assert own["name"] not in s._button_names(), "not in the buttons list"
    items = s._device_use_items(KITCHEN, "songs_by")
    codes = [code for code, _n, _l, _h in items]
    assert codes[0] == devices.OWN and "@" + LOUNGE in codes
    assert own["id"] not in codes, "a device's own settings aren't one of your playlists"
    lounge = next(i for i in items if i[0] == "@" + LOUNGE)
    assert lounge[1] == "Lounge Dot settings" and lounge[3] != "off"
    # one of your playlists, as it is
    consensus = next(b for b in buttons.load() if b["name"] == "Consensus")
    s._device_use_open()
    ui.pump(0.2)
    s._device_use_pick(consensus["id"])
    ui.pump(0.4)
    assert devices.playlist_for(KITCHEN, "songs_by")["id"] == consensus["id"]
    assert row_texts(s)[1] == "Songs by: Consensus"
    assert s._device_use_button.cget("text").startswith("Consensus") and s._device_reset_link is None
    assert any(x.startswith("Runs Consensus as it is.") for x in labels(s._device_strip)), labels(s._device_strip)
    assert s._button_page is None, "the settings hide; the device's own are kept"
    assert buttons.get(own["id"]) is not None
    # another device's settings
    s._device_use_pick("@" + LOUNGE)
    ui.pump(0.4)
    assert row_texts(s)[1] == "Songs by: Lounge Dot settings"
    assert devices.playlist_for(KITCHEN, "songs_by")["id"] == devices.own_for(LOUNGE, "songs_by")["id"]
    back = next(i for i in s._device_use_items(LOUNGE, "songs_by") if i[0] == "@" + KITCHEN)
    assert back[3] == "off", "the Kitchen Echo follows the Lounge Dot, so the Lounge Dot can't follow it"
    assert not devices.set_use(LOUNGE, "songs_by", "@" + KITCHEN)
    # back to its own: the settings it had
    s._device_use_pick(devices.OWN)
    ui.pump(0.4)
    assert s._button_id == own["id"] and s._button_page is not None and row_texts(s)[1] == "Songs by: Own Settings"
    page_named(ui, "Playlist Settings")
    assert s._from_device is None and s._device_strip is None, "Playlist Settings leaves the device's page"
    assert not any(row.chosen for _p, row, _u, _s in s._device_rows), "no device row outlined"
    assert not ui.errors, ui.errors[0]


def test_reset_to_default_asks_then_puts_the_shipped_settings_back(app, ui, monkeypatch):
    import buttons
    import devices
    from tkinter import messagebox
    s = box_page(ui)
    s._device_slot_page(KITCHEN, "music_like")
    ui.pump(0.3)
    own = devices.own_for(KITCHEN, "music_like")
    buttons.set_config_kind(own["id"], 0, "tracks")
    asked = []
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: asked.append(a[1]) or False)
    s._device_reset_link.event_generate("<Button-1>")
    ui.pump(0.3)
    assert asked and "can't be undone" in asked[0] and buttons.get(own["id"])["kind"] == "tracks", "a no keeps them"
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    s._device_reset(KITCHEN, "music_like")
    ui.pump(0.4)
    back = buttons.get(own["id"])
    assert back["kind"] == "artists" and back["settings"] == buttons.ship(dict(back))["settings"]
    assert s._from_device == (KITCHEN, "music_like") and s._button_id == own["id"]
    assert not ui.errors, ui.errors[0]


def test_devices_is_a_tab_of_its_own_and_each_tab_keeps_its_page(app, ui):
    """Ben, 5 Nov 2026: Settings > Playlist Settings split in two. Each tab is the old one minus the other box,
    the same page on the right of both. The page is built on whichever tab is showing; each remembers its own."""
    import buttons
    s = ui.settings
    page_named(ui, "Playlist Settings")
    chosen = buttons.standard("tracks")["id"]
    s._pick_button(chosen)
    ui.pump(0.3)
    assert s._button_right is s._list_right and s._name_box.winfo_ismapped()
    assert not s._device_right.winfo_children(), "nothing built on the hidden tab"
    page_named(ui, "Devices")
    assert s._button_right is s._device_right and not s._list_right.winfo_children()
    assert s._from_device == (KITCHEN, "music_like"), "the chosen device's first phrase opens"
    assert s._device_strip is not None and s._device_strip.winfo_ismapped(), "Use on its first row"
    s._device_rows[2][1].event_generate("<Button-1>")   # Tracks like this
    ui.pump(0.4)
    assert s._from_device == (KITCHEN, "tracks_like")
    page_named(ui, "Playlist Settings")
    assert s._button_right is s._list_right and s._from_device is None and s._device_strip is None
    assert s._button_id == chosen, "back on Playlist Settings, the playlist chosen there"
    assert [r for r in s._button_rows if r[0] == chosen][0][1].chosen
    page_named(ui, "Devices")
    assert s._from_device == (KITCHEN, "tracks_like"), "back on Devices, the row opened there"
    s.show_playlist(buttons.standard("top")["id"])   # the Play tab's cog, from the Devices tab
    ui.pump(0.4)
    assert s._button_right is s._list_right and s._from_device is None
    assert s._button_id == buttons.standard("top")["id"] and s._name_box.winfo_ismapped()
    assert not ui.errors, ui.errors[0]


def test_zone_switch_rename_and_remove_live_in_the_box(app, ui, monkeypatch):
    import buttons
    import devices
    import tabs
    s = box_page(ui)
    s._device_zone_cb.set("Sonos")
    s._device_zone_cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.4)
    assert dict((d[0], d[2]) for d in app.voice.devices())[KITCHEN] == "Sonos"
    assert "disabled" not in s._device_switch.state()
    s._device_switch.invoke()
    ui.pump(0.2)
    assert "Sonos" in app.voice.switch_unticked()
    own = devices.own_for(KITCHEN, "tracks_like")
    monkeypatch.setattr(tabs, "ask_name", lambda *a, **k: "Kitchen Dot")
    s._device_rename(KITCHEN, "Kitchen Echo")
    ui.pump(0.3)
    assert dict((d[0], d[1]) for d in app.voice.devices())[KITCHEN] == "Kitchen Dot"
    assert "Kitchen Dot" in [w.cget("text") for w in walk(s._device_tabs) if isinstance(w, tk.Label)]
    assert buttons.get(own["id"])["name"] == "Kitchen Dot: Tracks like this", "its own settings follow the new name"
    from tkinter import messagebox
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    s._device_remove()
    ui.pump(0.3)
    assert KITCHEN not in [d[0] for d in app.voice.devices()] and KITCHEN not in devices.load()
    assert buttons.of_device(KITCHEN) == [], "its own settings went with it"
    assert s._device_id == LOUNGE and s._from_device == (LOUNGE, "music_like"), "the next device's page opens"
    assert not ui.errors, ui.errors[0]


def test_deleting_a_playlist_a_device_uses_says_where_it_goes_back_to(app, ui, monkeypatch):
    """Ben, 2 Dec 2026: deleting a used playlist sends those phrases back to their Own Settings, and the question says so."""
    import buttons
    import devices
    from tkinter import messagebox
    s = ui.settings
    page_named(ui, "Playlist Settings")
    consensus = next(b for b in buttons.load() if b["name"] == "Consensus")
    assert devices.set_use(KITCHEN, "music_like", consensus["id"])
    s._pick_button(consensus["id"])
    ui.pump(0.3)
    asked = []
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: asked.append(a[1]) or True)
    s._button_remove()
    ui.pump(0.3)
    assert asked and 'Kitchen Echo\'s "Music like" goes back to its Own Settings.' in asked[0], asked
    assert buttons.get(consensus["id"]) is None and devices.use_of(KITCHEN, "music_like") == devices.OWN
    assert not ui.errors, ui.errors[0]


def test_zones_are_back_under_other_and_voice_keeps_the_timing(app, ui):
    import settings_gui
    other = page_named(ui, "Other")
    ui.pump(0.8)
    texts = labels(other)
    assert "Follow JRiver's active zone" in texts and "Speakers" in texts and "Kitchen" in texts, texts[:40]
    s = ui.settings
    s.zone_vars["Kitchen"].set(False)
    s._save_zone_settings()
    ui.pump(0.2)
    assert settings_gui.read_env().get("HIDDEN_ZONES") == "Kitchen"
    voice = page_named(ui, "Voice Commands")
    texts = labels(voice)
    assert "Switch Timing Adjustment" in texts and "Enable Switch To" not in texts and "Last heard" not in texts
    assert not ui.errors, ui.errors[0]
