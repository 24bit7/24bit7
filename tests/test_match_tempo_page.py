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


def test_the_page_offers_off_prefer_strict_and_saves(app, ui):
    s = ui.settings
    pick_button(ui, "Similar Artists")
    ui.pump(0.4)
    p = s._button_page
    cb = p.tempo_choice
    assert list(cb.cget("values")) == ["Off", "Prefer", "Strict"] and cb.get() == "Off"
    cb.set("Strict")
    cb.event_generate("<<ComboboxSelected>>")
    ui.pump(0.3)
    assert setting("Similar Artists", "MATCH_TEMPO_ARTISTS") == "strict"
    pick_button(ui, "Similar Tracks")
    ui.pump(0.4)
    assert s._button_page.tempo_choice.get() == "Off", "each config its own"
    assert not ui.errors, ui.errors[0]
