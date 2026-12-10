# Text and translation rules

Read this before changing any user-facing text.

## How text goes through t()

- `from i18n import t`, then `t("English text")`. Numbers and names are `{blanks}` filled by `t(text, n=3)`. Never stitch sentences from fragments.
- Add the German to `locale\de.json` in the same change; `tests\test_i18n.py` fails otherwise.
- English kept in a constant at the top of a file is marked `N_("...")` and passed through `t()` where it's shown (the file is read before the language is set).
- Values the code reads or compares (a switch's "Off", a dropdown's "Same zone", a button the code finds by name) stay English in code and are shown through `t()`. `ClickThrough` does this itself, a button keeps its English in `_name`, and a list of choices is marked with `N_()`.
- Song, artist and album names are never translated.

## German

- "du" (Ben, 20 Oct 2026), standard spelling with ß.
- Setting and button names match the screens. A message that names a screen ("Settings > Keys") uses the German names.
- Feature names stay English: "Playlist", "Non-stop", "Drift", "Deep Cuts", "Review", "Seed", "Playing Now" and the rest.
- Glossary: Play tab "Abspielen", Discover "Entdecken", Settings "Einstellungen"; Settings tabs Sources "Quellen", Playlist "Playlist", Filters "Filter", Keys "Schlüssel", Other "Sonstiges", About "Info", Voice Commands "Sprachbefehle"; Output "Ausgabe", Same zone "Gleiche Zone", Sign In to Tidal "Bei Tidal anmelden", Console "Konsole", Preview "Vorhören", track "Titel", artist "Künstler", library "Bibliothek", session "Sitzung", ticked "angehakt".
- JRiver's own names (from Helmut, 6 Nov 2026): Playing Now list "Aktuelle Wiedergabe" ("in der Aktuellen Wiedergabe"), Media Network "Mediennetzwerk", Tools > Options "Extras > Optionen", Library Tools > Analyze Audio "Extras > Erweiterte Werkzeuge > Audioanalyse". 24bit7's own Seed value "Playing Now" (the Playing Now column, Steer's "Playing Now (alle)") stays English.
- "Authentication" and "Use Media Network to share this library" keep their English until Helmut gives the German.
- Retake the German shots (`py screenshots.py --lang de`) whenever the English ones are retaken.
