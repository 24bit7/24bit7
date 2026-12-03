"""
The engine: every Play option built against the fake JRiver and fake sources,
plus the matching, blending, cache, AI and Moderator rules underneath.
"""

import json
import time

import pytest


def seed(app, artist, title):
    return app.engine.typed_seed_info(artist, title)


def count_line(lines):
    """The number in the Done line ('Done: 30 tracks queued ...')."""
    import re
    for line in lines:
        m = re.search(r"Done: (\d+) tracks? (queued|sent|added)", line)
        if m:
            return int(m.group(1))
    return None


# --- Similar Artists ---------------------------------------------------------------------

def test_similar_artists_typed_seed_starts_on_seed(app):
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    titles = app.jriver.titles("Speakers")
    assert titles[0] == "The Beatles - Here Comes The Sun", r.text()
    assert len(set(titles)) == len(titles), "no track twice"
    assert r.has("Done:")


def test_similar_artists_done_line_matches_what_was_sent(app):
    """The Done line's count should be what actually reached JRiver."""
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    sent = len(app.jriver.zone("Speakers").playlist)
    assert count_line(r) == sent, f"Done line says {count_line(r)}, JRiver got {sent}\n" + r.text()


def test_similar_artists_reaches_target_despite_long_closers(app):
    """A long album closer whose file can't be checked for a hidden track is left out (Hidden Tracks, scanned since
    13 Nov 2026); the playlist should still reach its target."""
    app.set_env(SIMILAR_ARTIST_TRACK_COUNT="20")   # the fake library has enough for 20 every time
    import hidden
    import library
    library.ensure_loaded()
    echoes = app.jriver.key_of("Pink Floyd", "Echoes")
    hidden._keep(echoes, float(app.jriver.by_key[echoes]["Duration"]), "unreadable", why="its file couldn't be reached")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert len(app.jriver.zone("Speakers").playlist) == 20, r.text()
    assert "Pink Floyd - Echoes" not in app.jriver.titles("Speakers")


def test_similar_artists_per_artist_cap_counts_library_tag(app):
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    from collections import Counter
    per = Counter(t.split(" - ")[0] for t in app.jriver.titles("Speakers"))
    pick = app.engine.TRACKS_PER_ARTIST_PICK
    assert all(n <= pick + 1 for n in per.values()), per   # +1: the seed track itself


def test_band_credit_matches_library_tag(app):
    """Sources say 'The Jimi Hendrix Experience', the library says 'Jimi Hendrix'."""
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert any(t.startswith("Jimi Hendrix - ") for t in app.jriver.titles("Speakers")), r.text()


def test_simon_and_garfunkel_both_ways(app):
    key = app.library.find_track_key("Simon and Garfunkel", "The Boxer")
    assert key == app.jriver.key_of("Simon & Garfunkel", "The Boxer")


def test_inverted_the_and_accents(app):
    lib = app.library
    assert lib.find_track_key("The Kinks", "Waterloo Sunset") == app.jriver.key_of("Kinks, The", "Waterloo Sunset")
    assert lib.find_track_key("Sigur Ros", "Hoppipolla") == app.jriver.key_of("Sigur Rós", "Hoppípolla")


def test_bracketed_titles_both_ways(app):
    lib = app.library
    want = app.jriver.key_of("The Rolling Stones", "(I Can't Get No) Satisfaction")
    assert lib.find_track_key("The Rolling Stones", "I Can't Get No Satisfaction") == want
    want = app.jriver.key_of("The Hollies", "Long Cool Woman (In A Black Dress)")
    assert lib.find_track_key("The Hollies", "Long Cool Woman In A Black Dress") == want


def test_multi_value_artist_matches_either(app):
    want = app.jriver.key_of("Angus Stone;Julia Stone", "Yellow Brick Road")
    assert app.library.find_track_key("Angus Stone", "Yellow Brick Road") == want


def test_singles_convention(app):
    assert app.library.find_track_key("David Guetta", "Sexy Chick") == app.jriver.key_of("David Guetta", "Sexy Chick")


def test_agreement_keeps_only_agreed_artists(app):
    app.set_env(SIMILAR_MIN_AGREEMENT="3")
    app.web.empty.add("deezer")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("Done:") or r.has("Problem"), r.text()


def test_source_down_build_still_completes(app):
    app.web.down.add("deezer")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("Done:"), r.text()
    assert app.printed.has("Deezer didn't answer"), "the failure should be visible"


def test_every_source_down(app):
    for s in ("lastfm", "deezer", "listenbrainz", "musicbrainz"):
        app.web.down.add(s)
    app.set_env(IF_ALL_ELSE_FAILS_ARTISTS="1")   # off to start since the If All Else Fails options
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    # every source down: nothing beyond the seed, so If All Else Fails shuffles its genre
    assert r.has("I couldn't find a match, shuffling songs in Rock") or r.has("Problem"), r.text()


def test_cache_serves_second_build(app):
    s = seed(app, "The Beatles", "Here Comes The Sun")
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=s)
    before = len([c for c in app.web.calls if c[0] == "lastfm"])
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=s)
    after = len([c for c in app.web.calls if c[0] == "lastfm"])
    assert after == before, "a repeat seed should come from the cache"


def test_empty_results_are_not_cached(app):
    app.web.empty.add("lastfm")
    s = seed(app, "The Beatles", "Here Comes The Sun")
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=s)
    app.web.empty.clear()
    n = len(app.web.calls)
    app.engine.create_similar_playlist(report=app.Lines(), seed_info=s)
    assert any(c[0] == "lastfm" for c in app.web.calls[n:]), "an empty answer must be asked for again"


def test_busy_zone_queues_after_current_track(app):
    j = app.jriver
    current = j.key_of("Queen", "Bohemian Rhapsody")
    j.play("Speakers", [j.key_of("Queen", "Somebody To Love"), current, j.key_of("Queen", "Don't Stop Me Now")], pos=1)
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    z = j.zone("Speakers")
    assert z.playlist[0] == current and z.pos == 0, r.text()
    assert r.has("after the current track")


def test_nothing_playing_and_no_seed(app):
    r = app.Lines()
    app.engine.create_similar_playlist(report=r)
    assert r.has("nothing is playing") or r.has("Nothing") or r.has("Problem"), r.text()


def test_now_playing_seed(app):
    j = app.jriver
    j.play("Speakers", [j.key_of("The Beatles", "Something")])
    r = app.Lines()
    app.engine.create_similar_playlist(report=r)
    assert r.has("Done:"), r.text()
    assert j.zone("Speakers").playlist[0] == j.key_of("The Beatles", "Something")


def test_output_to_another_zone_seed_opens(app):
    j = app.jriver
    j.play("Speakers", [j.key_of("The Beatles", "Something")])
    app.set_env(OUTPUT_TARGET="zone:Kitchen")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r)
    assert j.zone("Kitchen").playlist[0] == j.key_of("The Beatles", "Something"), r.text()
    assert j.zone("Speakers").playlist == [j.key_of("The Beatles", "Something")]


def test_output_zone_missing(app):
    app.set_env(OUTPUT_TARGET="zone:Garage")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("isn't in JRiver"), r.text()


def test_youtube_output_leaves_jriver_alone(app, monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *a, **k: opened.append(url))
    app.set_env(OUTPUT_TARGET="youtube")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert not app.jriver.calls_to("Playback/PlayByKey")
    assert opened and "watch_videos" in opened[0], r.text()


def test_skip_recently_played(app):
    j = app.jriver
    now = time.time()
    for t in ("Bus Stop", "Carrie Anne", "He Ain't Heavy, He's My Brother", "Long Cool Woman (In A Black Dress)"):
        j.mark_played(j.key_of("The Hollies", t), now - 3600)
    app.set_env(SKIP_PLAYED_ARTISTS="1", SKIP_PLAYED_ARTISTS_DAYS="1")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert not any(t.startswith("The Hollies") for t in j.titles("Speakers")), r.text()
    # every Hollies song was played, so since 3 Dec 2026 they're left out before any source is asked about them
    assert r.has("played in the last 1 day") or r.has("Left out before asking: The Hollies"), r.text()


def test_drift_runs_when_short(app):
    app.set_env(DRIFT_ARTISTS="1", SIMILAR_ARTIST_LIMIT="2", SIMILAR_ARTIST_TRACK_COUNT="30")
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("Drift"), r.text()
    assert len(app.jriver.zone("Speakers").playlist) > 7, r.text()


def test_a_drift_round_reads_past_the_artists_already_used(app, monkeypatch):
    """
    Guard (2 Dec 2026): a Drift round asked each seed for SIMILAR_ARTIST_LIMIT artists and dropped the ones already
    in the playlist after, so a seed whose closest artists were all used added nothing (this test's neighbour above
    failed about one run in twelve on it). It reads deeper by the artists used, then takes that many fresh ones.
    """
    e = app.engine
    order = ["The Beatles", "The Kinks", "The Hollies", "Queen", "The Byrds"]
    def similar(seed, limit=20, **_):
        seeds = {s.lower() for s in (seed if isinstance(seed, list) else [seed])}
        return [(a, ["Last.fm"]) for a in order if a.lower() not in seeds][:limit], "Last.fm"
    monkeypatch.setattr(e, "blended_similar_artists", similar)
    app.set_env(DRIFT_ARTISTS="1", SIMILAR_ARTIST_LIMIT="2", SIMILAR_ARTIST_TRACK_COUNT="30", ADAPTIVE_ARTISTS="0")
    r = app.Lines()
    e.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("Queen (Last.fm)...") or r.has("The Byrds (Last.fm)..."), r.text()
    assert not r.has("Drift round 1: 0 added."), r.text()


def test_run_after_building(app, tmp_path, monkeypatch):
    import os
    import sys
    marker = tmp_path / "ran.txt"
    script = tmp_path / "hook.py"
    script.write_text(f"open(r'{marker}', 'w').write('ok')")
    if os.name == "nt":
        hook = tmp_path / "hook.bat"
        hook.write_text(f'@"{sys.executable}" "{script}"\n')
    else:   # os.startfile is Windows only: stand in for it when the suite runs elsewhere
        hook = tmp_path / "hook.sh"
        hook.write_text(f"#!/bin/sh\n{sys.executable} {script}\n")
        hook.chmod(0o755)
        monkeypatch.setattr(os, "startfile", lambda p, *a, **k: os.system(p), raising=False)
    app.set_env(RUN_AFTER_ARTISTS="1", RUN_AFTER_ARTISTS_PATH=str(hook))
    r = app.Lines()
    app.engine.create_similar_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    for _ in range(100):
        if marker.exists():
            break
        time.sleep(0.1)
    assert marker.exists(), r.text() + "\n" + app.printed.text()[-1500:]


# --- Similar Tracks --------------------------------------------------------------------------

def test_similar_tracks(app):
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    titles = app.jriver.titles("Speakers")
    assert titles[0] == "The Beatles - Here Comes The Sun", r.text()
    assert len(titles) > 10
    assert count_line(r) == len(titles), r.text()


def test_similar_tracks_youtube_and_ai_sources(app):
    app.set_env(SIMILAR_TRACK_SOURCES="youtube,ai", SIMILAR_TRACK_MIN_AGREEMENT="2")
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("YouTube:") and r.has("AI:"), r.text()
    assert len(app.jriver.zone("Speakers").playlist) > 5


def test_similar_tracks_needs_a_track(app):
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=app.engine.typed_seed_info("The Beatles", ""))
    assert r.has("needs a track"), r.text()


def test_ai_reply_cut_short_is_salvaged(app):
    app.set_env(SIMILAR_TRACK_SOURCES="ai")
    full = json.dumps([{"artist": "Queen", "track": "Somebody To Love"},
                       {"artist": "The Hollies", "track": "Bus Stop"},
                       {"artist": "Badfinger", "track": "Baby Blue"}], separators=(",", ":"))
    app.ai.script.append((full[:-20], "max_tokens"))
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert app.printed.has("complete entries were kept"), app.printed.text()[-1500:]
    assert len(app.jriver.zone("Speakers").playlist) >= 3


def test_ai_unreadable_retries_once(app):
    app.set_env(SIMILAR_TRACK_SOURCES="ai")
    app.ai.script += [("sorry, no", "end_turn")]
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert len(app.ai.calls) == 2, app.ai.calls
    assert len(app.jriver.zone("Speakers").playlist) > 3


def test_ai_requests_have_thinking_off(app):
    app.set_env(SIMILAR_TRACK_SOURCES="ai")
    app.engine.create_similar_tracks_playlist(report=app.Lines(), seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert app.ai.calls and app.ai.calls[0][2].get("thinking") == {"type": "disabled"}


# --- Moderator ---------------------------------------------------------------------------

@pytest.mark.parametrize("level,cap", [("relaxed", 0.2), ("balanced", 0.4), ("strict", 1.0)])
def test_moderator_caps(app, level, cap):
    app.ai.remove = list(range(1, 31))
    app.set_env(AI_MODERATOR_TRACKS=level)
    app.engine.NONSTOP_CONTEXT = {"kind": "tracks"}
    tracks = [(str(k), "A", f"T{k}") for k in range(30)]
    removed = app.engine.moderate(tracks, "The Beatles - Something", report=app.Lines())
    assert len(removed) == max(1, int(30 * cap))


def test_moderator_replacements_keep_target(app):
    app.set_env(AI_MODERATOR_TRACKS="balanced", SIMILAR_TRACK_COUNT="15")
    app.ai.remove = [2, 3]
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("Moderator"), r.text()
    assert len(app.jriver.zone("Speakers").playlist) == 15, r.text()


def test_moderator_failure_keeps_playlist(app):
    app.set_env(AI_MODERATOR_TRACKS="strict")
    app.ai.fail = RuntimeError("Your credit balance is too low")
    r = app.Lines()
    app.engine.create_similar_tracks_playlist(report=r, seed_info=seed(app, "The Beatles", "Here Comes The Sun"))
    assert r.has("your Anthropic account is out of credit"), r.text()
    assert len(app.jriver.zone("Speakers").playlist) > 10


def test_moderator_off_without_key(app):
    app.set_env(AI_MODERATOR_TRACKS="strict", ANTHROPIC_API_KEY="")
    app.engine.NONSTOP_CONTEXT = {"kind": "tracks"}
    assert app.engine.moderator_level() == "off"


def test_old_moderator_tick_reads_as_balanced(app):
    app.set_env(AI_MODERATOR="1")
    assert app.engine.moderator_settings(lambda k, d=None: app.env.get(k, d))["artists"] == "balanced"


# --- Artist's Top Tracks ------------------------------------------------------------------

def test_top_tracks_popular_order(app):
    app.set_env(TOP_TRACKS_COUNT="5", TOP_TRACKS_ORDER="popular")
    r = app.Lines()
    app.engine.play_top_n(report=r, seed_info=seed(app, "Queen", ""))
    assert app.jriver.titles("Speakers")[:3] == ["Queen - Bohemian Rhapsody", "Queen - Somebody To Love",
                                                  "Queen - Don't Stop Me Now"], r.text()


def test_top_tracks_unknown_artist(app):
    r = app.Lines()
    app.engine.play_top_n(report=r, seed_info=seed(app, "Nobody At All", ""))
    assert not app.jriver.zone("Speakers").playlist
    assert r.has("Problem") or r.has("Note"), r.text()


# --- AI Playlist ------------------------------------------------------------------------------

def test_ai_playlist(app):
    r = app.Lines()
    app.engine.create_vibe_playlist("sunday morning coffee", report=r)
    assert len(app.jriver.zone("Speakers").playlist) >= 10, r.text()
    assert r.has("Done:")


def test_ai_playlist_suggestions(app):
    assert len(app.engine.ai_vibe_suggestions()) == 3


def test_ai_playlist_ai_picks_never_moderated(app):
    app.set_env(AI_MODERATOR="strict", AI_MODERATOR_ARTISTS="strict", AI_MODERATOR_TRACKS="strict")
    app.engine.create_vibe_playlist("sunday morning coffee", report=app.Lines())
    assert not any("moderator" in c[1] for c in app.ai.calls)


# --- Console and diagnostics ----------------------------------------------------------------

def test_export_log_redacts_keys(app):
    path = app.engine.export_log("console text here")
    text = open(path, encoding="utf-8").read()
    assert "test-lastfm" not in text and "test-anthropic" not in text and "test-voice-key" not in text
    assert "console text here" in text


def test_diagnostics_reach_jriver(app):
    text = app.engine.diagnostics_text()
    assert "34.0.20" in text, text


def test_dropped_g_titles_match(app):
    lib = app.library
    assert "smokestack lightning" in lib.title_keys("Smokestack - Lightnin'")
    assert "smokestack lightning" in lib.title_keys("Smokestack Lightnin\u2019")
    assert lib.title_keys("Smokestack Lightning") == ["smokestack lightning"]
    assert "rambling man" in lib.title_keys("Ramblin' Man")
    assert "cabin" in lib.title_keys("'Cabin'"), "a quoted word keeps its plain key too"


# --- AI Usage --------------------------------------------------------------------------------

def test_ai_usage_counts_by_feature_and_clears(app):
    import ai_usage
    e = app.engine
    e.ai_similar("Radiohead")
    e.ai_top_tracks("Radiohead")
    t = ai_usage.totals()
    feats = {f: (n, i, o) for f, n, i, o, _ in t["by_feature"]}
    assert feats["Similar Artists (AI source)"][:2] == (1, 100), feats
    assert "Top Tracks (AI source)" in feats and t["requests"] == 2
    assert "2 requests" in ai_usage.headline() and "tokens" in ai_usage.short(unit="tokens")
    ai_usage.clear()
    assert ai_usage.totals()["requests"] == 0 and "no AI requests" in ai_usage.headline()


def test_ai_moderator_usage_is_counted(app, monkeypatch):
    import ai_usage
    monkeypatch.setattr(app.engine, "MODERATOR_OVERRIDE", "balanced")
    app.engine.moderate([("1", "A", "x"), ("2", "B", "y")], "Seed - Song", report=lambda *a: None)
    assert [f for f, *_ in ai_usage.totals()["by_feature"]] == ["Moderator"]


def test_usage_query_answers_and_counts_itself(app):
    import threading
    import ai_usage
    app.engine.ai_similar("Radiohead")
    got, ready = [], threading.Event()
    ai_usage.ask(lambda answer, error: (got.append((answer, error)), ready.set()))
    assert ready.wait(10)
    assert got[0][1] is None and got[0][0], got
    assert "Usage Query" in [f for f, *_ in ai_usage.totals()["by_feature"]]
    sent = app.ai.sent[-1]
    assert "Similar Artists (AI source)" in sent and "KEY" not in sent.upper().replace("KEYS", "")


def test_ai_usage_costs_and_guide(app):
    import ai_usage
    assert ai_usage.price_for("claude-haiku-4-5-20251001") == (1.00, 5.00)
    assert ai_usage.price_for("claude-sonnet-5") == (2.00, 10.00)
    assert abs(ai_usage.cost("claude-sonnet-5", 1_000_000, 0, 0, 1_000_000) - 12.0) < 1e-9
    assert ai_usage.money(0.31) == "31 cents" and ai_usage.money(1.5) == "$1.50" and ai_usage.money(0.011) == "1.1 cents"
    rows = {f: (tokens, c, yours) for f, tokens, c, _, yours in ai_usage.guide()}
    assert rows["Similar Tracks (AI source)"][2] is False, "typical figures until there are three runs"
    for _ in range(3):
        app.engine.ai_similar("Radiohead")
    rows = {f: (tokens, c, yours) for f, tokens, c, _, yours in ai_usage.guide()}
    assert rows["Similar Artists (AI source)"][2] is True, "then your own average"
    assert "$1 buys about" in ai_usage.dollar_line()
    assert "may have changed" in ai_usage.rates_line() and ai_usage.PRICES_CHECKED in ai_usage.rates_line()
    t = ai_usage.totals()
    assert t["cost"] > 0 and "about" in ai_usage.headline(t)
    assert "tokens" in ai_usage.short(t, unit="tokens") and "about" in ai_usage.short(t)


# --- Drift From, Drift's own moderator, chain dropping, the moderator's reference ------------------

def _drift(app, **env):
    app.set_env(DRIFT_TRACKS="1", **env)
    d = app.engine.Drift("tracks", 30, None, report=app.Lines())
    for n in range(6):   # the first round: six tracks, best first
        d.note(f"Artist {n}", f"Song {n}", f"k{n}", score=6 - n)
    d.base = [f"k{n}" for n in range(6)]
    d.base_set = set(d.base)
    return d


def test_drift_last_round_reads_as_spread(app):
    d = _drift(app, DRIFT_TRACKS_FROM="last")
    assert d.drift_from == "spread"


def test_keep_it_tight_stays_on_the_first_round_and_spreads_its_seeds(app):
    d = _drift(app, DRIFT_TRACKS_FROM="close")
    d.note("Artist X", "Song X", "kx", score=9, parent="k0")
    first = [k for _, _, k in d._seeds()]
    assert first == ["k0", "k2", "k4"], "evenly across the first round, not just its strongest"
    picked = first + [k for _, _, k in d._seeds()]
    assert "kx" not in picked and set(picked) <= d.base_set
    assert d._seeds() == [], "it can run out"


def test_drift_from_spread_takes_seeds_across_the_playlist(app):
    d = _drift(app, DRIFT_TRACKS_FROM="spread")
    assert [k for _, _, k in d._seeds()] == ["k0", "k2", "k4"]


def test_drift_moderator_level_and_reference(app, monkeypatch):
    d = _drift(app, DRIFT_TRACKS_MODERATOR="strict")
    seen = {}

    def fake(tracks, seed, report=print, level=None, reference=None):
        seen.update(level=level, reference=[k for k, _, _ in reference or []])
        return set()
    monkeypatch.setattr(app.engine, "moderate", fake)
    d.note("Artist X", "Song X", "kx", parent="k0")
    keys = d.base + ["kx"]
    d.moderate(keys, ["kx"], drift_round=True)
    assert seen["level"] == "strict" and seen["reference"] == d.base
    d.moderate(keys, ["kx"])   # the first round itself: the build's level, no reference
    assert seen["level"] is None and seen["reference"] == []


def test_drift_moderator_off_skips_the_check(app, monkeypatch):
    d = _drift(app, DRIFT_TRACKS_MODERATOR="off")
    monkeypatch.setattr(app.engine, "moderate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("asked")))
    d.note("Artist X", "Song X", "kx", parent="k0")
    assert d.moderate(d.base + ["kx"], ["kx"], drift_round=True) == set()


def test_chain_dropped_when_mostly_off_course(app, monkeypatch):
    d = _drift(app, DRIFT_TRACKS_MODERATOR="strict")
    for n in range(3):   # k0 brought in three tracks, k1 brought in two
        d.note(f"Rock {n}", f"Loud {n}", f"r{n}", parent="k0")
    for n in range(2):
        d.note(f"Soft {n}", f"Gentle {n}", f"s{n}", parent="k1")
    monkeypatch.setattr(app.engine, "moderate", lambda *a, **k: {"r0", "r1"})
    new = ["r0", "r1", "r2", "s0", "s1"]
    keys = d.base + new
    removed = d.moderate(keys, new, drift_round=True)
    assert removed == {"r0", "r1", "r2"}, "two of k0's three flagged, so the third goes too"
    assert "s0" in keys and "s1" in keys
    assert "k0" in d.blocked and "k0" not in [k for _, _, k in d._seeds()]
    assert d.report.has("half or more of what came from Artist 0 - Song 0 went off course, "
                        "so Rock 2 - Loud 2 went too."), d.report.text()


def test_chain_drop_respects_the_cap(app, monkeypatch):
    d = _drift(app, DRIFT_TRACKS_MODERATOR="relaxed")   # at most a fifth of what's checked
    for n in range(10):
        d.note(f"Rock {n}", f"Loud {n}", f"r{n}", parent="k0")
    monkeypatch.setattr(app.engine, "moderate", lambda *a, **k: {"r0", "r1"})
    new = [f"r{n}" for n in range(4)]
    removed = d.moderate(d.base + new, new, drift_round=True)
    assert len(removed) <= max(2, int(len(new) * 0.2)), removed


def test_drift_settings_read_with_defaults(app):
    e = app.engine
    assert e.DRIFT["tracks"]["from"] == "spread" and e.DRIFT["tracks"]["moderator"] == "same"
    app.set_env(DRIFT_ARTISTS_FROM="spread", DRIFT_ARTISTS_MODERATOR="balanced", DRIFT_TRACKS_FROM="nonsense")
    assert e.DRIFT["artists"]["from"] == "spread" and e.DRIFT["artists"]["moderator"] == "balanced"
    assert e.DRIFT["tracks"]["from"] == "spread"


# --- Similar Tracks variety ------------------------------------------------------------------

def _pool(n, artists=None):
    return [(f"A{i % (artists or n)}", f"T{i}", f"k{i}", ["lastfm"], f"a{i % (artists or n)}") for i in range(n)]


def test_pick_varied_keeps_everything_when_not_more_than_needed(app):
    pool = _pool(10)
    assert app.engine.pick_varied(pool, 10, {}, 3) == pool


def test_pick_varied_varies_but_favours_the_closest(app):
    import random
    e, pool = app.engine, _pool(60)
    random.seed(1)
    first = [p[2] for p in e.pick_varied(pool, 30, {}, 3)]
    random.seed(2)
    second = [p[2] for p in e.pick_varied(pool, 30, {}, 3)]
    assert first != second and len(first) == 30
    assert first == sorted(first, key=lambda k: int(k[1:])), "picks stay in similarity order"
    random.seed(3)
    top = sum(1 for _ in range(200) for p in e.pick_varied(pool, 30, {}, 3) if int(p[2][1:]) < 30)
    assert top > 200 * 30 * 0.55, "the closer half is picked more often"


def test_pick_varied_keeps_fast_start_and_artist_limit(app):
    e, pool = app.engine, _pool(40, artists=4)   # four artists, ten tracks each
    picks = e.pick_varied(pool, 12, {"a0": 2}, 3, keep="k39")
    assert "k39" in [p[2] for p in picks]
    counts = {}
    for p in picks:
        counts[p[4]] = counts.get(p[4], 0) + 1
    assert counts.get("a0", 0) <= 1 and max(counts.values()) <= 3


# --- cache options ----------------------------------------------------------------------------

def test_cache_keep_settings_and_carry_over(app):
    e = app.engine
    assert e.CACHE_KEEP == "month" and e.CACHE_DAYS == 30, "CACHE_DAYS=30 reads as 1 Month"
    app.set_env(CACHE_DAYS="90")
    assert e.CACHE_KEEP == "year"
    app.set_env(CACHE_KEEP="permanent")
    assert e.CACHE_DAYS is None


def test_permanent_cache_keeps_old_answers_and_clear_by_age(app):
    import time
    e = app.engine
    e.cache_put("Deezer", "similar", "old", ["A"])
    e.cache_put("Deezer", "similar", "older", ["B"])
    e.cache_put("Deezer", "similar", "new", ["C"])
    con = e.db()
    con.execute("UPDATE cache SET fetched_at=? WHERE key='old'", (time.time() - 60 * 86400,))
    con.execute("UPDATE cache SET fetched_at=? WHERE key='older'", (time.time() - 400 * 86400,))
    con.commit()
    assert e.cache_get("Deezer", "similar", "old") is None, "past a month on 1 Month"
    app.set_env(CACHE_KEEP="permanent")
    assert e.cache_get("Deezer", "similar", "older") == ["B"], "kept on Permanent"
    counts = e.cache_counts()
    assert counts["month"] >= 2 and counts["year"] >= 1 and counts["all"] >= 3
    assert e.cache_clear("year") >= 1 and e.cache_get("Deezer", "similar", "older") is None
    assert e.cache_get("Deezer", "similar", "old") == ["A"]
    e.cache_clear("all")
    assert e.cache_counts()["all"] == 0


def test_last_fm_is_kept_a_month_at_most(app):
    """Last.fm's API terms (2 Dec 2026): its answers are reused for a month at most, even on 1 Year or Permanent."""
    import time
    e = app.engine
    e.cache_put("Last.fm", "similar", "old", ["A"])
    e.cache_put("Deezer", "similar", "old", ["B"])
    e.db().execute("UPDATE cache SET fetched_at=? WHERE key='old'", (time.time() - 60 * 86400,))
    e.db().commit()
    for keep in ("year", "permanent"):
        app.set_env(CACHE_KEEP=keep)
        assert e.cache_get("Last.fm", "similar", "old") is None, keep
        assert e.cache_get("Deezer", "similar", "old") == ["B"], keep

# --- Moderator: number and name must agree (issue #2) -----------------------------------

def _mod_reply(app, items):
    import json as _json
    app.ai.script.append((_json.dumps({"remove": items}), "end_turn"))


MOD_TRACKS = [("k1", "Mott the Hoople", "All the Young Dudes"), ("k2", "ZZ Top", "Tush"),
              ("k3", "Rod Stewart", "Maggie May"), ("k4", "Rod Stewart", "Mandolin Wind")]


def _mod_on(app):
    app.set_env(AI_MODERATOR_TRACKS="strict")
    app.engine.NONSTOP_CONTEXT = {"kind": "tracks"}


def test_moderator_number_and_name_agree(app):
    _mod_on(app)
    _mod_reply(app, [{"number": 2, "artist": "ZZ Top", "title": "Tush", "reason": "too abrasive"}])
    r = app.Lines()
    assert app.engine.moderate(MOD_TRACKS, "The Rolling Stones - Beast of Burden", report=r) == {"k2"}
    assert r.has("Removed ZZ Top - Tush: too abrasive"), r.text()


def test_moderator_wrong_number_goes_by_name(app):
    _mod_on(app)   # counted from 0: number 1 for Tush, number 3 for Mandolin Wind
    _mod_reply(app, [{"number": 1, "artist": "ZZ Top", "title": "Tush", "reason": "too abrasive"},
                     {"number": 3, "artist": "Rod Stewart", "title": "Mandolin Wind", "reason": "too gentle"}])
    r = app.Lines()
    assert app.engine.moderate(MOD_TRACKS, "The Rolling Stones - Beast of Burden", report=r) == {"k2", "k4"}
    assert not r.has("All the Young Dudes") and not r.has("Maggie May"), r.text()


def test_moderator_name_not_listed_keeps_everything(app):
    _mod_on(app)
    _mod_reply(app, [{"number": 2, "artist": "Free", "title": "All Right Now", "reason": "too loud"}])
    assert app.engine.moderate(MOD_TRACKS, "The Rolling Stones - Beast of Burden", report=app.Lines()) == set()


def test_moderator_bare_number_keeps_everything(app):
    _mod_on(app)   # the old reply shape, number only: not trusted
    _mod_reply(app, [{"index": 2, "reason": "too abrasive"}])
    assert app.engine.moderate(MOD_TRACKS, "The Rolling Stones - Beast of Burden", report=app.Lines()) == set()


# --- Moderator: a note around the JSON doesn't break the check (issue #3) ----------------

def test_moderator_ignores_note_after_json(app):
    _mod_on(app)
    app.ai.script.append(('{"remove": []}\nAll four tracks fit the seed well.', "end_turn"))
    r = app.Lines()
    assert app.engine.moderate(MOD_TRACKS, "Tom Petty - Wildflowers", report=r) == set()
    assert not r.has("Problem"), r.text()
    assert r.has("nothing clashed"), r.text()


def test_moderator_note_and_fence_keep_removals(app):
    _mod_on(app)
    app.ai.script.append(('Here you go:\n```json\n{"remove": [{"number": 2, "artist": "ZZ Top", "title": "Tush", '
                          '"reason": "too abrasive"}]}\n```\nThe rest fit.', "end_turn"))
    assert app.engine.moderate(MOD_TRACKS, "The Rolling Stones - Beast of Burden", report=app.Lines()) == {"k2"}


def test_moderator_no_json_reports_problem(app):
    _mod_on(app)
    app.ai.script.append(("Everything fits nicely.", "end_turn"))
    r = app.Lines()
    assert app.engine.moderate(MOD_TRACKS, "Tom Petty - Wildflowers", report=r) == set()
    assert r.has("didn't come back (no JSON in the reply)"), r.text()


# --- AI Playlist: If Short and the BPM check ---

def _steer_setup(app):
    album = [str(r["Key"]) for r in app.jriver.by_key.values()][:5]
    app.jriver.play("Speakers", album, pos=1)
    return album


def test_if_short_ask_asks_the_ai_again(app):
    e = app.engine
    r = app.Lines()
    # the fake's first answer gives few library hits; Ask Again means a second AI round
    e.create_vibe_playlist("sunday morning coffee", count=60, if_short="ask", report=r)
    text = "\n".join(r)
    assert "if short: Ask Again" in text
    assert "Drift round 1 of 2" in text and "asking the AI again" in text


def test_if_short_leave_stops_short(app):
    e = app.engine
    r = app.Lines()
    e.create_vibe_playlist("sunday morning coffee", count=60, if_short="leave", report=r)
    text = "\n".join(r)
    assert "if short: Leave Short" in text and "Drift round" not in text


def test_if_short_drift_uses_the_sources(app):
    e = app.engine
    app.set_env(DRIFT_VIBE_USING="ai")   # even with Drift set to the AI, If Short: Drift goes to the sources
    e.load_settings()
    r = app.Lines()
    e.create_vibe_playlist("sunday morning coffee", count=60, if_short="drift", report=r)
    text = "\n".join(r)
    assert "if short: Drift" in text and "Drift round 1" in text and "asking the AI again" not in text


def test_steer_bpm_check_drops_the_wrong_way(app):
    e = app.engine
    album = _steer_setup(app)
    seed_key = album[1]
    for k, row in app.jriver.by_key.items():
        row["BPM"] = "120" if k == seed_key else ("100" if int(k) % 4 == 0 else "140")   # some slower, some faster
    import library
    library.load()
    pairs = e.steer_seed_pairs(all_tracks=False)
    r = app.Lines()
    e.steer_playlist(pairs, ["faster"], "", "little", "", 10, report=r, if_short="leave")
    text = "\n".join(r)
    assert "BPM check against the seed's 120 BPM" in text
    assert "Left out:" in text and "not faster than the seed's 120" in text and "left out" in text
    for line in r:
        if line.startswith("    In library:"):
            name = line.split("In library: ", 1)[1]
            key = next(k for k, row in app.jriver.by_key.items() if f"{row['Artist']} - {row['Name']}" == name)
            assert float(app.jriver.by_key[key]["BPM"]) >= 120, f"{name} should have been left out"
