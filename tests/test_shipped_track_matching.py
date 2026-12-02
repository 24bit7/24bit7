"""
Track Matching as shipped (Ben, 2 Dec 2026, "Yes, make that the default"): ListenBrainz and YouTube, neither
needing a key, with no agreement needed, so the songs both name come first and the rest follow from either.
Before it a fresh install asked Last.fm and YouTube with two to agree, and Last.fm's API now needs Pro.
"""


def env_lines(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line and not line.startswith("#"))


def test_a_fresh_env_matches_tracks_on_listenbrainz_and_youtube_with_no_agreement_needed(app):
    shipped = env_lines(app.engine.DEFAULT_ENV)
    assert shipped["SIMILAR_TRACK_SOURCES"] == "listenbrainz,youtube"
    assert shipped["SIMILAR_TRACK_MIN_AGREEMENT"] == "1"
    assert all(app.engine.source_has_key(code) for code in ("listenbrainz", "youtube")), "no key needed"


def test_a_missing_setting_reads_as_shipped(app, monkeypatch):
    engine = app.engine
    monkeypatch.delenv("SIMILAR_TRACK_SOURCES", raising=False)
    monkeypatch.delenv("SIMILAR_TRACK_MIN_AGREEMENT", raising=False)
    monkeypatch.setattr(engine, "load_dotenv", lambda *a, **k: None, raising=False)
    engine.load_settings()
    try:
        assert engine.SIMILAR_TRACK_SOURCES == ["listenbrainz", "youtube"]
        assert engine.SIMILAR_TRACK_MIN_AGREEMENT == 1
    finally:
        monkeypatch.undo()
        engine.load_settings()


def test_a_fresh_installs_track_matching_playlist_is_made_from_it(app):
    import buttons
    env = env_lines(app.engine.DEFAULT_ENV)
    tracks = next(b for b in buttons.standard_buttons(env) if b["kind"] == "tracks")
    settings = tracks["settings"]
    assert settings.get("SIMILAR_TRACK_SOURCES", env["SIMILAR_TRACK_SOURCES"]) == "listenbrainz,youtube"
    assert settings.get("SIMILAR_TRACK_MIN_AGREEMENT", env["SIMILAR_TRACK_MIN_AGREEMENT"]) == "1"
