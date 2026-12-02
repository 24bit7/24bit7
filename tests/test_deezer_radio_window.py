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
    p = ui.settings._button_page   # Deezer Radio alone has a sentence of its own, so the page is drawn again (B6)
    frame, agree = p.source_ticks["SIMILAR_SOURCES"], p.agree_cb.master
    assert ticked(p) == ["deezer_radio"] and saved() == ["deezer_radio"] and choice(p) == "Deezer Radio"
    assert not frame.winfo_manager() and not agree.winfo_manager(), "one source: no ticks, nothing to agree"
    p.source_pick("deezer")
    ui.pump(0.3)
    p = ui.settings._button_page
    frame = p.source_ticks["SIMILAR_SOURCES"]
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
    s._source_pane.select(1)   # a source is picked on its own tab
    ui.pump(0.2)
    pages[1].source_pick("deezer_radio")
    ui.pump(0.3)
    assert [tab.cget("text") for tab in s._source_pane._tabs] == ["Deezer", "Deezer Radio"], "named by source, as they change"
    assert s._source_pane.index() == 1, "the page drawn again for Deezer Radio's sentence keeps its tab showing"
    pages = s._button_pages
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
    p = s._button_page   # drawn again for Deezer Radio's sentence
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


def test_deezer_radio_alone_has_its_own_sentence_and_the_artists_boxes_stop_at_the_sources_cap(app, ui):
    """
    B6 (Ben, 1 Dec 2026, 20:31): Deezer Radio gives songs, so its line is a number of tracks (up to fifty) and at most
    so many by one artist. Deezer's related artists stop at twenty and ListenBrainz's list is only good to thirty, so
    the artists boxes stop there, a number over it coming down.
    """
    import buttons
    words = lambda p, name="current": [w.cget("text") for w in p.seed_boxes[name]["TRACKS_PER_ARTIST_PICK" if name == "current"
                                       else "PN_TRACKS_PER_ARTIST_PICK"].master.winfo_children() if w.winfo_class() == "Label"]
    p = pick_button(ui, "Similar Artists")
    box = p.seed_boxes["current"]["SIMILAR_ARTIST_LIMIT"]
    assert choice(p) == "Several Sources" and int(box.cget("to")) == 50
    box.delete(0, "end")
    box.insert(0, "40")
    ui.pump(0.3)
    p.source_pick("listenbrainz")
    ui.pump(0.4)
    assert p is ui.settings._button_page, "one artist source to another: the same page, its caps moved"
    assert int(box.cget("to")) == 30 and box.get() == "30", (box.cget("to"), box.get())
    p.source_pick("deezer")
    ui.pump(0.4)
    assert int(box.cget("to")) == 20 and box.get() == "20"
    assert buttons.standard("artists")["settings"]["SIMILAR_ARTIST_LIMIT"] == "20"
    assert int(p.seed_boxes["pn"]["PN_ARTISTS_PER_SAMPLE"].cget("to")) == 20
    p.source_pick("several")
    p.vars["SIMILAR_SOURCES"]["listenbrainz"].set(True)
    p.save()
    ui.pump(0.4)
    assert int(box.cget("to")) == 30, "several: the deepest of them"
    p.source_pick("deezer_radio")
    ui.pump(0.4)
    p = ui.settings._button_page
    assert words(p) == ["Limit To", "tracks from the seed artist's radio, at most", "by one artist"], words(p)
    assert int(p.seed_boxes["current"]["SIMILAR_ARTIST_TRACK_COUNT"].cget("to")) == 50
    assert "SIMILAR_ARTIST_LIMIT" not in p.seed_boxes["current"], "no artists to count"
    assert words(p, "pn") == ["Limit To", "tracks, sample", "artists from Playing Now, at most", "by one artist"], words(p, "pn")
    assert not [h for h in getattr(p, "hit_lines", []) if h["row"].winfo_exists()], "nothing for Adaptive Selections to colour"
    notes = [w.cget("text") for w in p.adaptive_tick.master.winfo_children() if w.winfo_class() == "Label"]
    assert "It runs the numbers in this colour above." not in notes, "so it doesn't say it colours them"
    assert buttons.standard("artists")["settings"]["SIMILAR_ARTIST_LIMIT"] == "20", "kept for when another source is picked"
    assert not ui.errors, ui.errors[0]


def test_deezer_radio_starts_at_42_tracks_and_a_number_you_set_stays(app, ui):
    """
    Ben, 2 Dec 2026 ("It's got to be 42"): picking Deezer Radio takes Limit To from Artist Matching's thirty to 42, on
    both seed lines; picking another source takes it back. A number you've set yourself is left alone either way.
    """
    import buttons
    count = lambda p, name="current": p.seed_boxes[name][
        "SIMILAR_ARTIST_TRACK_COUNT" if name == "current" else "PN_SIMILAR_ARTIST_TRACK_COUNT"].get()
    saved = lambda key="SIMILAR_ARTIST_TRACK_COUNT": buttons.standard("artists")["settings"].get(key)
    p = pick_button(ui, "Similar Artists")
    assert count(p) == "30"
    p.source_pick("deezer_radio")
    ui.pump(0.4)
    p = ui.settings._button_page
    assert count(p) == "42" and count(p, "pn") == "42", (count(p), count(p, "pn"))
    assert saved() == "42"
    p.source_pick("deezer")
    ui.pump(0.4)
    p = ui.settings._button_page
    assert count(p) == "30" and saved() == "30", "back to Artist Matching's own"
    box = p.seed_boxes["current"]["SIMILAR_ARTIST_TRACK_COUNT"]
    box.delete(0, "end")
    box.insert(0, "25")
    ui.pump(0.3)
    p.source_pick("deezer_radio")
    ui.pump(0.4)
    p = ui.settings._button_page
    assert count(p) == "25" and count(p, "pn") == "42", "your own number stays"
    assert not ui.errors, ui.errors[0]
