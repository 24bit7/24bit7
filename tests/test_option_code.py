"""
A dropdown's label maps back to its saved value in any language (2 Nov 2026). The Mix section's Combine
box showed t("Alternate"), so in German option_code saw "Abwechseln", matched nothing, fell back to the
first option (Shuffle), hid the Pattern row and saved the wrong combine on any change. Combine went on
1 Dec 2026; the rule is checked here with a list of the same shape.
"""



def test_a_translated_label_maps_to_its_code(app):
    import i18n   # after the fixture's fresh import, so it's the i18n settings_gui uses
    import buttons
    import settings_gui
    try:
        i18n.set_language("de")
        choices = [("off", "Off"), ("on", "On")]
        assert i18n.t("On") == "An", "the German the box shows"
        assert settings_gui.option_code(choices, "An") == "on"
        assert settings_gui.option_code(choices, "On") == "on", "the English still works"
        assert settings_gui.option_code(choices, "nonsense") == "off", "unknown: the first option"
    finally:
        i18n.set_language("en")
