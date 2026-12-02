"""
Settings > About names every music source and every AI provider, so none is left out when one is added.
"""


def test_about_intro_names_every_source_and_ai_provider(app):
    import settings_gui
    intro = settings_gui.ABOUT_INTRO
    for key, name in settings_gui.SOURCE_NAMES:
        if key != "ai":
            assert name in intro, f"{name} is missing from the About intro"
    for key, name in app.engine.AI_PROVIDERS:
        assert name.split(" (")[0] in intro, f"{name} is missing from the About intro"


def test_credits_name_every_source_and_ai_provider(app):
    import settings_gui
    credits = " ".join(name for name, _url in settings_gui.CREDITS)
    for key, name in settings_gui.SOURCE_NAMES:
        if key != "ai":
            assert name in credits, f"{name} is missing from Credits"
    for key, name in app.engine.AI_PROVIDERS:
        assert name.split(" (")[0] in credits, f"{name} is missing from Credits"


def test_last_fm_is_credited_as_its_api_terms_ask(app):
    """Last.fm's API terms ask for "Powered by AudioScrobbler" with a link to Last.fm (2 Dec 2026)."""
    import settings_gui
    assert ("Last.fm, powered by AudioScrobbler", "https://www.last.fm") in settings_gui.CREDITS
