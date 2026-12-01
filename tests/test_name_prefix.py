"""
The artist's own name in front of a title (Ben, 1 Dec 2026). Deezer files classical music composer first,
"Einaudi: Berlin Song", and his first Deezer Radio build called six songs he owns not in the library. The prefix is
dropped only when the title isn't found as given and its words are all in the artist's name. No window opens.
"""

from test_which_copy import _add


def test_the_composer_in_front_of_the_title_finds_the_song(app):
    berlin = _add(app, 9501, "Berlin Song", "Ludovico Einaudi", "Nightbook", 2009)
    sky = _add(app, 9502, "Written on the Sky", "Max Richter", "The Blue Notebooks", 2004)
    daylight = _add(app, 9503, "On the Nature of Daylight", "Max Richter", "The Blue Notebooks", 2004)
    app.library.load()
    find = app.library.find_track_key
    assert find("Ludovico Einaudi", "Einaudi: Berlin Song") == berlin, "the guard: None without the rule"
    assert find("Max Richter", "Richter: Written on the Sky") == sky
    assert find("Max Richter", "Richter: On the Nature of Daylight (Piano Version)") == daylight, "then the usual rules"
    assert find("Ludovico Einaudi", "Ludovico Einaudi: Berlin Song") == berlin, "the whole name in front"
    assert find("Ludovico Einaudi", "EINAUDI:  Berlin Song") == berlin, "whatever the case"
    assert find("Ludovico Einaudi", "Einaudi: A Song He Doesn't Own") is None


def test_another_name_in_front_is_left_alone(app):
    _add(app, 9511, "Una Mattina", "Ludovico Einaudi", "Una Mattina", 2004)
    _add(app, 9512, "Una Mattina", "Mari Samuelsen", "Mari", 2019)
    _add(app, 9513, "Live", "Massive Attack", "Collected", 2006)
    app.library.load()
    find = app.library.find_track_key
    assert find("Mari Samuelsen", "Einaudi: Una Mattina (Arr. Badzura)") is None, "a composer who isn't the artist"
    assert find("Massive Attack", "Mezzanine: Live") is None, "words that aren't the artist's name stay part of the title"
    assert find("Ludovico Einaudi", "Una Mattina: Reprise") is None, "and a colon further in is no prefix"


def test_a_title_found_as_given_is_never_shortened(app):
    whole = _add(app, 9521, "Sting: The Dream", "Sting", "Songs", 1999)
    _add(app, 9522, "The Dream", "Sting", "Other Songs", 2001)
    app.library.load()
    assert app.library.find_track_key("Sting", "Sting: The Dream") == whole, "the title as given wins"
