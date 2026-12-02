"""
Match Tempo on the playlist page (Ben, 5 Nov 2026): in Playlist Selection for Similar Artists and Similar
Tracks configs. Advanced: Off, Prefer or Strict. Simple: one tick, ticked for Prefer (and for Strict, which
builds as Prefer there). Saved into the config like its other settings.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button


def setting(name, key):
    import buttons
    b = next(x for x in buttons.load() if x["name"] == name)
    return (b.get("settings") or {}).get(key)


def test_match_tempo_is_a_filter_you_add_then_prefer_or_strict(app, ui):
    """1 Dec 2026: a row in Filters while it's on. It was a line of Playlist Selection, Off, Prefer or Strict."""
    s = ui.settings
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    assert not s._filter_on("tempo") and setting("Similar Artists", "MATCH_TEMPO_ARTISTS") in (None, "off")
    s._filter_add("tempo")
    ui.pump(0.3)
    cb = s._button_page.tempo_choice
    assert list(cb.cget("values")) == ["Prefer", "Strict"] and cb.get() == "Prefer"
    assert setting("Similar Artists", "MATCH_TEMPO_ARTISTS") == "prefer"
    cb.set("Strict")
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert setting("Similar Artists", "MATCH_TEMPO_ARTISTS") == "strict"
    s._filter_remove("tempo")
    ui.pump(0.3)
    assert setting("Similar Artists", "MATCH_TEMPO_ARTISTS") == "off" and not s._filter_on("tempo")
    pick_button(ui, "Similar Tracks")
    ui.pump(0.4)
    assert not s._filter_on("tempo"), "each playlist its own"
    assert not ui.errors, ui.errors[0]
