"""
A source's Source row (Ben, 1 Dec 2026: "a dropdown instead of a checkbox system"). One source is picked from a
list, each with a line under its name saying what it gives; Several Sources shows the ticks and Must agree as
before. Deezer Radio is one of Artist Matching's sources, and on its own a build takes its songs as they come.
A source that can't be asked for want of its key is grey in the list, with what it needs. Opens Settings.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button


def ticked(p, group="SIMILAR_SOURCES"):
    return sorted(code for code, v in p.vars[group].items() if v.get())


def saved(name="Similar Artists", key="SIMILAR_SOURCES"):
    import buttons
    b = next(b for b in buttons.load() if b["name"] == name)
    return sorted(x for x in buttons.configs(b)[0]["settings"].get(key, "").split(",") if x)


def choice(p):
    return p.source_shown.get().split("   ")[0]


def test_one_source_is_picked_from_the_list_and_several_shows_the_ticks(app, ui):
    p = pick_button(ui, "Similar Artists")
    frame, agree = p.source_ticks["SIMILAR_SOURCES"], p.agree_cb.master
    assert len(ticked(p)) > 1 and choice(p) == "Several Sources", "the fake world starts on three sources"
    assert frame.winfo_manager() and agree.winfo_manager(), "several: the ticks and Must agree show"
    p.source_pick("deezer_radio")
    ui.pump(0.3)
    assert ticked(p) == ["deezer_radio"] and saved() == ["deezer_radio"] and choice(p) == "Deezer Radio"
    assert not frame.winfo_manager() and not agree.winfo_manager(), "one source: no ticks, nothing to agree"
    p.source_pick("deezer")
    ui.pump(0.3)
    assert ticked(p) == ["deezer"] and saved() == ["deezer"] and choice(p) == "Deezer"
    p.source_pick("several")
    ui.pump(0.3)
    assert choice(p) == "Several Sources" and frame.winfo_manager() and saved() == ["deezer"], "the ticks as they were"
    p.vars["SIMILAR_SOURCES"]["deezer_radio"].set(True)
    p.vars["SIMILAR_SOURCES"]["listenbrainz"].set(True)
    p.save()
    ui.pump(0.3)
    assert saved() == ["deezer", "deezer_radio", "listenbrainz"], "Deezer Radio ticks beside the others: its artists join the blend"
    assert "LISTENBRAINZ_ALGORITHM" not in p.vars, "ListenBrainz Recent has gone, and its box with it"
    p = pick_button(ui, "Similar Artists")   # the page built again reads what's saved
    assert choice(p) == "Several Sources"
    assert not ui.errors, ui.errors[0]


def test_the_list_says_what_each_source_gives_and_greys_one_without_its_key(app, ui):
    import settings_gui
    p = pick_button(ui, "Similar Artists")
    items = {code: (name, line, how) for code, name, line, how in
             ui.settings._source_items("artists", settings_gui.SIMILAR_SOURCE_NAMES, "similar")}
    assert list(items) == ["deezer", "deezer_radio", "listenbrainz", "youtube", "ai", "tidal", "lastfm", "several"]
    assert items["deezer"] == ("Deezer", "Up to twenty related artists. The closest free match to Last.fm.", "")
    assert items["deezer_radio"][1].startswith("Songs from the artist's radio")
    assert items["ai"][2] == "ai" and items["several"][2] == "rule"
    assert items["tidal"][2] == "off" and items["tidal"][1].startswith("Needs a Client ID and Secret"), \
        "the fake world has no Tidal keys: greyed, with what it needs"
    p.source_open()
    ui.pump(0.3)
    pop = p.source_list
    assert pop.open and list(pop.rows) == list(items)
    assert pop.rows["tidal"].off and pop.rows["tidal"].line_label.cget("text").startswith("Needs a Client ID")
    pop.pick("tidal")
    ui.pump(0.2)
    assert pop.open and "tidal" not in ticked(p), "a greyed source can't be picked"
    pop.pick("listenbrainz")
    ui.pump(0.3)
    assert not pop.open and ticked(p) == ["listenbrainz"] and choice(p) == "ListenBrainz"
    p.source_open()
    ui.pump(0.2)
    p.source_open()   # a second click on the box closes the list
    ui.pump(0.2)
    assert not p.source_list.open
    assert not ui.errors, ui.errors[0]


def test_each_kind_offers_its_own_sources(app, ui):
    import settings_gui
    s = ui.settings
    for names in (settings_gui.SOURCE_NAMES, settings_gui.TOP_SOURCE_NAMES, settings_gui.TRACK_SOURCE_NAMES,
                  settings_gui.DRIFT_ARTIST_SOURCE_NAMES):
        assert "deezer_radio" not in [code for code, _ in names], "Deezer Radio is Artist Matching's alone"
    tracks = [code for code, *_ in s._source_items("tracks", settings_gui.TRACK_SOURCE_NAMES, "similar")]
    assert tracks == ["listenbrainz", "youtube", "ai", "tidal", "lastfm", "several"], "Deezer has no radio for a track"
    top = {code: how for code, _n, _l, how in s._source_items("top", settings_gui.TOP_SOURCE_NAMES, "top")}
    assert list(top) == ["deezer", "listenbrainz", "ai", "tidal", "lastfm", "several"]
    p = pick_button(ui, "Similar Tracks")
    assert "deezer_radio" not in p.vars["SIMILAR_TRACK_SOURCES"]
    p.source_pick("youtube")
    ui.pump(0.3)
    assert saved("Similar Tracks", "SIMILAR_TRACK_SOURCES") == ["youtube"] and choice(p) == "YouTube"
    assert not p.track_agree_cb.master.winfo_manager()
    p = pick_button(ui, "Artist's Top Tracks")
    p.source_pick("deezer")
    ui.pump(0.3)
    assert saved("Artist's Top Tracks", "TOP_TRACK_SOURCES") == ["deezer"] and choice(p) == "Deezer"
    assert not ui.errors, ui.errors[0]


def test_a_stacks_tab_takes_its_sources_name(app, ui):
    import buttons
    s = ui.settings
    b = buttons.add("Pair", "artists")
    buttons.add_config(b["id"], "artists")
    pick_button(ui, "Pair")
    ui.pump(0.3)
    pages = s._button_pages
    pages[0].source_pick("deezer")
    pages[1].source_pick("deezer_radio")
    ui.pump(0.3)
    assert [tab.cget("text") for tab in s._source_pane._tabs] == ["Deezer", "Deezer Radio"], "named by source, as they change"
    pages[1].source_pick("deezer")
    ui.pump(0.3)
    assert [tab.cget("text") for tab in s._source_pane._tabs] == ["Deezer", "Deezer 2"], "a name that comes again is numbered"
    assert not ui.errors, ui.errors[0]


def test_source_info_says_what_the_source_is_like_for_this_kind(app, ui):
    import source_info
    s = ui.settings
    p = pick_button(ui, "Similar Artists")
    p.source_pick("deezer_radio")
    ui.pump(0.3)
    assert p.source_info.cget("text") == "Source Info"
    assert p.source_info.winfo_rootx() > p.source_button.winfo_rootx() + 200, "at the right of the Source row"
    win = p.source_info_open()
    ui.pump(0.2)
    assert win.title_label.cget("text") == "Deezer Radio for Artist Matching"
    assert list(win.fields) == ["Gives", "Good at", "Watch for", "Needs"]
    assert win.fields["Gives"].cget("text").startswith("Songs, not artists")
    assert "It knows the artist, not the song." in win.fields["Watch for"].cget("text"), "every artist-only source says so"
    assert win.fields["Needs"].cget("text") == "Nothing."
    p.source_pick("several")
    again = p.source_info_open()
    ui.pump(0.2)
    assert not win.winfo_exists() and again.title_label.cget("text") == "Several Sources for Artist Matching", "one at a time"
    again.destroy()
    p = pick_button(ui, "Similar Tracks")
    p.source_pick("listenbrainz")
    win = p.source_info_open()
    ui.pump(0.2)
    assert win.title_label.cget("text") == "ListenBrainz for Track Matching"
    assert "about one song in five" in win.fields["Watch for"].cget("text")
    win.destroy()
    p = pick_button(ui, "AI Playlist")
    win = p.source_info_open()
    ui.pump(0.2)
    assert win.title_label.cget("text") == "AI for AI Playlist"
    win.destroy()
    # every source a kind offers has its note
    import settings_gui
    for kind, names, purpose in (("artists", settings_gui.SIMILAR_SOURCE_NAMES, "similar"),
                                 ("tracks", settings_gui.TRACK_SOURCE_NAMES, "similar"), ("top", settings_gui.TOP_SOURCE_NAMES, "top")):
        for code, *_ in s._source_items(kind, names, purpose):
            assert len(source_info.note(kind, code)) == 4, (kind, code)
    assert not ui.errors, ui.errors[0]
