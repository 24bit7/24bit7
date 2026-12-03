"""
Same Genre's row and the Genre Families tab (Ben, 3 Dec 2026). + Add Filter switches Same Genre on as The Seed's
Genre or Family; its drop-down has the two settings and no Off. Settings > Global Filters has two tabs of its own,
Filters and Genre Families: a family is made, ticked genres are added to it from Your Genres (a genre can join
several), and the cross on a genre takes it out. Opens the Settings window.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button
from test_filter_rows import shown, offered, settings_of


def test_same_genre_is_a_filter_row_with_two_settings(app, ui):
    import buttons
    b = buttons.add("Plain", "artists")
    buttons.set_settings(b["id"], dict(b["settings"], SAME_GENRE_ARTISTS="off", SIMILAR_SOURCES="deezer"))
    pick_button(ui, "Plain")
    s = ui.settings
    ui.pump(0.3)
    assert offered(s)["genre"][:2] == ("Same Genre", "Keep to the seed's genre, or its Genre Families.")
    s._filter_add("genre")
    ui.pump(0.3)
    assert "genre" in shown(s) and settings_of("Plain")[0]["SAME_GENRE_ARTISTS"] == "family"
    cb = s._button_page.genre_choice
    assert list(cb.cget("values")) == ["Only the Seed's Genre", "The Seed's Genre or Family"]
    assert cb.get() == "The Seed's Genre or Family"
    cb.set("Only the Seed's Genre")
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert settings_of("Plain")[0]["SAME_GENRE_ARTISTS"] == "genre"
    s._filter_remove("genre")
    ui.pump(0.3)
    assert "genre" not in shown(s) and settings_of("Plain")[0]["SAME_GENRE_ARTISTS"] == "off"
    assert not ui.errors, ui.errors[0]


def test_genre_families_tab_makes_a_family_and_adds_ticked_genres(app, ui, monkeypatch):
    import genres
    import library
    import tabs
    for n, (k, row) in enumerate(app.jriver.by_key.items()):
        row["Genre"] = ("Trip-Hop", "Downtempo", "Lounge; Downtempo", "Ambient")[n % 4]
    library.load()
    s = ui.settings
    win = s._open_families()
    ui.pump(0.3)
    assert s._filters_inner.select() == str(s._families_page)
    names = ["Chill", "Ambient"]
    monkeypatch.setattr(tabs, "ask_name", lambda *a, **k: names.pop(0))
    s._family_new()
    s._family_new()
    ui.pump(0.2)
    assert [f["name"] for f in genres.load()] == ["Chill", "Ambient"]
    for g in ("trip-hop", "downtempo", "lounge"):
        s._genre_ticks[g].set(True)
    s._genre_target.set("Chill")
    s._family_add_ticked()
    s._genre_ticks["downtempo"].set(True)
    s._genre_ticks["ambient"].set(True)
    s._genre_target.set("Ambient")
    s._family_add_ticked()
    ui.pump(0.2)
    fams = {f["name"]: sorted(f["genres"]) for f in genres.load()}
    assert fams == {"Chill": ["Downtempo", "Lounge", "Trip-Hop"], "Ambient": ["Ambient", "Downtempo"]}, fams
    assert not any(v.get() for v in s._genre_ticks.values()), "the ticks clear after Add"
    ui.pump(0.3)

    def chips(w):
        """Genre chips on show in the family cards: a label in a frame the flow placed."""
        out = []
        for c in w.winfo_children():
            if isinstance(c, tk.Label) and c.master.winfo_manager() == "place" and c.cget("text") != "✕":
                out.append(c.cget("text"))
            out += chips(c)
        return out
    import tkinter as tk
    assert sorted(chips(s._families_win)) == ["Ambient", "Downtempo", "Downtempo", "Lounge", "Trip-Hop"],         "each family's genres show on its card"
    chill = next(f for f in genres.load() if f["name"] == "Chill")
    s._family_take(chill["id"], "Lounge")
    ui.pump(0.2)
    assert sorted(next(f for f in genres.load() if f["name"] == "Chill")["genres"]) == ["Downtempo", "Trip-Hop"]
    s._open_filters()
    ui.pump(0.2)
    assert s._filters_inner.select() == str(s._filters_page), "Edit Filters still opens the Filters tab"
    assert not ui.errors, ui.errors[0]
