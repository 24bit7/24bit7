"""
The console as a waterfall (Ben, 2 Dec 2026: "can we drop everything in line by line, to give that waterfall effect,
I just think it looks nicer"). Lines that arrive together are drawn one at a time, about thirty milliseconds apart,
taking more a tick once a backlog builds so the screen is never much more than a second behind; a Console Query
answer falls the same way, a wrapped line at a time. Only the screen waits: the build's own list has every line at
once. Opens the real window.
"""

import time

from test_gui import ui  # noqa: F401  (the GUI fixture)


def text(ui):
    return ui.play.log.get("1.0", "end-1c")


def settled(ui):
    ui.pump(until=lambda: not ui.play._greeting_active, timeout=20)
    ui.play._clear_log()


def test_wrap_pieces_cut_at_spaces_and_put_back_together_exactly(app, ui):
    wrap = ui.gui.wrap_pieces
    answer = "The first line of an answer that runs on.\nThen a second paragraph with several words in it\n"
    pieces = wrap(answer, 20)
    assert "".join(pieces) == answer
    assert len(pieces) > 4 and all(len(p.rstrip("\n ")) <= 20 for p in pieces), pieces
    assert wrap("x" * 45, 20) == ["x" * 20, "x" * 20, "x" * 5], "a word longer than the line is cut"


def test_a_burst_of_lines_falls_one_at_a_time_and_all_are_kept_at_once(app, ui, monkeypatch):
    monkeypatch.setattr(ui.gui, "FALL_MS", 30)
    play = ui.play
    settled(ui)
    play.running = True
    lines = [f"  line {n:02d} of the burst" for n in range(1, 31)]
    for line in lines:
        play.report(line)
    ui.pump(until=lambda: "line 01" in text(ui), timeout=5)
    started = time.monotonic()
    assert "line 30" not in text(ui), "not all at once"
    assert all(line in play._live for line in lines), "the build's own list has them all straight away"
    ui.pump(until=lambda: "line 30" in text(ui), timeout=5)
    took = time.monotonic() - started
    shown = [x for x in text(ui).splitlines() if "of the burst" in x]
    assert shown == lines, "every line, in order, once"
    assert 0.4 < took < 2.0, took
    play.running = False
    assert not ui.errors, ui.errors[0]


def test_a_big_burst_catches_up_within_about_a_second(app, ui, monkeypatch):
    monkeypatch.setattr(ui.gui, "FALL_MS", 30)
    play = ui.play
    settled(ui)
    play.running = True
    for n in range(1, 201):
        play.report(f"  song {n:03d} found")
    ui.pump(until=lambda: "song 001" in text(ui), timeout=5)
    started = time.monotonic()
    ui.pump(until=lambda: "song 200" in text(ui), timeout=5)
    assert time.monotonic() - started < 1.8, "two hundred lines, not six seconds of them"
    play.running = False
    assert not ui.errors, ui.errors[0]


def test_clearing_the_console_drops_what_was_still_to_fall(app, ui, monkeypatch):
    monkeypatch.setattr(ui.gui, "FALL_MS", 30)
    play = ui.play
    settled(ui)
    play.running = True
    for n in range(1, 41):
        play.report(f"  pending {n:02d}")
    ui.pump(until=lambda: "pending 01" in text(ui), timeout=5)
    play._clear_log()
    ui.pump(1.5)
    assert "pending" not in text(ui), text(ui)
    play.running = False
    assert not ui.errors, ui.errors[0]


def test_a_console_query_answer_falls_a_line_at_a_time(app, ui, monkeypatch):
    monkeypatch.setattr(ui.gui, "FALL_MS", 30)
    play = ui.play
    settled(ui)
    answer = " ".join(f"word{n}" for n in range(1, 400)) + "\n"
    play._append_query(answer)
    ui.pump(0.05)
    assert "word399" not in text(ui), "not in one go"
    ui.pump(until=lambda: "word399" in text(ui), timeout=5)
    assert text(ui).strip().endswith(answer.strip()), "put back together exactly"
    assert not ui.errors, ui.errors[0]
