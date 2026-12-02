"""
Match Tempo on Radio (Ben, 1 Dec 2026, sprint item 7a). Radio has no seed track, so a round keeps near the BPM of
the pillar song that starts it, with Artist Matching's Off, Prefer and Strict and its rules (ten per cent, half
and double time). Off unless set on Radio's own page: a Radio from before doesn't take Artist Matching's from .env.
"""

from test_radio import radio, play_counts, EVERYONE  # noqa: F401  (the fixture and the fake world's plays)


def tag_bpms(app):
    """Every track tagged: 120, its double 240, or an off-tempo 90, by key."""
    for k, row in app.jriver.by_key.items():
        row["BPM"] = ("120", "240", "90")[int(k) % 3]
    import library
    library.load()


def a_round(app, radio, **env):
    play_counts(app, EVERYONE)
    tag_bpms(app)
    app.set_env(**env)
    radio.analyse(app.Lines())
    r = app.Lines()
    picks, _circle = radio.find(radio.lanes()[0], r)
    return r, picks


def test_strict_keeps_the_round_near_its_first_songs_tempo(app, radio):
    r, picks = a_round(app, radio, MATCH_TEMPO_ARTISTS="strict")
    assert len(picks) > 1, r.text()
    e, rows = app.engine, app.jriver.by_key
    seed = float(rows[picks[0]]["BPM"])
    assert r.has(f"Match Tempo, Strict: within 10% of the seed's {seed:.0f} BPM"), r.text()
    assert all(e.tempo_gap(float(rows[k]["BPM"]), seed) <= e.TEMPO_BAND for k in picks), \
        [rows[k]["BPM"] for k in picks]
    assert r.has("Match Tempo left out"), r.text()
    assert e.current_tempo() is None, "done with the round"


def test_off_leaves_the_round_as_it_was(app, radio):
    r, picks = a_round(app, radio, MATCH_TEMPO_ARTISTS="off")
    rows = app.jriver.by_key
    assert not r.has("Match Tempo"), r.text()
    assert len({rows[k]["BPM"] for k in picks}) > 1, "every tempo"


def test_prefer_says_so_and_leaves_nothing_out(app, radio):
    r, picks = a_round(app, radio, MATCH_TEMPO_ARTISTS="prefer")
    assert r.has("Match Tempo, Prefer: tempos closest to the seed's"), r.text()
    assert not r.has("Match Tempo left out"), r.text()


def test_a_radio_from_before_is_off_whatever_artist_matching_says(app, radio, monkeypatch):
    import buttons
    play_counts(app, EVERYONE)
    tag_bpms(app)
    app.set_env(MATCH_TEMPO_ARTISTS="strict")   # Artist Matching's, in .env
    radio.analyse(app.Lines())
    b, _ = buttons.add_from_choice(("template", "radio"))
    assert b["settings"]["MATCH_TEMPO_ARTISTS"] == "off", "a new Radio starts Off"
    items = buttons.load()
    for x in items:
        if x["id"] == b["id"]:
            x["settings"].pop("MATCH_TEMPO_ARTISTS")   # as one saved before Match Tempo came to Radio
    buttons.save(items)
    r = app.Lines()
    buttons.run_radio(buttons.get(b["id"]), report=r)
    assert not r.has("Match Tempo"), r.text()
    assert app.jriver.zone("Speakers").playlist, r.text()
