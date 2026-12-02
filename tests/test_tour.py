"""
The section notes (Ben, 2 Nov 2026): each section of a playlist's page carries a hover note, what it does and then
why you'd want it. They were Take a Tour's pop-ups too, until Simple, Advanced and the tour went on 1 Dec 2026.
"""

from test_gui import ui  # noqa: F401  (the GUI fixture)
from test_settings_buttons import pick_button, walk


def notes_on(page):
    return {getattr(w, "_note_text", None) for w in walk(page)} - {None}


def test_every_note_is_two_sentences_or_so_and_has_german(app):
    import json
    import os
    import tour
    with open(os.path.join(str(app.folder), "locale", "de.json"), encoding="utf-8") as f:
        german = json.load(f)
    assert len(tour.SECTION_NOTES) >= 12
    for title, note in tour.SECTION_NOTES.items():
        assert note in german, title
        assert tour.note_for(title) == note, "English as written"
    assert tour.note_for("No Such Section") is None
    assert not hasattr(tour, "Tour") and not hasattr(tour, "ORDER"), "the tour itself has gone"


def test_the_sections_on_a_page_carry_their_notes_and_there_is_no_tour_or_mode(app, ui):
    import tour
    pick_button(ui, "Similar Artists")
    s = ui.settings
    page_notes = notes_on(s._button_inner)
    for title in ("Sources", "Playlist Selection", "Filters", "Consensus", "Deep Cuts", "Non-stop"):
        assert tour.note_for(title) in page_notes, title
    assert [n for n in page_notes if n.startswith(tour.note_for("Drift"))], \
        "Drift's note leads If It Comes Up Short's, its choices after it (2 Dec 2026)"
    texts = {str(w.cget("text")) for w in walk(s._button_right) if w.winfo_class() == "Label"}
    assert not {"Simple", "Advanced", "Take a Tour"} & texts, "no mode and no tour (1 Dec 2026)"
    assert not hasattr(s, "_start_tour") and not hasattr(s, "_set_mode")
    assert not ui.errors, ui.errors[0]
