"""
24bit7 - Settings tab.

A frame (embedded in the main window's notebook) that reads current values from
.env, presents them as sub-tabbed controls, and auto-saves changes back to .env
whenever a control changes. Comments, blank lines and unmanaged keys are
preserved; only managed keys are updated or appended. Text fields save when
focus leaves them (so half-typed keys aren't written); checkboxes and dropdowns
save immediately. The engine picks up the file via its .env mod-time check.
Each page is made of boxed sections; a setting's explanation sits behind a small
? beside it, shown while the pointer is over it.
"""

import os
import re
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import ttk, messagebox, filedialog

import engine
import tray
import voice
import hotkeys
import saved_playlists
import filters
import genres
import buttons
import devices
import ai_usage
import i18n
import tabs
import radio
import source_info
import tour
from tabs import TabbedPane, PALETTE, FlatButton, TCombobox, NamePrompt, PromptWindow, PickRow
from multiroom import clockcheck, fetch as mr_fetch, mcws as mr_mcws, output as mr_output, profiles as mr_profiles
from multiroom import sonos as mr_sonos
from datetime import datetime
from i18n import N_, t, tn

ENV_FILE = engine.ENV_FILE   # single source of truth for where .env lives

# The Voice Commands guides, on GitHub (linked from the bottom of Settings > Voice Commands)
DOCS_URL = "https://github.com/24bit7/24bit7/blob/main/docs/"
VOICE_DOCS = [(N_("How Voice Commands work"), DOCS_URL + "MANUAL.md#voice-commands",
               N_("What it does, what you can say, and how zones and devices fit together.")),
              (N_("Setting up the Alexa skill"), DOCS_URL + "MANUAL.md#setting-up-the-alexa-skill",
               N_("Step by step, from an Amazon developer account to your first command."))]

# --- About tab -------------------------------------------------------------
REPO_URL = "https://github.com/24bit7/24bit7"
FORUM_URL = "https://yabb.jriver.com/interact/index.php/topic,144381.0.html"   # the JRiver forum thread; empty hides the link
MANUAL_PDF = "24bit7_Manual.pdf"   # shipped next to 24bit7.exe in the release zip
MANUAL_PDFS = {"de": ("24bit7_Handbuch.pdf", "MANUAL.de.md")}   # other languages' manuals, and their source
# The About tab's opening lines: they name every music source and every AI provider
ABOUT_INTRO = (N_("Builds playlists from your own JRiver library around whatever is playing, using "
               "Last.fm, ListenBrainz, Deezer, Tidal and YouTube Music. It runs without AI; the AI "
               "features are optional and need your own key for Anthropic, OpenAI or Google Gemini, "
               "or a local model through Ollama."))
# Settings > Voice Commands > New Playlists: (saved value, label shown)
VOICE_NEW_OPTIONS = [("after", N_("After this track")), ("now", N_("Play now"))]

# The voice commands, as in the manual's Voice Commands chapter
VOICE_COMMAND_LIST = [
    ("songs by <artist>", N_("Artist's Top Tracks")),
    ("music like <artist>", N_("Similar Artists, seeded from the artist's most popular track")),
    ("tracks like <song>  (by <artist>)", N_("Similar Tracks")),
    ("genre <anything>", N_("AI Playlist, e.g. \"genre nu metal with grunge\" (needs the AI set up)")),
    ("only <artist> <mood>", N_("AI Playlist of one artist you own, e.g. \"only chill Led Zeppelin\" (needs the AI set up)")),
    ("album <name>", N_("Plays the album now, in track order")),
    ("song <title>  (by <artist>)", N_("Plays the song now, then stops")),
    ("playlist <name>", N_("Plays one of your JRiver playlists or smartlists now")),
    ("shuffle songs by <artist>", N_("Every track by the artist in your library, shuffled")),
    ("skip / next / next song", N_("The next track in that device's zone")),
    ("who is this / what's playing", N_("Alexa says the track, artist and album")),
    ("more like this / more of this", N_("Similar Tracks seeded from what's playing")),
    ("more artists like this", N_("Similar Artists seeded from what's playing")),
    ("switch / switch to <zone>", N_("Moves what's playing to another zone (Enable Switch To)")),
    ("stop / pause / resume the music", N_("On that device's zone")),
    ("keep it going / non stop / go continuous", N_("Non-stop, once, for whatever is playing")),
    ("radio <station> / radio", N_("Plays a Radio station; \"radio\" alone lists the last five played to choose from")),
    ("top up, then a command", N_("The next command joins what's left of Playing Now instead of replacing it")),
    ("list commands / help", N_("Alexa reads the commands once")),
]
CREDITS = [
    ("Last.fm, powered by AudioScrobbler", "https://www.last.fm"),   # the credit its API terms ask for (2 Dec 2026)
    ("ListenBrainz", "https://listenbrainz.org"),
    ("MusicBrainz", "https://musicbrainz.org"),
    ("Deezer", "https://www.deezer.com"),
    ("Tidal", "https://tidal.com"),
    ("YouTube Music (via ytmusicapi)", "https://github.com/sigma67/ytmusicapi"),
    ("Discogs", "https://www.discogs.com"),
    ("Anthropic (Claude)", "https://www.anthropic.com"),
    ("OpenAI", "https://openai.com"),
    ("Google Gemini", "https://ai.google.dev"),
    ("Ollama", "https://ollama.com"),
    ("JRiver Media Center", "https://jriver.com"),
]

THANKS = [   # Settings > About > Thanks, and the README's Thanks section
    ("datdude", N_("Early testing and ideas, including Switch Profiles.")),
    ("Helmut", N_("Shaping Review.")),
    ("Denis", N_("The local AI work, testing it with Ollama and Gemma 3 4B, and testing 24bit7 against a 187,000-track library.")),
]


# Listed alphabetically by display name
SOURCE_NAMES = [("ai", "AI"), ("deezer", "Deezer"),
                ("lastfm", "Last.fm"), ("listenbrainz", "ListenBrainz"),
                ("tidal", "Tidal"), ("youtube", "YouTube")]
# Artist Matching's own list: Deezer Radio (1 Dec 2026) gives songs, not artists, so it's offered there alone,
# and it's ticked by itself: ticking it unticks the others, and ticking another unticks it (one source a config)
SIMILAR_SOURCE_NAMES = sorted(SOURCE_NAMES + [(engine.DEEZER_RADIO, engine.DEEZER_RADIO_NAME)], key=lambda s: s[1].lower())
MOST_SOURCES = 5   # a playlist's stack of sources: five tabs fit the page, and each is another round of asking
SOURCE_KEY = {"artists": "SIMILAR_SOURCES", "tracks": "SIMILAR_TRACK_SOURCES", "top": "TOP_TRACK_SOURCES"}
# A playlist's filters (Ben, 1 Dec 2026: "+ Add Filter"), one set for all its sources, in the order their rows show.
# Each is a row in the Filters section while it's on: + Add Filter switches one on, Remove switches it off.
# in the one fold, as plain rows (2 Dec 2026: Drift moved to The Finished Playlist as If It Comes Up Short)
MORE_SECTIONS = ("Shortcut", "Hidden Tracks", "If All Else Fails", "Run After Building", "Review Mode")
# When This Playlist Ends: Non-stop, asked as a question (Ben, 1 Dec 2026)
ENDS_OPTIONS = [("off", N_("Stop")), ("tight", N_("Non-stop: Keep It Tight")), ("journey", N_("Non-stop: Wander"))]
COUNT_KEYS = {"artists": ("SIMILAR_ARTIST_TRACK_COUNT", "30"), "tracks": ("SIMILAR_TRACK_COUNT", "30"),
              "top": ("TOP_TRACKS_COUNT", "10"), "vibe": ("VIBE_TRACK_COUNT", "20")}   # each kind's number of tracks
FILTER_ORDER = ["hits", "tempo", "genre", "deep", "variety", "skip", "consensus", "moderator"]
FILTER_NAMES = {"hits": N_("Adaptive Selections"), "tempo": N_("Match Tempo"), "genre": N_("Same Genre"),
                "deep": N_("Deep Cuts"),
                "variety": N_("Variety"), "skip": N_("Skip Tracks Played"), "consensus": N_("Consensus"),
                "moderator": N_("Moderator")}
FILTER_LINES = {"hits": N_("Select From Hits: fewer songs from an artist with few hits, more from one with many."),
                "tempo": N_("Keep near the tempo of the seed."),
                "genre": N_("Keep to the seed's genre, or its Genre Families."),
                "deep": N_("Mix in songs from beyond the hits."),
                "variety": N_("A different pick each build: chosen at random from twice as many matches."),
                "skip": N_("Leave out what you've played lately."),
                "consensus": N_("Only what a circle of the seed's closest agrees on."),
                "moderator": N_("The AI checks the playlist and takes out what clashes. Uses AI credits.")}
HITS_CHOICES = {"down": N_("↓ Fewer if they have fewer"), "both": N_("↕ Fewer or more, up to half again")}   # Adaptive Selections
FILTER_SWITCH = {"hits":"ADAPTIVE_{G}", "tempo": "MATCH_TEMPO_{G}", "genre": "SAME_GENRE_{G}", "deep": "DEEP_CUTS_{G}", "skip": "SKIP_PLAYED_{G}",
                 "variety": "SIMILAR_TRACK_VARIETY",
                 "consensus": "INNER_CIRCLE_{G}", "moderator": "AI_MODERATOR_{G}"}
# A source picked on its own that a filter has nothing to work on: Deezer Radio and YouTube's queue give songs,
# so there are no top tracks to choose between and no list of artists for a circle; the queue plays as it comes
# Variety is Track Matching's (Ben, 2 Dec 2026: "rather than not applied, it should just not be there"): Artist
# Matching already picks at random from each artist's top tracks, and Deezer Radio from twice as many as wanted, so
# + Add Filter offers it only while a Track Matching source is in the playlist, and its row never says Not applied.
FILTER_ALWAYS_ELSEWHERE = {"variety"}
FILTER_NOT_FOR = {"hits": ("deezer_radio", "youtube"), "consensus": ("deezer_radio", "youtube"), "tempo": ("youtube",)}
SEVERAL = "several"   # the Source list's last entry: more than one source, ticked, with Must agree
SOURCE_ORDER = ["deezer", "deezer_radio", "listenbrainz", "youtube", "ai", "tidal", "lastfm"]   # as the list shows them
# A line under each source's name in the Source list (Ben, 1 Dec 2026): the shape of what it gives, by kind
SOURCE_SHAPES = {
    "artists": {"deezer": N_("Up to twenty related artists. The closest free match to Last.fm."),
                "deezer_radio": N_("Songs from the artist's radio. Reaches further, a little looser."),
                "listenbrainz": N_("What listeners play alongside. Broad, and leans to the big names."),
                "youtube": N_("The up-next queue for the track that's playing."),
                "ai": N_("Asks the AI for similar artists. Uses AI credits."),
                "tidal": N_("Tidal's similar artists: a long list, up to two hundred deep."),
                "lastfm": N_("Last.fm's similar artists. Its API has needed a Pro account since December 2026."),
                SEVERAL: N_("Tick more than one and say how many must agree.")},
    "tracks": {"listenbrainz": N_("Songs that listeners play around this one. Answers for about four songs in five."),
               "youtube": N_("The up-next queue for the track that's playing."),
               "ai": N_("Asks the AI for similar songs. Uses AI credits."),
               "tidal": N_("Tidal's similar tracks for the song that's playing."),
               "lastfm": N_("Last.fm's similar tracks. Its API has needed a Pro account since December 2026."),
               SEVERAL: N_("Tick more than one and say how many must agree.")},
    "top": {"deezer": N_("The artist's most played songs on Deezer."),
            "listenbrainz": N_("The artist's most listened songs, with real play counts."),
            "ai": N_("Asks the AI for the artist's best-known songs. Uses AI credits."),
            "tidal": N_("The artist's most popular songs on Tidal."),
            "lastfm": N_("The artist's most played songs on Last.fm. Its API has needed a Pro account since December 2026."),
            SEVERAL: N_("Tick more than one: their lists are blended.")},
}
# Why a source can't be asked, shown in amber in place of its line (Ben, 1 Dec 2026: greyed until its key is right)
SOURCE_NEEDS = {"lastfm": N_("Needs a key from a Last.fm Pro account. Add it under Settings > Keys."),
                "tidal": N_("Needs a Client ID and Secret, free from developer.tidal.com. Add them under Settings > Keys."),
                "ai": N_("Needs an AI key. Add it under Settings > Keys."),
                "listenbrainz": N_("Needs your free ListenBrainz token. Add it under Settings > Keys.")}
# Last.fm's own refusal of the key it has (sprint item 8, 2 Dec 2026), by engine.lastfm_refused()'s reason
LASTFM_TURNED_AWAY = {"pro": N_("Last.fm turned your key away: its API answers only keys on a Pro account. "
                                "Settings > Keys."),
                      "key": N_("Last.fm turned your key away, as it isn't a valid key. Settings > Keys.")}
ADD_SOURCE_NOTE = N_("Another source finds tracks its own way. Each source has a tab, they're shuffled together, "
                     "and nothing plays twice.")
# YouTube suggests artists only, so it isn't offered as a top-track source
TOP_SOURCE_NAMES = [s for s in SOURCE_NAMES if s[0] != "youtube"]
# Sources that can suggest tracks like a track
TRACK_SOURCE_NAMES = [("ai", "AI"), ("lastfm", "Last.fm"), ("listenbrainz", "ListenBrainz"), ("tidal", "Tidal"),
                      ("youtube", "YouTube")]


KEY_HELP = {
    "LASTFM_API_KEY": (N_("Last.fm API key"),
        N_("Create an API account at last.fm/api (Get an API account).\n"
        "Your key is shown on your account's API page.\n"
        "Since December 2026 Last.fm only answers keys on a Pro account.\n"
        "It's optional: Deezer, ListenBrainz and YouTube need no key.")),
    "LISTENBRAINZ_TOKEN": (N_("ListenBrainz token"),
        N_("Sign in at listenbrainz.org (uses a MusicBrainz account),\n"
        "then copy your User Token from listenbrainz.org/settings.\n"
        "It's free. Select From Hits needs it, for the listen counts.")),
    "TIDAL_CLIENT_ID": (N_("Tidal Client ID"),
        N_("At developer.tidal.com, sign in with a TIDAL account, open Dashboard\n"
        "and choose Create App. Copy the Client ID and Client Secret from the\n"
        "app's overview page into the two Tidal fields. It's free.")),
    "TIDAL_CLIENT_SECRET": (N_("Tidal Client Secret"),
        N_("At developer.tidal.com, sign in with a TIDAL account, open Dashboard\n"
        "and choose Create App. Copy the Client ID and Client Secret from the\n"
        "app's overview page into the two Tidal fields. It's free.")),
    "TIDAL_ACCOUNT": (N_("Sign In to Tidal"),
        N_("Only needed to send playlists to Tidal. At developer.tidal.com, open Dashboard\n"
        "and the app you made for the Client ID. Under Redirect URIs add\n"
        "http://localhost:47807/tidal and under Scopes tick playlists.read\n"
        "and playlists.write. Save, then press Sign In to Tidal here.")),
    "DISCOGS_TOKEN": (N_("Discogs token"),
        N_("Go to discogs.com/settings/developers and click\n"
        "'Generate new token' under Personal access token.")),
    "ANTHROPIC_API_KEY": (N_("Anthropic API key"),
        N_("At platform.claude.com, add billing credit under Settings,\n"
        "then create a key under API keys. Copy it once at creation.")),
    "OPENAI_API_KEY": (N_("OpenAI API key"),
        N_("At platform.openai.com, add billing credit under Settings,\n"
        "then create a key under API keys. Copy it once at creation.")),
    "GEMINI_API_KEY": (N_("Google Gemini API key"),
        N_("At aistudio.google.com, choose Get API key and create one.\n"
        "There's a free tier with lower limits; add billing for more.")),
    "OLLAMA_URL": (N_("Ollama"),
        N_("Install Ollama from ollama.com, then pull a model, for example\n"
        "ollama pull gemma3:4b. Ollama's address is usually the one filled\n"
        "in here; change it only if Ollama runs on another computer.")),
    "JRIVER_PASS": (N_("JRiver Media Network"),
        N_("Set the username and password in JRiver under\n"
        "Tools > Options > Media Network > Authentication.")),
}

KEY_FIELDS = ["LASTFM_API_KEY", "LISTENBRAINZ_TOKEN", "DISCOGS_TOKEN", "TIDAL_CLIENT_ID", "TIDAL_CLIENT_SECRET",
              "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "OLLAMA_URL", "OLLAMA_MODEL",
              "JRIVER_USER", "JRIVER_PASS"]
AI_FIELDS = {"anthropic": ["ANTHROPIC_API_KEY"], "openai": ["OPENAI_API_KEY"], "gemini": ["GEMINI_API_KEY"],
             "ollama": ["OLLAMA_URL", "OLLAMA_MODEL"]}   # Settings > Keys > AI shows the chosen provider's
AI_KEY_FIELDS = {k for fields in AI_FIELDS.values() for k in fields}
UNTESTED_NOTE = N_("Untested so far: please report how it goes on the JRiver forum or GitHub.")

NO_KEY_TEXT = N_("You need to set up the AI under Settings > Keys to use this function")
CONSOLE_QUERY_WARNING = (N_("Console Query sends the console, your settings (without keys) and 24bit7's "
                         "manual to your AI provider each time you ask a question. The first question costs a few "
                         "pence, more than the Moderator.\n\nTurn it on?"))
MODERATOR_CHOICES = [N_("Off"), N_("Relaxed"), N_("Balanced"), N_("Strict")]   # English: shown through t()
MODERATOR_LEVELS_HELP = (
    N_("Relaxed: removes only clear clashes, at most a fifth of the tracks.\n"
    "Balanced: removes anything that noticeably shifts the tone, energy or mood, at most two fifths.\n"
    "Strict: keeps only tracks close to the seed, however many that leaves. Drift can top a short "
    "playlist up.\n"
    "Tracks it doesn't know well enough to judge are always kept, and genre is never a reason on its own."))
def moderator_warning():
    """The one-off note when Moderator is first switched on, naming the chosen provider."""
    if engine.AI_PROVIDER == "ollama":
        return t("Moderator checks each playlist with your own AI model (Ollama), on your PC. It costs nothing.")
    return t("Moderator checks each playlist using your chosen AI ({name}), which uses a little credit from your "
             "{name} account. Each playlist costs a fraction of a penny.", name=engine.ai_provider_name())


NOTE_DELAY_MS = 500   # a note waits this long, so passing the pointer over a title doesn't flash one up
NOTE_WRAP = 720       # wide and short rather than narrow and tall


def scaled(widget, pixels):
    """A width designed at 100% display scaling, at this display's scaling."""
    try:
        return int(pixels * max(1.0, widget.winfo_fpixels("1i") / 96.0))
    except tk.TclError:
        return pixels


def follow_width(label, container, margin=24, minimum=300):
    """Wrapped text follows its container's width rather than a fixed number of pixels."""
    def fit(_event=None):
        try:
            right = container.winfo_rootx() + container.winfo_width()
            width = max(scaled(label, minimum), right - label.winfo_rootx() - margin)
        except tk.TclError:
            return
        if int(float(str(label.cget("wraplength")) or 0)) != width:
            label.config(wraplength=width)
    container.bind("<Configure>", fit, add="+")
    label.bind("<Map>", fit, add="+")


class Tooltip:
    """
    A small note shown while the pointer rests on a widget, after a short delay, or on a
    click (when click is True), when when() says so. Kept fully on screen.
    """

    def __init__(self, widget, text, when=lambda: True, click=True, delay=NOTE_DELAY_MS, wrap=None):
        self.widget, self.text, self.when, self.tip = widget, text, when, None
        self.wrap = wrap   # its width in pixels, or a function giving it; the usual width if None
        self.delay, self._pending = delay, None
        widget._has_note = True
        widget._tooltip = self
        widget.bind("<Enter>", lambda e: self._wait(), add="+")
        widget.bind("<Leave>", lambda e: self.hide(), add="+")
        if click:
            widget.bind("<Button-1>", lambda e: self.show(), add="+")
        widget.bind("<Destroy>", lambda e: self.hide(), add="+")

    def _wait(self):
        self._cancel()
        if self.delay:
            self._pending = self.widget.after(self.delay, self.show)
        else:
            self.show()

    def _cancel(self):
        if self._pending is not None:
            try:
                self.widget.after_cancel(self._pending)
            except tk.TclError:
                pass
            self._pending = None

    def show(self):
        self._cancel()
        if self.tip or not self.when():
            return
        try:
            x = self.widget.winfo_rootx()
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        except tk.TclError:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        tk.Label(self.tip, text=self.text, bg=PALETTE["tooltip_bg"], fg=PALETTE["tooltip_fg"], relief="solid",
                 borderwidth=1, justify="left", wraplength=self._wrap(), font=("Segoe UI", 9),
                 padx=10, pady=6).pack()
        self.tip.update_idletasks()   # its size, so it can be kept on screen
        w, h = self.tip.winfo_reqwidth(), self.tip.winfo_reqheight()
        sw, sh = self.tip.winfo_screenwidth(), self.tip.winfo_screenheight()
        x = max(0, min(x, sw - w - 4))
        if y + h > sh - 4:   # no room below: above the widget instead
            y = max(0, self.widget.winfo_rooty() - h - 4)
        self.tip.wm_geometry(f"+{x}+{y}")

    def _wrap(self):
        wrap = self.wrap() if callable(self.wrap) else self.wrap
        return wrap or scaled(self.widget, NOTE_WRAP)

    def hide(self):
        self._cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


def warn_moderator_once(parent):
    """The one-off credits warning, the first time Moderator is switched on anywhere."""
    if engine.MODERATOR_WARNED:
        return
    messagebox.showinfo(t("Moderator"), moderator_warning(), parent=parent)
    write_env({"MODERATOR_WARNED": "1"})
    engine.MODERATOR_WARNED = True


HEADING_FONT = "S24.heading"   # the Settings named fonts (tabs.settings_fonts), sized by A- and A+ (3 Nov 2026)
# the sections for the whole playlist, under its configs, in this order (English titles: see _fill_playlist)
WHOLE_SECTIONS = ("Consensus", "Moderator", "Drift", "Deep Cuts", "Non-stop", "Shortcut", "Hidden Tracks", "If All Else Fails",
                  "Run After Building")
HELP_FONT = "S24.body"
HELP_FG = "#666"
# Settings > Other > Multiroom: the keys its boxes hold besides MULTIROOM_ENABLED (kit settings, out of Profiles)
MULTIROOM_KEYS = ("MULTIROOM_LEADER", "MULTIROOM_FOLLOWER", "MULTIROOM_SERVER", "MULTIROOM_SPEAKER",
                  "MULTIROOM_DEVICE", "MULTIROOM_START", "MULTIROOM_RESUME", "MULTIROOM_DAC", "MULTIROOM_FROM")
VERDICT_FG = {"green": "#2e9e4f", "amber": "#d08a1a", "red": "#e05a5a"}   # Check Clock's verdict
# Check Clock's verdicts and the line under the Adjustments, worded here so they go through t(); the multiroom
# package keeps the English (clockcheck.Verdict.text, profiles.ENGLISH_LINES) for the command line
CLOCK_VERDICTS = {
    "no_answer": N_("The speaker didn't answer, so its clock can't be read. Multiroom won't start."),
    "nothing_playing": N_("The speaker answers, but nothing was playing, so the clock couldn't be checked. Play "
                          "something on it and try again."),
    "wrong_rate": N_("The speaker's counter doesn't keep time with this PC (it runs at {rate} of our clock), so the "
                     "rooms would drift apart. Multiroom won't start."),
    "ms_good": N_("Clock: millisecond position, {rtt} ms round trip, steady. Good."),
    "ms_slow": N_("Clock: millisecond position, {rtt} ms round trip, steady. Slow to answer, but usable."),
    "whole_seconds": N_("Clock: whole seconds only, {rtt} ms round trip, steady. Multiroom can run on it, but the "
                        "rooms may sit a few hundredths of a second apart. Worth trying."),
}
def _today():
    """Today as "10 Nov 2026", for the calibration's date."""
    import datetime
    d = datetime.date.today()
    return f"{d.day} {d.strftime('%b %Y')}"


CALIBRATION_PROBLEMS = {   # calibrate_fit's refusals, worded here
    "no_log": N_("The run's log is missing, so the recording can't be matched to it."),
    "no_pattern": N_("The Sonos's clicks weren't found in the recording at all."),
    "passage_lost": N_("The {passage} passage wasn't found where the run put it."),
    "too_few": N_("Only {found} of {expected} clicks were clear in the {passage} passage."),
    "scattered": N_("The {passage} passage's clicks spread by {scatter} ms, too much to trust."),
    "dac_negative": N_("The DAC delay came out below zero ({dac} samples), which can't be right."),
}
SOURCE_LINES = {
    "recording": N_("From your recording of {date}."),
    "typed": N_("Typed by hand."),
    "generic": N_("Generic: not measured yet. The rooms may be a few hundredths of a second apart until you calibrate."),
    "two_profiles": N_("From the {a} and {b} profiles."),
    "one_profile": N_("From the {a} profile."),
    "profiles": N_("From the profiles."),
}
LABEL_FONT = "S24.bold"
SECTION_FG = "#1f4e8c"    # section titles, in the logo blue
SECTION_EDGE = "#aab4c3"  # the thin line round each section
HELP_MARK_BG = "#8a97aa"


NOTE_TITLES = (tk.Label, ttk.Label, tk.Checkbutton, ttk.Checkbutton)


_FOLDS = []   # (outer, tidy) for every folding section built: a click elsewhere tidies the open ones that are off


def _fold_click(event):
    """A click anywhere in a Settings window: each folding section that's open but off, and wasn't clicked in,
    closes (Ben, 6 Nov 2026: an opened Consensus with nothing switched on had no way to close)."""
    widget = event.widget
    if isinstance(widget, str):
        return
    for item in list(_FOLDS):
        outer, tidy = item
        try:
            if not outer.winfo_exists():
                _FOLDS.remove(item)
                continue
            if outer.winfo_toplevel() is not widget.winfo_toplevel():
                continue
        except (tk.TclError, KeyError):
            _FOLDS.remove(item)
            continue
        w = widget
        while w is not None and w is not outer:
            w = getattr(w, "master", None)
        if w is None:
            tidy()


def _make_fold(outer, head, arrow, title_label, box, fold):
    """
    The fold of a section (2 Nov 2026, revised 6 Nov): open when its thing is on and closed when it's off;
    the header (arrow or title) opens and closes it either way, and a section opened while off closes by
    itself at the next click outside it if it's still off. A section you've closed while on stays closed
    until you open it again or the page is built again. Returns refold, run after a save.
    """
    state = {"open": True, "shut": False}   # shut: closed by hand while on

    def show(open_):
        if open_ and not state["open"]:
            box.pack(fill="both", expand=True)
        elif not open_ and state["open"]:
            box.pack_forget()
        state["open"] = open_
        arrow.config(text="\u25be" if open_ else "\u25b8")

    def is_on():
        try:
            return bool(fold())
        except (tk.TclError, KeyError, AttributeError):
            return state["open"]

    def refold():
        try:
            on = is_on()
            if not on:
                state["shut"] = False
            show(on and not state["shut"])
        except tk.TclError:
            pass

    def tidy():
        if state["open"] and not is_on():
            show(False)

    def header_clicked(_e=None):
        opening = not state["open"]
        state["shut"] = not opening and is_on()
        show(opening)   # the window's own click runs next and tidies the other sections, not this one
    for w in (head, arrow, title_label):
        w.bind("<Button-1>", header_clicked)
    top = outer.winfo_toplevel()
    if not getattr(top, "_fold_watch", False):
        top._fold_watch = True
        top.bind("<Button-1>", _fold_click, add="+")
    _FOLDS.append((outer, tidy))
    box.is_open = lambda: state["open"]
    box.open = lambda: show(True)
    box.refold = refold
    refold()
    return refold


def section_fold(box, fold):
    """
    Gives a section built by section() its fold after the fact, once the values it reads exist:
    the same rule, arrow and header click as section(fold=). Returns the refold function.
    """
    outer = box.master
    head = outer.winfo_children()[0]
    head_bg = head.cget("bg")
    title_label = next(w for w in head.winfo_children() if isinstance(w, tk.Label))
    arrow = tk.Label(head, text="\u25be", font=("Segoe UI", 8), fg=title_label.cget("fg"), bg=head_bg, cursor="hand2")
    arrow.pack(side="left", padx=(8, 0), pady=4, before=title_label)
    title_label.pack_configure(padx=(4, 0))
    title_label.config(cursor="hand2")
    return _make_fold(outer, head, arrow, title_label, box, fold)


def help_mark(parent, text, on=None):
    """
    A note for a setting, shown while the pointer rests on its title (the pointer
    becomes a question mark there). Returns an empty placeholder for the caller to
    pack or grid where the old ? went; once it's placed, the note goes on the row's
    title: the first label or tick box in that stretch of the row (back to the
    previous note), or in the same grid row. on names the title outright.
    If no title can be found, a ? is shown as before, so no note is ever lost.
    """
    anchor = tk.Frame(parent, width=1, height=1, bd=0, highlightthickness=0)
    anchor._note_text = text
    anchor._note_target = None
    anchor._pending = None
    if on is not None:
        _note_on(anchor, on)
    else:
        anchor._pending = anchor.after_idle(lambda: _place_note(anchor))
        anchor.bind("<Destroy>", lambda e: _cancel_note(anchor), add="+")
    return anchor


def _cancel_note(anchor):
    """
    A note still looking for its title when its row is torn down: the pending look is
    cancelled. Left to fire, Tk would run a command whose name a widget built since may
    have been given again (tkinter names them by id), with no event to pass it.
    """
    pending, anchor._pending = getattr(anchor, "_pending", None), None
    if pending:
        try:
            anchor.after_cancel(pending)
        except tk.TclError:
            pass


def _is_title(w):
    try:
        return isinstance(w, NOTE_TITLES) and str(w.cget("text")).strip() != "" \
            and not getattr(w, "_has_note", False)
    except tk.TclError:
        return False


def _note_title(anchor):
    """
    The title a placed note belongs to, or None. Looks in the note's own row first; if
    the note sits in a cell of its own (a box holding just the control), it looks
    beside that cell instead, up to two levels out.
    """
    spot = anchor
    for _ in range(3):
        title = _title_before(spot)
        if title is not None:
            return title
        spot = spot.master
        if spot is None or not spot.winfo_manager() or spot.master is None:
            return None
    return None


def _title_before(anchor):
    """The first title before this widget: in its grid row, or in its stretch of a packed row."""
    parent = anchor.master
    if anchor.winfo_manager() == "grid":
        info = anchor.grid_info()
        row, col = int(info["row"]), int(info["column"])
        before = [w for w in parent.grid_slaves(row=row)
                  if w is not anchor and int(w.grid_info()["column"]) < col]
        before.sort(key=lambda w: int(w.grid_info()["column"]))
        return next((w for w in before if _is_title(w)), None)
    if anchor.winfo_manager() != "pack":
        return None
    stretch = []
    for w in reversed(parent.winfo_children()[:parent.winfo_children().index(anchor)]):
        if hasattr(w, "_note_text"):   # the previous note's place: its title is behind it
            break
        stretch.append(w)
    return next((w for w in reversed(stretch) if _is_title(w)), None)


def _note_on(anchor, title):
    anchor._note_target = title
    Tooltip(title, anchor._note_text, click=False)
    try:
        title.config(cursor="question_arrow")
    except tk.TclError:
        pass


def _place_note(anchor):
    anchor._pending = None
    try:
        if not anchor.winfo_exists() or anchor._note_target is not None:
            return
        title = _note_title(anchor) if anchor.winfo_manager() else None
    except tk.TclError:
        return
    if title is not None:
        _note_on(anchor, title)
        return
    if not anchor.winfo_manager():   # not placed yet: look again once it is, for a while
        anchor._tries = getattr(anchor, "_tries", 0) + 1
        if anchor._tries < 50:
            anchor._pending = anchor.after(200, lambda: _place_note(anchor))
        return
    mark = tk.Label(anchor, text="?", font=("Segoe UI", 8, "bold"), fg=PALETTE["help_mark_fg"],
                    bg=PALETTE["help_mark_bg"], width=2, cursor="question_arrow")
    mark.pack()
    _note_on(anchor, mark)


def _english():
    """A translated section title back to its English (read when asked, after the language is set)."""
    return {t(k): k for k in tour.SECTION_NOTES}


def settings_text_size():
    """SETTINGS_FONT_SIZE from .env, within bounds: the size the Settings screens are drawn at (3 Nov 2026)."""
    try:
        size = int(read_env().get("SETTINGS_FONT_SIZE", tabs.SETTINGS_FONT_DEFAULT))
    except ValueError:
        size = tabs.SETTINGS_FONT_DEFAULT
    return max(tabs.SETTINGS_FONT_MIN, min(tabs.SETTINGS_FONT_MAX, size))


def ensure_fonts(widget):
    """The Settings named fonts, made now if this interpreter hasn't got them yet (a section built before the tab)."""
    try:
        tkfont.nametofont("S24.body", root=widget)
    except tk.TclError:
        tabs.settings_fonts(widget, settings_text_size())


def section(parent, title, help_text=None, row=None, title_fg=None, fold=None):
    """
    A Settings section: a solid header bar with its title (and optional ?), black in
    dark and grey in light, over a thin-edged box. Returns the box to build the
    section's controls in. Stacked with grid in column 0 of parent, one under
    another, or at row if given.
    fold (2 Nov 2026, revised 6 Nov): a function saying whether the section's thing is on.
    Given, the section is open when it's on and closed when it's off, with an arrow in the
    header that opens and closes it; one opened while off closes at the next click outside
    it if still off (_make_fold). box.refold() re-reads the state (after a save).
    """
    ensure_fonts(parent)
    edge = PALETTE["section_edge"]
    outer = tk.Frame(parent, bd=0, highlightthickness=1, highlightbackground=edge, highlightcolor=edge)
    outer.section_title = _english().get(title, title)   # for Take a Tour, which lights sections by title (tour.py)
    head_bg = PALETTE.get("head_bg") or outer.cget("bg")
    head = tk.Frame(outer, bg=head_bg)
    head.pack(fill="x")
    fg = title_fg or PALETTE.get("head_fg") or PALETTE["section_fg"]
    arrow = None
    if fold is not None:
        arrow = tk.Label(head, text="\u25be", font=("Segoe UI", 8), fg=fg, bg=head_bg, cursor="hand2")
        arrow.pack(side="left", padx=(8, 0), pady=4)
    title_label = tk.Label(head, text=title, font=HEADING_FONT, fg=fg, bg=head_bg, cursor="hand2" if fold else "")
    title_label.pack(side="left", padx=(10 if fold is None else 4, 0), pady=4)
    if help_text:
        help_mark(head, help_text).pack(side="left", padx=(6, 0))
    box = tk.Frame(outer, padx=14, pady=10)
    box.pack(fill="both", expand=True)
    box.head = head   # for a link at the right of the bar (a source's + Add Source, 1 Dec 2026)
    if row is None:
        row = parent.grid_size()[1]
    outer.grid(row=row, column=0, sticky="ew", pady=(0, 14))
    parent.grid_columnconfigure(0, weight=1)
    if fold is not None:
        _make_fold(outer, head, arrow, title_label, box, fold)
    else:   # always on: refold is a no-op, and there's no is_open, so a test can tell the folding sections apart
        box.refold = lambda: None
    return box


def read_env():
    values = {}
    if os.path.isfile(ENV_FILE):
        with open(ENV_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip()
    return values


def write_env(updates):
    """
    Updates managed keys in place, preserving comments, blanks and unmanaged
    keys. A key whose value is None is removed from the file.
    """
    removals = {k for k, v in updates.items() if v is None}
    updates = {k: v for k, v in updates.items() if v is not None}
    lines = []
    if os.path.isfile(ENV_FILE):
        with open(ENV_FILE, encoding="utf-8") as f:
            lines = f.read().splitlines()
    seen = set()
    out = []
    for line in lines:
        stripped = line.lstrip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key in removals:
                continue
            if key in updates:
                out.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        out.append(line)
    appended = [f"{k}={v}" for k, v in updates.items() if k not in seen]
    if appended:
        if out and out[-1].strip():
            out.append("")
        out.extend(appended)
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


class ProfilePage:
    """
    One settings page: a button's (Settings > Buttons: its Sources and Playlist pages share
    one of these), or a JRiver Playlists page (Windows (Main), device_id None, or a device's).
    Holds its values (env), its controls (vars) and how it saves, so the same builder fills
    every page. columns: the Review Mode and Playing Now columns, on a standard button's page.
    """

    def __init__(self, kind, device_id, env, vars_, save):
        self.kind, self.device_id, self.env, self.vars, self.save = kind, device_id, env, vars_, save
        self.loading, self.body, self.resync = False, None, lambda: None
        self.button, self.columns = None, device_id is None

    def values(self):
        """The page's settings as .env strings: only the controls it has (a button's page has one kind's)."""
        if self.kind == "saved":   # the Saved Playlists page keeps its own table
            return self.collect()
        v = self.vars
        out = {}
        for group in ("SIMILAR_SOURCES", "SIMILAR_TRACK_SOURCES", "TOP_TRACK_SOURCES"):
            if group in v:
                out[group] = ",".join(code for code, tick in v[group].items() if tick.get())
        for key in ("SIMILAR_MIN_AGREEMENT", "SIMILAR_TRACK_MIN_AGREEMENT"):
            if key in v:
                out[key] = "1" if v[key].get() == "Off" else v[key].get()
        for key in ("LISTENBRAINZ_ALGORITHM", "LISTENBRAINZ_TRACK_ALGORITHM"):
            if key in v:
                out[key] = v[key].get()
        for group in engine.MODERATOR_GROUPS:
            key = f"AI_MODERATOR_{group.upper()}"
            if key in v:
                out[key] = v[key].get().lower()
        for key in PLAYLIST_TEXT_KEYS:
            if key in v:
                out[key] = v[key].get().strip()
        for key in ("SIMILAR_ARTIST_TRACK_LIMIT", "PN_SIMILAR_ARTIST_TRACK_LIMIT"):
            if key in v:
                out[key] = "1" if v[key].get() else "0"
        for group, (on, using, rounds, _) in getattr(self, "drift", {}).items():
            name = f"DRIFT_{group.upper()}"
            out[name] = "1" if on.get() else "0"
            out[f"{name}_USING"] = option_code(drift_using_options(group), using.get())
            if f"{name}_SOURCES_MODE" in v:
                out[f"{name}_SOURCES_MODE"] = option_code(DRIFT_SOURCE_MODES, v[f"{name}_SOURCES_MODE"].get())
                for kind in ("ARTIST", "TRACK"):
                    out[f"{name}_{kind}_SOURCES"] = ",".join(
                        code for code, tick in v[f"{name}_{kind}_SOURCES"].items() if tick.get())
                    agree = v[f"{name}_{kind}_AGREE"].get()
                    out[f"{name}_{kind}_AGREE"] = "1" if agree == "Off" else agree
            out[f"{name}_ROUNDS"] = rounds.get()
            if f"{name}_FROM" in v:
                out[f"{name}_FROM"] = v[f"{name}_FROM"].get()
            if f"{name}_MODERATOR" in v:
                out[f"{name}_MODERATOR"] = option_code(DRIFT_MODERATOR_OPTIONS, v[f"{name}_MODERATOR"].get())
        if "AI_MODERATOR_VIBE" in v:
            out["AI_MODERATOR_VIBE"] = v["AI_MODERATOR_VIBE"].get().lower()
        for g in ("ARTISTS", "TRACKS"):
            if f"INNER_CIRCLE_{g}" in v:
                out[f"INNER_CIRCLE_{g}"] = "1" if v[f"INNER_CIRCLE_{g}"].get() else "0"
                out[f"INNER_CIRCLE_{g}_SIZE"] = v[f"INNER_CIRCLE_{g}_SIZE"].get()
                out[f"INNER_CIRCLE_{g}_AGREE"] = v[f"INNER_CIRCLE_{g}_AGREE"].get()
                out[f"INNER_CIRCLE_{g}_FALLBACK"] = "1" if v[f"INNER_CIRCLE_{g}_FALLBACK"].get() else "0"
                out[f"INNER_CIRCLE_{g}_FALLBACK_MIN"] = v[f"INNER_CIRCLE_{g}_FALLBACK_MIN"].get().strip() or "10"
        if "FALLBACK_SPOKEN" in v:
            out["FALLBACK_SPOKEN"] = "1" if v["FALLBACK_SPOKEN"].get() else "0"
        for key in ("ADAPTIVE_ARTISTS", "ADAPTIVE_TOP"):   # Select From Hits: off, down or both
            if key in v:
                out[key] = engine.hits_mode(v[key].get())
        for group in engine.TEMPO_GROUPS:   # Match Tempo: off, prefer or strict
            if f"MATCH_TEMPO_{group.upper()}" in v:
                out[f"MATCH_TEMPO_{group.upper()}"] = v[f"MATCH_TEMPO_{group.upper()}"].get()
        for group in engine.GENRE_GROUPS:   # Same Genre: off, genre or family
            if f"SAME_GENRE_{group.upper()}" in v:
                out[f"SAME_GENRE_{group.upper()}"] = v[f"SAME_GENRE_{group.upper()}"].get()
        for group in engine.PLAYED_GROUPS:
            g = group.upper()
            if f"SKIP_PLAYED_{g}" not in v:   # another kind's section: not on this page
                continue
            out[f"SKIP_PLAYED_{g}"] = "1" if v[f"SKIP_PLAYED_{g}"].get() else "0"
            out[f"SKIP_LONG_CLOSERS_{g}"] = engine.closer_stored(
                option_code(CLOSER_MODE_OPTIONS, v[f"SKIP_LONG_CLOSERS_{g}"].get()))
            minutes = str(v[f"LONG_CLOSER_MINUTES_{g}"].get()).strip() if f"LONG_CLOSER_MINUTES_{g}" in v else ""
            if minutes.isdigit():
                out[f"LONG_CLOSER_MINUTES_{g}"] = str(min(30, max(3, int(minutes))))
            if f"IF_ALL_ELSE_FAILS_{g}" in v:
                out[f"IF_ALL_ELSE_FAILS_{g}"] = "1" if v[f"IF_ALL_ELSE_FAILS_{g}"].get() else "0"
                out[f"IF_ALL_ELSE_FAILS_{g}_MODE"] = option_code(FALLBACK_MODE_OPTIONS,
                                                                 v[f"IF_ALL_ELSE_FAILS_{g}_MODE"].get())
                for part in ("PATH", "PLAYLIST", "PLAYLIST_NAME"):
                    out[f"IF_ALL_ELSE_FAILS_{g}_{part}"] = v[f"IF_ALL_ELSE_FAILS_{g}_{part}"].get().strip()
            out[f"NONSTOP_{g}"] = "1" if v[f"NONSTOP_{g}"].get() else "0"
            out[f"NONSTOP_{g}_RESEED"] = option_code(NONSTOP_RESEED_OPTIONS, v[f"NONSTOP_{g}_RESEED"].get())
            if f"NONSTOP_{g}_MODE" in v:
                out[f"NONSTOP_{g}_MODE"] = v[f"NONSTOP_{g}_MODE"].get()
            out[f"RUN_AFTER_{g}"] = "1" if v[f"RUN_AFTER_{g}"].get() else "0"
            out[f"RUN_AFTER_{g}_PATH"] = v[f"RUN_AFTER_{g}_PATH"].get().strip()
            if f"NONSTOP_{g}_USING" in v:
                out[f"NONSTOP_{g}_USING"] = option_code(NONSTOP_USING_OPTIONS, v[f"NONSTOP_{g}_USING"].get())
        if "NONSTOP_VIBE_WITH" in v:
            out["NONSTOP_VIBE_WITH"] = option_code(NONSTOP_WITH_OPTIONS, v["NONSTOP_VIBE_WITH"].get())
        for group in engine.DEEP_CUT_GROUPS:
            g = group.upper()
            if f"DEEP_CUTS_{g}_SHARE" in v:
                out[f"DEEP_CUTS_{g}_SHARE"] = v[f"DEEP_CUTS_{g}_SHARE"].get().strip() or "10"
            if f"DEEP_CUTS_{g}" in v:
                out[f"DEEP_CUTS_{g}"] = option_code(DEVICE_DEEP_CUTS, v[f"DEEP_CUTS_{g}"].get())
        if "NONSTOP_TOP_REST" in v:
            out["NONSTOP_TOP_REST"] = "1" if v["NONSTOP_TOP_REST"].get() else "0"
            out["NONSTOP_TOP_REST_COUNT"] = v["NONSTOP_TOP_REST_COUNT"].get().strip().lower()
        return out


# Playlist settings saved as typed (spin boxes and dropdowns)
PLAYLIST_TEXT_KEYS = ["SIMILAR_ARTIST_TRACK_COUNT", "SIMILAR_ARTIST_LIMIT", "TRACKS_PER_ARTIST_POOL",
                      "TRACKS_PER_ARTIST_PICK", "SIMILAR_TRACK_COUNT", "SIMILAR_TRACK_PER_ARTIST",
                      "SIMILAR_TRACK_ORDER", "SIMILAR_TRACK_VARIETY", "TOP_TRACKS_COUNT", "TOP_TRACKS_ORDER",
                      "VIBE_TRACK_COUNT", "VIBE_PER_ARTIST",
                      "SKIP_PLAYED_ARTISTS_DAYS", "SKIP_PLAYED_TRACKS_DAYS",
                      "SKIP_PLAYED_TOP_DAYS", "SKIP_PLAYED_VIBE_DAYS",
                      # each playlist's own Playing Now figures (3 Dec 2026)
                      *engine.PLAYING_NOW_ARTIST_FIGURES, *engine.PLAYING_NOW_TRACK_FIGURES]

# Drift using: (saved value, label shown). AI is for vibe playlists only, and never the default.
DRIFT_USING_OPTIONS = [("artists", N_("Similar artists")), ("tracks", N_("Similar tracks")), ("ai", "AI")]
# AI Playlist's Drift choices say plainly which ones use the AI
VIBE_DRIFT_USING_OPTIONS = [("artists", N_("Similar artists (no AI)")), ("tracks", N_("Similar tracks (no AI)")),
                            ("ai", N_("AI (uses credits)"))]
DRIFT_SOURCE_MODES = [("same", N_("Same as the Sources")), ("custom", N_("Custom Sources"))]
# If All Else Fails: what happens when a build finds nothing at all
FALLBACK_MODE_OPTIONS = [("shuffle", N_("Shuffle Genre")), ("file", N_("Run File")), ("playlist", N_("Play Playlist"))]
FALLBACK_HELP = (N_("When a build finds nothing at all. Shuffle Genre plays songs from your library in the seed "
                 "track's genre (or the artist's most common genre), at a similar tempo when the seed has a BPM "
                 "tag, leaving out the seed artist and anything played recently. Run File starts a file of your "
                 "own, such as a .bat, and Run After Building is skipped for that build. Play Playlist plays one "
                 "of your JRiver playlists or smartlists, as JRiver gives it. Unticked, the build ends with a "
                 "message."))
SPOKEN_HELP = (N_("For voice commands and keyboard shortcuts that play in a zone: before the music starts, "
               "Windows' own voice says why in that zone. The message is a short WAV file played in JRiver, so "
               "it shows in Playing Now. One setting for every playlist type. Off to start."))
NO_PLAYLIST = N_("No playlist chosen")


def choose_playlist(parent, on_pick):
    """A small window to pick a JRiver playlist or smartlist: most used first, then the rest, with a search."""
    import playmix
    try:
        playlists = saved_playlists.scan()
    except Exception:
        playlists = None
    win = tk.Toplevel(parent)
    win.title(t("Choose a Playlist"))
    win.transient(parent.winfo_toplevel())
    win.resizable(False, False)
    search = ttk.Entry(win, width=48)
    search.pack(fill="x", padx=10, pady=(10, 6))
    lb = tk.Listbox(win, height=14, width=52, activestyle="none", exportselection=False, font=("Segoe UI", 9))
    lb.pack(fill="both", expand=True, padx=10)
    items = []

    def fill(*_):
        lb.delete(0, "end")
        items.clear()
        if playlists is None:
            lb.insert("end", t("JRiver isn't answering, so there are no playlists to show."))
            items.append(None)
            return
        used, rest = playmix.picker_order(playlists, search.get())
        for p, _count in used:
            lb.insert("end", p["Name"])
            items.append(p)
        if used and rest:
            lb.insert("end", "")
            items.append(None)
        for p in rest:
            lb.insert("end", p["Name"] + (f"   ({p['Folder']})" if p.get("Folder") not in (None, "", saved_playlists.ROOT)
                                          else ""))
            items.append(p)
        if not items:
            lb.insert("end", t("No playlists match"))
            items.append(None)

    def pick(_e=None):
        sel = lb.curselection()
        item = items[sel[0]] if sel else next((x for x in items if x is not None), None)
        if item is None:
            return
        on_pick(item)
        win.destroy()

    buttons = tk.Frame(win)
    buttons.pack(fill="x", padx=10, pady=10)
    ttk.Button(buttons, text=t("Cancel"), command=win.destroy).pack(side="right")
    ttk.Button(buttons, text=t("Choose"), command=pick).pack(side="right", padx=(0, 6))
    search.bind("<KeyRelease>", lambda e: fill() if e.keysym != "Return" else None)
    search.bind("<Return>", pick)
    lb.bind("<Double-Button-1>", pick)
    win.bind("<Escape>", lambda e: win.destroy())
    fill()
    search.focus_set()
    return win
# Drift: Off, or how each round picks its seeds
DRIFT_MODE_OPTIONS = [("off", N_("Off")), ("close", N_("Keep It Tight")), ("spread", N_("Spread"))]
# The Finished Playlist asks Drift as a question (Ben, 2 Dec 2026): If It Comes Up Short
SHORT_OPTIONS = [("off", N_("Leave It Short")), ("close", N_("Drift: Keep It Tight")), ("spread", N_("Drift: Spread"))]
DRIFT_MODE_HELP = (N_("When a playlist comes up short, Drift searches again using what's already been found.\n"
                   "Keep It Tight: seeds only from the first round's tracks, so nothing strays far from your "
                   "seed. If the first round was short, Drift may run out of seeds and finish short; the "
                   "console says when.\n"
                   "Spread: seeds from across the whole playlist, including what Drift has added, so it "
                   "can travel further while branching in several directions."))
# Moderator on Drift tracks, for Similar Artists and Similar Tracks
DRIFT_MODERATOR_OPTIONS = [("same", N_("Same as build")), ("off", N_("Off")), ("relaxed", N_("Relaxed")),
                           ("balanced", N_("Balanced")), ("strict", N_("Strict"))]
DRIFT_ARTIST_SOURCE_NAMES = [s for s in SOURCE_NAMES if s[0] != "ai"]   # Drift from the sources never uses the AI
DRIFT_SOURCES_HELP = (N_("Same as the Sources uses the sources ticked in this config. Custom "
                      "Sources lets Drift's rounds use different ones, for example steadier sources first "
                      "and more adventurous ones to fill the gaps."))
DRIFT_SAME_WARNING = (N_("Same sources keep Drift's picks closest to the seed. Custom Sources give Drift a "
                      "different route if the playlist finds nothing and provide a back-up route to build "
                      "out the playlist."))


def drift_using_options(group):
    """The Drift using choices for a Play option (AI only for AI Playlist)."""
    return VIBE_DRIFT_USING_OPTIONS if group == "vibe" else DRIFT_USING_OPTIONS[:2]

# The Play options, as the tabs inside Sources and Playlist

# Deep Cuts: the switch on a button's Playlist page
DEVICE_DEEP_CUTS = [("off", N_("Off")), ("spaced", N_("Spaced")), ("shuffled", N_("Shuffled"))]

# Non-stop dropdowns: (saved value, label shown)
NONSTOP_USING_OPTIONS = [("artists", N_("Similar artists")), ("tracks", N_("Similar tracks"))]
NONSTOP_RESEED_OPTIONS = [("last", N_("Last track")), ("second", N_("2nd track"))]
# Hidden Tracks (Ben, 13 Nov 2026): scanned (Listen for Them, the default) or the old rule by length (Over Minutes)
CLOSER_MODE_OPTIONS = [("listen", N_("Listen for Them")), ("off", N_("Off")), ("minutes", N_("Over Minutes"))]
SAVED_RESEED_OPTIONS = NONSTOP_RESEED_OPTIONS + [("whole", "Whole playlist")]   # JRiver Playlists rows only
NONSTOP_MODE_OPTIONS = [("off", N_("Off")), ("tight", N_("Keep It Tight")), ("journey", N_("Wander"))]
NONSTOP_MODE_HELP = (N_("When the last track of a playlist 24bit7 built starts, more are added so the music keeps going.\n"
                     "Keep It Tight: each time it adds more, it reseeds from a track of the original playlist, a different one "
                     "each time, so the evening stays close to where it started. When every track has been used "
                     "as a seed, it carries on as Wander, and the console says so.\n"
                     "Wander: each time it adds more, it reseeds from where the music has got to (Reseed "
                     "from), so the evening travels."))
NONSTOP_WITH_OPTIONS = [("vibe", N_("More from the AI")), ("artists", N_("Similar artists")), ("tracks", N_("Similar tracks"))]
# Saved Playlists dropdowns
SAVED_NONSTOP_OPTIONS = [("no", N_("No")), ("artists", N_("Similar artists")), ("tracks", N_("Similar tracks"))]
SAVED_SKIP_OPTIONS = [("0", N_("Off")), ("1", N_("1 day")), ("2", N_("2 days")), ("3", N_("3 days")), ("7", N_("7 days")),
                      ("14", N_("14 days")), ("30", N_("30 days"))]
CACHE_KEEP_OPTIONS = [("month", N_("1 Month")), ("year", N_("1 Year")), ("permanent", N_("Permanent"))]
# Restore JRiver (17 Nov 2026): what a request that finds JRiver not answering does; engine.restore_plan
RESTORE_OPTIONS = [("off", N_("Off")), ("start", N_("Start If Closed")),
                   ("restart", N_("Start If Closed, Restart If Hung"))]
RESTORE_NOTES = {
    "off": N_("24bit7 tells you JRiver isn't answering and leaves it to you."),
    "start": N_("If JRiver isn't running, 24bit7 starts its Media Server and carries on."),
    "restart": N_("If JRiver is running but hasn't answered for ten seconds, 24bit7 closes it, by force if it won't "
                  "close, and starts it again. A forced close while JRiver is writing to its library could damage the "
                  "library, so make sure JRiver's automatic library backups are switched on."),
}
CREDITS_SCOPE_OPTIONS = [("current", N_("Album/Current Track")), ("all", N_("Album/All Tracks"))]
CREDITS_FIRST_OPTIONS = [("track", N_("Tracks")), ("album", N_("Album"))]
CLEAR_CACHE_OPTIONS = [("month", N_("Older Than 1 Month")), ("year", N_("Older Than 1 Year")), ("all", N_("Clear All"))]
ALL_FOLDERS = N_("All folders")   # the JRiver Playlists folder filter's first choice


def table_colours():
    """(heading, odd row, even row) backgrounds for the Saved Playlists table, light or dark."""
    import tabs
    if tabs.THEME == "dark":
        return "#000000", "#1f2023", "#2a2c30"
    return "#bfc3c9", "#ffffff", "#f3f4f6"


# The ? beside each Number of tracks
LIMIT_HELP = N_("Ticked, the playlist stops at this many tracks, picked at random from everything found. Unticked, every track found goes in: Number of artists times Tracks per artist selection, plus the seed artist's, so the playlist can run long, and Drift doesn't run as there's no target to fall short of. When Non-stop adds more, it keeps to this number.\nTo switch the random pick off altogether, set Tracks per artist selection to the same as Number of artist's top tracks (say 5 of 5) and untick this.")
TEMPO_CHOICES = [("off", N_("Off")), ("prefer", N_("Prefer")), ("strict", N_("Strict"))]   # Match Tempo (5 Nov 2026)
# Same Genre (Ben, 3 Dec 2026): a filter you add, so its row has no Off; Radio's page doesn't offer it
GENRE_CHOICES = [("off", N_("Off")), ("genre", N_("Only the Seed's Genre")), ("family", N_("The Seed's Genre or Family"))]
GENRE_HELP = N_("Keeps the playlist to the seed track's genre, read from your own Genre tags: each song's own tag, "
                "not its artist's, so a trip-hop band's dance remix is left out. The Seed's Genre or Family also "
                "keeps the genres in the seed's Genre Families, which you make under Settings > Global Filters > "
                "Genre Families. A song with no Genre tag is left out too, and the console says how many went. "
                "With Seed on Playing Now, every genre in Playing Now counts. A seed with no Genre tag: not in "
                "effect, and the console says so.")
TEMPO_HELP = N_("Uses your files' BPM tags to keep the playlist near the seed track's tempo. Half and double time "
                "count as a match.\nPrefer: where there's a choice, such as which of an artist's top tracks to "
                "pick, the closest tempos go first. Nothing is left out.\nStrict: only tracks within ten per cent "
                "of the seed's BPM. Tracks with no BPM tag are left out too, so the playlist may come up short, and "
                "the console says how many went.\nJRiver can fill BPM tags in for the whole library: Tools > "
                "Library Tools > Analyze Audio.")
SIMPLE_TEMPO_HELP = N_("Uses your files' BPM tags to pick, where there's a choice, the tracks closest to the seed "
                       "track's tempo. Half and double time count as a match. Nothing is left out. JRiver can fill "
                       "BPM tags in for the whole library: Tools > Library Tools > Analyze Audio.")
TARGET_HELP = N_('This is the target number of tracks. The playlist may come out shorter, depending on how many matches are in your library. If your playlists are often too short, tick Drift to fill them out.')
# How many artists a source's list is worth asking for (Ben, 1 Dec 2026, 20:31): Deezer's related artists stop
# at twenty; ListenBrainz's list is only good near the top. Any other source, or several, up to fifty.
ARTIST_CAPS = {"deezer": 20, "listenbrainz": 30}
ARTIST_TRACKS = "30"   # Artist Matching's Limit To as shipped; Deezer Radio's is engine.DEEZER_RADIO_TRACKS
RADIO_LINE_HELP = N_("Deezer Radio gives songs, not artists: about a hundred each time the seed artist's radio is "
                     "asked, different every time. 24bit7 asks two to four times, as many as it needs, and picks from "
                     "the songs you own, the ones named most often the most likely. At most: includes the seed artist.")
RADIO_PN_HELP = N_("The Play tab's Seed set to Playing Now: a few artists are picked at random from the whole list and "
                   "each one's radio is asked in turn, so the songs take turns between them. Tracks already in Playing "
                   "Now are left out.")


def source_codes(value):
    """A saved list of sources, "deezer,listenbrainz", as its codes."""
    return [c.strip().lower() for c in str(value or "").split(",") if c.strip()]


def artist_cap(codes):
    """The most artists worth asking these sources for: the deepest of them (fifty when none says otherwise)."""
    caps = [ARTIST_CAPS.get(c, 50) for c in codes if c != engine.DEEZER_RADIO]
    return max(caps) if caps else 50


VARIETY_HELP = N_("Yes: gathers up to twice the matches it needs and picks from them at random, the closest the most "
                  "likely, so the same seed gives a different playlist each run.\nNo: takes the closest matches in order "
                  "and stops at the number of tracks, so the same seed gives the same playlist.")
TOP_TARGET_HELP = N_("This is the target number of tracks. The playlist may come out shorter, depending on how many of the artist's top tracks are in your library.")


def option_code(options, label):
    """
    A dropdown's label back to the value saved in .env (the first option if it's not recognised). The
    label may be the English or its translation: a German Mix read Abwechseln as the first option,
    Shuffle, so the Pattern row never showed and a change saved the wrong combine (2 Nov 2026).
    """
    return next((code for code, shown in options if shown == label or t(shown) == label), options[0][0])


def option_label(options, code):
    return dict(options).get(code, options[0][1])

def drift_values(env, group):
    """A group's Drift settings from a tab's values, or Main's (with its carried-over top-up) if unset."""
    name = f"DRIFT_{group.upper()}"
    if name not in env:
        return engine.DRIFT[group]
    rounds = env.get(f"{name}_ROUNDS", "3")
    return {"on": env[name].strip().lower() in ("1", "true", "yes"),
            "using": {"tracks": "tracks", "ai": "ai"}.get(env.get(f"{name}_USING", ""), "artists")
                     if group == "vibe" else ("tracks" if env.get(f"{name}_USING", "") == "tracks" else "artists"),
            "rounds": int(rounds) if rounds.isdigit() else 3}


def set_enabled(widget, enabled):
    """Greys out (or brings back) every control inside widget. The ? marks stay live."""
    for child in widget.winfo_children():
        if isinstance(child, tk.Label) and child.cget("text") == "?":
            continue
        if isinstance(child, ttk.Widget):
            try:
                child.state(["!disabled"] if enabled else ["disabled"])
            except tk.TclError:
                pass
        elif isinstance(child, (tk.Label, tk.Spinbox, tk.Entry, tk.Checkbutton, tk.Button)):
            try:
                child.config(state="normal" if enabled else "disabled")
            except tk.TclError:
                pass
        set_enabled(child, enabled)


def sync_agreement(p, sources_key, agree_key, box_name, most):
    """Off, 2 ... the number of ticked sources (at most `most`); greyed out below two."""
    box = getattr(p, box_name, None)
    if box is None or sources_key not in p.vars:   # another kind's sources: not on this page
        return
    ticked = sum(1 for v in p.vars[sources_key].values() if v.get())
    if ticked < 2:
        box.config(state="disabled")
        return
    options = [N_("Off")] + [str(n) for n in range(2, min(ticked, most) + 1)]
    box.config(values=options, state="readonly")
    if p.vars[agree_key].get() not in options:
        p.vars[agree_key].set(options[-1])


def sync_drift(p):
    """Drift using and Rounds grey out while their Drift tick is off."""
    for on, _, _, boxes in p.drift.values():
        for cb in boxes:
            cb.config(state="readonly" if on.get() else "disabled")
    sync_drift_sources(p)
    # AI Playlist's moderator: only for Drift from the sources, and only with the AI set up
    mod_cb = getattr(p, "vibe_mod_cb", None)
    if mod_cb is not None and "vibe" in p.drift:
        on, using, _, _ = p.drift["vibe"]
        ok = (on.get() and option_code(drift_using_options("vibe"), using.get()) != "ai"
              and engine.ai_configured())
        mod_cb.config(state="readonly" if ok else "disabled")
    # If It Comes Up Short on a playlist's page (2 Dec 2026): Drift's rows show only while it drifts
    for group, (always, sources) in getattr(p, "drift_hide", {}).items():
        if p.drift[group][0].get():
            for w in always:
                w.grid()
        else:
            for w in always + sources:
                w.grid_remove()


def sync_drift_sources(p):
    """Drift sources: hidden when Drift uses the AI; the ticks only with Custom Sources, following Drift using."""
    for group, (mode, mode_row, panel, frames) in getattr(p, "drift_src", {}).items():
        _, using, _, _ = p.drift[group]
        code = option_code(drift_using_options(group), using.get())
        warn = getattr(p, "drift_warn", {}).get(group)
        if code == "ai":
            mode_row.grid_remove()
            panel.grid_remove()
            if warn is not None:
                warn.grid_remove()
            continue
        mode_row.grid()
        if option_code(DRIFT_SOURCE_MODES, mode.get()) != "custom":
            panel.grid_remove()
            if warn is not None:
                warn.grid()
            continue
        if warn is not None:
            warn.grid_remove()
        panel.grid()
        for kind, frame in frames.items():
            if (kind == "ARTIST") == (code == "artists"):
                frame.pack(anchor="w")
            else:
                frame.pack_forget()


def sync_played(p):
    """Each group's days box greys out while its Skip recently played tick is off."""
    for group, box in p.played_boxes.items():
        box.config(state="normal" if p.vars[f"SKIP_PLAYED_{group.upper()}"].get() else "disabled")


def sync_long_closers(p):
    """Each option's minutes box shows only while its Hidden Tracks is Over Minutes (the mock-up, 13 Nov 2026)."""
    for g, cell in p.closer_sbs.items():
        if not cell.winfo_exists():
            continue
        if option_code(CLOSER_MODE_OPTIONS, p.vars[f"SKIP_LONG_CLOSERS_{g}"].get()) == "minutes":
            if not cell.winfo_ismapped():
                cell.pack(side="left", padx=(8, 0))
        else:
            cell.pack_forget()


def sync_nonstop(p):
    """Each option's Non-stop choices grey out while it's off; the song count while its own tick is off."""
    for g, (body, rest_cb) in p.nonstop_parts.items():
        on = p.vars[f"NONSTOP_{g}"].get()
        set_enabled(body, on)
        if g in getattr(p, "nonstop_hide", ()):   # When This Playlist Ends: Stop shows nothing under it (2 Dec 2026)
            body.grid() if on else body.grid_remove()
        reseed_cb, mode = getattr(p, "nonstop_reseed", {}).get(g), p.vars.get(f"NONSTOP_{g}_MODE")
        if reseed_cb is not None and on and mode is not None and mode.get() == "tight":
            reseed_cb.state(["disabled"])   # Keep It Tight reseeds from the original playlist instead
        if rest_cb is not None:
            rest_cb.state(["!disabled"] if on and p.vars["NONSTOP_TOP_REST"].get() else ["disabled"])


def sync_pick_limit(p):
    """
    Keeps 'tracks per artist selection' from exceeding 'number of artist's top
    tracks': the selection's ceiling follows the pool, and the selection is
    clamped down if the pool drops below it. Ignores half-typed values.
    """
    try:
        pool = max(1, int(p.vars["TRACKS_PER_ARTIST_POOL"].get()))
    except (ValueError, KeyError):
        return
    p.pick_sb.config(to=pool)
    try:
        pick = int(p.vars["TRACKS_PER_ARTIST_PICK"].get())
    except ValueError:
        return
    if pick > pool:
        p.vars["TRACKS_PER_ARTIST_PICK"].set(str(pool))   # its trace saves


TEMPLATE_NOTES = {   # what each template is, for the Add a Playlist window
    "artists": N_("Artist Matching as 24bit7 ships it: artists like the seed's, a pick of each one's top tracks."),
    "tracks": N_("Track Matching as 24bit7 ships it: songs like the seed track, suggested song by song."),
    "top": N_("Artist's Top Tracks as 24bit7 ships it: the artist's most popular tracks that you own."),
    "vibe": N_("AI Playlist as 24bit7 ships it: describe a mood and the AI picks from your library. Uses AI credits."),
    "headliner": N_("The artist's top tracks, two at a time, with one track from a close similar artist between them."),
    "inner_circle": N_("The seed's three closest artists, then only the artists their own lists agree on. Tight, and "
                       "sometimes short."),
    "top10_first": N_("The artist's ten most popular tracks that you own, best first."),
    "top10_last": N_("The artist's ten most popular tracks that you own, least popular first."),
    "radio": N_("No seed: a station of what you play most, a round at a time from its best-known artists and the "
                "artists they agree on, and it never stops."),
}


class PickList(tk.Frame):
    """
    A list of names to pick one from, drawn as rows (tabs.PickRow) on the field colour, so it reads
    as a list against the window: the chosen row has a rounded outline in the accent colour and no
    fill, the same as the list under Settings > Playlists (a Tk listbox can only fill a row). Keeps
    the listbox calls its callers use: get(0, "end"), curselection, selection_set, selection_clear,
    and <<ListboxSelect>> after a pick. Up and Down move the pick.
    """

    def __init__(self, parent, items, bg, fg, colours=None, on_double=None, indents=None):
        super().__init__(parent, bg=bg, bd=1, relief="solid", takefocus=1, highlightthickness=0)
        self._items = list(items)
        self._index = 0 if self._items else None
        self._rows = []
        self._bg = bg
        colours, indents = colours or {}, indents or {}
        for i, text in enumerate(self._items):
            row = PickRow(self, text, fg=colours.get(i) or fg, bg=bg, chosen=i == self._index, indent=indents.get(i, 0))
            row.configure(cursor="hand2")
            row.pack(fill="x", padx=3, pady=1)
            row.bind("<Button-1>", lambda e, k=i: (self.focus_set(), self.pick(k)))
            if on_double is not None:
                row.bind("<Double-Button-1>", lambda e, k=i: (self.pick(k), on_double()))
            self._rows.append(row)
        self.bind("<Up>", lambda e: self.step(-1))
        self.bind("<Down>", lambda e: self.step(1))
        self._paint()

    def _paint(self):
        for i, row in enumerate(self._rows):
            row.set_chosen(i == self._index)

    def step(self, by):
        """Moves the pick up (-1) or down (1), from the keyboard."""
        if self._items:
            self.pick(min(len(self._items) - 1, max(0, (self._index if self._index is not None else -1) + by)))
        return "break"

    def pick(self, i):
        self._index = i if 0 <= i < len(self._items) else None
        self._paint()
        self.event_generate("<<ListboxSelect>>")

    def get(self, first, last=None):
        if last is None:
            return self._items[first]
        return tuple(self._items[first:(len(self._items) if last == "end" else last + 1)])

    def curselection(self):
        return (self._index,) if self._index is not None else ()

    def selection_set(self, i):
        self._index = i if 0 <= i < len(self._items) else None
        self._paint()

    def selection_clear(self, *_):
        self._index = None
        self._paint()


class AddPlaylistPrompt(PromptWindow):
    """
    The Add a Playlist window: three tabs. From Existing lists every playlist: one that's off the
    Play tab, Add ticks back; one that's on it, Create Copy copies (Name 2, right after it). From
    Template lists the four kinds as shipped, Artist + Guests and Consensus; New makes a blank slate
    and opens its page with the name box ready. The answer in .result is ("existing", id),
    ("copy", id), ("template", key) or ("new", None); None for Cancel.
    """

    ok_text = N_("Add")

    def __init__(self, parent):
        self._existing = [b for b in buttons.load() if not b.get("device")]   # a device's own aren't buttons
        self._templates = [(kind, t(label), t(TEMPLATE_NOTES[kind])) for kind, label in buttons.KIND_LABELS.items()]
        self._templates += [(r["key"], t(r["name"]), t(TEMPLATE_NOTES[r["key"]])) for r in buttons.READY_MADE
                            if r["key"] not in buttons.RETIRED]
        self._tab = "existing"
        super().__init__(parent, t("Add a Playlist"))
        self._describe()   # the OK button exists now: Add or Create Copy for the first pick
        # Keys from the moment the window opens: Tab and Shift+Tab walk the tabs, Up and Down the current list
        self.bind("<Tab>", lambda e: self._tab_by(1))
        self.bind("<Shift-Tab>", lambda e: self._tab_by(-1))
        try:
            self.bind("<ISO_Left_Tab>", lambda e: self._tab_by(-1))   # Shift+Tab as some X servers name it
        except tk.TclError:
            pass
        self.bind("<Up>", lambda e: self._list_step(-1))
        self.bind("<Down>", lambda e: self._list_step(1))

    TAB_ORDER = ("existing", "template", "new")

    def _tabs_here(self):
        return self.TAB_ORDER

    def _tab_by(self, by):
        order = self._tabs_here()
        self._pick_tab(order[(order.index(self._tab) + by) % len(order)])
        return "break"

    def _list_step(self, by):
        lb = {"existing": self.existing_list, "template": self.template_list}.get(self._tab)
        if lb is not None:
            lb.step(by)
        return "break"

    def _body(self, inner, bg, fg):
        px = self._px
        self._tabs = {}
        row = tk.Frame(inner, bg=bg)
        row.pack(anchor="w")
        for key, label in (("existing", N_("From Existing")), ("template", N_("From Template")), ("new", N_("New"))):
            if key not in self._tabs_here():
                continue
            cell = tk.Frame(row, bg=bg)
            cell.pack(side="left", padx=(0, px(18)))
            tab = tk.Label(cell, text=t(label), font=("Segoe UI", 10, "bold"), bg=bg, cursor="hand2", pady=px(4))
            tab.pack()
            bar = tk.Frame(cell, height=px(2), bg=bg)
            bar.pack(fill="x")
            tab.bind("<Button-1>", lambda e, k=key: self._pick_tab(k))
            self._tabs[key] = (tab, bar)
        tk.Frame(inner, bg=PALETTE["line"], height=px(1)).pack(fill="x", pady=(0, px(12)))
        self._pages = {}
        rows = max(len(self._existing), len(self._templates))   # tall enough for the longer list and its note
        self._page_holder = tk.Frame(inner, bg=bg, width=px(420), height=max(px(190), rows * px(29) + px(80)))
        self._page_holder.pack(anchor="w", fill="x")
        self._page_holder.pack_propagate(False)
        list_bg = PALETTE.get("field_bg") or bg   # the text boxes' colour: the list stands apart from the window
        # From Existing
        page = tk.Frame(self._page_holder, bg=bg)
        self._pages["existing"] = page
        self.existing_list = self._listbox(page, list_bg, fg, [b["name"] for b in self._existing],
                                           {i: PALETTE["ai_purple"] for i, b in enumerate(self._existing)
                                            if b["kind"] == "vibe"},
                                           indents={i: px(22) for i, b in enumerate(self._existing) if b.get("parent")})
        self.existing_list.bind("<<ListboxSelect>>", lambda e: self._describe())
        self.existing_note = tk.Label(page, text="", font=HELP_FONT, bg=bg, fg=PALETTE["help_fg"], anchor="w",
                                      justify="left", wraplength=px(400))
        self.existing_note.pack(anchor="w", pady=(px(8), 0))
        # From Template
        page = tk.Frame(self._page_holder, bg=bg)
        self._pages["template"] = page
        self.template_list = self._listbox(page, list_bg, fg, [label for _k, label, _n in self._templates],
                                           {i: PALETTE["ai_purple"] for i, (k, _l, _n) in enumerate(self._templates)
                                            if k == "vibe"})
        self.template_list.bind("<<ListboxSelect>>", lambda e: self._describe())
        self.template_note = tk.Label(page, text="", font=HELP_FONT, bg=bg, fg=PALETTE["help_fg"], anchor="w",
                                      justify="left", wraplength=px(400))
        self.template_note.pack(anchor="w", pady=(px(8), 0))
        # New
        page = tk.Frame(self._page_holder, bg=bg)
        self._pages["new"] = page
        tk.Label(page, text=t("A blank slate: a playlist with no config yet. Its page opens under Settings > Playlists "
                              "with the name box ready to type in, and + Add a Config says what it builds."),
                 font=("Segoe UI", 10), bg=bg, fg=fg, anchor="w", justify="left",
                 wraplength=px(400)).pack(anchor="w")
        self._pick_tab(self._tab)

    def _listbox(self, page, bg, fg, items, colours=None, indents=None):
        lb = PickList(page, items, bg, fg, colours=colours, on_double=self.ok, indents=indents)
        lb.pack(fill="x")
        return lb

    def _pick_tab(self, key):
        self._tab = key
        for k, (tab, bar) in self._tabs.items():
            on = k == key
            tab.config(fg=PALETTE["button_fg"] if on else PALETTE["help_fg"])
            bar.config(bg=PALETTE["button_fg"] if on else self._colours[0])
        for k, page in self._pages.items():
            page.pack_forget()
        self._pages[key].pack(fill="both", expand=True)
        if hasattr(self, "ok_button") and key != "existing":   # From Existing's button follows the pick (_describe)
            self.set_ok_text(t("Create") if key == "new" else t("Add"))
        self._describe()
        if hasattr(self, "ok_button"):
            self._focus_first()   # the keyboard follows the tab: a list's own Up and Down bind to the list that has focus

    def _chosen(self, lb, items):
        sel = lb.curselection() if lb is not None else ()
        i = sel[0] if sel else 0
        return items[i] if 0 <= i < len(items) else None

    def _describe(self):
        if self._tab == "existing":
            b = self._chosen(self.existing_list, self._existing)
            if b is not None:
                parent = next((p for p in self._existing if p["id"] == b.get("parent")), None)
                if parent is not None:
                    words = t("{name}: {what}. In the menu of {parent} already; Create Copy makes {copy} beside it.",
                              name=b["name"], what=buttons.describe(b), parent=parent["name"],
                              copy=buttons.unique_name(b["name"]))
                else:
                    words = t("{name}: {what}. On the Play tab already; Create Copy makes {copy} right after it.",
                              name=b["name"], what=buttons.describe(b), copy=buttons.unique_name(b["name"]))
                self.existing_note.config(text=words)
                wanted = t("Create Copy")
                if hasattr(self, "ok_button") and self.ok_button.cget("text") != wanted:
                    self.set_ok_text(wanted)
        elif self._tab == "template":
            chosen = self._chosen(self.template_list, self._templates)
            if chosen is not None:
                self.template_note.config(text=chosen[2])

    def _focus_first(self):
        lb = {"existing": self.existing_list, "template": self.template_list}.get(self._tab)
        (lb or self).focus_set()

    def ok(self):
        if self._tab == "existing":
            b = self._chosen(self.existing_list, self._existing)
            if b is None:
                return
            self.result = ("copy", b["id"])
        elif self._tab == "template":
            chosen = self._chosen(self.template_list, self._templates)
            if chosen is None:
                return
            self.result = ("template", chosen[0])
        else:
            self.result = ("new", None)
        self.destroy()


def ask_new_button(parent):
    """Opens the Add a Playlist window and waits: ("existing", id), ("copy", id), ("template", key), ("new", None), or None."""
    win = AddPlaylistPrompt(parent)
    try:
        win.grab_set()
    except tk.TclError:
        pass
    win.wait_window()
    return win.result


class SettingsTab(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.env = read_env()
        self._text_size = tabs.settings_fonts(self, settings_text_size())   # the named fonts, at the listener's size
        self.vars = {}
        self._source_boxes = []   # (tick, code, label, purpose) greyed while their key is missing
        self._loading = True   # suppress auto-save while building controls
        self._button_page = None   # the ProfilePage of the button open under Settings > Buttons
        self.hotkey_vars, self.hotkey_notes = {}, {}   # every shortcut box: Other's, and the open button's
        self._hotkey_capturing, self._hotkey_held = None, set()

        nb = TabbedPane(self, font=("Segoe UI", 10, "bold"), pad=(16, 6))
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self._pane = nb
        self._build_buttons(nb)
        self._build_search_sites(nb)
        self._build_keys(nb)
        self._build_voice(nb)
        self._build_saved(nb)   # after Voice Commands: these settings only apply to playlists asked for by voice
        self._build_filters(nb)
        self._build_other(nb)
        self._build_about(nb)
        tabs.use_fonts(self)   # every tick box, dropdown and number box in the Settings body font

        self._loading = False
        self._refresh_key_marks()
        self._radio_refresh = None   # Radio's page, while open: shows the stations as they are now
        self.winfo_toplevel().bind("<<RadioChanged>>", lambda e: self._radio_changed(), add="+")

    def _radio_changed(self):
        """A Re-analyse or a new count finished on the Play tab: Radio's page, if it's open, shows the new stations."""
        refresh = getattr(self, "_radio_refresh", None)
        if refresh is not None:
            try:
                refresh()
            except tk.TclError:
                self._radio_refresh = None   # the page has gone

    # --- persistence -------------------------------------------------------

    def _devices_changed(self):
        """Settings > Other > Devices: saved, and the Devices look follows straight away (its next look)."""
        engine.DEVICES_TAB = self.vars["DEVICES_TAB"].get() != "Off"
        self._save()
        poke = getattr(getattr(self, "play", None), "devices_known", None)
        if poke is not None:
            poke()

    def _add_device(self):
        """Settings > Other > + Add a Device: the Devices tab shown and brought forward (gui.attach_devices)."""
        show = getattr(getattr(self, "play", None), "show_devices", None)
        if show is not None:
            show()

    def _restore_changed(self, save=True):
        """Restore JRiver's line under its drop-down; Restart If Hung's spells out the risk to the library."""
        code = option_code(RESTORE_OPTIONS, self.vars["JRIVER_RESTORE"].get())
        if code == "restart":
            self.restore_note.config(text=t(RESTORE_NOTES[code]), bg=PALETTE["button_hover"], fg=PALETTE["button_fg"],
                                     padx=8, pady=5)
        else:
            self.restore_note.config(text=t(RESTORE_NOTES[code]), bg=self.restore_note.master.cget("bg"),
                                     fg=PALETTE["help_fg"], padx=0, pady=0)
        if save:
            self._save()

    def _current_updates(self):
        # Each button's sources and playlist settings are saved by its own page (_save_button_page)
        updates = {}
        if "JRIVER_RESTORE" in self.vars:
            updates["JRIVER_RESTORE"] = option_code(RESTORE_OPTIONS, self.vars["JRIVER_RESTORE"].get())
        if "DEVICES_TAB" in self.vars:
            updates["DEVICES_TAB"] = "off" if self.vars["DEVICES_TAB"].get() in ("Off", t("Off")) else "on"
        if "RECENT_KEEP" in self.vars:   # Recent Playlists (9 Dec 2026)
            keep = self.vars["RECENT_KEEP"].get()
            updates["RECENT_KEEP"] = "inf" if keep == "∞" else keep
            updates["RECENT_PREFIX"] = self.vars["RECENT_PREFIX"].get().strip()
            for key in ("RECENT_EVERY", "RECENT_DATE", "RECENT_TIME", "RECENT_SEED"):
                updates[key] = "1" if self.vars[key].get() else "0"
        updates["CACHE_KEEP"] = option_code(CACHE_KEEP_OPTIONS, self.vars["CACHE_KEEP"].get())
        updates["CACHE_DAYS"] = None   # replaced by Keep Cache For
        updates["CREDITS_SCOPE"] = option_code(CREDITS_SCOPE_OPTIONS, self.vars["CREDITS_SCOPE"].get())
        updates["CREDITS_FIRST"] = option_code(CREDITS_FIRST_OPTIONS, self.vars["CREDITS_FIRST"].get())
        for key in ["JRIVER_HOST", "YOUTUBE_PLAYLIST_LENGTH"] + KEY_FIELDS:
            updates[key] = self.vars[key].get().strip()
        updates["AI_PROVIDER"] = self._ai_provider()
        for group in ("DIGITAL_STORES", "REFERENCE_SITES"):
            updates[group] = ",".join(code for code, v in self.vars[group].items() if v.get())
        updates["DIGITAL_STORE"] = None   # pre-1.1.0 single-store key, superseded
        if "DISCOVER_LABEL" in self.vars:
            updates["DISCOVER_LABEL"] = "1" if self.vars["DISCOVER_LABEL"].get() else "0"
        updates["LISTEN_SITES"] = ",".join(code for code, v in self.vars["LISTEN_SITES"].items() if v.get())
        for group in ("PLAYLIST_SITES", "EXTRA_OUTPUTS"):
            if group in self.vars:
                updates[group] = ",".join(code for code, v in self.vars[group].items() if v.get())
        if "TIDAL_OPEN" in self.vars:
            updates["TIDAL_OPEN"] = "web" if self.vars["TIDAL_OPEN"].get() == "Tidal Web" else "app"
        for n in range(1, engine.CUSTOM_SITE_SLOTS + 1):
            name = self.vars[f"CUSTOM_SITE_{n}_NAME"].get().strip()
            url = self.vars[f"CUSTOM_SITE_{n}_URL"].get().strip()
            artist_only = self.vars[f"CUSTOM_SITE_{n}_MODE"].get() == "Artist only"
            # An empty row is removed from .env altogether, which keeps the file tidy
            updates[f"CUSTOM_SITE_{n}_NAME"] = name or None
            updates[f"CUSTOM_SITE_{n}_URL"] = url or None
            updates[f"CUSTOM_SITE_{n}_MODE"] = ("artist" if artist_only else "track") if (name or url) else None
        updates["DEBUG"] = None   # replaced by the console's Simple/Advanced switch in 1.11.0
        updates["CONSOLE_QUERY"] = "1" if self.vars["CONSOLE_QUERY"].get() else "0"
        updates["THEME"] = self.vars["THEME"].get().lower()
        updates["ACCENT_COLOUR"] = self.vars["ACCENT_COLOUR"].get()
        if "UI_LANGUAGE" in self.vars:
            codes = {name: code for code, name in i18n.LANGUAGES}
            updates["UI_LANGUAGE"] = codes.get(self.vars["UI_LANGUAGE"].get(), "en")
        updates["SIMILAR_REQUIRE_AGREEMENT"] = None   # old on/off key, superseded
        updates["SIMILAR_TRACK_TOPUP"] = None   # replaced by Drift in 1.4.0
        for key in ("START_IN_TRAY", "CLOSE_TO_TRAY", "PREFER_OFFICIAL_VIDEOS", "WINDOWS_TITLE_BAR"):
            updates[key] = "1" if self.vars[key].get() else "0"
        if "MULTIROOM_ENABLED" in self.vars:
            updates["MULTIROOM_ENABLED"] = "1" if self.vars["MULTIROOM_ENABLED"].get() else "0"
            for key in MULTIROOM_KEYS:
                updates[key] = self.vars[key].get().strip()
        return updates

    def _on_title_bar_toggled(self):
        """Saves the title bar choice, then offers to restart so it takes effect."""
        self._save()
        ask = (t("Restart 24bit7 now to use Windows' title bar?") if self.vars["WINDOWS_TITLE_BAR"].get()
               else t("Restart 24bit7 now to use 24bit7's own title bar?"))
        if messagebox.askyesno(t("Title bar"), ask, parent=self):
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")

    def _on_theme_changed(self, *_):
        """Saves the theme, then offers to restart so it takes effect."""
        self._save()
        ask = (t("Restart 24bit7 now to switch to the dark theme?") if self.vars["THEME"].get() == "Dark"
               else t("Restart 24bit7 now to switch to the light theme?"))
        if messagebox.askyesno(t("Theme"), ask, parent=self):
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")

    def _choose_accent(self):
        from tkinter import colorchooser
        current = tabs.tidy_accent(self.vars["ACCENT_COLOUR"].get())
        _rgb, picked = colorchooser.askcolor(color=current, title=t("Accent Colour"), parent=self)
        if picked:
            self._set_accent(picked)

    def _set_accent(self, picked):
        """Shows a colour in the preview and saves it (blank is the default), then offers a restart."""
        used = tabs.tidy_accent(picked) if picked else ""
        if used == self.vars["ACCENT_COLOUR"].get():
            return
        self.vars["ACCENT_COLOUR"].set(used)
        self._draw_accent_preview()
        why = tabs.accent_change(picked, used) if picked else None
        note = {"magenta": t("Moved away from magenta, which marks anything that uses AI credits."),
                "lighter": t("Made lighter, so it reads on the dark theme's buttons.")}.get(why, "")
        self.accent_note.config(text=note)
        if note:
            self.accent_note.pack(anchor="w")
        else:
            self.accent_note.pack_forget()
        self._save()
        if messagebox.askyesno(t("Accent Colour"), t("Restart 24bit7 now to use the new accent colour?"),
                               parent=self):
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")

    def _draw_accent_preview(self):
        """A small piece of the dark theme in the chosen colour: logo, tabs, two buttons and the console."""
        a = tabs.tidy_accent(self.vars["ACCENT_COLOUR"].get())
        self.accent_swatch.config(bg=a)
        self.accent_code.config(text=a if self.vars["ACCENT_COLOUR"].get() else t("Default"))
        d, c = tabs.DARK, self.accent_preview
        k = scaled(self, 100) / 100
        c.delete("all")
        c.config(bg=d["window_bg"])
        c.create_rectangle(0, 0, 520 * k, 26 * k, fill="#000000", width=0)
        x = 10 * k
        for name in (t("Play"), t("Discover"), t("Settings")):
            item = c.create_text(x, 13 * k, text=name, anchor="w", fill=a, font=("Segoe UI", 9, "bold"))
            x = c.bbox(item)[2] + 18 * k
        x = 10 * k
        for part, colour in (("24", a), ("bit", tabs.logo_partner(a)), ("7", a)):
            item = c.create_text(x, 50 * k, text=part, anchor="w", fill=colour, font=("Segoe UI", 15, "bold"))
            x = c.bbox(item)[2] + 5 * k   # spaced as on the Play tab
        for i, (name, fg, bar) in enumerate(((t("Similar Tracks"), a, d["button_accent"]),
                                             (t("AI Playlist"), d["ai_purple"], d["ai_purple"]))):
            left = (10 + i * 128) * k
            c.create_rectangle(left, 82 * k, left + 120 * k, 110 * k, fill=d["button_bg"], width=0)
            c.create_rectangle(left, 107 * k, left + 120 * k, 110 * k, fill=bar, width=0)
            c.create_text(left + 60 * k, 95 * k, text=name, fill=fg, font=("Segoe UI", 8, "bold"))
        c.create_rectangle(276 * k, 36 * k, 510 * k, 140 * k, fill="#000000", width=0)
        c.create_rectangle(276 * k, 70 * k, 510 * k, 92 * k, fill=tabs.shade(a, 0.3), width=0)
        for i, text in enumerate((t("Similar Tracks") + ": Braided Hair", "  1 Giant Leap", t("Playing Now"))):
            c.create_text(284 * k, (48 + i * 33) * k, text=text, anchor="w", fill=a, font=("Consolas", 9))

    def _on_language_changed(self, *_):
        """Saves the language, then offers to restart so the whole app switches at once."""
        self._save()
        if messagebox.askyesno(t("Language"), t("Restart 24bit7 now to switch to {language}?",
                                                language=self.vars["UI_LANGUAGE"].get()), parent=self):
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")

    def _source_missing(self, code, purpose="similar"):
        """Whether a source can't be asked for want of its key, a key just typed on the Keys tab counted."""
        key = {"lastfm": "LASTFM_API_KEY", "ai": AI_FIELDS[self._ai_provider()][-1]}.get(code)
        if code == "listenbrainz" and purpose == "top":
            key = "LISTENBRAINZ_TOKEN"
        var = self.vars.get(key) if key else None
        missing = var is not None and not var.get().strip()
        if code == "tidal":   # needs both halves
            missing = any(k in self.vars and not self.vars[k].get().strip()
                          for k in ("TIDAL_CLIENT_ID", "TIDAL_CLIENT_SECRET"))
        return missing

    def _hits_missing(self):
        """Select From Hits can't run: its hits are counted on ListenBrainz, which needs the token (sprint item 6,
        1 Dec 2026). A token just typed on the Keys tab counts."""
        var = self.vars.get("LISTENBRAINZ_TOKEN")
        return not ((var.get() if var is not None else engine.LISTENBRAINZ_TOKEN) or "").strip()

    def _hits_watch(self, refresh):
        """Runs refresh now and whenever a key changes, until it says its widget has gone (returns False)."""
        watch = self.__dict__.setdefault("_hits_watchers", [])
        if refresh() is not False:
            watch.append(refresh)

    def _source_need(self, code, purpose="similar"):
        """
        Why a source can't be asked, or None: its key missing (a key just typed on the Keys tab counted), or
        Last.fm having turned away the key it still has (sprint item 8, 2 Dec 2026).
        """
        if self._source_missing(code, purpose):
            return t(SOURCE_NEEDS[code])
        why = engine.lastfm_refused() if code == "lastfm" else None
        if why:
            var = self.vars.get("LASTFM_API_KEY")
            if var is None or var.get().strip() == (engine.LASTFM_KEY or ""):   # a new key gets its chance
                return t(LASTFM_TURNED_AWAY.get(why, LASTFM_TURNED_AWAY["key"]))
        return None

    def _refresh_key_marks(self):
        """
        Greys a source tick that can't be asked, with a note saying what it needs that shows whatever the notes
        setting (Ben, 1 Dec 2026: in place of the "(no key yet)" after its name). A greyed tick keeps its value:
        a source already ticked stays ticked and builds skip it, saying why.
        """
        self._hits_watchers = [w for w in getattr(self, "_hits_watchers", []) if w() is not False]
        self._source_boxes = [b for b in self._source_boxes if b[0].winfo_exists()]   # button pages rebuild theirs
        for box, code, _label, purpose in self._source_boxes:
            need = self._source_need(code, purpose)
            try:
                box.state(["disabled"] if need else ["!disabled"])
            except tk.TclError:
                continue
            note = getattr(box, "_tooltip", None)
            if note is None and need:
                note = Tooltip(box, need, when=lambda box=box: bool(getattr(box, "_need", None)))
            if note is not None:
                note.text = need or ""
            box._need = need

    def _save(self, *_):
        """Auto-save. Skips writing an empty store list (keeps the last good file)."""
        if self._loading:
            return
        self._refresh_key_marks()
        if self._button_page is not None:
            self._sync_moderator_box(self._button_page)
        updates = self._current_updates()
        if not updates["DIGITAL_STORES"]:
            return   # don't persist a no-stores state; user is mid-change
        try:
            write_env(updates)
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    # --- tabs --------------------------------------------------------------

    def _scroll_tab(self, nb, text):
        """
        A Settings page that scrolls (scrollbar and mouse wheel) when its content is
        taller than the window. Returns the inner frame to build on. The inner frame
        gets <<Shown>> each time the page is opened, in place of <Map>.
        """
        outer = tk.Frame(nb)
        nb.add(outer, text=t(text))
        return self._scroll_page(outer, fill_outer=False)

    def _scroll_page(self, outer, fill_outer=True, fit_width=False):
        """
        The scrolling part of _scroll_tab, in any frame (a page with no tab row of its own). fit_width: the
        canvas asks for the width its content needs (a column), rather than taking what it's given (a page).
        """
        if fill_outer:
            holder = tk.Frame(outer)
            holder.pack(fill="both", expand=True)
            outer = holder
        canvas = tk.Canvas(outer, highlightthickness=0, bd=0, bg=outer.cget("bg"))
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, padx=12, pady=12)
        window = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: (canvas.configure(scrollregion=canvas.bbox("all")),
                                             fit_width and canvas.configure(width=inner.winfo_reqwidth())))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))

        def wheel(e):
            if canvas.bbox("all") and canvas.bbox("all")[3] > canvas.winfo_height():
                canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        outer.bind("<Map>", lambda e: inner.event_generate("<<Shown>>"))
        return inner

    # --- a row inside a section ---------------------------------------------------------

    def _line(self, box, r, label=None, pady=(4, 4)):
        """A row inside a section: an optional bold label, then whatever is packed into the frame returned."""
        row = tk.Frame(box)
        row.grid(row=r, column=0, columnspan=6, sticky="w", pady=pady)
        if label:
            tk.Label(row, text=label, font=LABEL_FONT).pack(side="left", padx=(0, 10))
        return row

    def _build_saved(self, nb):
        """JRiver Playlists: one set of rows, shared by every Alexa device."""
        tab = self._scroll_tab(nb, N_("Playlists & Albums"))
        self._main_saved = ProfilePage("saved", None, saved_playlists.main_settings(), {}, self._save_saved_main)
        self._fill_saved(tab, self._main_saved)

    # --- the Buttons page --------------------------------------------------------------------

    def _build_buttons(self, nb):
        """
        Settings > Playlists: the playlists listed on the left, a tick beside each for the Play tab;
        the chosen one's page on the right, one scrolling page: its name (click to rename), its
        filters and shortcut, then its config's sources and settings. Each playlist carries one
        kind's settings. The standard playlist of each kind also writes .env.
        """
        ttk.Style(self).configure("Big.TCheckbutton", font="S24.body")   # the Settings size, like every other tick (3 Nov 2026)
        outer = tk.Frame(nb)
        nb.add(outer, text=t("Playlist Settings"))
        self._buttons_outer = outer
        self._button_id = None
        column = tk.Frame(outer)
        column.pack(side="left", fill="y")
        left = self._scroll_page(column, fit_width=True)   # the whole column scrolls as one (Ben, 3 Nov 2026)
        box = section(left, t("Your Playlist Buttons"),
                      t("Each playlist is a recipe of its own: a kind of build, its sources and settings, the "
                        "filters it runs under and a keyboard shortcut. Ticked, it's a button on the Play tab; "
                        "unticked, it's kept here for voice commands and shortcuts. Click a name to change it. A "
                        "voice command runs the playlist its device names for the phrase (Settings > Devices), or "
                        "the standard playlist of that kind."))
        holder = tk.Frame(box)
        holder.grid(row=0, column=0, sticky="we")
        self._button_list = tk.Frame(holder, bd=1, relief="solid", bg=PALETTE.get("field_bg") or box.cget("bg"))
        self._button_list.pack(side="left", fill="x", expand=True, anchor="n")
        self._button_rows = []
        strip = tk.Frame(holder)   # six square buttons beside the list: add, delete, up, down, out, nest
        strip.pack(side="left", anchor="n", padx=(8, 0))
        self._list_buttons = {}
        self._folded = set()   # parents whose children are folded away in the list
        for key, symbol, note, command, gap in (
                ("add", "+", N_("Add a playlist: a copy of one, a template, or a new one."), self._button_add, 0),
                ("remove", "\u2212", N_("Delete the chosen playlist. Its children come out onto the row."),
                 self._button_remove, 0),
                ("up", "\u25b2", N_("Move the chosen playlist up: left on the Play tab."), lambda: self._button_move(-1), 8),
                ("down", "\u25bc", N_("Move the chosen playlist down: right on the Play tab."), lambda: self._button_move(1), 0),
                ("out", "\u25c0", N_("Bring the chosen playlist out of its parent's menu, back onto the row."),
                 self._button_unnest, 8),
                ("nest", "\u25b6", N_("Nest the chosen playlist under the one above it: off the row and into that "
                                      "playlist's menu, which its button's arrow opens."), self._button_nest, 0)):
            b = FlatButton(strip, text=symbol, width=2, command=command, quiet=True)
            b.pack(pady=(gap, 4))
            Tooltip(b, t(note))
            self._list_buttons[key] = b
        restore = tk.Label(box, text=t("Restore Default Playlists"), fg=PALETTE["button_fg"], font=HELP_FONT, cursor="hand2")
        restore.grid(row=1, column=0, sticky="w", pady=(8, 0))
        restore.bind("<Button-1>", lambda e: self._button_restore())
        Tooltip(restore, t("Puts back anything 24bit7 ships that's been deleted: a standard playlist, Artist + Guests, "
                           "Consensus or a Top 10, under the playlist it came under."))
        self._list_right = tk.Frame(outer, pady=12)
        self._list_right.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self._button_right = self._list_right   # the page is built on whichever of the two tabs is showing
        self._list_button_id = None
        outer.bind("<Map>", lambda e: self._show_side("list"))
        # Devices, a tab of its own again (Ben, 5 Nov 2026): the Devices box on the left, the same page on the right
        devices_tab = tk.Frame(nb)
        nb.add(devices_tab, text=t("Devices"))
        self._devices_outer = devices_tab
        column = tk.Frame(devices_tab)
        column.pack(side="left", fill="y")
        self._build_device_box(self._scroll_page(column, fit_width=True))
        self._device_right = tk.Frame(devices_tab, pady=12)
        self._device_right.pack(side="left", fill="both", expand=True, padx=(0, 12))
        devices_tab.bind("<Map>", lambda e: self._show_side("devices"))
        self._buttons_refresh()

    def _use_side(self, which):
        """
        Moves the page to the Playlist Settings tab ("list") or the Devices tab ("devices"), emptying the other.
        Each tab remembers its own: back on Playlist Settings, the playlist chosen there before. True if it moved.
        """
        frame = self._device_right if which == "devices" else self._list_right
        if self._button_right is frame:
            return False
        for child in self._button_right.winfo_children():
            child.destroy()
        self._button_right = frame
        self._button_page = None
        if which == "devices":
            self._list_button_id = self._button_id
        else:
            self._device_opened = getattr(self, "_from_device", None)   # Devices reopens it next time
            self._from_device = None
            self._button_id = self._list_button_id or self._button_id
        return True

    def _show_side(self, which):
        """A tab came into view: the page follows it. Devices opens the row last opened there, else the chosen
        device's first phrase."""
        if not self._use_side(which) and self._button_page is not None:
            self._buttons_refresh()
            return
        if which == "list":
            self._buttons_refresh()
            return
        opened = getattr(self, "_from_device", None) or getattr(self, "_device_opened", None)
        if opened and opened[0] in [r[0] for r in voice.devices()]:
            self._device_slot_page(*opened)
        else:
            self._device_open_first()

    def _device_open_first(self):
        """The Devices tab with nothing open: the chosen device's first phrase, or an empty page if no device has
        spoken yet."""
        self._from_device = None
        self._devices_refresh()
        if self._device_id is not None:
            self._device_slot_page(self._device_id, devices.PHRASES[0][0])
            return
        for child in self._button_right.winfo_children():
            child.destroy()
        self._button_page = None

    def show_playlist(self, button_id, rename=False):
        """
        Opens Settings on this playlist's page (the Play tab's cog, right-click Settings, a new playlist).
        rename: the name box opens at once, cursor in it, for a playlist that's just been made.
        """
        self._use_side("list")
        self._button_id = self._list_button_id = button_id
        if getattr(self, "_from_device", None):   # from the Play tab: the list's page, not a device's
            self._from_device = None
            self._button_page = None   # so the refresh rebuilds it without the strip
        self._pane.select(self._buttons_outer)
        self._buttons_refresh()
        if rename:
            button = buttons.get(button_id)
            if button is not None:
                self.after(150, lambda: self._button_rename_inline(button))

    def _button_names(self):
        return [b["name"] for b in self._buttons]

    def _buttons_refresh(self):
        """Lists the playlists as the Play tab has them; rebuilds the right side when the chosen one changed."""
        self._buttons = buttons.buttons_only()
        ids = [b["id"] for b in self._buttons] + [b["id"] for b in buttons.load() if b.get("device")]
        if self._button_id not in ids:
            self._button_id = self._buttons[0]["id"] if self._buttons else None
        page = self._button_page
        rebuild = page is None or page.button is None or page.button["id"] != self._button_id
        self._fill_button_list()
        self._devices_refresh()
        if rebuild:
            self._button_fill_page()
        elif self._button_id is not None:   # the name may have changed on the Play tab
            title = getattr(self, "_button_title", None)
            if title is not None and title.winfo_exists():
                title.config(text=buttons.get(self._button_id)["name"])

    def _fill_button_list(self):
        """One row per playlist: its tick (on the Play tab) and its name; the chosen one highlighted."""
        for child in self._button_list.winfo_children():
            child.destroy()
        self._button_rows = []
        bg = self._button_list.cget("bg")
        parents = {b["parent"] for b in self._buttons if b.get("parent")}
        indent = scaled(self._button_list, 22)
        for b in self._buttons:
            if b.get("parent") in self._folded:
                continue   # folded away under its parent
            on = b["id"] == self._button_id and not getattr(self, "_from_device", None)   # the chosen row, outlined; a
            # device's page open outlines its Devices row instead, even when the phrase copies this playlist
            is_parent = b["id"] in parents
            parent = next((p for p in self._buttons if p["id"] == b.get("parent")), None)
            row = PickRow(self._button_list, b["name"], fg=PALETTE["ai_purple"] if b["kind"] == "vibe" else None, bg=bg,
                          font=HELP_FONT, tag_font="S24.small", chosen=on, indent=indent if parent is not None else 0,   # no tick: everything here is on the Play tab
                          fold=("closed" if b["id"] in self._folded else "open") if is_parent else None,
                          on_fold=lambda bt=b: self._fold(bt["id"]),
                          tag=t("default") if parent is not None and parent.get("default") == b["id"] else "",
                          fit=True)   # as wide as its name needs, not Tk's ten centimetres: the page gets the rest
            row.configure(cursor="hand2")
            row.pack(fill="x", padx=3, pady=1)
            row.bind("<Button-1>", lambda e, bt=b: self._pick_button(bt["id"]))
            if parent is not None:
                row.bind("<Button-3>", lambda e, bt=b, p=parent: self._child_row_menu(e, p, bt))
            self._button_rows.append((b["id"], row, None, row, None))
        if self._button_rows:   # every row the width of the widest, with room for a longer name to come
            width = max(scaled(self._button_list, 220), max(r.winfo_reqwidth() for _i, r, _l, _r, _v in self._button_rows))
            for _i, r, _l, _r, _v in self._button_rows:
                r.configure(width=width)
        if not self._buttons:
            tk.Label(self._button_list, text=t("No playlists yet."), fg=PALETTE["help_fg"], font=HELP_FONT, bg=bg).pack(
                anchor="w", padx=8, pady=6)
        self._sync_list_buttons()

    def _sync_list_buttons(self):
        """
        Remove, Up, Down, Out and Nest grey out when they can't apply: nothing chosen; the first or last
        among its siblings; not a child; a parent, a child, or the first top-level one.
        """
        strip = getattr(self, "_list_buttons", None)
        if not strip:
            return
        chosen = next((b for b in self._buttons if b["id"] == self._button_id), None)
        sibs = [b for b in self._buttons if chosen is not None
                and (b.get("parent") or "") == (chosen.get("parent") or "")]
        i = sibs.index(chosen) if chosen is not None else -1
        strip["remove"].config(state="normal" if chosen is not None else "disabled")
        strip["up"].config(state="normal" if i > 0 else "disabled")
        strip["down"].config(state="normal" if 0 <= i < len(sibs) - 1 else "disabled")
        strip["out"].config(state="normal" if chosen is not None and chosen.get("parent") else "disabled")
        can_nest = (chosen is not None and not chosen.get("parent") and i > 0
                    and not any(b.get("parent") == chosen["id"] for b in self._buttons))
        strip["nest"].config(state="normal" if can_nest else "disabled")

    def _fold(self, parent_id):
        """The arrow on a parent row: its children fold away, or come back."""
        if parent_id in self._folded:
            self._folded.discard(parent_id)
        else:
            self._folded.add(parent_id)
        self._fill_button_list()

    def _button_nest(self):
        """Nests the chosen playlist under the top-level playlist above it."""
        chosen = next((b for b in self._buttons if b["id"] == self._button_id), None)
        if chosen is None or chosen.get("parent"):
            return
        above = [b for b in self._buttons if not b.get("parent")]
        i = above.index(chosen)
        if i == 0 or not buttons.nest(chosen["id"], above[i - 1]["id"]):
            return
        self._buttons_refresh()
        self._buttons_changed()

    def _button_unnest(self):
        if self._button_id is not None and buttons.unnest(self._button_id):
            self._buttons_refresh()
            self._buttons_changed()

    def _set_child_default(self, parent, child):
        """Make Default on a child, or Not the Default on the one that is; the Play tab's face follows."""
        is_default = parent.get("default") == child["id"]
        buttons.set_default(parent["id"], "" if is_default else child["id"])
        self._buttons_refresh()
        self._buttons_changed()

    def _child_row_menu(self, event, parent, child):
        """Right-click on a child in the list: Make Default (or Not the Default), Out to the Row."""
        import review_gui
        p = review_gui.palette()
        menu = tk.Menu(self, tearoff=0, bg=p["bg"], fg=p["text"], activebackground=p["row_on"],
                       activeforeground=p["accent"])
        is_default = parent.get("default") == child["id"]
        menu.add_command(label=t("Not the Default") if is_default else t("Make Default"),
                         command=lambda: self._set_child_default(parent, child))
        menu.add_command(label=t("Out to the Row"), command=lambda: (buttons.unnest(child["id"]), self._buttons_refresh(),
                                                                     self._buttons_changed()))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _pick_button(self, button_id):
        left_device = getattr(self, "_from_device", None) is not None
        if (button_id != self._button_id or left_device) and buttons.get(button_id) is not None:   # a button's or a device's
            self._button_id = button_id
            self._from_device = None   # the page is the list's now: no device strip, no device row outlined
            self._fill_button_list()
            self._devices_refresh()
            self._button_fill_page()

    def _button_move(self, by):
        if self._button_id is None:
            return
        buttons.move(self._button_id, by)
        self._buttons_refresh()
        self._buttons_changed()

    def _buttons_changed(self):
        """Tells the Play tab to redraw its row: names, ticks, notes and which playlists are greyed out."""
        self._refold_page()
        try:
            self.winfo_toplevel().event_generate("<<ButtonsChanged>>")
        except tk.TclError:
            pass

    def _refold_page(self):
        """Every folding section on the open page reads its state again: open when on, closed when off."""
        for refold in list(getattr(self, "_page_folds", [])):
            refold()

    def _button_add(self):
        answer = ask_new_button(self)
        if answer is None:
            return
        button, wants_page = buttons.add_from_choice(answer)
        if button is None:
            return
        self.show_playlist(button["id"], rename=wants_page)
        self._buttons_changed()

    def _button_remove(self):
        button = buttons.get(self._button_id) if self._button_id else None
        if button is None:
            return
        if not messagebox.askyesno(t("Remove Playlist"),
                                   t("Delete {name}? Its page and settings go with it.",
                                     name=button["name"]) + devices.going_line(button["id"]), parent=self):
            return
        buttons.remove(button["id"])
        self._button_id = None
        self._buttons_refresh()
        self._buttons_changed()

    def _button_restore(self):
        missing = buttons.restore_standard()
        if not missing:
            messagebox.showinfo(t("Restore Default Playlists"), t("Everything 24bit7 ships is there already."),
                                parent=self)
            return
        self._button_id = missing[0]["id"]
        self._buttons_refresh()
        self._buttons_changed()

    def _button_fill_page(self):
        """The right side: the playlist's name (click to rename), its filters and shortcut, then its config."""
        right = self._button_right
        for child in right.winfo_children():
            child.destroy()
        self._button_page = None
        self._page_folds = []   # the folding sections' refold() calls, run after each save (2 Nov 2026)
        self._button_filter_rows, self._button_filter_vars = {}, {}   # a Filters strip per config (2 Nov 2026)
        self._subtitle_box = None
        self._filter_host = None   # set for a playlist's page (_filters_section); Radio's keeps its own sections
        self._finished = None      # The Finished Playlist's section and its parts, made by the first source that needs it
        button = buttons.get(self._button_id) if self._button_id else None
        if button is None:
            holder = tk.Frame(right)
            holder.pack(fill="x")
            box = section(holder, t("No playlist chosen"))
            tk.Label(box, text=t("Click Add to make a playlist."), fg=PALETTE["help_fg"],
                     font=HELP_FONT).grid(row=0, column=0, sticky="w")
            return
        kind = button["kind"]
        inner = self._button_inner = self._scroll_page(right)   # the whole page scrolls, header included (Ben, 3 Nov 2026)
        inner.grid_columnconfigure(0, weight=1)
        head = tk.Frame(inner)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        head.grid_columnconfigure(2, weight=1)
        self._device_strip, self._device_linked = None, False
        if getattr(self, "_from_device", None):   # opened from a Devices row: Copy Settings From on the first row
            self._build_device_strip(head, button)
        fields = tk.Frame(head)
        if self._device_strip is None:   # a device's settings are never in a menu: no Name or Title in Menu (2 Dec 2026)
            fields.grid(row=0, column=0, sticky="nw")
        # Name: the playlist's name everywhere (its button, the list, the console, what Alexa says)
        tk.Label(fields, text=t("Name"), font=LABEL_FONT).grid(row=0, column=0, sticky="w", pady=(0, 6))
        self._name_var = tk.StringVar(value=button["name"])
        self._name_box = ttk.Entry(fields, textvariable=self._name_var, width=30)
        self._name_box.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=(0, 6))
        Tooltip(self._name_box, t("The playlist's name: on its button, in the list, in the console and in what Alexa says."))

        def save_name(_e=None, bid=button["id"]):
            current = (buttons.get(bid) or {}).get("name", "")
            name = self._name_var.get().strip()
            if not name:
                self._name_var.set(current)
            elif name != current:
                buttons.rename(bid, name)
                button["name"] = name
                self._buttons = buttons.buttons_only()
                self._fill_button_list()
                self._devices_refresh()
                self._draw_preview()
                self._buttons_changed()
        self._name_box.bind("<FocusOut>", save_name)
        self._name_box.bind("<Return>", save_name)
        self._name_box.bind("<Escape>", lambda e, bid=button["id"]: self._name_var.set((buttons.get(bid) or {}).get("name", "")))
        # Title in Menu: how its row reads in a menu, a parent's own row or a child's (2 Nov 2026: any playlist)
        tk.Label(fields, text=t("Title in Menu"), font=LABEL_FONT).grid(row=1, column=0, sticky="w")
        self._subtitle_var = tk.StringVar(value=button.get("subtitle") or "")
        self._subtitle_box = ttk.Entry(fields, textvariable=self._subtitle_var, width=30)
        self._subtitle_box.grid(row=1, column=1, sticky="w", padx=(10, 0))
        Tooltip(self._subtitle_box, t("How this playlist's row reads in a menu: its own row at the top of its menu when "
                                      "playlists are nested under it, or its row in its parent's menu. Blank, the name is used."))

        def save_subtitle(_e=None, bid=button["id"]):
            if self._subtitle_var.get().strip() != (buttons.get(bid) or {}).get("subtitle", ""):
                buttons.set_subtitle(bid, self._subtitle_var.get())
                self._buttons = buttons.buttons_only()
                self._draw_preview()
                self._buttons_changed()
        self._subtitle_box.bind("<FocusOut>", save_subtitle)
        self._subtitle_box.bind("<Return>", save_subtitle)
        about = t("No source yet: choose a Kind below.") if kind is None else t(buttons.label_of(kind))
        if kind == buttons.RADIO:
            about = t(TEMPLATE_NOTES["radio"])
        if button.get("device"):
            phrase = next((label for ph, label in devices.PHRASES
                           if devices.for_device(button["device"])["buttons"].get(ph) == button["id"]), None)
            about = t("{device}'s own playlist for \"{phrase}\": what its voice command runs.",
                      device=devices.name_of(button["device"]), phrase=t(phrase) if phrase else "")
        used = devices.used_line(button["id"])   # "Used by Sonos for "Music like"." (2 Dec 2026)
        if used and not button.get("device"):
            about = f"{about}. {used}"
        if self._device_strip is None:   # the device strip says it already
            tk.Label(head, text=about, fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w", justify="left",   # under the row, so
                     wraplength=scaled(head, 700)).grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))   # it never squeezes the Preview
        # the Preview: the button with its menu, this playlist's row outlined (a child shows its parent's button)
        self._preview_frame = tk.Frame(head)
        if self._device_strip is None:   # a device's page has no Preview: its phrase isn't a button (Ben, 3 Nov 2026)
            self._preview_frame.grid(row=0, column=1, rowspan=2, sticky="nw", padx=(24, 0))
        else:
            self._preview_frame, self._preview = None, None
        self._preview_button = button
        self._draw_preview()
        controls = tk.Frame(head)   # top right: A- A+ (Simple | Advanced and Take a Tour sat here until 1 Dec 2026)
        controls.grid(row=0, column=2, rowspan=2, sticky="ne")
        top = tk.Frame(controls)
        top.pack(anchor="e")
        self._size_buttons(top)
        for old in [c for c in self.hotkey_vars if hotkeys.is_button(c)]:   # the page before this one's box
            del self.hotkey_vars[old], self.hotkey_notes[old]
        if self._device_linked:   # Use on a playlist or another device: its settings are set up on its own page
            tabs.use_fonts(right)
            self._button_page, self._button_pages = None, []
            self._refresh_key_marks()
            return
        if buttons.is_radio(button):   # its own page: no configs (Ben, 6 Nov 2026)
            self._radio_page(inner, button)
            tabs.use_fonts(right)
            self._refresh_key_marks()
            return
        cfgs = buttons.configs(button)
        mix = buttons.tidy_mix(button.get("mix"), len(cfgs))
        base_env = dict(read_env())
        self._matching_configs = 0   # one Consensus and one Moderator for the playlist (1 Dec 2026; one a config, by kind, before)
        pages = []
        self._source_at = getattr(self, "_source_at", {})   # playlist id -> the tab last shown
        pane = self._source_pane = None
        if getattr(self, "_pending_source", None) != button["id"] or not cfgs or len(cfgs) >= MOST_SOURCES:
            self._pending_source = None   # + Add Source's New Source tab is for the playlist it was opened on
        pending = self._pending_source is not None
        if not cfgs:   # a blank slate: Kind and Source to choose (2 Dec 2026; a "+ Add Source" button before)
            self._button_page, self._button_pages = None, []
            self._blank_source(self._config_block(inner, button, 0, None), button)
            tabs.use_fonts(right)
            self._refresh_key_marks()
            return
        if len(cfgs) > 1 or pending:   # a stack of sources: a tab each, named by source (1 Dec 2026; a box per config before)
            pane = self._source_pane = TabbedPane(inner, font=("Segoe UI", 10, "bold"), pad=(14, 5), box=True)
            pane.grid(row=inner.grid_size()[1], column=0, sticky="ew", pady=(0, 12))
            inner.grid_columnconfigure(0, weight=1)
        names = self._source_names(cfgs, base_env)
        for n, cfg in enumerate(cfgs):
            block = self._config_block(inner, button, n, cfg, pane)
            if pane is not None:
                pane.add(block, text=t(names[n]))
            env = dict(base_env)
            env.update(cfg["settings"])
            p = ProfilePage("button", None, env, {}, lambda *_: None)
            p.button, p.columns = button, bool(button.get("standard")) and n == 0
            p.config_index, p.config_kind = n, cfg["kind"]
            p.save = lambda *_, p=p: self._save_button_page(p)
            pages.append((p, block))
        self._button_page, self._button_pages = (pages[0][0] if pages else None), [p for p, _ in pages]
        if pane is not None:
            if pending:   # + Add Source's New Source tab, Kind and Source blank (2 Dec 2026)
                block = self._config_block(inner, button, len(cfgs), None, pane)
                pane.add(block, text=t("New Source"))
                self._blank_source(block, button, pending=True)
            elif len(cfgs) < MOST_SOURCES:
                self._add_source_link = pane.add_action(t("+ Add Source"), lambda: self._source_add(button))
                Tooltip(self._add_source_link, t(ADD_SOURCE_NOTE))
            pane.select(min(self._source_at.get(button["id"], 0), len(cfgs) - (0 if pending else 1)))
            pane.bind("<<NotebookTabChanged>>",
                      lambda e, bid=button["id"], pane=pane: self._source_at.__setitem__(bid, pane.index()))
        # Under the sources (1 Dec 2026): Filters, The Finished Playlist, then one More Options fold for the
        # housekeeping. Consensus, the Moderator and Deep Cuts are rows of Filters now, so their old places are spare.
        whole = tk.Frame(inner)
        whole.grid(row=inner.grid_size()[1], column=0, sticky="ew")
        whole.grid_columnconfigure(0, weight=1)
        places, spare = {}, tk.Frame(whole)
        for title in ("Filters", "Non-stop"):
            places[title] = tk.Frame(whole)
            places[title].grid(row=len(places) - 1, column=0, sticky="ew")
            places[title].grid_columnconfigure(0, weight=1)
        more = self._more_options(whole)
        for title in WHOLE_SECTIONS:
            if title in places:
                continue
            places[title] = tk.Frame(more if title in MORE_SECTIONS else spare)
            if title in MORE_SECTIONS:
                places[title].grid(row=MORE_SECTIONS.index(title), column=0, sticky="ew")
            places[title].grid_columnconfigure(0, weight=1)
        places["Review Mode"] = tk.Frame(more)   # its line moved from Playlist Selection (2 Dec 2026)
        places["Review Mode"].grid(row=MORE_SECTIONS.index("Review Mode"), column=0, sticky="ew")
        if button["kind"] != "vibe" and hotkeys.AVAILABLE:   # an AI Playlist needs a theme typed, so no key can run it
            self._shortcut_section(places["Shortcut"], button)
        self._filters_section(places["Filters"], button)   # its rows are filled as each source's page is built
        resyncs = []
        for n, (p, block) in enumerate(pages):
            kind = cfgs[n]["kind"]
            if kind != "vibe":
                self._fill_sources(block, p, kind, where_=places)
                resyncs.append(p.resync)
            else:   # an AI Playlist's tracks come from the AI, so its Source is said, not picked
                box = section(block, t("Source"))
                row = self._line(box, self._source_bar(p, box), t("Source"), pady=(0, 0))
                tk.Label(row, text="AI", fg=PALETTE["ai_purple"], font=LABEL_FONT).pack(side="left")
                tk.Label(row, text=t("An AI Playlist comes from the AI alone."), fg=PALETTE["help_fg"],
                         font=HELP_FONT).pack(side="left", padx=(10, 0))
                self._source_info_link(p, box, 1, "vibe", lambda: "ai")
            if len(cfgs) == 1:
                self._fill_playlist(block, p, kind, where_=places)
            else:   # the whole-playlist sections from the first source that has each; Drift and Non-stop follow the Mix
                parts = {"Playlist Selection"} | ({"Hidden Tracks", "If All Else Fails", "Run After Building"}
                                                  if n == 0 else set())
                if buttons.stack_owner(cfgs, "DEEP_CUTS_{G}") == n:
                    parts.add("Deep Cuts")
                if n == mix["drift_from"]:
                    parts.add("Drift")
                if n == mix["continue_as"]:
                    parts.add("Non-stop")
                self._fill_playlist(block, p, kind, parts=parts, where_=places)
            self._selection_waits(block, p)
            resyncs.append(p.resync)
            self._sync_moderator_box(p)
        self._filters_show()
        pages[0][0].resync = lambda: [r() for r in resyncs]
        tabs.use_fonts(right)   # the page's tick boxes, dropdowns and number boxes
        self._refresh_key_marks()

    def _radio_block(self, inner, title, note=None):
        """A green-edged box with a tinted head, as a config's: Radio's page has two. Returns its body."""
        edge = PALETTE["button_fg"]
        block = tk.Frame(inner, highlightthickness=1, highlightbackground=edge, highlightcolor=edge)
        block.grid(row=inner.grid_size()[1], column=0, sticky="ew", pady=(0, 10))
        block.grid_columnconfigure(0, weight=1)
        tint = tabs.mix_colour(inner, edge, inner.cget("bg"), 0.12)
        head = tk.Frame(block, bg=tint, padx=8, pady=4)
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(head, text=title, font=HEADING_FONT, fg=PALETTE["section_fg"], bg=tint).pack(side="left")
        if note:
            tk.Label(head, text=note, font=HELP_FONT, fg=PALETTE["help_fg"], bg=tint).pack(side="right")
        body = tk.Frame(block, padx=8, pady=6)
        body.grid(row=1, column=0, sticky="ew")
        body.grid_columnconfigure(0, weight=1)
        return body

    def _radio_page(self, inner, button):
        """
        Radio's page (Ben, 6 Nov 2026; shared settings and stations, 7 Nov 2026). This Button: the station it
        plays and its Shortcut, the only things that differ between Radio buttons. All Radio Buttons: Stations
        (the count, Re-analyse, a row per station to rename or split), Sources, Playlist Selection, Filters,
        and in Advanced the Moderator and Deep Cuts, one set for every Radio button (buttons.set_settings).
        Its settings are Artist Matching's (buttons.RADIO_KEYS). There's no Drift, Mix, Consensus or If All
        Else Fails, and it always plays on, so no Non-stop either.
        """
        self._matching_configs = 0
        mine = self._radio_block(inner, t("This Button"))
        self._radio_station_section(mine, button)
        if hotkeys.AVAILABLE:
            self._shortcut_section(mine, button)
        shared = self._radio_block(inner, t("All Radio Buttons"),
                                   t("Shared by every Radio button: a change here changes them all."))
        self._radio_stations_section(shared)
        env = dict(read_env())
        env.update(button.get("settings") or {})
        env["MATCH_TEMPO_ARTISTS"] = (button.get("settings") or {}).get("MATCH_TEMPO_ARTISTS", "off")   # as run_radio
        p = ProfilePage("button", None, env, {}, lambda *_: None)
        p.button, p.columns = button, False
        p.config_index, p.config_kind = 0, buttons.RADIO
        p.save = lambda *_, p=p: self._save_button_page(p)
        self._button_page, self._button_pages = p, [p]
        whole = tk.Frame(shared)   # Moderator and Deep Cuts, placed under Filters once those are built
        whole.grid_columnconfigure(0, weight=1)
        places = {}
        for title in WHOLE_SECTIONS:
            places[title] = tk.Frame(whole)
            places[title].grid(row=len(places), column=0, sticky="ew")
            places[title].grid_columnconfigure(0, weight=1)
        self._fill_sources(shared, p, "artists", where_=places, radio=True)
        sources_resync = p.resync
        self._fill_playlist(shared, p, buttons.RADIO, parts={"Playlist Selection", "Deep Cuts"},
                            where_=places)
        playlist_resync = p.resync
        self._config_filters(shared, button, 0)
        whole.grid(row=shared.grid_size()[1], column=0, sticky="ew")
        p.resync = lambda: (sources_resync(), playlist_resync())
        self._sync_moderator_box(p)
        tk.Label(inner, text=t("Radio always plays on: each round comes from other well-known artists of the "
                               "station. Drift, Mix, Consensus and If All Else Fails don't apply to it."),
                 fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w", justify="left",
                 wraplength=scaled(inner, 700)).grid(row=inner.grid_size()[1], column=0, sticky="w", pady=(6, 0))

    def _radio_station_section(self, body, button):
        """Station: Last Played (the station last played from any Radio's arrow) or one station, kept by its name."""
        box = section(body, t("Station"), t("Last Played plays the station you last picked from a Radio button's "
                                            "arrow (the biggest, the first time). Pick a station to make this "
                                            "button play that one always: Add as a Button on a station's "
                                            "right-click does the same."))
        last = t("Last Played")
        row = tk.Frame(box)
        row.grid(row=0, column=0, sticky="w")
        var = tk.StringVar()
        cb = TCombobox(row, textvariable=var, state="readonly")
        cb.pack(side="left")
        note = tk.Label(row, fg=PALETTE["help_fg"], font=HELP_FONT)
        note.pack(side="left", padx=(10, 0))

        def fill():
            current = (buttons.get(button["id"]) or button).get("lane") or ""
            names = [lane_["name"] for lane_ in radio.lanes(include_children=True)]
            gone = bool(current) and current not in names
            shown = names + ([current] if gone else [])   # gone since the stations were made again: still shown
            cb.config(values=[last] + shown, width=max(14, max((len(n) for n in [last] + shown), default=10) + 2))
            var.set(current or last)
            if radio.analysis() is None:
                note.config(text=t("The stations are made the first time Radio plays."))
            elif gone:
                note.config(text=t("This station has gone since the stations were made again: pick another."))
            else:
                note.config(text="")

        def chosen(_e=None, bid=button["id"]):
            cb.selection_clear()
            buttons.set_lane(bid, "" if var.get() == last else var.get())
            self._buttons = buttons.buttons_only()
            self._draw_preview()
            self._buttons_changed()
        cb.bind("<<ComboboxSelected>>", chosen)
        fill()
        self._radio_lane_box = cb
        self._radio_lane_fill = fill

    def _radio_stations_section(self, body):
        """
        Stations (Ben, 7 Nov 2026): Show [n] stations (a new count cuts the stations again from the genres kept,
        on the Play tab, so the console shows it), Re-analyse with when it last ran, then a row per station: its
        name to rename (the genre name in grey beside a renamed one), its share of your plays, its artists and
        first pillars. The arrow beside a station that has halves is Split, as on the Play tab's arrow.
        """
        box = section(body, t("Stations"), t("Radio's stations: groups of the artists you play most, by the genres "
                                             "the sources give them. Fewer stations joins the closest ones together; "
                                             "more splits the biggest. Re-analyse makes them again from what you "
                                             "play now. Click a station's name to rename it."))
        top = tk.Frame(box)
        top.grid(row=0, column=0, sticky="w")
        tk.Label(top, text=t("Show")).pack(side="left")
        count_var = tk.StringVar()
        count_sb = tk.Spinbox(top, from_=2, to=radio.STATIONS_MAX, textvariable=count_var, width=3)
        count_sb.pack(side="left", padx=(6, 6))
        tk.Label(top, text=t("stations")).pack(side="left")
        again = tk.Button(top, command=lambda: self._radio_event("<<RadioAnalyse>>"))
        again.pack(side="left", padx=(18, 0))
        when_label = tk.Label(top, fg=PALETTE["help_fg"], font=HELP_FONT)
        when_label.pack(side="left", padx=(10, 0))
        table = tk.Frame(box)
        table.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        status = tk.Label(box, fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w", justify="left")
        status.grid(row=2, column=0, sticky="w")
        state = {"count": None}

        def count_changed(_e=None):
            try:
                n = int(count_var.get())
            except ValueError:
                return
            n = max(2, min(radio.STATIONS_MAX, n))
            if n == state["count"]:
                return
            state["count"] = n
            radio.set_row(count=n)
            self._radio_event("<<RadioRecount>>")
        count_sb.config(command=count_changed)
        count_sb.bind("<Return>", count_changed)
        count_sb.bind("<FocusOut>", count_changed)

        def renamed(lane_id, entry):
            text = entry.get().strip()
            found = radio.lane(lane_id)
            if found is None or text == found["name"]:
                return
            problem = radio.rename(lane_id, text)
            status.config(text=problem or "")
            refresh()
            self._buttons = buttons.buttons_only()
            self._buttons_changed()

        def fold(lane_id):
            opened = radio.row()["open"]
            open_ = lane_id not in opened
            opened = [i for i in opened if i != lane_id and not (not open_ and i.startswith(lane_id))]
            radio.set_row(open=opened + ([lane_id] if open_ else []))
            draw()

        def draw():
            for w in table.winfo_children():
                w.destroy()
            self._radio_station_rows = []
            result = radio.analysis()
            if result is None:
                tk.Label(table, text=t("No stations yet: they're made the first time Radio plays, or with Analyse Now."),
                         fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, columnspan=5, sticky="w")
                return
            if result.get("resting"):
                why = result["resting"]
                tk.Label(table, text=t("Radio is resting: it needs {need} artists you've played {plays} or more times, "
                                       "and there are {have} so far. It wakes once there are enough.",
                                       need=why["need"], plays=radio.MIN_PLAYS, have=why["have"]),
                         fg=PALETTE["help_fg"], font=HELP_FONT, wraplength=scaled(table, 600),
                         justify="left").grid(row=0, column=0, columnspan=5, sticky="w")
                return
            opened = set(radio.row()["open"])
            width = max([len(x["name"]) for x in radio.lanes(include_children=True)] + [18]) + 2
            for r, (lane_, depth) in enumerate(radio.visible_rows()):
                if lane_.get("children"):   # the arrow in a box, the whole cell a target (Ben, 22 Nov 2026)
                    arrow = tabs.FoldBox(table, lane_["id"] in opened, lambda i=lane_["id"]: fold(i))
                    arrow.grid(row=r, column=0, sticky="nsw")
                    Tooltip(arrow, t("Split: the stations within this one, here and in the Play tab's list. "
                                     "Click again to join them back."))
                else:   # the box's room, so the names line up
                    tk.Frame(table, width=scaled(table, 26), height=1).grid(row=r, column=0, sticky="w")
                cell = tk.Frame(table)
                cell.grid(row=r, column=1, sticky="w", padx=(18 * depth, 0), pady=1)
                entry = ttk.Entry(cell, width=width)
                entry.insert(0, lane_["name"])
                entry.pack(side="left")
                entry.bind("<Return>", lambda e, i=lane_["id"], w=entry: renamed(i, w))
                entry.bind("<FocusOut>", lambda e, i=lane_["id"], w=entry: renamed(i, w))
                if lane_.get("auto") and lane_["auto"] != lane_["name"]:
                    tk.Label(cell, text=lane_["auto"], fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left", padx=(6, 0))
                tk.Label(table, text=f"{radio.share(lane_)}%").grid(row=r, column=2, sticky="e", padx=(12, 0))
                tk.Label(table, text=tn("{count} artist", "{count} artists", lane_["artists"]),
                         fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=r, column=3, sticky="w", padx=(12, 0))
                pillars = lane_.get("pillars") or []
                tk.Label(table, text=", ".join(pillars[:4]) + ("..." if len(pillars) > 4 else ""),
                         fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w").grid(row=r, column=4, sticky="w", padx=(12, 0))
                edit = tk.Button(table, text=t("Edit"), command=lambda i=lane_["id"]: self._edit_pillars(i, draw))
                edit.grid(row=r, column=5, sticky="e", padx=(12, 0), pady=1)
                Tooltip(edit, t("Edit this station's pillars: the artists each round starts from."))
                self._radio_station_rows.append((lane_["id"], entry))
            table.grid_columnconfigure(4, weight=1)
            tabs.use_fonts(table)

        def refresh():
            if not box.winfo_exists():
                self._radio_refresh = None
                return
            result = radio.analysis()
            shown = len(radio.lanes())
            state["count"] = radio.row()["count"] or shown or None
            count_var.set(str(state["count"] or ""))
            again.config(text=t("Re-analyse") if result else t("Analyse Now"))
            if result and result.get("when"):
                when_label.config(text=t("Last analysed {when}, from {count} artists you've played {plays} or more "
                                         "times.", when=radio.when_text(result["when"]), count=len(result.get("known") or []),
                                         plays=radio.MIN_PLAYS))
            else:
                when_label.config(text="")
            draw()
            fill = getattr(self, "_radio_lane_fill", None)
            if fill is not None:
                try:
                    fill()
                except tk.TclError:
                    pass
        refresh()
        self._radio_refresh = refresh
        self._radio_count_box = count_sb
        self._radio_again = again

    def _edit_pillars(self, lane_id, redraw):
        """Edit on a station's row (Ben, 7 Nov 2026): the Edit Pillars window; the row's pillars follow each change."""
        import pillars_gui
        self._pillars_window = pillars_gui.open_for(self, lane_id, changed=redraw)
        return self._pillars_window

    def _radio_event(self, name):
        """Asks the Play tab to make the stations again (it runs the job, so the console shows it)."""
        try:
            self.winfo_toplevel().event_generate(name)
        except tk.TclError:
            pass

    def _config_block(self, inner, button, n, cfg, pane=None):
        """
        A source's block (a config, in the code): on a tab of `pane` when the playlist is a stack of sources, else
        straight on the page, since one source needs no tabs and no box (1 Dec 2026; a bordered box headed
        "Config n" before). Returns its body, where the Source and Playlist Selection sections are built.
        """
        if pane is not None:
            body = tk.Frame(pane, padx=8, pady=8)
        else:   # one source: a green edge round its Source and Playlist Selection, as a stack's tabs have (Ben, 2 Dec 2026)
            edge = PALETTE["button_fg"]
            body = tk.Frame(inner, padx=8, pady=8, highlightthickness=1, highlightbackground=edge, highlightcolor=edge)
            body.grid(row=inner.grid_size()[1], column=0, sticky="ew", pady=(0, 14))
            body.source_box = True
            inner.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        return body

    def _source_bar(self, p, box):
        """
        The top of a source's Source section: at the right of the section's bar, Remove This Source (a stack) or
        + Add Source (one source); then the Kind row. Returns the row the source itself goes on.
        """
        button, n, kind = p.button, p.config_index, p.config_kind
        cfgs = buttons.configs(button)
        head = box.head
        bg, fg = head.cget("bg"), PALETTE.get("head_fg") or PALETTE["section_fg"]
        if len(cfgs) > 1 or getattr(self, "_pending_source", None) == button["id"]:
            remove = tk.Label(head, text=t("Remove This Source"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2", bg=bg)
            remove.pack(side="right", padx=(0, 10))
            remove.bind("<Button-1>", lambda e: self._config_remove(button, n))
            Tooltip(remove, t("Takes this source off the playlist. Its settings go with it."))
            p.remove_source = remove
        elif len(cfgs) < MOST_SOURCES:
            add = tk.Label(head, text=t("+ Add Source"), fg=fg, font=LABEL_FONT, cursor="hand2", bg=bg)
            add.pack(side="right", padx=(0, 10))
            add.bind("<Button-1>", lambda e: self._source_add(button))
            Tooltip(add, t(ADD_SOURCE_NOTE))
            p.add_source = add
            remove = tk.Label(head, text=t("Remove This Source"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2", bg=bg)
            remove.pack(side="right", padx=(0, 14))   # one source can go, leaving a blank slate
            remove.bind("<Button-1>", lambda e: self._config_remove(button, n))
            Tooltip(remove, t("Takes this source off the playlist. Its settings go with it."))
            p.remove_source = remove
        self._kind_row(box, button, n, kind)
        return 1

    def _kind_row(self, box, button, n, kind, chose=None):
        """
        The Kind row, a drop-down on every playlist's page (Ben, 2 Dec 2026: Artist Matching and Track Matching are
        the same config, our defaults make them). kind None is a source still to be set up: "Choose a Kind", and
        chose(kind) is called. Every playlist's Kind changes, the standard ones' too, now that voice runs each
        device's Own Settings (Ben, 2 Dec 2026).
        """
        row = self._line(box, 0, t("Kind"), pady=(0, 6))
        labels = [t(label) for label in buttons.KIND_LABELS.values()]
        kind_var = tk.StringVar(value=t(buttons.KIND_LABELS[kind]) if kind else t("Choose a Kind"))
        kind_cb = TCombobox(row, textvariable=kind_var, values=labels, state="readonly",
                            width=max(len(label) for label in labels + [t("Choose a Kind")]) + 2)
        kind_cb.pack(side="left")
        self._kind_boxes = getattr(self, "_kind_boxes", [])
        self._kind_boxes.append(kind_cb)
        box.kind_box = kind_cb
        Tooltip(kind_cb, t("What this source does. Artist Matching starts from the seed's artist, Track Matching "
                           "from the seed track. Changing it clears the Source, so you choose one that suits the new Kind."))

        def kind_chosen(_e=None):
            kind_cb.selection_clear()
            chosen = next((k for k, label in buttons.KIND_LABELS.items() if t(label) == kind_var.get()), kind)
            if chosen != kind:
                (chose or (lambda k: self._config_set_kind(button, n, k)))(chosen)
        kind_cb.bind("<<ComboboxSelected>>", kind_chosen)
        return row

    def _config_set_kind(self, button, n, kind):
        """A source's Kind changed: its Source is cleared, to choose from those that suit the new Kind (Ben, 2 Dec 2026)."""
        source = "" if kind in buttons.SOURCE_KEYS else None
        buttons.set_config_kind(button["id"], n, kind, source=source)
        self._buttons = buttons.buttons_only()
        self._button_fill_page()
        self._buttons_changed()

    def _config_remove(self, button, n):
        cfg = buttons.configs(button)[n]
        if not messagebox.askyesno(t("Remove Source"),
                                   t("Remove this source ({kind}) from {name}?",
                                     kind=t(buttons.KIND_LABELS[cfg["kind"]]), name=button["name"]), parent=self):
            return
        buttons.remove_config(button["id"], n)
        self._source_at = getattr(self, "_source_at", {})
        self._source_at[button["id"]] = max(0, n - 1)
        self._buttons = buttons.buttons_only()
        self._button_fill_page()
        self._buttons_changed()

    def _blank_source(self, body, button, pending=False):
        """
        A source still to be set up (Ben, 2 Dec 2026: "Kind and Source should be blank"): a new playlist's page, or
        the New Source tab + Add Source opens. Kind reads "Choose a Kind"; Source is grey until then; Playlist
        Selection says what to do. Choosing a Kind makes the source, its Source blank to choose (an AI Playlist's is
        the AI). pending: the New Source tab, which Remove This Source takes away again unmade.
        """
        box = section(body, t("Source"), tour.note_for("Sources"))
        if pending:
            head = box.head
            remove = tk.Label(head, text=t("Remove This Source"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2",
                              bg=head.cget("bg"))
            remove.pack(side="right", padx=(0, 10))
            remove.bind("<Button-1>", lambda e: self._source_pending_cancel(button))
            self._pending_remove = remove

        def chose(kind):
            n = len(buttons.configs(button))
            self._pending_source = None
            self._source_at = getattr(self, "_source_at", {})
            self._source_at[button["id"]] = n
            buttons.add_config(button["id"], kind, blank_source=True)
            self._buttons = buttons.buttons_only()
            self._button_fill_page()
            self._buttons_changed()
        self._kind_row(box, button, len(buttons.configs(button)), None, chose=chose)
        row = self._line(box, 1, t("Source"), pady=(0, 4))
        grey = tk.Label(row, text=t("Choose a Kind first") + "   ▾", fg=PALETTE["help_fg"], padx=10, pady=2,
                        anchor="w", bg=PALETTE["field_bg"], highlightthickness=1,
                        highlightbackground=PALETTE["section_edge"], highlightcolor=PALETTE["section_edge"])
        grey.pack(side="left")
        self._blank_kind = box.kind_box
        sel = section(body, t("Playlist Selection"), tour.note_for("Playlist Selection"))
        tk.Label(sel, text=t("Choose a Kind and a Source above, and how the playlist is chosen appears here."),
                 fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, sticky="w")

    def _selection_waits(self, block, p):
        """
        A source whose Source is still blank has no Playlist Selection yet (2 Dec 2026): a line says to choose one,
        and the section comes back once a source is chosen (p.selection_show, called by the Source row).
        """
        outer = next((w for w in block.winfo_children() if getattr(w, "section_title", "") == "Playlist Selection"), None)
        if outer is None or getattr(p, "source_refresh", None) is None:
            return
        wait = section(block, t("Playlist Selection"), tour.note_for("Playlist Selection"), row=int(outer.grid_info()["row"]))
        tk.Label(wait, text=t("Choose a Source above, and how the playlist is chosen appears here."),
                 fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, sticky="w")
        waiting = wait.master   # in the same place: one or the other shows
        waiting.section_title = ""

        def show(on):
            if not outer.winfo_exists():
                return
            (outer.grid() if on else outer.grid_remove())
            (waiting.grid_remove() if on else waiting.grid())
        p.selection_show = show
        p.selection_wait = waiting
        p.source_refresh()

    def _source_pending_cancel(self, button):
        self._pending_source = None
        self._button_fill_page()

    def _source_add(self, button):
        """+ Add Source: a New Source tab, Kind and Source blank to choose (2 Dec 2026), which opens."""
        cfgs = buttons.configs(button)
        if not cfgs or len(cfgs) >= MOST_SOURCES:
            return
        self._source_at = getattr(self, "_source_at", {})
        self._source_at[button["id"]] = len(cfgs)
        self._pending_source = button["id"]
        self._button_fill_page()

    def _source_items(self, kind, names, purpose):
        """
        The Source list for a kind: [(code, name, line, how)] for tabs.ChoiceList. A source that can't be asked for
        want of its key is greyed, with what it needs as its line; the AI is magenta; Several Sources comes last.
        """
        display, items = dict(names), []
        for code in [c for c in SOURCE_ORDER if c in display]:
            need = self._source_need(code, purpose)
            if need:
                items.append((code, display[code], need, "off"))
            else:
                items.append((code, display[code], t(SOURCE_SHAPES[kind][code]), "ai" if code == "ai" else ""))
        return items + [(SEVERAL, t("Several Sources"), t(SOURCE_SHAPES[kind][SEVERAL]), "rule")]

    def _source_choice(self, p, box, r, group, names, purpose, changed, kind, agree_row):
        """
        A source's Source row (Ben, 1 Dec 2026: "a dropdown instead of a checkbox system"): one source, picked
        from a list with a line under each name saying what it gives, or Several Sources, which shows the ticks
        and Must agree as before. The ticks (built already, by _source_ticks) still hold what's saved, so one
        source is one tick; picking Several Sources keeps the ticks as they are and shows them.
        Left on the page: p.source_button (its text is the choice), p.source_pick(code), p.source_open().
        """
        row = self._line(box, r, t("Source"), pady=(0, 4))
        ticks, frame, display = p.vars[group], p.source_ticks[group], dict(names)
        shown = tk.StringVar()
        button = tk.Label(row, textvariable=shown, cursor="hand2", padx=10, pady=2, anchor="w",
                          bg=PALETTE["field_bg"], highlightthickness=1,
                          highlightbackground=PALETTE["button_fg"], highlightcolor=PALETTE["button_fg"])
        button.pack(side="left")

        def chosen():
            return [code for code, v in ticks.items() if v.get()]
        # blank: a source still to be chosen (2 Dec 2026), "Choose a Source", and no Playlist Selection until it is
        state = {"several": len(chosen()) > 1, "list": None}

        def one():
            codes = chosen()
            return codes[0] if len(codes) == 1 and not state["several"] else None

        def blank():
            return not chosen() and not state["several"]

        def refresh():
            code = one()
            if blank():
                shown.set(t("Choose a Source") + "   \u25be")
                button.config(fg=PALETTE["help_fg"])
            else:
                shown.set((display.get(code, code) if code else t("Several Sources")) + "   \u25be")
                button.config(fg=PALETTE["ai_purple"] if code == "ai" else PALETTE["text"])
            for part in (frame, agree_row):
                if part is not None:
                    part.grid_remove() if code or blank() else part.grid()
            show = getattr(p, "selection_show", None)
            if show is not None:
                show(bool(chosen()))
            info = getattr(p, "source_info", None)
            if info is not None and info.winfo_exists():
                info.grid_remove() if blank() else info.grid()
            shape = getattr(p, "source_shape", None)   # Playlist Selection follows the source (B6, 2 Dec 2026)
            if shape is not None:
                shape(chosen())

        def pick(code):
            if code == SEVERAL:
                state["several"] = True
            elif code in ticks:
                state["several"] = False
                for c, v in ticks.items():
                    v.set(c == code)
                changed()
                self._retitle_sources()
            refresh()
        for v in ticks.values():   # Several Sources: Playlist Selection shows once something is ticked
            v.trace_add("write", lambda *_a: self.after_idle(lambda: button.winfo_exists() and refresh()))

        def open_list(_e=None):
            if state["list"] is not None and state["list"].open:
                state["list"].close()
                return
            state["list"] = tabs.ChoiceList(button, self._source_items(kind, names, purpose), pick,
                                            chosen=None if blank() else (one() or SEVERAL))
            p.source_list = state["list"]
        button.bind("<Button-1>", open_list)
        p.source_button, p.source_pick, p.source_open, p.source_shown = button, pick, open_list, shown
        p.source_refresh = refresh
        self._source_info_link(p, box, r, kind, lambda: one() or SEVERAL)
        refresh()

    def _source_shape(self, p, radio):
        """
        Playlist Selection follows an Artist Matching source's shape (B6, 2 Dec 2026). Deezer Radio alone has a
        sentence of its own, so a change to or from it draws the page again; any other change moves the artists
        boxes' caps (Deezer twenty, ListenBrainz thirty), bringing a number over the cap down to it.
        """
        lines = ("current", "pn", "review_current", "review_pn")
        caps = [(name, key, hi) for name in lines
                for key, hi in (("SIMILAR_ARTIST_LIMIT", 50), ("PN_ARTISTS_PER_SAMPLE", 20))]
        counts = [(name, key) for name in lines for key in ("SIMILAR_ARTIST_TRACK_COUNT", "PN_SIMILAR_ARTIST_TRACK_COUNT")]
        pending = {"id": None}

        def follow_default(to_radio):
            # Deezer Radio's Limit To starts at 42 (Ben, 2 Dec 2026): a count still at the other shape's default follows
            # the source, one you set stays as it is
            old, new = ((ARTIST_TRACKS, str(engine.DEEZER_RADIO_TRACKS)) if to_radio
                        else (str(engine.DEEZER_RADIO_TRACKS), ARTIST_TRACKS))
            for name, key in counts:
                sb = p.seed_boxes.get(name, {}).get(key)
                if sb is not None and sb.winfo_exists() and sb.get().strip() == old:
                    sb.setvar(str(sb.cget("textvariable")), new)

        def again():
            pending["id"] = None
            if not p.loading and p.pick_sb.winfo_exists():   # the page is still up
                self._button_fill_page()

        def shape(codes):
            if (codes == [engine.DEEZER_RADIO]) != radio:
                if pending["id"] is None:
                    follow_default(not radio)
                    pending["id"] = self.after_idle(again)
                return
            cap = artist_cap(codes)
            for name, key, hi in caps:
                sb = p.seed_boxes.get(name, {}).get(key)
                if sb is None or not sb.winfo_exists():
                    continue
                most = min(hi, cap)
                sb.config(to=most)
                try:
                    if int(sb.get()) > most:
                        sb.setvar(str(sb.cget("textvariable")), str(most))
                except ValueError:
                    pass
        p.source_shape = shape
        shape(source_codes(p.env.get("SIMILAR_SOURCES", "")))

    def _source_info_link(self, p, box, r, kind, which):
        """Source Info, at the right of a source's Source row, under Remove This Source (Ben, 1 Dec 2026)."""
        box.grid_columnconfigure(5, weight=1)   # so the row's far end is the section's
        link = tk.Label(box, text=t("Source Info"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2")
        link.grid(row=r, column=0, columnspan=6, sticky="e")
        link.bind("<Button-1>", lambda e: self._source_info(kind, which()))
        Tooltip(link, t("What this source gives, what it's good at, what to watch for and what it needs."))
        p.source_info = link
        p.source_info_open = lambda: self._source_info(kind, which())

    def _source_info(self, kind, code):
        """
        The Source Info window: a short note on the shape of a source, for the kind of build it's picked for
        (source_info.py). One at a time; opening another replaces it. Returns the window, or None when there's
        no note for that source and kind.
        """
        old = getattr(self, "_source_info_win", None)
        if old is not None and old.winfo_exists():
            old.destroy()
        rows = source_info.note(kind, code)
        if not rows:
            return None
        names = dict(SIMILAR_SOURCE_NAMES, **{SEVERAL: t("Several Sources")})
        win = self._source_info_win = tk.Toplevel(self)
        win.title(t("Source Info"))
        win.transient(self.winfo_toplevel())
        win.resizable(False, False)
        body = tk.Frame(win, padx=18, pady=14)
        body.pack(fill="both", expand=True)
        title = tk.Label(body, text=t("{source} for {kind}", source=names.get(code, code), kind=t(buttons.KIND_LABELS[kind])),
                         font=HEADING_FONT, fg=PALETTE["ai_purple"] if code == "ai" else PALETTE["section_fg"])
        title.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        win.fields = {}
        for n, (label, text) in enumerate(rows, start=1):
            tk.Label(body, text=label, fg=PALETTE["help_fg"], anchor="nw").grid(row=n, column=0, sticky="nw", padx=(0, 14), pady=3)
            value = tk.Label(body, text=text, wraplength=scaled(body, 380), justify="left", anchor="w")
            value.grid(row=n, column=1, sticky="w", pady=3)
            win.fields[label] = value
        close = ttk.Button(body, text=t("Close"), command=win.destroy)
        close.grid(row=len(rows) + 1, column=0, columnspan=2, sticky="e", pady=(12, 0))
        win.title_label = title
        win.bind("<Escape>", lambda e: win.destroy())
        tabs.use_fonts(win)
        try:
            tabs.dark_title_bar(win)
        except Exception:
            pass
        win.update_idletasks()
        top = self.winfo_toplevel()
        x = top.winfo_rootx() + max(0, (top.winfo_width() - win.winfo_reqwidth()) // 2)
        y = top.winfo_rooty() + max(0, (top.winfo_height() - win.winfo_reqheight()) // 3)
        win.geometry(f"+{x}+{y}")
        return win

    def _source_names(self, cfgs, env):
        """
        What each source's tab is called: its source ("Deezer Radio"), Several Sources when more than one is
        ticked, or AI Playlist; with its kind where the stack mixes kinds ("ListenBrainz · Track Matching"),
        and a number on a name that comes again.
        """
        display = dict(SIMILAR_SOURCE_NAMES)
        mixed = len({c["kind"] for c in cfgs}) > 1
        out, seen = [], {}
        for c in cfgs:
            if c["kind"] == "vibe":
                name = t("AI Playlist")
            else:
                key = SOURCE_KEY[c["kind"]]
                raw = c["settings"][key] if key in c["settings"] else env.get(key) or ""
                codes = [x.strip().lower() for x in raw.split(",") if x.strip()]
                name = (display.get(codes[0], codes[0]) if len(codes) == 1 else t("Several Sources")) if codes else t("New Source")
                if mixed:
                    name = f"{name} \u00b7 {t(buttons.KIND_LABELS[c['kind']])}"
            seen[name] = seen.get(name, 0) + 1
            out.append(name if seen[name] == 1 else f"{name} {seen[name]}")
        return out

    def _retitle_sources(self):
        """A source's ticks changed: its tab follows."""
        pane = getattr(self, "_source_pane", None)
        button = buttons.get(self._button_id) if self._button_id else None
        if pane is None or button is None or not pane.winfo_exists():
            return
        for page, name in zip(pane.pages(), self._source_names(buttons.configs(button), dict(read_env()))):
            pane.rename(page, name)
        total = getattr(self, "_stack_total_label", None)
        if total is not None and total.winfo_exists():   # a source's number of tracks changed
            total.config(text=self._stack_total(button))

    def _config_add(self, button, kind):
        buttons.add_config(button["id"], kind)
        self._buttons = buttons.buttons_only()
        self._button_fill_page()
        self._buttons_changed()

    def _button_rename_inline(self, button):
        """A new playlist's page opens with the Name box ready to type in (2 Nov 2026: the name is a box now)."""
        box = getattr(self, "_name_box", None)
        if box is not None and box.winfo_exists():
            box.focus_set()
            box.selection_range(0, "end")
        return

    def _button_rename_inline_old(self, button):
        title = self._button_title
        if not title.winfo_exists():
            return
        parent = title.master
        var = tk.StringVar(value=button["name"])
        entry = tk.Entry(parent, textvariable=var, font=("Segoe UI", 12, "bold"), width=max(12, len(button["name"]) + 2))
        title.pack_forget()
        entry.pack(side="left", before=parent.winfo_children()[1])
        entry.focus_set()
        entry.selection_range(0, "end")

        def finish(save):
            if not entry.winfo_exists():
                return
            name = var.get().strip()
            entry.destroy()
            first = next((w for w in parent.winfo_children() if w is not title and w.winfo_manager()), None)
            if first is not None:   # back in front of "click to rename" (before= needs a packed sibling)
                title.pack(side="left", before=first)
            else:
                title.pack(side="left")
            if save and name and name != button["name"]:
                buttons.rename(button["id"], name)
                button["name"] = name
                title.config(text=name)
                self._buttons = buttons.buttons_only()
                self._fill_button_list()
                self._buttons_changed()
        entry.bind("<Return>", lambda e: finish(True))
        entry.bind("<FocusOut>", lambda e: finish(True))
        entry.bind("<Escape>", lambda e: finish(False))

    def _more_options(self, parent):
        """
        More Options (Ben, 1 Dec 2026: "an advance options for everything else in a nice tidy group"): one fold for
        the housekeeping, closed until its bar is clicked and as it was left while Settings stays open. Returns
        the frame its sections go in.
        """
        edge = PALETTE["section_edge"]
        outer = tk.Frame(parent, bd=0, highlightthickness=1, highlightbackground=edge, highlightcolor=edge)
        outer.grid(row=parent.grid_size()[1], column=0, sticky="ew", pady=(0, 14))
        head_bg = PALETTE.get("head_bg") or outer.cget("bg")
        fg = PALETTE.get("head_fg") or PALETTE["section_fg"]
        head = tk.Frame(outer, bg=head_bg, cursor="hand2")
        head.pack(fill="x")
        arrow = tk.Label(head, text="\u25b8", font=("Segoe UI", 8), fg=fg, bg=head_bg, cursor="hand2")
        arrow.pack(side="left", padx=(8, 0), pady=4)
        title = tk.Label(head, text=t("More Options"), font=HEADING_FONT, fg=fg, bg=head_bg, cursor="hand2")
        title.pack(side="left", padx=(4, 0), pady=4)
        body = tk.Frame(outer, padx=10, pady=10)
        body.grid_columnconfigure(0, weight=1)

        def show(open_):
            self._more_open = bool(open_)
            arrow.config(text="\u25be" if open_ else "\u25b8")
            if open_:
                body.pack(fill="both", expand=True)
            else:
                body.pack_forget()
        for w in (head, arrow, title):
            w.bind("<Button-1>", lambda e: show(not self._more_open))
        show(getattr(self, "_more_open", False))
        self._more_show, self._more_body, self._more_head = show, body, title
        return body

    def _stack_total(self, button):
        """'60 tracks in all (30 + 20 + 10), shuffled together, and nothing plays twice.' for a stack; '' for one source."""
        cfgs = buttons.configs(button)
        if len(cfgs) < 2:
            return ""
        env, counts = dict(read_env()), []
        for c in cfgs:
            key, default = COUNT_KEYS[c["kind"]]
            try:
                counts.append(int(c["settings"].get(key) or env.get(key) or default))
            except ValueError:
                counts.append(int(default))
        return t("{total} tracks in all ({parts}), shuffled together, and nothing plays twice.",
                 total=sum(counts), parts=" + ".join(str(n) for n in counts))

    def _filters_section(self, place, button):
        """
        A playlist's Filters section (Ben, 1 Dec 2026): the library filters' line (Use Main Filter), then a row for
        each filter that's on, then + Add Filter. The rows are made by whichever source's page owns each filter
        (_filter_row, as the page is built), so this leaves a host for them: self._filter_host.
        """
        box = section(place, t("Filters"), tour.note_for("Filters"))
        box.grid_columnconfigure(0, weight=1)
        main = tk.Frame(box)
        main.grid(row=0, column=0, sticky="w")
        self._button_filter_rows[0] = self._button_filter_row = main
        self._filter_lines(main, button, 0)
        rows = tk.Frame(box)
        rows.grid(row=1, column=0, sticky="ew")
        rows.grid_columnconfigure(0, weight=1)
        foot = tk.Frame(box)
        foot.grid(row=2, column=0, sticky="w", pady=(10, 0))
        add = ttk.Button(foot, text=t("+ Add Filter"), command=self._filter_add_open)
        add.pack(side="left")
        Tooltip(add, t("What trims or shapes the playlist, for all its sources. A filter that's on is a row here; "
                       "Remove at its right switches it off."))
        self._filter_host = {"frame": rows, "rows": {}, "ui": {}, "add": add, "list": None, "button": button}

    def _filter_row(self, code):
        """
        A filter's row in the playlist's Filters section: its name, then its controls, then Remove at the right.
        Returns the frame its controls are built in (marked with the filter's code). Shown while the filter's on.
        """
        host = self._filter_host
        outer = tk.Frame(host["frame"])
        outer.grid(row=FILTER_ORDER.index(code), column=0, sticky="ew", pady=(8, 0))
        outer.grid_columnconfigure(4, weight=1)
        name = tk.Label(outer, text=t(FILTER_NAMES[code]), font=LABEL_FONT, anchor="nw",
                        fg=PALETTE["ai_purple"] if code == "moderator" else PALETTE["text"])
        name.grid(row=0, column=0, sticky="nw", padx=(0, 14), pady=(2, 0))
        body = tk.Frame(outer)
        body.grid(row=0, column=1, sticky="w")
        # Remove straight after the filter's own controls (Ben, 2 Dec 2026: at the far right it could be missed)
        remove = tk.Label(outer, text=t("Remove"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2")
        remove.grid(row=0, column=2, sticky="nw", padx=(14, 0), pady=(3, 0))
        note = tk.Label(outer, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        note.grid(row=1, column=1, columnspan=3, sticky="w", pady=(2, 0))   # its own line: a stack's names run long
        remove.bind("<Button-1>", lambda e, c=code: self._filter_remove(c))
        body.filter_code = code
        about = {"consensus": "Consensus", "moderator": "Moderator", "deep": "Deep Cuts"}.get(code)
        if about:   # the note its section's title carried (the other rows carry theirs on their own controls)
            help_mark(outer, tour.note_for(about), on=name)
        host["rows"][code] = {"outer": outer, "name": name, "note": note, "remove": remove, "body": body}
        return body

    def _filter_register(self, code, is_on, turn):
        """A filter's row is built: how to tell whether it's on, and how to switch it (turn(True) with its default)."""
        self._filter_host["ui"][code] = (is_on, turn)

    def _filter_on(self, code):
        ui = (self._filter_host or {}).get("ui", {}).get(code)
        return bool(ui and ui[0]())

    def _filter_skips(self, code):
        """The tabs' names of the sources a filter isn't applied to: another kind, or a source it has nothing to work on."""
        button = buttons.get(self._button_id) if self._button_id else None
        cfgs = buttons.configs(button) if button else []
        env = dict(read_env())
        names, out = self._source_names(cfgs, env), []
        for cfg, name in zip(cfgs, names):
            kind = cfg["kind"]
            has = FILTER_SWITCH[code].format(G=kind.upper()) in buttons.KIND_KEYS[kind]
            key = SOURCE_KEY.get(kind)
            codes = [x.strip().lower() for x in (cfg["settings"].get(key) or env.get(key) or "").split(",") if x.strip()] if key else []
            if not has or (len(codes) == 1 and codes[0] in FILTER_NOT_FOR.get(code, ())):
                out.append(name)
        return out, len(cfgs)

    def _filters_show(self):
        """Each filter's row shows while it's on, with the sources it isn't applied to said beside it."""
        host = self._filter_host
        if not host:
            return
        for code, row in host["rows"].items():
            skips, total = self._filter_skips(code)
            if self._filter_on(code) and not (total and len(skips) >= total):
                row["outer"].grid()
            else:   # off, or no source here can use it (Adaptive Selections on Deezer Radio alone): not there at all,
                row["outer"].grid_remove()   # its setting kept for a source that can (Ben, 2 Dec 2026)
            if code in FILTER_ALWAYS_ELSEWHERE:
                skips = []   # the other sources already do it: nothing to say
            row["note"].config(text=t("Not applied to {names}", names=engine.and_list(skips)) if skips else "")
            row["note"].grid() if skips else row["note"].grid_remove()   # a line of its own only when it says something

    def _filter_items(self):
        """+ Add Filter's list: the filters not on. One no source of the playlist has anything for is grey, saying so."""
        host, items = self._filter_host, []
        for code in FILTER_ORDER:
            if self._filter_on(code):
                continue
            skips, total = self._filter_skips(code)
            if code not in host["ui"] or len(skips) >= total:
                continue   # not offered at all where no source can use it (Ben, 2 Dec 2026: Variety, then the rest)
            if code == "hits" and self._hits_missing():
                items.append((code, t(FILTER_NAMES[code]), t(tabs.HITS_NEEDS), "off"))
            else:
                items.append((code, t(FILTER_NAMES[code]), t(FILTER_LINES[code]), "ai" if code == "moderator" else ""))
        return items

    def _filter_add_open(self):
        host = self._filter_host
        if not host:
            return
        if host["list"] is not None and host["list"].open:
            host["list"].close()
            return
        items = self._filter_items() or [("", t("Every filter is already on this page."), "", "off")]
        host["list"] = tabs.ChoiceList(host["add"], items, self._filter_add)

    def _filter_add(self, code):
        """+ Add Filter picked one: it's switched on with its usual setting, and its row shows."""
        host = self._filter_host
        if host and code in host["ui"] and not self._filter_on(code):
            host["ui"][code][1](True)
            self._filters_show()

    def _filter_remove(self, code):
        """Remove on a filter's row: it's switched off for the playlist, and the row goes."""
        host = self._filter_host
        if host and code in host["ui"]:
            host["ui"][code][1](False)
            self._filters_show()

    def _config_filters(self, body, button, n):
        """
        Filters at the end of a config's box (Ben, 20 Nov 2026): Use Main Filter, Yes or No. Yes, the default, and
        the config builds under the Main Filter, which the grey text names. No, and a second line shows a tick per
        filter, its own: they start as the Main Filter's, and from then the Main Filter doesn't apply to it at all.
        Simple shows it as Advanced does (it kept Filters folded away before).
        """
        box = section(body, t("Filters"), tour.note_for("Filters"))
        holder = tk.Frame(box)
        holder.grid(row=0, column=0, sticky="w")
        self._button_filter_rows[n] = holder
        self._filter_lines(holder, button, n)
        if n == 0:
            self._button_filter_row = holder

    @staticmethod
    def _filter_config(button, n):
        """Config n of a playlist as far as filters go; Radio has the one list, shared by every Radio button."""
        cfgs = [{"filters": button.get("filters") or []}] if buttons.is_radio(button) else buttons.configs(button)
        return cfgs[n] if 0 <= n < len(cfgs) else None

    def _filter_lines(self, holder, button, n):
        for child in holder.winfo_children():
            child.destroy()
        self._button_filter_vars[n] = {}
        cfg = self._filter_config(button, n)
        if cfg is None:
            return
        uses, items = buttons.uses_main(cfg), filters.load()

        def named(f):
            return filters.tick_name(f) + ("" if f.get("on") else "   " + t("(off)"))
        line = tk.Frame(holder)
        line.pack(anchor="w")
        label = tk.Label(line, text=t("Use Global Filters"), font=LABEL_FONT)   # renamed from Main Filter (Ben, 2 Dec 2026)
        label.pack(side="left", padx=(0, 10))
        help_mark(line, t("Yes: this playlist builds under the Global Filters, the filters with In Global Filters "
                          "ticked under Settings > Global Filters, so one change there reaches every playlist. No: it "
                          "has filters of its own, ticked on the line below, and the Global Filters don't apply to it."),
                  on=label)
        var = tk.StringVar(value=t("Yes") if uses else t("No"))
        choice = TCombobox(line, textvariable=var, values=[t("Yes"), t("No")], state="readonly", width=5)
        choice.pack(side="left")
        choice.bind("<<ComboboxSelected>>", lambda e, n=n: self._use_main_changed(n, var.get() == t("Yes")))
        holder.use_main, holder.choice = var, choice   # held while the line shows; the tests pick it
        if uses:   # the line alone: no list of what's in them beside it (Ben, 2 Dec 2026)
            return
        ticks = tk.Frame(holder)
        ticks.pack(anchor="w", pady=(8, 0))
        if not items:
            tk.Label(ticks, text=t("No filters yet."), fg=PALETTE["help_fg"]).pack(side="left", padx=(0, 10))
        for f in items:
            ticked = tk.BooleanVar(value=f["id"] in cfg["filters"])
            self._button_filter_vars[n][f["id"]] = ticked
            ttk.Checkbutton(ticks, text=named(f), variable=ticked,
                            command=lambda n=n: self._config_filters_changed(n)).pack(side="left", padx=(0, 12))
        tk.Button(ticks, text=t("Edit Filters..."), command=self._open_filters).pack(side="left")

    def _use_main_changed(self, n, yes):
        if self._button_id:
            buttons.set_use_main(self._button_id, yes, n)
            self._one_list_of_filters()
            self._button_filters_refresh()
            self._buttons_changed()

    def _one_list_of_filters(self):
        """A playlist's library filters are one list for all its sources (1 Dec 2026): the first's goes to the rest."""
        b = buttons.get(self._button_id)
        if b is not None and not buttons.is_radio(b) and b.get("configs"):
            buttons.set_stack_filters(b["id"], b.get("filters") or [])

    def _button_filters_refresh(self):
        """A change of Use Main Filter, or of the filters themselves: every config's lines on the open page follow."""
        button = buttons.get(self._button_id) if self._button_id else None
        if button is None:
            return
        for n, holder in list(getattr(self, "_button_filter_rows", {}).items()):
            if holder.winfo_exists():
                self._filter_lines(holder, button, n)

    def _config_filters_changed(self, n):
        if self._button_id:
            buttons.set_filters(self._button_id, [fid for fid, var in self._button_filter_vars[n].items() if var.get()], n)
            self._one_list_of_filters()
            self._buttons_changed()

    def _save_button_page(self, p):
        """A button's page saves into the button; the standard button of its kind also writes .env."""
        if p.loading or self._loading or p.button is None:
            return
        self._refresh_key_marks()
        self._sync_moderator_box(p)
        values = p.values()
        index = getattr(p, "config_index", 0)
        kind = getattr(p, "config_kind", None) or p.button["kind"]
        sources_key = {"artists": "SIMILAR_SOURCES", "tracks": "SIMILAR_TRACK_SOURCES",
                       "top": "TOP_TRACK_SOURCES"}.get(kind)
        if sources_key in values and not values[sources_key]:
            return   # every source unticked: mid-change, keep the last good set
        if kind == buttons.RADIO:   # Radio: its own settings, Artist Matching's keys (6 Nov 2026)
            if not values.get("SIMILAR_SOURCES", "x"):
                return
            settings = dict(p.button.get("settings") or {})
            settings.update({k: v for k, v in values.items() if k in buttons.RADIO_KEYS})
            buttons.set_settings(p.button["id"], settings)
            p.button["settings"] = settings
            self._buttons_changed()
            return
        # laid over what the config has: a setting with no control on the page stays as it was
        cfg = buttons.configs(p.button)[index]
        settings = dict(cfg.get("settings") or {})
        # the playlist's one set of filters (1 Dec 2026): a family is drawn once, by the first source that has it.
        # This page built the others' out of sight, so it leaves those alone, then the owners' are spread to all.
        theirs = buttons.not_owned(p.button, index)
        settings.update({k: v for k, v in values.items() if k in buttons.KIND_KEYS[kind] and k not in theirs})
        buttons.set_config_settings(p.button["id"], index, settings)
        saved = buttons.spread(p.button["id"]) if len(buttons.configs(p.button)) > 1 else buttons.get(p.button["id"])
        p.button["settings"] = saved["settings"]
        p.button["configs"] = saved["configs"]
        settings = buttons.configs(saved)[index]["settings"]
        env = {k: v for k, v in values.items() if k in buttons.GLOBAL_KEYS}   # Say why in the room: one for all
        if p.button.get("standard") and index == 0:
            env.update(settings)
        if env:
            try:
                write_env(env)
            except Exception as e:
                messagebox.showerror(t("Save failed"), str(e), parent=self)
        self._retitle_sources()
        self._buttons_changed()

    # --- the Devices page --------------------------------------------------------------------


    # --- the Devices box ----------------------------------------------------------------------------

    def _build_device_box(self, left):
        """
        Under the buttons: a tab per Alexa device, the zone it plays to, Enable Switch To, and what each of its
        phrases uses (Ben, 2 Dec 2026): its Own Settings, one of your playlists, or another device's settings.
        A row opens the device's page for that phrase.
        """
        box = section(left, t("Devices"),
                      t("Each Alexa device that has spoken to 24bit7 and what each of its phrases uses: its Own "
                        "Settings, one of your playlists, or another device's settings. Click a row to change it, "
                        "and click the device's name to rename it. A new device appears here the first time it speaks."))
        self._device_id = None
        self._device_tabs = tk.Frame(box)
        self._device_tabs.grid(row=0, column=0, sticky="w")
        self._device_head = tk.Frame(box)
        self._device_head.grid(row=1, column=0, sticky="we", pady=(6, 4))
        self._device_rows_box = tk.Frame(box, bd=1, relief="solid", bg=PALETTE.get("field_bg") or box.cget("bg"))
        self._device_rows_box.grid(row=2, column=0, sticky="we")
        self._device_rows = []

    def _devices_refresh(self):
        """The device tabs, the chosen device's header and its four phrase rows, as things stand."""
        if not hasattr(self, "_device_tabs") or not self._device_tabs.winfo_exists():
            return
        rows = voice.devices()
        ids = [r[0] for r in rows]
        if self._device_id not in ids:
            self._device_id = ids[0] if ids else None
        for frame in (self._device_tabs, self._device_head, self._device_rows_box):
            for child in frame.winfo_children():
                child.destroy()
        self._device_rows = []
        bg = self._device_rows_box.cget("bg")
        if not rows:
            tk.Label(self._device_head, text=t("Say a command on an Alexa device and it appears here."),
                     fg=PALETTE["help_fg"], font=HELP_FONT).pack(anchor="w")
            self._device_rows_box.grid_remove()
            return
        self._device_rows_box.grid()
        for device_id, name, zone, heard in rows:
            on = device_id == self._device_id
            cell = tk.Frame(self._device_tabs)
            cell.pack(side="left", padx=(0, 14))
            tab = tk.Label(cell, text=name or t("Unnamed device"), font=HEADING_FONT, cursor="hand2",
                           fg=PALETTE["button_fg"] if on else PALETTE["help_fg"])
            tab.pack()
            bar = tk.Frame(cell, height=2, bg=PALETTE["button_fg"] if on else cell.cget("bg"))
            bar.pack(fill="x")
            tab.bind("<Button-1>", lambda e, d=device_id: self._device_pick(d))
            tab.bind("<Double-Button-1>", lambda e, d=device_id, n=name: self._device_rename(d, n))
            tab.bind("<Button-3>", lambda e, d=device_id, n=name: self._device_rename(d, n))
            Tooltip(tab, t("Click to see this device's phrases; double-click to rename it."))
        device_id, name, zone, heard = next(r for r in rows if r[0] == self._device_id)
        head = self._device_head
        line = tk.Frame(head)
        line.pack(fill="x")
        tk.Label(line, text=t("Plays to"), font=LABEL_FONT).pack(side="left")
        zones = engine.zone_names()
        zone_var = tk.StringVar(value=zone or "Not set")
        zone_cb = TCombobox(line, textvariable=zone_var, state="readonly", width=16,
                            values=[N_("Not set")] + zones + ([zone] if zone and zone not in zones else []))
        zone_cb.pack(side="left", padx=(8, 0))
        Tooltip(zone_cb, t("The JRiver zone this device's commands play in."))

        def zone_changed(_e=None):
            zone_cb.selection_clear()
            picked = "" if zone_var.get() == t("Not set") else zone_var.get()
            voice.update_device(device_id, zone=picked)
            self._devices_refresh()   # the Switch tick depends on the zone
        zone_cb.bind("<<ComboboxSelected>>", zone_changed)
        self._device_zone_cb = zone_cb
        remove = tk.Label(line, text=t("Remove"), fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2")
        remove.pack(side="right")
        remove.bind("<Button-1>", lambda e: self._device_remove())
        Tooltip(remove, t("Forgets this device and its own settings. It comes back the next time it speaks to 24bit7."))
        switch_var = tk.BooleanVar(value=bool(zone) and zone not in voice.switch_unticked())
        switch = ttk.Checkbutton(head, text=t("Enable Switch To"), variable=switch_var,
                                 command=lambda: voice.set_switch_enabled(zone, switch_var.get()))
        switch.pack(anchor="w", pady=(4, 0))
        Tooltip(switch, t("Ticked, this device's zone is one you can switch the music to, with \"Alexa, ask needle drop "
                          "to switch\" or the Switch Zones keyboard shortcut. With two zones ticked, switching moves the "
                          "music straight to the other one. With three or more, Alexa asks which zone, or you can say "
                          "\"switch to\" and the zone name; the shortcut steps through them in turn. The music carries "
                          "on from the same track, and the zone it left stops. Two devices on the same zone share one tick."))
        if not zone:
            switch.state(["disabled"])
        self._device_switch = switch
        for phrase, label, use, shown in devices.rows(device_id):
            own = use == devices.OWN
            text = t("{phrase}: {name}", phrase=t(label), name=shown)
            row = PickRow(self._device_rows_box, text, fg=PALETTE["text"] if own else PALETTE["help_fg"], bg=bg, fit=True,
                          font=HELP_FONT, tag_font="S24.small",
                          chosen=getattr(self, "_from_device", None) == (device_id, phrase))   # the row whose page is open
            row.configure(cursor="hand2")
            row.pack(fill="x", padx=3, pady=1)
            row.bind("<Button-1>", lambda e, ph=phrase: self._device_slot_page(self._device_id, ph))
            if own:
                Tooltip(row, t("{device}'s Own Settings for \"{phrase}\". Click to set them up.",
                               device=name or t("Device"), phrase=t(label)))
            else:
                Tooltip(row, t("\"{phrase}\" on {device} runs {name}. Click to change what it uses.",
                               name=shown, device=name or t("Device"), phrase=t(label)))
            self._device_rows.append((phrase, row, use, shown))
        if self._device_rows:
            width = max(scaled(self._device_rows_box, 220), max(r.winfo_reqwidth() for _p, r, _u, _s in self._device_rows))
            for _p, r, _u, _s in self._device_rows:
                r.configure(width=width)
        tabs.use_fonts(self._device_head)

    def _device_pick(self, device_id):
        if device_id != self._device_id:
            self._device_id = device_id
            self._devices_refresh()

    def _device_rename(self, device_id, name):
        new = tabs.ask_name(self, t("Rename Device"), t("A name for this device:"), initial=name or "")
        if new is None:
            return
        new = new.strip() or t("Device")
        voice.update_device(device_id, name=new)
        devices.rename_own(device_id)   # "Sonos: Music like" follows the device's name
        opened = getattr(self, "_from_device", None)
        if opened and opened[0] == device_id:
            self._device_slot_page(*opened)
            return
        self._devices_refresh()

    def _device_remove(self):
        if self._device_id is None:
            return
        name = devices.name_of(self._device_id)
        if not messagebox.askyesno(t("Remove Device"), t("Remove {name}? Its own settings go with it. It comes back the "
                                                          "next time it speaks to 24bit7.", name=name), parent=self):
            return
        gone = {b["id"] for b in buttons.of_device(self._device_id)}
        if (getattr(self, "_from_device", None) or (None,))[0] == self._device_id:
            self._from_device = None   # its page goes with it
        voice.remove_device(self._device_id)
        devices.forget(self._device_id)
        if self._button_id in gone:
            self._button_id = None
        if self._button_right is self._device_right:
            self._device_id = None
            self._device_open_first()
            return
        self._buttons_refresh()
        self._button_fill_page()

    def _device_slot_page(self, device_id, phrase):
        """
        A Devices row clicked: the page on the right is the device's for that phrase, Use on its first row
        (2 Dec 2026). Its Own Settings are made the first time they're needed, so they're there to switch back to.
        """
        if device_id is None:
            return
        self._use_side("devices")
        self._from_device = (device_id, phrase)
        self._button_id = devices.own_for(device_id, phrase)["id"]
        self._fill_button_list()
        self._devices_refresh()
        self._button_fill_page()

    def _device_use_items(self, device_id, phrase):
        """The Use list (Ben, 2 Dec 2026): Own Settings, your playlists, then the other devices, greyed where it'd chain."""
        name = devices.name_of(device_id)
        label = t(dict(devices.PHRASES).get(phrase, phrase))
        items = [(devices.OWN, t("Own Settings"), t("{device}'s own, set up on this page.", device=name), "")]
        mine = [b for b in buttons.for_voice() if b.get("kind")]   # a blank slate has nothing to build
        for i, b in enumerate(mine):
            line = t(buttons.label_of(b["kind"]))
            items.append((b["id"], b["name"], line, "rule" if i == 0 else "ai" if b["kind"] == "vibe" else ""))
        followed = devices.followers(device_id, phrase)
        first = True
        for other, other_name, _zone, _heard in voice.devices():
            if other == str(device_id):
                continue
            shown = t("{device} settings", device=other_name or t("Device"))
            if devices.can_follow(device_id, phrase, other):
                items.append(("@" + other, shown, t("{device}'s own settings for \"{phrase}\".", device=other_name,
                                                    phrase=label), "rule" if first else ""))
                first = False
            elif followed:
                items.append(("@" + other, shown, t("Not offered: another device uses {device}'s settings.", device=name),
                              "off"))
            else:
                what = next((s for ph, _l, _u, s in devices.rows(other) if ph == phrase), "")
                items.append(("@" + other, shown, t("Not offered: {device} uses {what}.", device=other_name, what=what),
                              "off"))
        return items

    def _build_device_strip(self, head, button):
        """
        The top of a device's page (Ben, 2 Dec 2026): "Sonos: Music like", then Use: its Own Settings, one of
        your playlists, or another device's settings, from a list with a line under each. On Own Settings the
        page below is the device's own, with Reset to Default beside Use; on anything else a line says what runs
        and the page stops there, the device's own kept for switching back. No Name or Title in Menu.
        """
        device_id, phrase = self._from_device
        label = t(dict(devices.PHRASES).get(phrase, phrase))
        name = devices.name_of(device_id)
        use = devices.use_of(device_id, phrase)
        strip = tk.Frame(head)
        strip.grid(row=0, column=0, sticky="nw")
        self._device_strip, self._device_linked = strip, use != devices.OWN
        tk.Label(strip, text=t("{device}: {phrase}", device=name, phrase=label), font=HEADING_FONT,
                 fg=PALETTE["button_fg"]).pack(anchor="w")
        row = tk.Frame(strip)
        row.pack(anchor="w", pady=(8, 0))
        tk.Label(row, text=t("Use"), font=LABEL_FONT).pack(side="left")
        shown = next((s for ph, _l, _u, s in devices.rows(device_id) if ph == phrase), t("Own Settings"))
        pick_button = tk.Label(row, text=shown + "   ▾", cursor="hand2", padx=10, pady=2, anchor="w",
                               bg=PALETTE["field_bg"], fg=PALETTE["text"], highlightthickness=1,
                               highlightbackground=PALETTE["button_fg"], highlightcolor=PALETTE["button_fg"])
        pick_button.pack(side="left", padx=(10, 0))
        Tooltip(pick_button, t("What \"{phrase}\" runs on {device}: its Own Settings, set up below, one of your "
                               "playlists as it is, or another device's own settings.", phrase=label, device=name))
        state = {"list": None}

        def picked(code):
            if code != use and devices.set_use(device_id, phrase, code):
                self._device_slot_page(device_id, phrase)

        def open_list(_e=None):
            if state["list"] is not None and state["list"].open:
                state["list"].close()
                return
            state["list"] = tabs.ChoiceList(pick_button, self._device_use_items(device_id, phrase), picked, chosen=use)
            self._device_use_list = state["list"]
        pick_button.bind("<Button-1>", open_list)
        self._device_use_button, self._device_use_open, self._device_use_pick = pick_button, open_list, picked
        self._device_reset_link = None
        if use == devices.OWN:
            reset = tk.Label(row, text=t("Reset to Default"), fg=PALETTE["button_fg"], font=HELP_FONT, cursor="hand2")
            reset.pack(side="left", padx=(28, 0))
            reset.bind("<Button-1>", lambda e: self._device_reset(device_id, phrase))
            Tooltip(reset, t("Puts these settings back to how 24bit7 ships them, after asking."))
            self._device_reset_link = reset
            return
        if use.startswith("@"):
            what = t("{device}'s own settings for \"{phrase}\"", device=devices.name_of(use[1:]), phrase=label)
        else:
            what = shown
        tk.Label(strip, text=t("Runs {what} as it is. Its settings are on its own page; {device}'s own are kept for "
                               "when you switch back.", what=what, device=name),
                 fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w", justify="left",
                 wraplength=scaled(strip, 640)).pack(anchor="w", pady=(10, 0))

    def _device_reset(self, device_id, phrase):
        """Reset to Default on a device's page: its Own Settings for the phrase as 24bit7 ships them, after asking."""
        label = t(dict(devices.PHRASES).get(phrase, phrase))
        if not messagebox.askyesno(t("Reset to Default"), t(
                "Put {device}'s settings for \"{phrase}\" back to how 24bit7 ships them? This can't be undone.",
                device=devices.name_of(device_id), phrase=label), parent=self):
            return
        devices.reset_own(device_id, phrase)
        self._device_slot_page(device_id, phrase)

    def _draw_preview(self):
        """
        The Preview beside Name and Title in Menu (not on a device's page): "Preview:" then the button
        with its menu open and this playlist's row outlined, at half its first size, in text two points under
        the page's so it follows A- and A+ (Ben, 3 Nov 2026). A parent shows its own button; a child its
        parent's; a plain button shows the button alone over two greyed placeholder rows, so the menu's
        place is clear (Ben, 2 Nov 2026).
        """
        frame = getattr(self, "_preview_frame", None)
        if frame is None or not frame.winfo_exists():
            return
        for child in frame.winfo_children():
            child.destroy()
        button = buttons.get(self._preview_button["id"]) if self._preview_button else None
        if button is None:
            return
        parent = buttons.get(button["parent"]) if button.get("parent") else None
        face = parent or button
        if buttons.is_parent(face):
            rows = [(pl, text, is_default, pl["id"] == button["id"]) for pl, text, is_default in buttons.menu_rows(face)]
        else:
            rows = [(button, button.get("subtitle") or button["name"], True, True),
                    (None, t("playlist button abc"), False, False), (None, t("playlist button xyz"), False, False)]
        tk.Label(frame, text=t("Preview:"), fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left", anchor="n")
        px = lambda n: scaled(frame, n * 0.5)
        small, bold = tkfont.nametofont("S24.tiny", root=frame), tkfont.nametofont("S24.tinybold", root=frame)
        line = small.metrics("linespace")
        row_h, face_h = line + px(6), line + px(12)
        tag = t("default") if buttons.is_parent(face) else ""
        need = max([small.measure(text + "   " + tag) for _pl, text, _d, _m in rows] + [bold.measure(face["name"]) + px(40)])
        w = max(px(190), need + px(24))
        h = face_h + px(4) + len(rows) * row_h + px(4)
        canvas = tk.Canvas(frame, width=w + px(4), height=h + px(4), highlightthickness=0, bd=0, bg=frame.cget("bg"))
        canvas.pack(side="left", padx=(6, 0))
        x0, y0 = px(2), px(2)
        accent = PALETTE["ai_purple"] if face.get("kind") == "vibe" else PALETTE["button_accent"]
        canvas.create_rectangle(x0, y0, x0 + w, y0 + face_h, fill=PALETTE.get("button_bg") or PALETTE.get("field_bg") or "#ffffff",
                                outline=PALETTE["section_edge"])
        canvas.create_rectangle(x0, y0 + face_h - px(3), x0 + w, y0 + face_h, fill=accent, outline=accent)
        canvas.create_line(x0 + w - px(22), y0, x0 + w - px(22), y0 + face_h - px(3), fill=PALETTE["section_edge"])
        canvas.create_text(x0 + (w - px(22)) // 2, y0 + face_h // 2 - px(1), text=face["name"], font="S24.tinybold",
                           fill=PALETTE["ai_purple"] if face.get("kind") == "vibe" else PALETTE["button_fg"])
        canvas.create_text(x0 + w - px(11), y0 + face_h // 2 - px(1), text="\u25be", font="S24.tiny", fill=PALETTE["button_fg"])
        y = y0 + face_h + px(2)
        canvas.create_rectangle(x0, y, x0 + w, y + len(rows) * row_h + px(4), fill=PALETTE.get("field_bg") or "#ffffff",
                                outline=PALETTE["section_edge"])
        self._preview_rows = []
        for pl, text, is_default, mine in rows:
            ry = y + px(2) + len(self._preview_rows) * row_h
            if mine:
                canvas.create_rectangle(x0 + px(3), ry + px(1), x0 + w - px(3), ry + row_h - px(1), outline=PALETTE["button_fg"], width=2)
            fill = PALETTE["text"] if pl is not None else PALETTE["help_fg"]
            canvas.create_text(x0 + px(10), ry + row_h // 2, text=text, anchor="w", font="S24.tiny", fill=fill)
            if is_default and pl is not None and tag:
                canvas.create_text(x0 + w - px(8), ry + row_h // 2, text=tag, anchor="e", font="S24.tiny",
                                   fill=PALETTE["button_fg"])
            self._preview_rows.append(text)
        self._preview = canvas

    def _size_buttons(self, parent):
        """A- and A+ before the pill: the text size of every Settings screen, one setting for the listener (3 Nov 2026)."""
        frame = tk.Frame(parent)
        frame.pack(side="left", padx=(0, 12))
        self._size_labels = {}
        for key, text, note, step in (("smaller", "A-", N_("Smaller text on every Settings screen."), -1),
                                      ("larger", "A+", N_("Larger text on every Settings screen."), 1)):
            lab = tk.Label(frame, text=text, font=("Segoe UI", 9, "bold"), fg=PALETTE["button_fg"], cursor="hand2",
                           padx=6, pady=3)
            lab.pack(side="left")
            lab.bind("<Button-1>", lambda e, st=step: self._text_size_step(st))
            Tooltip(lab, t(note))
            self._size_labels[key] = lab

    def _text_size_step(self, step):
        """One point up or down, kept in .env; the named fonts follow at once and the drawn rows are rebuilt."""
        size = max(tabs.SETTINGS_FONT_MIN, min(tabs.SETTINGS_FONT_MAX, self._text_size + step))
        if size == self._text_size:
            return
        self._text_size = size
        write_env({"SETTINGS_FONT_SIZE": str(size)})
        tabs.settings_fonts(self, size)
        self._fill_button_list()   # the list and device rows draw their text at creation
        self._devices_refresh()
        self._button_fill_page()
        tabs.use_fonts(self)

    def _shortcut_section(self, place, button):
        """Shortcut, a plain row (2 Dec 2026: More Options has nothing folding inside it; a folding section before)."""
        row = tk.Frame(place)
        row.grid(row=place.grid_size()[1], column=0, sticky="ew", pady=(0, 6))
        row.section_title = "Shortcut"
        self._shortcut_row(row, 0, hotkeys.button_code(button["id"]), N_("Shortcut"), button.get("shortcut") or "")
        self.refresh_hotkey_notes()

    def _build_filters(self, nb):
        """
        Settings > Filters, a tab again (Ben, 20 Nov 2026; a window opened from a playlist's page since 2 Nov): the
        named filters on the left and the chosen one's rules on the right. Built the first time it's shown, since
        a filter's Only pick from may read JRiver's playlists.
        """
        outer = tk.Frame(nb)
        nb.add(outer, text=t("Global Filters"))   # Filters until 2 Dec 2026 (Ben: "to make it clearer")
        # Two tabs of its own (Ben, 3 Dec 2026): Filters, and Genre Families for the Same Genre filter
        inner = TabbedPane(outer, font=("Segoe UI", 10, "bold"), pad=(14, 5))
        inner.pack(fill="both", expand=True, pady=(6, 0))
        page, fams = tk.Frame(inner), tk.Frame(inner)
        inner.add(page, text=t("Filters"))
        inner.add(fams, text=t("Genre Families"))
        self._filters_outer, self._filters_page, self._families_page = outer, page, fams
        self._filters_inner, self._filter_win, self._families_win = inner, None, None
        page.bind("<Map>", lambda e: self._filters_shown() if e.widget is page else None)
        fams.bind("<Map>", lambda e: self._families_shown() if e.widget is fams else None)

    def _filters_shown(self):
        """The tab came into view: built the first time; after that, the list as it's kept now."""
        tab = self._filter_win
        if tab is not None and tab.winfo_exists():
            self._filters = filters.load()
            if self._filter_i is not None and self._filter_i >= len(self._filters):
                self._filter_i = 0 if self._filters else None
            self._filter_refresh()
            return tab
        tab = self._filter_win = self._scroll_page(self._filters_page, fill_outer=False)   # dialogs and timers hang off it
        self._filters = filters.load()
        self._filter_i = 0 if self._filters else None
        left = tk.Frame(tab)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 14))
        self._filter_right = tk.Frame(tab)
        self._filter_right.grid(row=0, column=1, sticky="nwe")
        tab.grid_columnconfigure(1, weight=1)

        box = section(left, t("Your Filters"),
                      t("Filters narrow the playlists 24bit7 builds, Drift and what Non-stop adds included. A filter "
                        "with In Global Filters ticked is one of the Global Filters, which every playlist uses until "
                        "it's given filters of its own on its page (Use Global Filters: No). Where several apply, a track "
                        "must pass them all. Albums, songs, shuffles and JRiver playlists asked for by voice play "
                        "as asked."))
        self._filter_list = tk.Listbox(box, height=8, width=30, activestyle="none", exportselection=False,
                                       font=("Segoe UI", 10))
        self._filter_list.grid(row=0, column=0, sticky="w")
        self._filter_list.bind("<<ListboxSelect>>", self._filter_picked)
        row = tk.Frame(box)
        row.grid(row=1, column=0, sticky="w", pady=(8, 0))
        for text, command in ((t("New"), self._filter_new), (t("Rename"), self._filter_rename),
                              (t("Duplicate"), self._filter_duplicate), (t("Delete"), self._filter_delete)):
            # as wide as its word needs: nine clipped the German Umbenennen (seen in the shot, 22 Nov 2026)
            tk.Button(row, text=text, width=max(9, len(text) + 1), command=command).pack(side="left", padx=(0, 3))
        tabs.use_fonts(tab)
        self._filter_refresh()
        return tab

    def _open_filters(self):
        """Edit Filters... on a playlist's page: Settings > Filters comes to the front. Returns the tab's page."""
        self._pane.select(self._filters_outer)
        self._filters_inner.select(self._filters_page)
        return self._filters_shown()

    # --- Genre Families (Ben, 3 Dec 2026) ----------------------------------------------------------------------

    def _open_families(self):
        """Genre Families on a Same Genre row: Settings > Global Filters > Genre Families comes to the front."""
        self._pane.select(self._filters_outer)
        self._filters_inner.select(self._families_page)
        return self._families_shown()

    def _families_shown(self):
        """The tab came into view: built the first time, then drawn as the families and the library are now."""
        if self._families_win is None or not self._families_win.winfo_exists():
            self._families_win = self._scroll_page(self._families_page, fill_outer=False)
            self._families_win.grid_columnconfigure(0, weight=1)
            self._genre_ticks = {}
        self._families_draw()
        return self._families_win

    def _families_draw(self):
        win = self._families_win
        for child in win.winfo_children():
            child.destroy()
        items = genres.load()
        box = section(win, t("Genre Families"),
                      t("A family is genres that play nicely together, such as Trip-Hop, Downtempo and Lounge. A "
                        "playlist with the Same Genre filter set to The Seed's Genre or Family keeps to the seed's "
                        "genre and the genres in its families. A genre can be in several families; a family "
                        "doesn't bring in the families of the genres in it."), row=0)
        box.grid_columnconfigure(0, weight=1)
        if not items:
            tk.Label(box, text=t("No families yet. Make one, then add genres to it from Your Genres below."),
                     fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w").grid(row=0, column=0, sticky="w")
        for n, fam in enumerate(items):
            self._family_card(box, n, fam)
        new = ttk.Button(box, text=t("+ New Family..."), command=self._family_new)
        new.grid(row=len(items) + 1, column=0, sticky="w", pady=(10, 0))
        self._families_genres(win, items)

    def _family_card(self, box, n, fam):
        edge = PALETTE["section_edge"]
        card = tk.Frame(box, highlightthickness=1, highlightbackground=edge, highlightcolor=edge, padx=10, pady=6)
        card.grid(row=n, column=0, sticky="ew", pady=(0, 8))
        card.grid_columnconfigure(0, weight=1)
        head = tk.Frame(card)
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(head, text=fam["name"], font=LABEL_FONT).pack(side="left")
        for text, act in ((t("Delete"), self._family_delete), (t("Rename"), self._family_rename)):
            link = tk.Label(head, text=text, fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2")
            link.pack(side="right", padx=(10, 0))
            link.bind("<Button-1>", lambda e, a=act, i=fam["id"]: a(i))
        chips = tk.Frame(card)
        chips.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        if not fam["genres"]:
            tk.Label(chips, text=t("No genres yet: tick them under Your Genres and add them here."),
                     fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left")
            return
        for g in fam["genres"]:
            chip = tk.Frame(chips, highlightthickness=1, highlightbackground=edge, padx=6)
            chip.pack(side="left")   # flow lays out what's packed
            tk.Label(chip, text=g).pack(side="left")
            x = tk.Label(chip, text="\u2715", fg=PALETTE["help_fg"], font=HELP_FONT, cursor="hand2")
            x.pack(side="left", padx=(6, 0))
            x.bind("<Button-1>", lambda e, i=fam["id"], g=g: self._family_take(i, g))
            Tooltip(x, t("Take {genre} out of {family}", genre=g, family=fam["name"]))
        tabs.flow(chips, gap=6, within=card)

    def _families_genres(self, win, items):
        """Your Genres: every genre in the library with its count and its families, ticks, and Add Ticked To."""
        box = section(win, t("Your Genres"), t("Every genre in your library's Genre tags, with how many tracks "
                                               "have it. Tick some, choose a family and click Add."), row=1)
        box.grid_columnconfigure(3, weight=1)
        found = genres.library_genres()
        if not found:
            tk.Label(box, text=t("No Genre tags found yet. 24bit7 reads your library in the background; "
                                 "come back to this tab in a minute."),
                     fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, columnspan=4, sticky="w")
            return
        bar = tk.Frame(box)
        bar.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        tk.Label(bar, text=t("Add ticked to")).pack(side="left")
        names = [f["name"] for f in items]
        self._genre_target = tk.StringVar(value=names[0] if names else "")
        pick = TCombobox(bar, textvariable=self._genre_target, values=names, state="readonly" if names else "disabled",
                         width=max([12] + [len(x) for x in names]) + 1)
        pick.pack(side="left", padx=(8, 8))
        add = ttk.Button(bar, text=t("Add"), command=self._family_add_ticked, state="normal" if names else "disabled")
        add.pack(side="left")
        if not names:
            tk.Label(bar, text=t("Make a family first."), fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left",
                                                                                                    padx=(10, 0))
        ticks = self._genre_ticks
        for n, (g, count) in enumerate(found, start=1):
            var = ticks.setdefault(genres.fold(g), tk.BooleanVar(value=False))
            tick = ttk.Checkbutton(box, text=g, variable=var)
            tick.grid(row=n, column=0, sticky="w")
            tick.not_a_setting = True   # a pick for Add, gone when Settings closes (the reopening test passes it by)
            tk.Label(box, text=str(count), fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=n, column=1, sticky="e",
                                                                                    padx=(10, 14))
            fams = [f["name"] for f in genres.families_of(g, items)]
            tk.Label(box, text=", ".join(fams), fg=PALETTE["button_fg"], font=HELP_FONT, anchor="w").grid(
                row=n, column=2, columnspan=2, sticky="w")
        self._genre_found = found

    def _family_new(self):
        name = tabs.ask_name(self._families_win, t("New Family"), t("Name for the new family:"))
        if name and name.strip():
            items = genres.load()
            items.append(genres.new(name.strip()))
            genres.save(items)
            self._families_draw()

    def _family_rename(self, fid):
        items = genres.load()
        fam = next((f for f in items if f["id"] == fid), None)
        if fam is None:
            return
        name = tabs.ask_name(self._families_win, t("Rename Family"), t("New name for the family:"), fam["name"])
        if name and name.strip():
            fam["name"] = name.strip()
            genres.save(items)
            self._families_draw()

    def _family_delete(self, fid):
        items = genres.load()
        fam = next((f for f in items if f["id"] == fid), None)
        if fam is None or not messagebox.askyesno(
                t("Delete Family"), t("Delete the {name} family? Its genres stay in your library and in any other "
                                      "family.", name=fam["name"]), parent=self._families_win):
            return
        genres.save([f for f in items if f["id"] != fid])
        self._families_draw()

    def _family_take(self, fid, genre):
        items = genres.load()
        for f in items:
            if f["id"] == fid:
                f["genres"] = [g for g in f["genres"] if genres.fold(g) != genres.fold(genre)]
        genres.save(items)
        self._families_draw()

    def _family_add_ticked(self):
        """Add: the ticked genres join the chosen family (and stay in any other), and the ticks clear."""
        items = genres.load()
        fam = next((f for f in items if f["name"] == self._genre_target.get()), None)
        picked = [g for g, _ in getattr(self, "_genre_found", []) if self._genre_ticks.get(genres.fold(g)) and
                  self._genre_ticks[genres.fold(g)].get()]
        if fam is None or not picked:
            return
        fam["genres"] = fam["genres"] + picked
        genres.save(items)
        for var in self._genre_ticks.values():
            var.set(False)
        self._families_draw()

    def _filter_playlists(self):
        """[(id, label)] for Only pick from, from the JRiver Playlists table (read from JRiver if it's empty)."""
        rows = saved_playlists.main_settings()["rows"]
        if not rows:
            try:
                rows = saved_playlists.merge_scan(saved_playlists.main_settings(), saved_playlists.scan())["rows"]
            except Exception:
                rows = {}
        items = [(pid, f"{r.get('name') or pid}  ({r.get('folder') or saved_playlists.ROOT}, {r.get('type') or 'Playlist'})")
                 for pid, r in rows.items()]
        return [("", t("None"))] + sorted(items, key=lambda x: x[1].lower())

    def _filter_save(self):
        try:
            filters.save(self._filters)
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)
        self._filter_fill_list()
        self._button_filters_refresh()   # the open playlist's Filters lines follow names, On and In Main Filter

    def _filter_refresh(self):
        self._filter_fill_list()
        self._filter_fill_editor()

    def _filter_fill_list(self):
        lb = self._filter_list
        if not lb.winfo_exists():
            return
        lb.delete(0, "end")
        for item in self._filters:   # "Stereo only   (Global)", "Long Tracks   (Global, off)", "Country"
            tag = {(True, True): t("(Global)"), (True, False): t("(Global, off)"), (False, False): t("(off)")}.get(
                (bool(item.get("every")), bool(item.get("on"))), "")
            lb.insert("end", item["name"] + ("   " + tag if tag else ""))
        if self._filter_i is not None and self._filter_i < len(self._filters):
            lb.selection_set(self._filter_i)

    def _filter_picked(self, _e=None):
        chosen = self._filter_list.curselection()
        if chosen:
            self._filter_i = chosen[0]
            self._filter_fill_editor()

    def _filter_fill_editor(self):
        right = self._filter_right
        if not right.winfo_exists():
            return
        for child in right.winfo_children():
            child.destroy()
        if self._filter_i is None or self._filter_i >= len(self._filters):
            box = section(right, t("No filter chosen"))
            tk.Label(box, text=t("Click New to make your first filter."), fg=PALETTE["help_fg"],
                     font=HELP_FONT).grid(row=0, column=0, sticky="w")
            return
        item = self._filters[self._filter_i]
        keep = []

        box = section(right, item["name"])
        row = tk.Frame(box)
        row.grid(row=0, column=0, sticky="w")
        on = tk.BooleanVar(value=bool(item.get("on")))
        keep.append(on)

        def on_toggled():
            item["on"] = on.get()
            self._filter_save()
        ttk.Checkbutton(row, text=t("On"), variable=on, command=on_toggled).pack(side="left")
        help_mark(row, t("Off keeps the filter for later without it applying anywhere.")).pack(side="left", padx=(8, 0))
        every = tk.BooleanVar(value=bool(item.get("every")))
        keep.append(every)

        def every_toggled():
            item["every"] = every.get()
            self._filter_save()
            self._filter_fill_editor()
        ttk.Checkbutton(row, text=t("In Global Filters"), variable=every, command=every_toggled).pack(side="left",
                                                                                                     padx=(24, 0))
        help_mark(row, t("Ticked, the filter is one of the Global Filters, which every playlist uses unless it has "
                         "filters of its own (Use Global Filters: No on its page).")).pack(side="left", padx=(8, 0))
        parts = filters.used_by(item["id"])
        tk.Label(box, text=(t("Used by: {names}", names=", ".join(parts)) if parts else
                            t("Not used yet. Tick In Global Filters, or tick it on a playlist that has filters of its own.")),
                 fg=PALETTE["help_fg"], font=HELP_FONT, wraplength=scaled(box, 560), justify="left").grid(
            row=1, column=0, sticky="w", pady=(8, 0))

        if item.get("builtin") == "skipped":   # its own rule, with its two numbers (Ben, 8 Nov 2026)
            self._skipped_numbers(right, item, keep)
            self._skipped_box(right)
            right.keep = keep
            return

        self._filter_what_it_does(right, item, keep)

        box = section(right, t("Only pick from"),
                      t("Every playlist this filter applies to only uses tracks on this JRiver playlist or "
                      "smartlist. Set up any filtering you like in JRiver's smartlist editor, and 24bit7 "
                      "respects it. With At least, a track on it counts towards the share instead. The list "
                      "comes from Settings > Playlists & Albums."))
        options = self._filter_playlists()
        labels = dict(options)
        pick = tk.StringVar(value=labels.get(item.get("pick_from", ""), "None"))
        keep.append(pick)
        cb = TCombobox(box, textvariable=pick, values=[l for _, l in options], state="readonly", width=44)
        cb.grid(row=0, column=0, sticky="w")

        def picked(_e=None):
            pid = next((p for p, l in options if l == pick.get()), "")
            item["pick_from"] = pid
            item["pick_name"] = pick.get().split("  (")[0] if pid else ""
            cb.selection_clear()
            self._filter_save()
        cb.bind("<<ComboboxSelected>>", picked)

        # --- Rules ---
        box = section(right, t("Rules"),
                      t("Tracks must match all (or any) of the rules. A track with no value for a field passes that "
                      "rule, and the log counts them; an unrated track counts as rating 0, and an unplayed one "
                      "as played 0 times and never played. Rating 0 means unrated. Sample rate at most 48 kHz "
                      "saves JRiver converting on the fly for a Sonos. With At least, a track with no value for "
                      "a field doesn't count towards the share. Other field reads any JRiver field by its name, "
                      "your own fields included."))
        top = tk.Frame(box)
        top.grid(row=0, column=0, sticky="w", pady=(0, 8))
        tk.Label(top, text=t("Tracks must match")).pack(side="left")
        match = tk.StringVar(value=item.get("match", "all"))
        keep.append(match)
        match_cb = TCombobox(top, textvariable=match, values=[N_("all"), N_("any")], state="readonly", width=7)
        match_cb.pack(side="left", padx=6)
        tk.Label(top, text=t("of these rules")).pack(side="left")

        def match_changed(_e=None):
            item["match"] = match.get()
            match_cb.selection_clear()
            self._filter_save()
        match_cb.bind("<<ComboboxSelected>>", match_changed)
        rows = tk.Frame(box)
        rows.grid(row=1, column=0, sticky="w")
        field_labels = [label for _, label, _, _ in filters.FIELDS]
        units = {"days": t("days"), "minutes": t("minutes"), "khz": "kHz"}

        def rule_row(r, rule):
            label, ops, kind = filters.FIELD_INFO[rule["field"]]
            field = tk.StringVar(value=label)
            op = tk.StringVar(value=dict(ops).get(rule.get("op"), ops[0][1]))
            keep.extend([field, op])
            r *= 2   # each rule's row, then a line under it for an Other field
            field_cb = TCombobox(rows, textvariable=field, values=field_labels, state="readonly", width=13)
            field_cb.grid(row=r, column=0, sticky="w", pady=3)
            if kind == "other":   # the field's name, then the condition
                middle = tk.Frame(rows)
                middle.grid(row=r, column=1, sticky="w", padx=6)
                self._other_field_name(middle, rule, keep)
                op_cb = TCombobox(middle, textvariable=op, values=[l for _, l in ops], state="readonly", width=12)
                op_cb.pack(side="left", padx=(6, 0))
            else:
                op_cb = TCombobox(rows, textvariable=op, values=[l for _, l in ops], state="readonly", width=17)
                op_cb.grid(row=r, column=1, sticky="w", padx=6)
            cell = tk.Frame(rows)
            cell.grid(row=r, column=2, sticky="w")

            def field_changed(_e=None):
                code = next(c for c, l, _, _ in filters.FIELDS if l == field.get())
                if code != rule["field"]:
                    rule.clear()
                    rule.update(filters.blank_rule(code))
                    self._filter_save()
                    self._filter_fill_editor()

            def op_changed(_e=None):
                rule["op"] = next(c for c, l in ops if l == op.get())
                self._filter_save()
                if kind == "year":
                    self._filter_fill_editor()   # between needs a second box
            field_cb.bind("<<ComboboxSelected>>", field_changed)
            op_cb.bind("<<ComboboxSelected>>", op_changed)
            if kind == "stars":
                chosen = {x for x in str(rule.get("value", "")).split(",") if x}
                stars = {}

                def stars_changed():
                    rule["value"] = ",".join(str(n) for n in range(6) if stars[n].get())
                    self._filter_save()
                for n in range(6):
                    stars[n] = tk.BooleanVar(value=str(n) in chosen)
                    keep.append(stars[n])
                    ttk.Checkbutton(cell, text=str(n), variable=stars[n], command=stars_changed).pack(
                        side="left", padx=(0, 6))
            else:
                def entry(key, width):
                    var = tk.StringVar(value=rule.get(key, ""))
                    keep.append(var)
                    tk.Entry(cell, textvariable=var, width=width).pack(side="left")

                    def typed(*_):
                        rule[key] = var.get().strip()
                        self._filter_save()
                    var.trace_add("write", typed)
                if kind == "other":   # the field's values in your library, or type one
                    self._other_field_value(cell, rows, r, rule, keep)
                elif rule["field"] == "file_type":   # a dropdown of the types in your library
                    var = tk.StringVar(value=rule.get("value", ""))
                    keep.append(var)
                    types = filters.file_types()
                    if var.get() and var.get().lower() not in types:
                        types.append(var.get().lower())
                    type_cb = ttk.Combobox(cell, textvariable=var, values=types, state="readonly", width=10)
                    type_cb.pack(side="left")

                    def type_picked(_e=None, var=var, type_cb=type_cb):
                        rule["value"] = var.get()
                        type_cb.selection_clear()
                        self._filter_save()
                    type_cb.bind("<<ComboboxSelected>>", type_picked)
                else:
                    entry("value", 18 if kind == "text" else 8)
                if kind == "year" and rule.get("op") == "between":
                    tk.Label(cell, text=t("and")).pack(side="left", padx=6)
                    entry("value2", 8)
                if kind in units:
                    tk.Label(cell, text=units[kind]).pack(side="left", padx=(6, 0))

            def remove():
                item["rules"].remove(rule)
                self._filter_save()
                self._filter_fill_editor()
            tk.Button(rows, text="\u2715", width=2, command=remove).grid(row=r, column=3, sticky="w", padx=(8, 0))
        for r, rule in enumerate(item.get("rules") or []):
            rule_row(r, rule)

        def add_rule():
            item.setdefault("rules", []).append(filters.blank_rule())
            self._filter_save()
            self._filter_fill_editor()
        tk.Button(box, text=t("Add rule"), width=max(10, len(t("Add rule")) + 2), command=add_rule).grid(
            row=2, column=0, sticky="w", pady=(8, 0))
        right.keep = keep   # hold the variables while the page shows

    def _filter_what_it_does(self, right, item, keep):
        """
        What It Does (Ben, 7 Nov 2026): leave out what doesn't match, as filters always have, or make at least
        a share of each playlist match, the rest as usual.
        """
        box = section(right, t("What It Does"),
                      t("Leave out: every playlist the filter applies to only uses tracks that match. At least: the "
                        "playlist is as usual, and at least that share of it matches. Where it can't find enough "
                        "tracks that match, it fills up with the usual ones and the console says how far short it fell."))
        how = tk.StringVar(value="least" if filters.is_share(item) else "leave")
        share = tk.StringVar(value=str(filters.share_of(item)))
        keep.extend([how, share])
        spin = None

        def changed():
            item["mode"] = how.get()
            spin.config(state="normal" if how.get() == "least" else "disabled")
            self._filter_save()
        ttk.Radiobutton(box, text=t("Leave out tracks that don't match"), variable=how, value="leave",
                        command=changed).grid(row=0, column=0, sticky="w")
        row = tk.Frame(box)
        row.grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Radiobutton(row, text=t("At least"), variable=how, value="least", command=changed).pack(side="left")
        spin = ttk.Spinbox(row, from_=1, to=100, width=3, textvariable=share, justify="center")
        spin.pack(side="left", padx=6)
        tk.Label(row, text=t("% of each playlist matches")).pack(side="left")
        spin.config(state="normal" if how.get() == "least" else "disabled")
        self._filter_share_box = spin

        def typed(*_):
            try:
                n = int(share.get())
            except ValueError:
                return
            if 1 <= n <= 100:
                item["share"] = n
                self._filter_save()
        share.trace_add("write", typed)

    def _other_field_name(self, parent, rule, keep):
        """An Other field rule's field name; a field the library copy hasn't read is read once it's typed."""
        name = tk.StringVar(value=rule.get("name", ""))
        keep.append(name)
        entry = ttk.Entry(parent, textvariable=name, width=14)
        entry.pack(side="left")

        def done(_e=None):
            typed = name.get().strip()
            known = filters.jriver_fields().get(typed.lower())
            if known and known != typed:   # as JRiver spells it, so the library copy reads it
                typed = known
                name.set(known)
            if typed == rule.get("name", ""):
                return
            rule["name"], rule["value"] = typed, ""
            self._filter_save()
            self._read_other_fields()
        entry.bind("<Return>", done)
        entry.bind("<FocusOut>", done)

    def _read_other_fields(self):
        """Reads the library again, in the background, when a rule names a field its copy doesn't hold."""
        import library
        wanted = filters.other_fields()
        if library.has_fields(wanted):
            self._filter_fill_editor()
            return
        state = {"done": False}

        def read():
            try:
                filters.jriver_fields(fresh=True)   # a field made in JRiver a moment ago is known too
                library.load()
            finally:
                state["done"] = True
        import threading
        threading.Thread(target=read, daemon=True).start()

        def wait():
            if not getattr(self, "_filter_win", None) or not self._filter_win.winfo_exists():
                return
            if state["done"]:
                self._filter_fill_editor()
            else:
                self._filter_win.after(150, wait)
        wait()

    def _other_field_value(self, cell, rows, r, rule, keep):
        """The value box for an Other field: the field's values in your library, or one typed; a line under it."""
        name = str(rule.get("name") or "").strip()
        var = tk.StringVar(value=rule.get("value", ""))
        keep.append(var)
        values, tracks, artists = filters.field_values(name) if name else ([], 0, 0)
        box = ttk.Combobox(cell, textvariable=var, values=values, width=18)   # your own values: never translated
        box.pack(side="left")

        def picked(*_):
            rule["value"] = var.get().strip()
            self._filter_save()
        var.trace_add("write", picked)
        if not name:
            return
        import library
        tried = self.__dict__.setdefault("_fields_tried", set())
        if not library.has_fields([name]) and name not in tried:
            # a rule saved before the library copy was read: read it again, once, and the line follows
            tried.add(name)
            tk.Label(rows, text=t("Reading {name} from JRiver...", name=name), fg=PALETTE["help_fg"],
                     font=HELP_FONT).grid(row=r + 1, column=0, columnspan=4, sticky="w", pady=(0, 4))
            self._filter_win.after_idle(self._read_other_fields)
            return
        if name.lower() not in filters.jriver_fields():
            text, colour = t("JRiver has no field called {name}, so this rule does nothing.", name=name), PALETTE["brand_orange"]
        elif not tracks:
            text, colour = t("{name}: no track in your library has a value yet.", name=name), PALETTE["help_fg"]
        else:
            text = t("{name}: {tracks} by {artists} have a value. The list holds the values in your library.", name=name,
                     tracks=tn("{count} track", "{count} tracks", tracks), artists=tn("{count} artist", "{count} artists", artists))
            colour = PALETTE["help_fg"]
        tk.Label(rows, text=text, fg=colour, font=HELP_FONT).grid(row=r + 1, column=0, columnspan=4, sticky="w",
                                                                    pady=(0, 4))
        self._other_field_line = text

    def _skipped_numbers(self, right, item, keep):
        """
        What It Leaves Out: "Leave out a track skipped by voice [2] times or more." and "Leave out every track by
        an artist with [3] tracks left out.", one to nine each, saved as typed, Left Out Now redrawn to match.
        """
        box = section(right, t("What It Leaves Out"))
        track_limit, artist_limit = filters.skip_limits(item)
        self._skip_boxes = {}
        for row, (field, value, before, after) in enumerate((
                ("track_skips", track_limit, t("Leave out a track skipped by voice"), t("times or more.")),
                ("artist_skips", artist_limit, t("Leave out every track by an artist with"), t("tracks left out.")))):
            line = tk.Frame(box)
            line.grid(row=row, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=str(value))
            keep.append(var)
            tk.Label(line, text=before).pack(side="left")
            spin = ttk.Spinbox(line, from_=1, to=filters.SKIPS_MAX, width=2, textvariable=var, justify="center")
            spin.pack(side="left", padx=6)
            tk.Label(line, text=after).pack(side="left")
            self._skip_boxes[field] = spin

            def typed(*_, field=field, var=var):
                try:
                    n = int(var.get())
                except ValueError:
                    return
                if 1 <= n <= filters.SKIPS_MAX and n != item.get(field):
                    item[field] = n
                    self._filter_save()
                    self._skipped_redraw(right)
            var.trace_add("write", typed)
        tk.Label(box, text=t(filters.SKIPPED_TEXT), fg=PALETTE["help_fg"], font=HELP_FONT,
                 wraplength=scaled(box, 560), justify="left").grid(row=2, column=0, sticky="w", pady=(6, 0))

    def _skipped_redraw(self, right):
        """Left Out Now again, at the numbers just typed: the old section goes and a new one takes its place at the end."""
        old = getattr(self, "_skipped_section", None)
        while old is not None and old.master is not right:
            old = old.master
        if old is not None:
            old.destroy()
        self._skipped_box(right)

    def _skipped_box(self, right):
        """Skipped Tracks' page: what it leaves out now, each with Let Back In, which clears the count."""
        limits = filters.skip_limits()
        tracks, artists = filters.skipped_list(limits)
        box = section(right, t("Left Out Now"))
        self._skipped_section = box
        if not tracks:
            tk.Label(box, text=tn("Nothing yet: no track has been skipped by voice {count} time.",
                                  "Nothing yet: no track has been skipped by voice {count} times.", limits[0]),
                     fg=PALETTE["help_fg"],
                     font=HELP_FONT).grid(row=0, column=0, sticky="w")
            return
        r = 0
        for artist, keys in sorted(artists.items(), key=lambda x: x[0].lower()):
            tk.Label(box, text=tn("{artist}, every track ({count} track left out)",
                                  "{artist}, every track ({count} tracks left out)", len(keys), artist=artist),
                     font=LABEL_FONT).grid(row=r, column=0, sticky="w", pady=2)
            tk.Button(box, text=t("Let Back In"), command=lambda k=keys: self._skipped_let_in(k)).grid(
                row=r, column=1, sticky="w", padx=(12, 0))
            r += 1
        for key, artist, title, n in tracks:
            tk.Label(box, text=tn("{artist} - {title}, skipped {count} time", "{artist} - {title}, skipped {count} times",
                                  n, artist=artist, title=title)).grid(row=r, column=0, sticky="w", pady=2)
            tk.Button(box, text=t("Let Back In"), command=lambda k=key: self._skipped_let_in([k])).grid(
                row=r, column=1, sticky="w", padx=(12, 0))
            r += 1
        self._skipped_rows = r

    def _skipped_let_in(self, keys):
        engine.clear_voice_skips(keys)
        self._filter_fill_editor()

    def _filter_new(self):
        name = tabs.ask_name(self._filter_win, t("New Filter"), t("Name for the new filter:"))
        if not name or not name.strip():
            return
        self._filters.append(filters.blank(name.strip()))
        self._filter_i = len(self._filters) - 1
        self._filter_save()
        self._filter_fill_editor()

    def _filter_rename(self):
        if self._filter_i is None:
            return
        item = self._filters[self._filter_i]
        name = tabs.ask_name(self._filter_win, t("Rename Filter"), t("New name for the filter:"), item["name"])
        if name and name.strip():
            item["name"] = name.strip()
            self._filter_save()
            self._filter_fill_editor()

    def _filter_duplicate(self):
        if self._filter_i is None:
            return
        if self._filters[self._filter_i].get("builtin"):
            return   # its rule is built in: a copy would be the same filter twice
        copy = filters.tidy(dict(self._filters[self._filter_i]))
        copy.update(id=filters.blank()["id"], name=t("{name} copy", name=copy["name"]))
        copy["rules"] = [dict(r) for r in copy["rules"]]
        self._filters.insert(self._filter_i + 1, copy)
        self._filter_i += 1
        self._filter_save()
        self._filter_fill_editor()

    def _filter_delete(self):
        if self._filter_i is None:
            return
        item = self._filters[self._filter_i]
        if item.get("builtin"):
            messagebox.showinfo(t("Delete filter"), t("{name} comes with 24bit7, so it stays. Untick On to switch it "
                                                      "off.", name=item["name"]), parent=self._filter_win)
            return
        if not messagebox.askyesno(t("Delete filter"), t("Delete the filter {name}?", name=item["name"]),
                                   parent=self._filter_win):
            return
        del self._filters[self._filter_i]
        self._filter_i = min(self._filter_i, len(self._filters) - 1) if self._filters else None
        self._filter_save()
        self._filter_fill_editor()

    # --- the Playlists & Albums page ---

    def _embellish_section(self, tab):
        """
        Embellish (Play & Embellish before 12 Nov 2026). Per amount, a tick for the arrow's menu and a round button for the default, which the
        button itself runs (Ben, 7 Nov 2026): at least one stays ticked, and unticking the default moves it to
        the first still ticked. And how an amount builds (10 Nov 2026): Shuffle, Deep Cuts (how, and by what
        share) and the Moderator, on the All amounts line while "Use the same settings for every amount" is
        ticked, the amounts' own lines greyed and showing it, or a line each when it isn't, each a copy of the
        one line until it's changed. The model is embellish.settings; kept in the database with the rest of
        Embellish. An album's own options, With Their Hits and And Their Hits, have rows of their own under
        Albums (12 Nov 2026): In the Menu, Default (an album's, apart from the amounts') and Non-stop; the amounts
        serve albums as they serve playlists. The model is embellish.albums.
        """
        import embellish
        box = section(tab, t("Embellish"),
                      t("Which amounts the arrow beside Embellish offers, which the button itself runs, and "
                        "how each one builds. +10%, +20% and +50% add one new track for every ten, five or two on "
                        "the playlist; Double adds as many as it has, Triple twice as many; Build It Out adds every "
                        "agreeing artist's top tracks you own, ten artists at a time, and Cancel keeps what's in. "
                        "Leave one ticked and the arrow goes.\n"
                        "Shuffle plays the result shuffled; unticked, your playlist keeps its order with the new "
                        "tracks woven in. Deep Cuts adds tracks you've played least, from the genre most of the "
                        "playlist shares, spaced through it or shuffled in; the percentage is how many, as a share "
                        "of what Embellish added. The Moderator checks the new tracks against the playlist and "
                        "removes any that clash, which uses AI credits. Non-stop adds more when the playlist "
                        "reaches its last track, from artists or tracks like the one playing.\n"
                        "Ticked, Use the same settings for every amount runs every amount from the All amounts "
                        "row. Unticked, each amount has a row of its own, a copy of that one until you change it.\n"
                        "For an album the arrow also offers With Their Hits, the album with the artist's widely "
                        "played songs from their other albums shuffled through it, and And Their Hits, the album in "
                        "order and then those songs, biggest first. Their rows under Albums say which the arrow "
                        "offers, which the button runs for an album, and Non-stop; with neither ticked, an album "
                        "runs the amounts' default. A hit is a song with at least three tenths of the ListenBrainz "
                        "listens of the artist's biggest, up to ten you own. Hits need a ListenBrainz token."))
        one = tk.BooleanVar(value=embellish.settings()["all"] == "1")
        lines, loading = {}, [False]   # lines: None (All amounts) or an amount -> its controls and their values

        def refresh(*_):
            """Every line from what's saved: an amount shows the row it would run, live only when it's its own."""
            data = embellish.settings()
            ai = self._ai_set_up()
            loading[0] = True
            try:
                one.set(data["all"] == "1")
                for amount, line in lines.items():
                    row = data["all_row"] if amount is None else embellish.row_for(amount, data)
                    live = (data["all"] == "1") == (amount is None)
                    line["live"] = live
                    line["shuffle"].set(row["shuffle"] == "1")
                    line["deep_cuts"].set(option_label(DEVICE_DEEP_CUTS, row["deep_cuts"]))
                    line["deep_share"].set(row["deep_share"])
                    line["moderator"].set(row["moderator"].title())
                    line["nonstop"].set(option_label(SAVED_NONSTOP_OPTIONS, row["nonstop"]))
                    for name in ("shuffle_box", "deep_box", "nonstop_box"):
                        line[name].state(["!disabled"] if live else ["disabled"])
                    line["mod_box"].state(["!disabled"] if live and ai else ["disabled"])
                    line["share_box"].config(state="readonly" if live and row["deep_cuts"] != "off" else "disabled")
                    line["percent"].config(state="normal" if live else "disabled")
                    if amount is None:
                        line["title"].config(state="normal" if live else "disabled")
            finally:
                loading[0] = False

        def store(amount):
            """A line's controls into its row. The Moderator's first switch-on anywhere gets the credits note."""
            if loading[0]:
                return
            line = lines[amount]
            level = line["moderator"].get().lower()
            if level != "off":
                warn_moderator_once(self)
            embellish.set_row(amount, shuffle="1" if line["shuffle"].get() else "0",
                              deep_cuts=option_code(DEVICE_DEEP_CUTS, line["deep_cuts"].get()),
                              deep_share=line["deep_share"].get(), moderator=level,
                              nonstop=option_code(SAVED_NONSTOP_OPTIONS, line["nonstop"].get()))
            refresh()

        def one_toggled():
            embellish.use_one_row(one.get())
            refresh()

        ttk.Checkbutton(box, text=t("Use the same settings for every amount"), variable=one,
                        command=one_toggled).grid(row=0, column=0, columnspan=7, sticky="w", pady=(0, 8))
        heads = {}
        for c, text in enumerate((N_("In the Menu"), N_("Default"), N_("Shuffle"), "Deep Cuts", N_("Moderator"),
                                  N_("Non-stop")), start=1):
            heads[text] = tk.Label(box, text=t(text), font=HELP_FONT,
                                   fg=PALETTE["ai_purple"] if text == "Moderator" else PALETTE["help_fg"])
            heads[text].grid(row=1, column=c, sticky="w", padx=(22, 0))
        Tooltip(heads["Moderator"], t(MODERATOR_LEVELS_HELP))

        def controls(r, amount):
            """Shuffle, Deep Cuts with its share, and the Moderator for one line of the table."""
            line = {"shuffle": tk.BooleanVar(), "deep_cuts": tk.StringVar(), "deep_share": tk.StringVar(),
                    "moderator": tk.StringVar(), "nonstop": tk.StringVar(), "live": True}
            line["shuffle_box"] = ttk.Checkbutton(box, variable=line["shuffle"], command=lambda: store(amount))
            line["shuffle_box"].grid(row=r, column=3, sticky="w", padx=(30, 0))
            cell = tk.Frame(box)
            cell.grid(row=r, column=4, sticky="w", padx=(22, 0), pady=1)
            deep = TCombobox(cell, textvariable=line["deep_cuts"], values=[shown for _, shown in DEVICE_DEEP_CUTS],
                             state="readonly", width=11)
            deep.pack(side="left")
            deep.bind("<<ComboboxSelected>>", lambda e: (deep.selection_clear(), store(amount)))
            line["share_box"] = tk.Spinbox(cell, from_=10, to=100, increment=10, width=4, state="readonly",
                                           textvariable=line["deep_share"], command=lambda: store(amount))
            line["share_box"].pack(side="left", padx=(8, 0))
            line["percent"] = tk.Label(cell, text="%")
            line["percent"].pack(side="left", padx=(2, 0))
            mod = TCombobox(box, textvariable=line["moderator"], values=MODERATOR_CHOICES, state="readonly",
                            width=max(9, max(len(t(c)) for c in MODERATOR_CHOICES) + 2))
            mod.grid(row=r, column=5, sticky="w", padx=(22, 0))
            mod.bind("<<ComboboxSelected>>", lambda e: (mod.selection_clear(), store(amount)))
            Tooltip(mod, t(NO_KEY_TEXT), when=lambda: line["live"] and not self._ai_set_up())
            ns_values = [t(shown) for _, shown in SAVED_NONSTOP_OPTIONS]
            ns = TCombobox(box, textvariable=line["nonstop"], values=ns_values, state="readonly",
                           width=max(len(v) for v in ns_values) + 2)
            ns.grid(row=r, column=6, sticky="w", padx=(22, 0))
            ns.bind("<<ComboboxSelected>>", lambda e: (ns.selection_clear(), store(amount)))
            line["deep_box"], line["mod_box"], line["nonstop_box"] = deep, mod, ns
            lines[amount] = line
            return line

        every = controls(2, None)
        every["title"] = tk.Label(box, text=t("All amounts"), font=LABEL_FONT)
        every["title"].grid(row=2, column=0, sticky="w", pady=(0, 6))

        now = embellish.amounts()
        default = tk.StringVar(value=now["default"])
        ticks, radios = {}, {}

        def sync():
            state = embellish.amounts()
            default.set(state["default"])
            for code, var in ticks.items():
                var.set(code in state["shown"])
                radios[code].state(["!disabled"] if code in state["shown"] else ["disabled"])
            album_sync()   # an album's default may have been an amount just unticked
            try:
                self.winfo_toplevel().event_generate("<<EmbellishAmounts>>")
            except tk.TclError:
                pass

        def ticked(code):
            shown = [c for c, v in ticks.items() if v.get()]
            if not shown:   # at least one stays
                ticks[code].set(True)
                return
            embellish.set_amounts(shown=shown)
            sync()

        for r, code in enumerate(embellish.AMOUNTS, start=3):
            tk.Label(box, text=t(embellish.AMOUNT_NAMES[code])).grid(row=r, column=0, sticky="w")
            var = tk.BooleanVar(value=code in now["shown"])
            ticks[code] = var
            ttk.Checkbutton(box, variable=var, command=lambda c=code: ticked(c)).grid(row=r, column=1, sticky="w",
                                                                                      padx=(30, 0), pady=1)
            radio_ = ttk.Radiobutton(box, variable=default, value=code,
                                     command=lambda c=code: (embellish.set_amounts(default=c), sync()))
            radio_.grid(row=r, column=2, sticky="w", padx=(30, 0))
            radios[code] = radio_
            controls(r, code)

        # Albums (12 Nov 2026): With Their Hits and And Their Hits, an album's own; the amounts above serve both
        first = 3 + len(embellish.AMOUNTS)
        tk.Label(box, text=t("Albums"), font=LABEL_FONT).grid(row=first, column=0, sticky="w", pady=(10, 2))
        album_default = tk.StringVar(value=embellish.albums()["default"])
        album_ticks, album_radios, album_ns = {}, {}, {}
        self._album_rows = album_ticks, album_radios, album_ns   # for the tests

        def album_sync():
            state = embellish.albums()
            album_default.set(state["default"])
            for code, var in album_ticks.items():
                var.set(code in state["shown"])
                album_radios[code].state(["!disabled"] if code in state["shown"] else ["disabled"])
                album_ns[code].set(option_label(SAVED_NONSTOP_OPTIONS, state["rows"][code]["nonstop"]))
            try:
                self.winfo_toplevel().event_generate("<<EmbellishAmounts>>")
            except tk.TclError:
                pass

        def album_ticked():
            embellish.set_albums(shown=[c for c, v in album_ticks.items() if v.get()])
            album_sync()

        def album_nonstop(code, box_):
            box_.selection_clear()
            embellish.set_albums(**{code: option_code(SAVED_NONSTOP_OPTIONS, album_ns[code].get())})
            album_sync()

        ns_values = [t(shown) for _, shown in SAVED_NONSTOP_OPTIONS]
        for r, code in enumerate(embellish.HITS, start=first + 1):
            tk.Label(box, text=t(embellish.HIT_NAMES[code])).grid(row=r, column=0, sticky="w")
            album_ticks[code] = tk.BooleanVar()
            ttk.Checkbutton(box, variable=album_ticks[code], command=album_ticked).grid(row=r, column=1, sticky="w",
                                                                                       padx=(30, 0), pady=1)
            album_radios[code] = ttk.Radiobutton(box, variable=album_default, value=code,
                                                 command=lambda c=code: (embellish.set_albums(default=c), album_sync()))
            album_radios[code].grid(row=r, column=2, sticky="w", padx=(30, 0))
            album_ns[code] = tk.StringVar()
            ns = TCombobox(box, textvariable=album_ns[code], values=ns_values, state="readonly",
                           width=max(len(v) for v in ns_values) + 2)
            ns.grid(row=r, column=6, sticky="w", padx=(22, 0))
            ns.bind("<<ComboboxSelected>>", lambda e, c=code, w=ns: album_nonstop(c, w))
        sync()
        refresh()
        box.bind("<Map>", refresh, add="+")   # back from Settings > Keys: the Moderator's boxes follow the AI's set-up
        self._embellish_ticks, self._embellish_default = ticks, default
        self._embellish_one, self._embellish_lines, self._embellish_refresh = one, lines, refresh

    def _fill_saved(self, tab, p):
        """
        How your JRiver playlists play when asked for by voice: one shared row
        (All playlists, ticked) or a row each (the table), never both at once.
        """
        p.loading = True
        p.data = saved_playlists.tidy(p.env)
        tab.grid_columnconfigure(0, weight=1)
        WIDTHS = (16, 26, 9)   # Folder, Playlist, Type

        def changed(*_):
            if not p.loading:
                p.save()

        def row_controls(parent, r, bg, row, on_change, col=3):
            """Shuffle, Non-stop, Reseed from and Skip for one row; writes back into row as they change."""
            sh = tk.BooleanVar(value=row.get("shuffle") == "1")
            bl = tk.StringVar(value=option_label(SAVED_NONSTOP_OPTIONS, row.get("blend", "no")))
            ns = tk.StringVar(value=option_label(SAVED_NONSTOP_OPTIONS, row.get("nonstop", "no")))
            rs = tk.StringVar(value=option_label(SAVED_RESEED_OPTIONS, row.get("reseed", "last")))
            sk = tk.StringVar(value=option_label(SAVED_SKIP_OPTIONS, str(row.get("skip", "0"))))
            p.keep += [sh, bl, ns, rs, sk]
            cell = tk.Frame(parent, bg=bg)
            cell.grid(row=r, column=col, sticky="nsew")
            ttk.Checkbutton(cell, variable=sh).pack(padx=20, pady=2)
            cell = tk.Frame(parent, bg=bg)
            cell.grid(row=r, column=col + 1, sticky="nsew")
            TCombobox(cell, textvariable=bl, values=[s for _, s in SAVED_NONSTOP_OPTIONS],
                         state="readonly", width=15).pack(anchor="w", padx=6, pady=2)
            cell = tk.Frame(parent, bg=bg)
            cell.grid(row=r, column=col + 2, sticky="nsew")
            ns_cb = TCombobox(cell, textvariable=ns, values=[s for _, s in SAVED_NONSTOP_OPTIONS],
                                 state="readonly", width=15)
            ns_cb.pack(anchor="w", padx=6, pady=2)
            cell = tk.Frame(parent, bg=bg)
            cell.grid(row=r, column=col + 3, sticky="nsew")
            rs_cb = TCombobox(cell, textvariable=rs, values=[s for _, s in SAVED_RESEED_OPTIONS],
                                 state="readonly", width=14)
            rs_cb.pack(anchor="w", padx=6, pady=2)
            cell = tk.Frame(parent, bg=bg)
            cell.grid(row=r, column=col + 4, sticky="nsew")
            sk_cb = TCombobox(cell, textvariable=sk, values=[s for _, s in SAVED_SKIP_OPTIONS],
                                 state="readonly", width=9)
            sk_cb.pack(anchor="w", padx=6, pady=2)

            def store(*_):
                row["shuffle"] = "1" if sh.get() else "0"
                row["blend"] = option_code(SAVED_NONSTOP_OPTIONS, bl.get())
                row["nonstop"] = option_code(SAVED_NONSTOP_OPTIONS, ns.get())
                row["reseed"] = option_code(SAVED_RESEED_OPTIONS, rs.get())
                row["skip"] = option_code(SAVED_SKIP_OPTIONS, sk.get())
                sync_reseed()
                on_change()

            def sync_reseed():
                live = "disabled" not in ns_cb.state()
                rs_cb.state(["!disabled"] if live and row.get("nonstop", "no") != "no" else ["disabled"])
            for var in (sh, bl, ns, rs, sk):
                var.trace_add("write", store)
            p.reseed_syncs.append(sync_reseed)

        def header(parent, labels, clicks=None):
            """A heading row; clicks maps a column to what clicking its heading does."""
            for c, text in enumerate(labels):
                holder = parent
                if text in HEAD_HELP:   # a heading with a ? beside it
                    holder = tk.Frame(parent, bg=table_colours()[0])
                    holder.grid(row=0, column=c, sticky="we", ipadx=8, ipady=4)
                lab = tk.Label(holder, text=t(text), font=LABEL_FONT, anchor="w", bg=table_colours()[0],
                               fg=PALETTE.get("head_fg") or PALETTE["section_fg"],
                               width=WIDTHS[c] if c < 3 else 0)
                if text in HEAD_HELP:
                    lab.pack(side="left")
                    help_mark(holder, t(HEAD_HELP[text])).pack(side="left", padx=(4, 0))
                else:
                    lab.grid(row=0, column=c, sticky="we", ipadx=8, ipady=4)
                if clicks and c in clicks:
                    lab.config(cursor="hand2")
                    lab.bind("<Button-1>", lambda e, f=clicks[c]: f())
            return parent

        def cell(parent, r, c, text, bg):
            tk.Label(parent, text=text, anchor="w", bg=bg, width=WIDTHS[c]).grid(
                row=r, column=c, sticky="we", ipadx=8, ipady=2)

        p.keep, p.reseed_syncs = [], []
        HEAD_HELP = {
            "Blend": N_("Weaves new music into a playlist asked for by voice: one of yours, then one new, until "
                      "the new tracks run out, up to 50. Similar artists adds top tracks by artists like the "
                      "ones in the playlist; Similar tracks adds songs like its tracks. The playlist starts "
                      "straight away and the new tracks join a few seconds later, after the song that's "
                      "playing. It uses the Sources and Playlist settings of the option you pick, and never "
                      "adds a song already in the playlist."),
            "Non-stop": N_("Keeps the music going after a playlist asked for by voice: when its last song "
                         "starts, more are added, Similar artists or Similar tracks, seeded from the song "
                         "chosen under Reseed from. It carries on until something else is played on that "
                         "zone."),
            "Reseed from": N_("Where Non-stop seeds from each time it adds more. Last track and 2nd track follow on from the "
                            "music, so the evening travels. Whole playlist is Keep It Tight: each time, it seeds "
                            "from one of the playlist's own tracks, a different one each time, and carries on "
                            "from the last track once they've all been used."),
        }
        CONTROLS = [N_("Shuffle"), N_("Blend"), "Non-stop", N_("Reseed from"), N_("Skip recent")]   # short, so headings fit their dropdowns

        self._embellish_section(tab)

        # --- All playlists ---
        box = section(tab, t("All playlists"),
                      t("Ticked, the two rows below apply, one to every playlist and one to every "
                      "smartlist, and the table is greyed out. Unticked, each playlist follows its own "
                      "row in the table.\n"
                      "JRiver can randomise a smartlist itself, for example with a random album sort, "
                      "and shuffling it here would break those albums up, so you may want Shuffle off "
                      "on the smartlist row.\n"
                      "Set as Default copies a row into the table rows of its type that are shown "
                      "below, replacing their own settings. New playlists start with their type's row."))
        p.all_var = tk.BooleanVar(value=p.data["all"] == "1")

        def all_toggled():
            p.data["all"] = "1" if p.all_var.get() else "0"
            p.resync()
            changed()
        ttk.Checkbutton(box, text=t("Use global playlist settings"), variable=p.all_var,
                        command=all_toggled).grid(row=0, column=0, sticky="w", pady=(0, 6))
        p.all_row = header(tk.Frame(box, bd=1, relief="solid"), [N_("Folder"), "Playlist", N_("Type")] + CONTROLS
                           + [N_("Defaults")])
        p.all_row.grid(row=1, column=0, sticky="w")
        bg = p.all_row.cget("bg")
        def set_default(kind):
            """Set as Default: the type's global row into the table rows of that type now shown."""
            smart = kind != "Playlist"
            shown = [pid for pid, row in getattr(p, "shown", []) if (row.get("type") or "Playlist") == kind]
            if not shown:
                messagebox.showinfo(t("Set as Default"), t("No smartlists are shown in the table below.") if smart
                                    else t("No playlists are shown in the table below."), parent=self)
                return
            total = sum(1 for row in p.data["rows"].values() if (row.get("type") or "Playlist") == kind)
            n = len(shown)
            # whole sentences, so each language can word them its own way
            if n == 1 and total == 1:
                ask = (t("Copy the smartlist defaults to your one smartlist? Its own settings will be replaced.")
                       if smart else
                       t("Copy the playlist defaults to your one playlist? Its own settings will be replaced."))
            elif n == 1:
                ask = (t("Copy the smartlist defaults to the 1 smartlist shown? Its own settings will be replaced.")
                       if smart else
                       t("Copy the playlist defaults to the 1 playlist shown? Its own settings will be replaced."))
            elif n == total:
                ask = (t("Copy the smartlist defaults to all {n} smartlists? Their own settings will be replaced.", n=n)
                       if smart else
                       t("Copy the playlist defaults to all {n} playlists? Their own settings will be replaced.", n=n))
            else:
                ask = (t("Copy the smartlist defaults to the {n} smartlists shown? Their own settings will be "
                         "replaced.", n=n) if smart else
                       t("Copy the playlist defaults to the {n} playlists shown? Their own settings will be "
                         "replaced.", n=n))
            if not messagebox.askyesno(t("Set as Default"), ask, parent=self):
                return
            saved_playlists.copy_defaults(p.data, shown, kind)
            build_table()
            changed()

        for r, (name, kind, key) in enumerate(((t("All playlists"), "Playlist", "all_row"),
                                               (t("All smartlists"), "Smartlist", "all_row_smart")), start=1):
            for c, text in enumerate((t(ALL_FOLDERS), name, kind)):
                cell(p.all_row, r, c, text, bg)
            row_controls(p.all_row, r, bg, p.data[key], changed)
            holder = tk.Frame(p.all_row, bg=bg)
            holder.grid(row=r, column=3 + len(CONTROLS), sticky="nsew")
            tk.Button(holder, text=t("Set as Default"), command=lambda k=kind: set_default(k)).pack(
                anchor="w", padx=8, pady=2)

        # --- Playlists ---
        box = section(tab, t("Playlists"),
                      t("Your JRiver playlists and smartlists. These settings apply when you ask for a playlist by "
                      "voice. Playlists you start in JRiver itself aren't changed. Click Folder or Playlist to "
                      "sort by it; click again for Z-A. Root (the top level) always comes first.\n"
                      "Skip recent leaves out tracks played in the last few days, but never empties a playlist.\n"
                      "Blend and Non-stop are explained by the ? beside each heading."))
        bar = tk.Frame(box)
        bar.grid(row=0, column=0, sticky="we", pady=(0, 8))
        tk.Label(bar, text=t("Folder")).pack(side="left")
        p.folder_var = tk.StringVar(value=t(ALL_FOLDERS))
        p.folder_cb = ttk.Combobox(bar, textvariable=p.folder_var, state="readonly", width=20)
        p.folder_cb.pack(side="left", padx=(8, 18))
        tk.Label(bar, text=t("Search")).pack(side="left")
        p.search_var = tk.StringVar()
        tk.Entry(bar, textvariable=p.search_var, width=24).pack(side="left", padx=(8, 0))
        p.count_label = tk.Label(bar, text="", fg=PALETTE["help_fg"], font=HELP_FONT)
        p.count_label.pack(side="left", padx=(14, 0))
        p.rescan_btn = tk.Button(bar, text=t("Rescan"), width=10, command=lambda: rescan(loud=True))
        p.rescan_btn.pack(side="right", padx=(24, 0))
        p.table_holder = tk.Frame(box)
        p.table_holder.grid(row=1, column=0, sticky="w")
        tk.Label(box, text=t("New playlists arrive with the settings of their type's row under All playlists."),
                 fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=2, column=0, sticky="w", pady=(6, 0))

        def text_key(text):
            text = (text or "").strip().lower()
            return text[4:] if text.startswith("the ") else text

        def ordered(rows):
            """Sorted by Folder or Playlist, A-Z or Z-A; with Folder, Root always comes first."""
            backwards = p.data.get("sort") == "za"
            if p.data.get("sort_by") == "name":
                return sorted(rows, key=lambda x: (text_key(x[1].get("name")), text_key(x[1].get("folder"))),
                              reverse=backwards)
            root = [x for x in rows if (x[1].get("folder") or saved_playlists.ROOT) == saved_playlists.ROOT]
            rest = [x for x in rows if x not in root]
            by_name = lambda x: text_key(x[1].get("name"))
            return (sorted(root, key=by_name, reverse=backwards)
                    + sorted(rest, key=lambda x: (text_key(x[1].get("folder")), by_name(x)), reverse=backwards))

        def sort_by(column):
            if p.data.get("sort_by") == column:
                p.data["sort"] = "za" if p.data.get("sort") == "az" else "az"
            else:
                p.data["sort_by"], p.data["sort"] = column, "az"
            build_table()
            changed()

        def fill_folders():
            folders = {row.get("folder") or saved_playlists.ROOT for row in p.data["rows"].values()}
            others = sorted((f for f in folders if f != saved_playlists.ROOT), key=text_key)
            p.folder_cb.config(values=[t(ALL_FOLDERS)] + ([saved_playlists.ROOT] if saved_playlists.ROOT in folders
                                                       else []) + others)
            if p.folder_var.get() not in p.folder_cb.cget("values"):
                p.folder_var.set(t(ALL_FOLDERS))

        def build_table(*_):
            for child in p.table_holder.winfo_children():
                child.destroy()
            p.table = None
            p.reseed_syncs[:] = p.reseed_syncs[:2]   # keep the two global rows'
            rows = ordered(list(p.data["rows"].items()))
            folder = p.folder_var.get()
            wanted = p.search_var.get().strip().lower()
            shown = [(pid, row) for pid, row in rows
                     if (folder == t(ALL_FOLDERS) or (row.get("folder") or saved_playlists.ROOT) == folder)
                     and (wanted in (row.get("name") or "").lower() or wanted in (row.get("folder") or "").lower())]
            p.shown = shown
            total = len(rows)
            if len(shown) != total:
                p.count_label.config(text=tn("{count} playlist, {shown} shown", "{count} playlists, {shown} shown",
                                             total, shown=len(shown)))
            else:
                p.count_label.config(text=tn("{count} playlist", "{count} playlists", total))
            if not rows:
                tk.Label(p.table_holder, text=t("No playlists yet. Make sure JRiver is running, then click Rescan."),
                         fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, sticky="w")
                return
            arrow = " \u25b2" if p.data.get("sort") == "az" else " \u25bc"
            by = p.data.get("sort_by")
            labels = [t("Folder") + (arrow if by != "name" else ""), "Playlist" + (arrow if by == "name" else ""),
                      t("Type")] + CONTROLS
            p.table = header(tk.Frame(p.table_holder, bd=1, relief="solid"), labels,
                             {0: lambda: sort_by("folder"), 1: lambda: sort_by("name")})
            p.table.grid(row=0, column=0, sticky="w")
            for r, (pid, row) in enumerate(shown, start=1):
                bg = table_colours()[1 if r % 2 else 2]
                cell(p.table, r, 0, row.get("folder") or saved_playlists.ROOT, bg)
                cell(p.table, r, 1, row.get("name") or pid, bg)
                cell(p.table, r, 2, row.get("type") or "", bg)
                row_controls(p.table, r, bg, row, changed)
            p.resync()

        def rescan(loud=False):
            try:
                found = saved_playlists.scan()
            except Exception as e:
                if loud:
                    messagebox.showerror(t("Rescan"), t("Couldn't read your playlists from JRiver.\n\n{error}", error=e), parent=self)
                return
            # refresh the playlist list only: the global rows' controls write into p.data's own
            # all_row and all_row_smart, so p.data must stay the same object
            p.data["rows"] = saved_playlists.merge_scan(p.data, found)["rows"]
            fill_folders()
            build_table()
            changed()

        p.search_var.trace_add("write", build_table)
        p.folder_cb.bind("<<ComboboxSelected>>", lambda e: (p.folder_cb.selection_clear(), build_table()))

        def resync():
            together = p.all_var.get()
            set_enabled(p.all_row, True)   # the global rows are the defaults too, so always editable
            if getattr(p, "table", None) is not None and p.table.winfo_exists():
                set_enabled(p.table, not together)
            for sync in p.reseed_syncs:
                sync()
        p.resync = resync
        p.collect = lambda: saved_playlists.tidy(p.data)
        fill_folders()
        build_table()
        p.loading = False
        self.after(200, rescan)   # each time the tab opens: names, folders and new playlists, fresh from JRiver

    def _save_saved_main(self, *_):
        p = getattr(self, "_main_saved", None)
        if p is None or p.loading or self._loading:
            return
        try:
            saved_playlists.set_main_settings(p.values())
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    # --- the Sources sections ---

    def _listenbrainz_row(self, p, box, r, key, notes):
        """The ListenBrainz algorithm dropdown for one section, with its notes behind a ?."""
        row = self._line(box, r, t("ListenBrainz algorithm"), pady=(10, 0))
        p.vars[key] = tk.StringVar(value=p.env.get(key, "alltime"))
        cb = TCombobox(row, textvariable=p.vars[key], values=[N_("alltime"), N_("recent")],
                          state="readonly", width=10)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", p.save)
        help_mark(row, t(notes)).pack(side="left", padx=(8, 0))
        return r + 1

    def _source_ticks(self, p, box, r, group, names, default, command, purpose, help_text=None,
                      lb_key=None, lb_notes=None):
        """
        The sources for one kind, across in one row, with an optional ? beside the first.
        lb_key: the ListenBrainz algorithm dropdown, on its line.
        """
        frame = tk.Frame(box)
        frame.grid(row=r, column=0, columnspan=6, sticky="w", pady=(2, 4))
        p.__dict__.setdefault("source_ticks", {})[group] = frame
        chosen = [x.strip().lower() for x in p.env.get(group, default).split(",") if x.strip()]
        p.vars[group] = {}
        for n, (code, label) in enumerate(names):
            line = tk.Frame(frame)
            line.pack(side="left", padx=(0, 14), pady=1)   # across in one row (Ben, 2 Nov 2026)
            v = tk.BooleanVar(value=code in chosen)
            p.vars[group][code] = v

            def ticked(command=command):
                self._sync_listenbrainz(p)
                command()
            tick = ttk.Checkbutton(line, text=label, variable=v, command=ticked,
                                   style="AI.Big.TCheckbutton" if code == "ai" else "Big.TCheckbutton")
            if code == "ai":   # magenta: uses AI credit
                ttk.Style(line).configure("AI.Big.TCheckbutton", font="S24.body",
                                          foreground=PALETTE["ai_purple"])
            tick.pack(side="left")
            self._source_boxes.append((tick, code, label, purpose))
            if help_text and n == 0:
                help_mark(line, help_text).pack(side="left", padx=(10, 0))
            if code == "listenbrainz" and lb_key:
                p.vars[lb_key] = tk.StringVar(value=p.env.get(lb_key, "alltime"))
                cb = TCombobox(line, textvariable=p.vars[lb_key], values=[N_("alltime"), N_("recent")],
                                  state="readonly", width=9)
                cb.pack(side="left", padx=(14, 0))
                cb.bind("<<ComboboxSelected>>", p.save)
                help_mark(line, t(lb_notes)).pack(side="left", padx=(8, 0))
                p.lb_cbs.append((v, cb))
        tabs.flow(frame, gap=14, within=box)   # across in one row, wrapping when the page is narrower
        return r + 1

    def _sync_listenbrainz(self, p):
        """Each ListenBrainz algorithm dropdown greys out while ListenBrainz is unticked."""
        for tick, cb in getattr(p, "lb_cbs", []):
            cb.state(["!disabled"] if tick.get() else ["disabled"])

    def _inner_circle_section(self, p, page, group):
        """Consensus for a matching config: On or Off, the circle's size, and how many lists must agree."""
        g = group.upper()
        what = t("artists") if group == "artists" else t("tracks")
        code = getattr(page, "filter_code", None)   # a row of the playlist's Filters section, not a section of its own
        on_key, size_key, agree_key = f"INNER_CIRCLE_{g}", f"INNER_CIRCLE_{g}_SIZE", f"INNER_CIRCLE_{g}_AGREE"
        p.vars[on_key] = tk.BooleanVar(value=p.env.get(on_key, "0").strip().lower() in engine.YES)
        if code:
            box = page
        else:
            box = section(page, self._by_kind(t("Consensus"), N_("Consensus for {kind}"), group), tour.note_for("Consensus"))
            box.refold = section_fold(box, lambda: bool(p.vars[on_key].get()))
            self._page_folds.append(box.refold)
        p.vars[size_key] = tk.StringVar(value=p.env.get(size_key, "3").strip() or "3")
        p.vars[agree_key] = tk.StringVar(value=p.env.get(agree_key, "2").strip() or "2")
        tick = ttk.Checkbutton(box, text=t("Consensus"), variable=p.vars[on_key], command=lambda: (sync(), p.save()))
        if not code:   # as a row, being there is being on
            tick.grid(row=0, column=0, columnspan=6, sticky="w")
        row = self._line(box, 1, t("Circle"), pady=(0 if code else 6, 0))
        size_cb = TCombobox(row, textvariable=p.vars[size_key], values=["3", "4", "5"], state="readonly", width=4)
        size_cb.pack(side="left")
        tk.Label(row, text=t("of the seed's closest {what}", what=what), fg=PALETTE["help_fg"], font=HELP_FONT).pack(
            side="left", padx=(8, 0))
        row = self._line(box, 2, t("Must agree"), pady=(4, 0))
        agree_cb = TCombobox(row, textvariable=p.vars[agree_key], values=["2", "3", "4", "5"], state="readonly", width=4)
        agree_cb.pack(side="left")
        tk.Label(row, text=t("of their lists"), fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left", padx=(8, 0))
        # the fallback: when the circle agrees on too little, the rest of the playlist is plain matching
        fb_key, min_key = f"INNER_CIRCLE_{g}_FALLBACK", f"INNER_CIRCLE_{g}_FALLBACK_MIN"
        p.vars[fb_key] = tk.BooleanVar(value=p.env.get(fb_key, "0").strip().lower() in engine.YES)
        p.vars[min_key] = tk.StringVar(value=p.env.get(min_key, "10").strip() or "10")
        row = tk.Frame(box)
        row.grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))
        fb_tick = ttk.Checkbutton(row, text=t("If Consensus finds fewer than"), variable=p.vars[fb_key],
                                  command=lambda: (sync(), p.save()))
        fb_tick.pack(side="left")
        fb_sb = tk.Spinbox(row, from_=1, to=100, textvariable=p.vars[min_key], width=3, command=p.save)
        fb_sb.pack(side="left", padx=(4, 4))
        p.vars[min_key].trace_add("write", p.save)
        plain = t("Artist Matching") if group == "artists" else t("Track Matching")
        tk.Label(row, text=t("tracks, finish the playlist with plain {kind}", kind=plain)).pack(side="left")
        help_mark(row, t("Off, a short Consensus stays short and the console says so (Drift fills in if it's on). "
                         "Ticked, when the circle agrees on fewer tracks than this, the rest of the playlist is found "
                         "the ordinary way, from the seed's own list, and the console says how many came from each."),
                  on=fb_tick)

        def sync(*_):
            size = int(p.vars[size_key].get() or 3)
            agree_cb.config(values=[str(n) for n in range(2, size + 1)])
            if int(p.vars[agree_key].get() or 2) > size:
                p.vars[agree_key].set(str(size))
            on = p.vars[on_key].get()
            for cb in (size_cb, agree_cb):
                cb.state(["!disabled"] if on else ["disabled"])
            fb_tick.state(["!disabled"] if on else ["disabled"])
            fb_sb.config(state="normal" if on and p.vars[fb_key].get() else "disabled")

        def size_changed(_e=None):
            size_cb.selection_clear()
            sync()
            p.save()
        size_cb.bind("<<ComboboxSelected>>", size_changed)
        agree_cb.bind("<<ComboboxSelected>>", lambda e: (agree_cb.selection_clear(), p.save()))
        sync()
        if code:
            self._filter_register(code, lambda: bool(p.vars[on_key].get()),
                                  lambda on: (p.vars[on_key].set(bool(on)), sync(), p.save()))

    def _by_kind(self, title, titled, group):
        """A section's title, with its config's kind when the playlist has more than one matching config."""
        if getattr(self, "_matching_configs", 0) > 1:
            return t(titled, kind=t(buttons.KIND_LABELS[group]))
        return title

    def _moderator_section(self, p, page, group):
        """A Moderator tick for one Play option, greyed out until the AI is set up."""
        code = getattr(page, "filter_code", None)   # a row of the playlist's Filters section, not a section of its own
        key = f"AI_MODERATOR_{group.upper()}"
        p.vars[key] = tk.StringVar(value=engine.moderator_settings(p.env.get)[group].title())
        if code:
            box = page
        else:
            box = section(page, self._by_kind(t("Moderator"), N_("Moderator for {kind}"), group), tour.note_for("Moderator"),
                          title_fg=PALETTE["ai_purple"])
            box.refold = section_fold(box, lambda: p.vars[key].get() != "Off")
            self._page_folds.append(box.refold)

        def chosen(*_):
            if p.vars[key].get() != "Off":
                warn_moderator_once(self)
            cb.selection_clear()
            p.save()
        row = self._line(box, 0, t("Level"), pady=(0, 0))
        cb = TCombobox(row, textvariable=p.vars[key], values=MODERATOR_CHOICES[1:] if code else MODERATOR_CHOICES,
                       state="readonly", width=max(9, max(len(t(c)) for c in MODERATOR_CHOICES) + 2))
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", chosen)
        help_mark(row, t(MODERATOR_LEVELS_HELP)).pack(side="left", padx=(8, 0))
        Tooltip(cb, t(NO_KEY_TEXT), when=lambda: not self._ai_set_up())
        p.moderator_boxes.append(cb)
        if code:
            def turn(on):
                p.vars[key].set("Balanced" if on else "Off")
                if on:
                    warn_moderator_once(self)
                p.save()
            self._filter_register(code, lambda: p.vars[key].get() != "Off", turn)

    def _fill_sources(self, tab, p, kind, where_=None, radio=False):
        """A config's Sources section, and its Consensus and Moderator in where_ (the whole-playlist frames under the configs)."""
        p.loading = True
        p.moderator_boxes = []
        pages = {kind: tab}   # an AI Playlist's tracks come from the AI, so it has no Sources page
        p.lb_cbs = []
        void = tk.Frame(tab)   # never gridded: a filter another source of the stack owns is built out of sight here

        def place_of(title, switch, group):
            """
            Where a whole-playlist section of this source goes: its place under the tabs when this source is the
            one the family belongs to (the first that has it, buttons.stack_owner), else out of sight, where its
            values stay whole and its save is left alone.
            """
            if not where_:
                return pages[group]
            if radio or p.button is None:
                return where_[title]
            owner = buttons.stack_owner(buttons.configs(p.button), switch)
            mine = owner in (None, getattr(p, "config_index", 0))
            if getattr(self, "_filter_host", None) is not None:   # a playlist's page: a row in its Filters section
                return self._filter_row({"Consensus": "consensus", "Moderator": "moderator"}[title]) if mine else void
            return where_[title] if mine else void

        def similar_changed():
            sync_agreement(p, "SIMILAR_SOURCES", "SIMILAR_MIN_AGREEMENT", "agree_cb", 5)
            p.save()

        def tracks_changed():
            sync_agreement(p, "SIMILAR_TRACK_SOURCES", "SIMILAR_TRACK_MIN_AGREEMENT", "track_agree_cb", 99)
            p.save()

        # --- Similar Artists ---
        if kind == "artists":
            box = section(pages["artists"], t("Sources") if radio else t("Source"), tour.note_for("Sources"))
            top = 0 if radio else self._source_bar(p, box)   # Radio's page has no Kind row and no Source list
            r = self._source_ticks(p, box, top if radio else top + 1, "SIMILAR_SOURCES",
                                   SOURCE_NAMES if radio else SIMILAR_SOURCE_NAMES,
                                   "lastfm", similar_changed, "similar")
            # How many sources must agree. Replaced the old on/off tick box; an old
            # on/off setting carries over (on -> 2, off -> Off).
            legacy_on = p.env.get("SIMILAR_REQUIRE_AGREEMENT", "1") in ("1", "true", "yes")
            start = p.env.get("SIMILAR_MIN_AGREEMENT", "").strip() or ("2" if legacy_on else "1")
            p.vars["SIMILAR_MIN_AGREEMENT"] = tk.StringVar(value="Off" if start in ("0", "1") else start)
            row = self._line(box, r, t("Must agree"), pady=(10, 0))
            p.agree_cb = TCombobox(row, textvariable=p.vars["SIMILAR_MIN_AGREEMENT"], state="readonly", width=6)
            p.agree_cb.pack(side="left")
            p.agree_cb.bind("<<ComboboxSelected>>", p.save)
            help_mark(row, t("How many sources must agree before an artist is picked. Higher means a smoother "
                           "playlist with fewer wildcards, but less chance of discovering something new. "
                           "Tip: try single sources on their own before blending.")).pack(side="left", padx=(8, 0))
            if not radio:
                self._source_choice(p, box, top, "SIMILAR_SOURCES", SIMILAR_SOURCE_NAMES, "similar", similar_changed,
                                    "artists", row)
            if not radio:   # Radio's rounds are a consensus already
                self._inner_circle_section(p, place_of("Consensus", "INNER_CIRCLE_{G}", "artists"), "artists")
            self._moderator_section(p, place_of("Moderator", "AI_MODERATOR_{G}", "artists"), "artists")

        # --- Similar Tracks: its own sources and agreement ---
        if kind == "tracks":
            box = section(pages["tracks"], t("Source"), tour.note_for("Sources"))
            top = self._source_bar(p, box)
            r = self._source_ticks(p, box, top + 1, "SIMILAR_TRACK_SOURCES", TRACK_SOURCE_NAMES, "lastfm,listenbrainz,youtube",
                                   tracks_changed, "similar")   # no alltime/recent box: Recent went (2 Dec 2026)
            start = p.env.get("SIMILAR_TRACK_MIN_AGREEMENT", "2").strip() or "2"
            p.vars["SIMILAR_TRACK_MIN_AGREEMENT"] = tk.StringVar(value="Off" if start in ("0", "1") else start)
            row = self._line(box, r, t("Must agree"), pady=(10, 0))
            p.track_agree_cb = TCombobox(row, textvariable=p.vars["SIMILAR_TRACK_MIN_AGREEMENT"],
                                            state="readonly", width=6)
            p.track_agree_cb.pack(side="left")
            p.track_agree_cb.bind("<<ComboboxSelected>>", p.save)
            help_mark(row, t("How many sources must agree on a track before it's used. If too few agreed tracks "
                           "are in your library, the agreement is relaxed a step at a time, and the log says so.")
                      ).pack(side="left", padx=(8, 0))
            self._source_choice(p, box, top, "SIMILAR_TRACK_SOURCES", TRACK_SOURCE_NAMES, "similar", tracks_changed,
                                "tracks", row)
            self._inner_circle_section(p, place_of("Consensus", "INNER_CIRCLE_{G}", "tracks"), "tracks")
            self._moderator_section(p, place_of("Moderator", "AI_MODERATOR_{G}", "tracks"), "tracks")

        # --- Artist's Top Tracks ---
        if kind == "top":
            box = section(pages["top"], t("Source"), tour.note_for("Sources"))
            top = self._source_bar(p, box)
            self._source_ticks(p, box, top + 1, "TOP_TRACK_SOURCES", TOP_SOURCE_NAMES, "deezer", p.save, "top")
            self._source_choice(p, box, top, "TOP_TRACK_SOURCES", TOP_SOURCE_NAMES, "top", p.save, "top", None)

        p.resync = lambda: (sync_agreement(p, "SIMILAR_SOURCES", "SIMILAR_MIN_AGREEMENT", "agree_cb", 5),
                            sync_agreement(p, "SIMILAR_TRACK_SOURCES", "SIMILAR_TRACK_MIN_AGREEMENT",
                                           "track_agree_cb", 99),
                            self._sync_moderator_box(p), self._sync_listenbrainz(p))
        p.resync()
        p.loading = False

    def _on_console_query_toggled(self):
        """Ticking Console Query asks first; with no AI set up, or on Ollama, it explains and stays off."""
        var = self.vars["CONSOLE_QUERY"]
        if var.get():
            if not self._ai_set_up():
                messagebox.showinfo(t("Console Query"), t(NO_KEY_TEXT), parent=self)
                var.set(False)
            elif self._ai_provider() == "ollama":
                messagebox.showinfo(t("Console Query"), t("Console Query isn't available with Ollama: it sends the "
                                    "console and 24bit7's manual, far more than a local model can hold."), parent=self)
                var.set(False)
            elif not messagebox.askyesno(t("Console Query"), t(CONSOLE_QUERY_WARNING), parent=self):
                var.set(False)
        self._save()

    def _ai_provider(self):
        """The provider chosen under Settings > Keys > AI (the saved one until that page is built)."""
        var = getattr(self, "ai_provider_var", None)
        return option_code(engine.AI_PROVIDERS, var.get()) if var is not None else engine.AI_PROVIDER

    def _ai_set_up(self):
        """True when the chosen provider has what it needs (its key, or Ollama's model), a key just typed included."""
        provider = self._ai_provider()
        var = self.vars.get(AI_FIELDS[provider][-1])
        typed = var.get().strip() if var is not None else ""
        return bool(typed) or (provider == engine.AI_PROVIDER and engine.ai_configured())

    def _sync_moderator_box(self, p):
        """Every Moderator tick is greyed out until the AI is set up (Settings > Keys)."""
        for tick in getattr(p, "moderator_boxes", []):
            tick.state(["!disabled"] if self._ai_set_up() else ["disabled"])

    # --- the Playlist sections ---

    def _fill_playlist(self, tab, p, kind, parts=None, where_=None):
        """
        A config's settings for its kind: the playlist itself, then Drift, Deep Cuts, Non-stop,
        Hidden Tracks, If All Else Fails and Run After Building, each in its own box. parts (English
        titles) says which boxes to show; the rest are built out of sight, so the page's values stay
        whole. where_ maps a title to the frame it goes in (the whole-playlist area under the configs).
        """
        p.loading = True
        void = tk.Frame(tab)   # never gridded: the boxes another config's block shows instead
        allowed = None if parts is None else {t(x) for x in parts}
        targets = {t(k): v for k, v in (where_ or {}).items()}
        p.drift = {}           # group -> (on, using, rounds, (dropdowns))
        p.drift_warn = {}      # group -> the Same as Settings > Sources note
        p.drift_src = {}       # group -> (mode, its row, the Custom Sources panel, {kind: frame})
        p.played_boxes = {}    # group -> its days box
        p.closer_sbs = {}      # GROUP -> its minutes box with its words, shown for Over Minutes
        p.nonstop_parts = {}   # GROUP -> (its choices, the song-count dropdown or None)
        pages = {kind: tab}
        nonstop_cfg = engine.nonstop_settings(p.env.get)
        closer_cfg = engine.closer_settings(p.env.get)
        where = {}     # the box being filled and its next row

        def fold_for(group, title):
            """Whether a whole-playlist section's thing is on, read live from the page's values (2 Nov 2026)."""
            G = group.upper()
            if title == t("Drift"):
                return lambda: bool(p.drift[group][0].get()) if group in p.drift else True
            if title == t("Deep Cuts"):
                return lambda: option_code(DEVICE_DEEP_CUTS, p.vars[f"DEEP_CUTS_{G}"].get()) != "off"
            if title == t("Non-stop"):
                return lambda: bool(p.vars[f"NONSTOP_{G}"].get())
            if title == t("Hidden Tracks"):
                return lambda: bool(p.vars[f"SKIP_LONG_CLOSERS_{G}"].get())
            if title == t("If All Else Fails"):
                return lambda: bool(p.vars[f"IF_ALL_ELSE_FAILS_{G}"].get())
            if title == t("Run After Building"):
                return lambda: bool(p.vars[f"RUN_AFTER_{G}"].get())
            return None

        fhost = getattr(self, "_filter_host", None) if p.button is not None and kind != buttons.RADIO else None

        def filter_parent(code):
            """
            Where a filter's controls go: its row in the playlist's Filters section when this source is the one
            the filter belongs to (the first that has it), a frame out of sight when another source is, and None
            on a page with no Filters rows (Radio's), where the filter stays where it always was.
            """
            if fhost is None:
                return None
            owner = buttons.stack_owner(buttons.configs(p.button), FILTER_SWITCH[code])
            return self._filter_row(code) if owner == getattr(p, "config_index", 0) else tk.Frame(void)

        def begin(group, title, help_text=None):
            where["finished"] = False   # True once it's a part of The Finished Playlist
            if allowed is not None and title not in allowed:
                parent = void
            else:
                parent = targets.get(title) or pages[group]
            if fhost is not None and title == t("Deep Cuts"):   # a filter: a row in the Filters section, or out of sight
                where["box"], where["r"] = (self._filter_row("deep") if parent is not void else tk.Frame(void)), 0
                return
            if fhost is not None and title in (t("Non-stop"), t("Drift")) and parent is not void:
                # The Finished Playlist (2 Dec 2026): a stack's total, Order, If It Comes Up Short (Drift), then
                # When This Playlist Ends (Non-stop, asked as a question)
                where["box"], where["r"] = finished("ends" if title == t("Non-stop") else "drift"), 0
                where["finished"] = True
                return
            if fhost is not None and title in (t("Hidden Tracks"), t("If All Else Fails"), t("Run After Building")) \
                    and parent is not void:   # More Options holds plain rows, nothing folding inside it (Ben, 2 Dec 2026)
                row = tk.Frame(parent)
                row.grid(row=0, column=0, sticky="ew", pady=(0, 6))
                row.grid_columnconfigure(3, weight=1)
                row.section_title = _english().get(title, title)
                where["box"], where["r"] = row, 0
                return
            where["box"], where["r"] = section(parent, title, help_text, fold=fold_for(group, title)), 0
            self._page_folds.append(where["box"].refold)

        def finished(part):
            """
            The Finished Playlist section, made once for the page under the sources, and its part: "order",
            "drift" (If It Comes Up Short) or "ends" (When This Playlist Ends), each a frame in that order.
            """
            have = getattr(self, "_finished", None)
            if not have or not have["box"].winfo_exists():
                box = section(targets.get(t("Non-stop")) or pages[kind], t("The Finished Playlist"), tour.note_for("Non-stop"))
                total = tk.Label(box, text=self._stack_total(p.button), fg=PALETTE["help_fg"], anchor="w")
                self._stack_total_label = total
                if total.cget("text"):
                    total.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
                have = self._finished = {"box": box}
                for n, name in enumerate(("order", "drift", "ends"), start=1):
                    frame = tk.Frame(box)
                    frame.grid(row=n, column=0, columnspan=6, sticky="ew")
                    have[name] = frame
            return have[part]

        def place(widget, pady=4):
            """Puts a label-less row (a tick box and friends) across the box."""
            widget.grid(row=where["r"], column=0, columnspan=3, sticky="w", pady=pady)
            where["r"] += 1

        review = {"same": {}, "boxes": {}, "frames": {}}   # a standard button: Review Mode's own figures
        review_fg = "#f28c28" if engine.THEME == "dark" else "#a85400"   # Review Mode's orange, as on the Play tab
        seed_fg = tabs.seed_colour("dark" if engine.THEME == "dark" else "light")   # Playing Now's colour, as on the Play tab
        p.seed_boxes = {}   # "current" / "pn" / "review_current" / "review_pn" -> {key: its number box}
        ROW_PAD = 7   # a little more room between rows than other pages: four columns are a lot to scan

        def spin(label, key, default, lo, hi, help_text=None):
            box, r = where["box"], where["r"]
            tk.Label(box, text=label, anchor="w").grid(row=r, column=0, sticky="w", pady=ROW_PAD)
            var = tk.StringVar(value=p.env.get(key, default))
            p.vars[key] = var
            cell = tk.Frame(box)   # the control with its ? right beside it
            cell.grid(row=r, column=1, sticky="w", padx=(12, 0))
            sb = tk.Spinbox(cell, from_=lo, to=hi, textvariable=var, width=6, command=p.save)
            sb.pack(side="left")
            if help_text:
                help_mark(cell, help_text).pack(side="left", padx=(8, 0))
            var.trace_add("write", p.save)
            where["r"] += 1
            return var, sb

        def label_row(label, help_text=None):
            """A row title with nothing under Current Track (a Playing Now-only row). Returns its grid row."""
            box, r = where["box"], where["r"]
            title = tk.Label(box, text=label, anchor="w")
            title.grid(row=r, column=0, sticky="w", pady=ROW_PAD)
            if help_text:
                help_mark(box, help_text, on=title)
            where["r"] += 1
            return r

        def choice(label, key, default, values, help_text=None, note=None):
            box, r = where["box"], where["r"]
            tk.Label(box, text=label, anchor="w").grid(row=r, column=0, sticky="w", pady=ROW_PAD)
            p.vars[key] = tk.StringVar(value=p.env.get(key, default))
            cell = tk.Frame(box)
            cell.grid(row=r, column=1, columnspan=4, sticky="w", padx=(12, 0))
            cb = TCombobox(cell, textvariable=p.vars[key], values=values, state="readonly", width=12)
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", p.save)
            if help_text:
                help_mark(cell, help_text).pack(side="left", padx=(8, 0))
            if note and p.columns:
                tk.Label(cell, text=note, fg=PALETTE["help_fg"]).pack(side="left", padx=(10, 0))
            where["r"] += 1

        def order(key, default, values, help_text):
            """
            Order (2 Dec 2026): a row of The Finished Playlist on a playlist of one source; a stack comes out
            shuffled, so there it's kept out of sight. Radio's page and the like keep it where it was.
            """
            held = (where["box"], where["r"])
            if fhost is not None:
                stacked = len(buttons.configs(p.button)) > 1
                where["box"], where["r"] = (tk.Frame(void) if stacked or allowed is not None and t("Non-stop") not in allowed
                                            else finished("order")), 0
            choice(t("Order"), key, default, values, help_text)
            if fhost is not None:
                where["box"], where["r"] = held

        def variety():
            """
            Variety (2 Dec 2026): a filter you add on Track Matching, a different pick each build. Being there is
            being on (yes); Remove sets it back to no. On a page with no Filters rows it's the old Yes or No row.
            """
            key = "SIMILAR_TRACK_VARIETY"
            mine = filter_parent("variety")
            if mine is None:
                choice(t("Variety"), key, "no", [N_("yes"), N_("no")], t(VARIETY_HELP))
                return
            var = p.vars[key] = tk.StringVar(value=(p.env.get(key) or "no").strip().lower())
            row = tk.Frame(mine)
            words = tk.Label(row, text=t("Picked at random from twice as many matches, the closest the most likely."),
                             fg=PALETTE["help_fg"])
            words.pack(side="left")
            help_mark(row, t(VARIETY_HELP), on=words).pack(side="left", padx=(8, 0))
            row.pack(anchor="w")
            if getattr(mine, "filter_code", None):
                self._filter_register("variety", lambda: var.get() in ("yes", "1", "true"),
                                      lambda on: (var.set("yes" if on else "no"), p.save()))

        def pn_line():
            """
            Whether the page has a Playing Now line (Ben, 3 Dec 2026): every playlist and every source of a stack,
            as each keeps its own figures; not a device's playlist, as voice always seeds from the current track.
            """
            return p.columns if p.button is None else not p.button.get("device")

        def pn_store():
            return "env" if p.button is None else "config"   # a playlist's own; the old Settings page kept .env's

        def seed_line(label, colour, parts, store="config", pady=(8, 0), note=None):
            """
            One line of Playlist Selection (Ben, 2 Nov 2026): the label on its own line, then the sentence with
            its boxes in it. parts: text, (key, default, lo, hi) for a number box, or ("tick", key, default) for
            a tick that greys the box after it. store: "config" saves into the config (p.vars and p.save); "env"
            straight to .env; "review" to .env as REVIEW_<key>.
            Returns {key: its box}.
            """
            box = where["box"]
            title = tk.Label(box, text=label, font=LABEL_FONT, fg=colour, anchor="w")
            title.grid(row=where["r"], column=0, columnspan=6, sticky="w", pady=pady)
            if note:
                help_mark(box, note, on=title)
            where["r"] += 1
            row = tk.Frame(box)
            row.grid(row=where["r"], column=0, columnspan=6, sticky="w", padx=(14, 0), pady=(2, 2))
            where["r"] += 1
            boxes = {}
            made = []        # (part, widget, var) in order, for Select From Hits' wording
            pending = None   # a tick waiting for the box it greys

            def env_var(skey, key, default, as_bool=False):
                raw = read_env().get(skey, "").strip()
                if not raw and store == "review":
                    raw = read_env().get(key, "").strip()
                if not raw:
                    raw = p.env.get(key, default)
                last = {"v": None}

                def changed(v, k, as_bool=as_bool):   # written to .env only when it really changed (a Spinbox re-sets its var)
                    value = ("1" if v.get() else "0") if as_bool else v.get().strip()
                    if value != last["v"]:
                        last["v"] = value
                        write_env({k: value})
                if as_bool:
                    v = tk.BooleanVar(value=str(raw).strip().lower() in ("1", "true", "yes"))
                    last["v"] = "1" if v.get() else "0"
                else:
                    v = tk.StringVar(value=str(raw))
                    last["v"] = str(raw).strip()
                v.trace_add("write", lambda *a, k=skey, v=v: changed(v, k))
                return v
            for part in parts:
                if isinstance(part, str):
                    word = tk.Label(row, text=part)
                    word.pack(side="left", padx=(0, 4))
                    made.append((part, word, None))
                    continue
                if part[0] == "tick":
                    _kind, key, default = part
                    if store == "config":
                        var = tk.BooleanVar(value=p.env.get(key, default) in ("1", "true", "yes"))
                        p.vars[key] = var
                        var.trace_add("write", lambda *a: p.save())
                    else:
                        var = env_var(key if store == "env" else f"REVIEW_{key}", key, default, as_bool=True)
                    tick = ttk.Checkbutton(row, variable=var)
                    tick.pack(side="left", padx=(0, 2))
                    boxes[key] = tick
                    pending = var
                    continue
                key, default, lo, hi = part
                if store == "config":
                    var = tk.StringVar(value=p.env.get(key, default))
                    p.vars[key] = var
                    sb = tk.Spinbox(row, from_=lo, to=hi, textvariable=var, width=3, command=p.save)
                    var.trace_add("write", p.save)
                else:
                    var = env_var(key if store == "env" else f"REVIEW_{key}", key, default)
                    sb = tk.Spinbox(row, from_=lo, to=hi, textvariable=var, width=3)
                sb.pack(side="left", padx=(0, 4))
                boxes[key] = sb
                made.append((part, sb, var))
                if pending is not None:
                    def follow(sb=sb, var=pending):
                        sb.config(state="normal" if var.get() else "disabled")
                    pending.trace_add("write", lambda *a, f=follow: f())
                    follow()
                    pending = None
            tabs.flow(row, within=box)   # the sentence wraps like a paragraph when the page is narrower than it
            top_words = t("of each artist's top")
            for i, (part, word, _var) in enumerate(made):   # "pick [5] of each artist's top [7] tracks": Select
                if part == top_words and 0 < i < len(made) - 2:   # From Hits rewords it (25 Nov 2026)
                    p.hit_lines = [h for h in getattr(p, "hit_lines", []) if h["row"].winfo_exists()]
                    p.hit_lines.append({"row": row, "top": word, "pool": made[i + 1][1], "tracks": made[i + 2][1],
                                        "pick": made[i - 1][2], "pick_box": made[i - 1][1]})
            return boxes

        def review_block(group, lines):
            """
            Review Mode uses the same settings (Ben, 3 Nov 2026), under Skip tracks on every kind that reviews, on
            the standard playlist: ticked to start; unticked, an orange-edged box opens with Review Mode's own
            lines (label, parts), saved as REVIEW_ keys. Saved as REVIEW_SAME_<GROUP> (and _PN for the matching
            kinds), as before.
            """
            if not p.columns:
                return
            G = group.upper()
            keys = (f"REVIEW_SAME_{G}", f"REVIEW_SAME_{G}_PN") if group in ("artists", "tracks") else (f"REVIEW_SAME_{G}",)
            same = all(read_env().get(k, "1").strip().lower() not in ("0", "false", "no") for k in keys)
            var = tk.BooleanVar(value=same)
            review["same"][group] = var
            held = (where["box"], where["r"])
            if fhost is not None and targets.get(t("Review Mode")) is not None:   # in More Options (2 Dec 2026)
                where["box"], where["r"] = targets[t("Review Mode")], 0
            box = where["box"]
            tick = ttk.Checkbutton(box, text=t("Review Mode uses the same settings"), variable=var)
            tick.grid(row=where["r"], column=0, columnspan=6, sticky="w", pady=(8, 0))
            where["r"] += 1
            help_mark(box, t("In Review Mode you're choosing from a list, so a shortlist is often better than a full "
                             "playlist. Untick it and Review Mode gets its own figures for this config; everything else "
                             "here (sources, Drift, hidden tracks) is shared. Standard playlist only, as voice builds "
                             "never review."), on=tick)
            frame = tk.Frame(box, highlightthickness=1, highlightbackground=review_fg, highlightcolor=review_fg, padx=8, pady=4)
            frame.grid(row=where["r"], column=0, columnspan=6, sticky="w", pady=(4, 2))
            where["r"] += 1
            outer_box, outer_r = where["box"], where["r"]
            where["box"], where["r"] = frame, 0
            for n, (name, label, parts) in enumerate(lines):
                p.seed_boxes[name] = seed_line(label, review_fg, parts, store="review", pady=(2 if n == 0 else 6, 0))
            where["box"], where["r"] = outer_box, outer_r

            def sync(*_):
                on = var.get()
                write_env({k: "1" if on else "0" for k in keys})
                frame.grid_remove() if on else frame.grid()
            var.trace_add("write", sync)
            frame.grid_remove() if same else frame.grid()
            if held[0] is not box:
                where["box"], where["r"] = held
            review["frames"][group] = (var, frame)
            self._review_vars = review   # {"same": {group: tick}, "frames": {group: (tick, box)}}

        def adaptive(key="ADAPTIVE_ARTISTS"):
            """Most Played (Ben, 12 Nov 2026, as Use Adaptive Selections; renamed 23 Nov): the pick shrinks to an
            artist's widely played songs. On by default for Similar Artists and Radio; off for Artist's Top Tracks
            (ADAPTIVE_TOP), where Top N is then up to N of them.
            Select From Hits since 25 Nov 2026: a click-through (Off, ↓, ↕) at the end of the first Playlist
            Selection sentence, which it rewords, with every other "of each artist's top" line on the page:
            "pick [5] of each artist's hits, fewer if they have fewer, up to 8 if they have plenty." Artist's Top
            Tracks, with no such sentence, has it on a row of its own."""
            default = engine.ADAPTIVE_PICK if key == "ADAPTIVE_ARTISTS" else engine.ADAPTIVE_TOP
            var = p.vars[key] = tk.StringVar(value=engine.hits_mode(p.env.get(key, default)))
            lines = [h for h in getattr(p, "hit_lines", []) if h["row"].winfo_exists()]
            mine = filter_parent("hits")
            if mine is not None:
                # Adaptive Selections, a row in the Filters section (1 Dec 2026): a drop-down since 2 Dec 2026 (Ben: the
                # sentence never changes; the numbers it adapts turn teal while it's on, so the page doesn't jump)
                host = tk.Frame(mine)
                labels = {"down": t(HITS_CHOICES["down"]), "both": t(HITS_CHOICES["both"])}
                shown = tk.StringVar(value=labels["both" if var.get() == "both" else "down"])
                button = TCombobox(host, textvariable=shown, state="readonly",
                                   width=max(30, max(len(x) for x in labels.values()) + 2),   # German runs longer
                                   values=list(labels.values()))
                button.pack(side="left")
                note = tk.Label(host, text="", fg=seed_fg)
                note.pack(side="left", padx=(10, 0))

                def picked(_e=None):
                    var.set(next(c for c, label in labels.items() if label == shown.get()))
                    button.selection_clear()
                    p.save()
                button.bind("<<ComboboxSelected>>", picked)

                def colour(*_a):
                    """The numbers it runs, teal while it's on (the pick and the pool on each line; Top Tracks' Limit To)."""
                    on = var.get() != "off"
                    boxes = []
                    for h in [h for h in getattr(p, "hit_lines", []) if h["row"].winfo_exists()]:
                        boxes += [h.get("pick_box"), h["pool"]]
                    if key != "ADAPTIVE_ARTISTS" and getattr(p, "top_count_sb", None) is not None:
                        boxes.append(p.top_count_sb)
                    for b in boxes:
                        if b is not None and b.winfo_exists():
                            b.config(fg=seed_fg if on else PALETTE["text"])
                    if on:
                        shown.set(labels["both" if var.get() == "both" else "down"])
                    live = [b for b in boxes if b is not None and b.winfo_exists()]   # none on a Deezer Radio page
                    note.config(text=t("It runs the numbers in this colour above.") if on and live else "",
                                fg=seed_fg)

                def need():
                    """Greyed without the ListenBrainz token, saying why in amber whatever else the note says."""
                    if not button.winfo_exists():
                        return False
                    missing = self._hits_missing()
                    button.config(state="disabled" if missing else "readonly")
                    if missing:
                        note.config(text=t(tabs.HITS_NEEDS), fg=PALETTE["amber"])
                    else:
                        colour()
                var.trace_add("write", lambda *_a: need())
                colour()
                self._hits_watch(need)
                host.pack(anchor="w")
                if getattr(mine, "filter_code", None):
                    self._filter_register("hits", lambda: var.get() != "off",
                                          lambda on: (var.set("down" if on else "off"), p.save()))
                help_mark(host, t(tabs.HITS_NOTE), on=button)
                p.adaptive_tick = button
                return
            elif key == "ADAPTIVE_ARTISTS" and lines:
                host = lines[0]["row"]
                button = tabs.hits_button(host, var, command=p.save)
                button.place(x=0, y=0)
                button.bind("<Configure>", lambda e, r=host: r.reflow(), add="+")
            else:
                host = tk.Frame(where["box"])
                button = tabs.hits_button(host, var, command=p.save)
                button.pack(side="left")
                place(host, pady=(8, 0))
            help_mark(host, t(tabs.HITS_NOTE), on=button)
            p.adaptive_tick = button

            def need(button=button):
                """Greyed without the ListenBrainz token, its hover note saying why."""
                if not button.winfo_exists():
                    return False
                missing = self._hits_missing()
                button.config(state="disabled" if missing else "normal")
                tip = getattr(button, "_tooltip", None)
                if tip is not None:
                    tip.text = t(tabs.HITS_NEEDS) if missing else t(tabs.HITS_NOTE)
            self._hits_watch(need)
            if key != "ADAPTIVE_ARTISTS":
                return

            def reword(*_a):
                """Each line's words for the setting, the pool's box and "tracks" hidden while it's on."""
                value = var.get()
                for h in [h for h in getattr(p, "hit_lines", []) if h["row"].winfo_exists()]:
                    try:
                        pick = int(h["pick"].get()) if h["pick"] is not None else 0
                    except (ValueError, tk.TclError):
                        pick = 0
                    if value == "off":
                        h["top"].config(text=t("of each artist's top"))
                    elif value == "down":
                        h["top"].config(text=t("of each artist's hits, fewer if they have fewer."))
                    else:
                        h["top"].config(text=t("of each artist's hits, fewer if they have fewer, up to {count} if "
                                               "they have plenty.", count=engine.hits_cap(max(pick, 1), "both")))
                    for w in (h["pool"], h["tracks"]):
                        if value == "off" and not w.winfo_manager():
                            w.place(x=0, y=0)
                        elif value != "off" and w.winfo_manager():
                            w.place_forget()
                    if h["pick"] is not None and not h.get("traced"):
                        h["traced"] = True
                        h["pick"].trace_add("write", reword)
                    if hasattr(h["row"], "reflow"):
                        h["row"].reflow()
            var.trace_add("write", reword)
            pending = {"id": None}

            def later():
                pending["id"] = None
                try:
                    reword()
                except tk.TclError:
                    pass   # the page went before the window updated
            pending["id"] = button.after_idle(later)   # once the page's other lines (Review Mode's) are built

            def gone(_e):
                if pending["id"]:
                    try:
                        button.after_cancel(pending["id"])
                    except tk.TclError:
                        pass
                    pending["id"] = None
            button.bind("<Destroy>", gone, add="+")

        def recent(group):
            """Skip tracks played in the last [n] days (1 by default), with its ?."""
            name = f"SKIP_PLAYED_{group.upper()}"
            main_on, main_days = engine.SKIP_PLAYED[group]
            p.vars[name] = tk.BooleanVar(value=p.env.get(name, "1" if main_on else "0") in ("1", "true", "yes"))
            p.vars[f"{name}_DAYS"] = tk.StringVar(value=p.env.get(f"{name}_DAYS", str(main_days)))
            mine = filter_parent("skip")
            row = tk.Frame(where["box"] if mine is None else mine)

            def toggled():
                sync_played(p)
                p.save()
            if mine is None:
                ttk.Checkbutton(row, text=t("Skip tracks played in the last"), variable=p.vars[name],
                                command=toggled).pack(side="left")
            else:   # a row in the Filters section: being there is being on
                tk.Label(row, text=t("in the last")).pack(side="left")
            days = tk.Spinbox(row, from_=1, to=365, textvariable=p.vars[f"{name}_DAYS"], width=4, command=p.save)
            days.pack(side="left", padx=(6, 6))
            tk.Label(row, text=t("days")).pack(side="left")
            help_mark(row, t("Leaves out anything JRiver has played within that many days, using its Last "
                           "Played date. The seed track is never left out. JRiver's library is re-read every "
                           "half hour, so a track played in the last few minutes may still get in. Drift, if "
                           "it's on, fills any gaps this leaves.")).pack(side="left", padx=(8, 0))
            p.vars[f"{name}_DAYS"].trace_add("write", p.save)
            p.played_boxes[group] = days
            if mine is None:
                place(row, pady=(8, 4))
            else:
                row.pack(anchor="w")
                if getattr(mine, "filter_code", None):
                    self._filter_register("skip", lambda: bool(p.vars[name].get()),
                                          lambda on: (p.vars[name].set(bool(on)), toggled()))

        def tempo(group):
            """Match Tempo (Ben, 5 Nov 2026): Off, Prefer or Strict."""
            key = f"MATCH_TEMPO_{group.upper()}"
            value = (p.env.get(key) or "off").strip().lower()
            value = value if value in dict(TEMPO_CHOICES) else "off"
            p.vars[key] = tk.StringVar(value=value)
            mine = filter_parent("tempo")
            row = tk.Frame(where["box"] if mine is None else mine)
            title = tk.Label(row, text=t("Match Tempo") if mine is None else t("Level"))
            title.pack(side="left")
            labels = {code: t(label) for code, label in TEMPO_CHOICES}
            shown = tk.StringVar(value=labels[value if mine is None or value != "off" else "prefer"])
            cb = TCombobox(row, textvariable=shown, state="readonly", width=8,   # as a row, being there is being on
                           values=[label for code, label in labels.items() if mine is None or code != "off"])
            cb.pack(side="left", padx=(8, 0))

            def chosen(_e=None):
                p.vars[key].set(next(c for c, label in labels.items() if label == shown.get()))
                cb.selection_clear()
                p.save()
            cb.bind("<<ComboboxSelected>>", chosen)
            help_mark(row, t(TEMPO_HELP), on=title).pack(side="left", padx=(8, 0))
            p.tempo_choice = cb
            if mine is None:
                place(row, pady=(4, 4))
            else:
                row.pack(anchor="w")
                if getattr(mine, "filter_code", None):
                    def turn(on):
                        p.vars[key].set("prefer" if on else "off")
                        shown.set(labels["prefer"])
                        p.save()
                    self._filter_register("tempo", lambda: p.vars[key].get() != "off", turn)

        def same_genre(group):
            """Same Genre (Ben, 3 Dec 2026): a filter row, Only the Seed's Genre or The Seed's Genre or Family."""
            if fhost is None:
                return   # Radio's page: its stations are genres already
            key = f"SAME_GENRE_{group.upper()}"
            value = (p.env.get(key) or "off").strip().lower()
            value = value if value in dict(GENRE_CHOICES) else "off"
            p.vars[key] = tk.StringVar(value=value)
            mine = filter_parent("genre")
            row = tk.Frame(mine)
            labels = {code: t(label) for code, label in GENRE_CHOICES if code != "off"}
            shown = tk.StringVar(value=labels[value if value != "off" else "family"])
            cb = TCombobox(row, textvariable=shown, state="readonly", values=list(labels.values()),
                           width=max(len(x) for x in labels.values()) + 1)
            cb.pack(side="left")

            def chosen(_e=None):
                p.vars[key].set(next(c for c, label in labels.items() if label == shown.get()))
                cb.selection_clear()
                p.save()
            cb.bind("<<ComboboxSelected>>", chosen)
            help_mark(row, t(GENRE_HELP)).pack(side="left", padx=(8, 0))
            link = tk.Label(row, text=t("Genre Families"), fg=PALETTE["button_fg"], font=HELP_FONT, cursor="hand2")
            link.pack(side="left", padx=(12, 0))
            link.bind("<Button-1>", lambda e: self._open_families())
            p.genre_choice = cb
            row.pack(anchor="w")
            if getattr(mine, "filter_code", None):
                def turn(on):   # added as The Seed's Genre or Family: with no families yet, that's the seed's genre
                    p.vars[key].set("family" if on else "off")
                    shown.set(labels["family"])
                    p.save()
                self._filter_register("genre", lambda: p.vars[key].get() != "off", turn)

        def drift(group):
            """The Drift section: its tick box, then Drift using and Rounds."""
            note = tour.note_for("Drift")
            if group == "vibe":
                note = t("Tops the playlist up from your music sources (Last.fm and the others you've ticked), "
                        "not the AI, unless Drift using is set to AI. AI asks again with your description, "
                        "leaving out what's already been found or tried, and uses a little AI credit "
                        "each round (none with Ollama).")
            begin(group, t("Drift"), note)
            box = where["box"]
            cfg = drift_values(p.env, group)
            on = tk.BooleanVar(value=cfg["on"])
            using = tk.StringVar(value=option_label(drift_using_options(group), cfg["using"]))
            rounds = tk.StringVar(value=str(cfg["rounds"]))

            def toggled():
                sync_drift(p)
                p.save()
            # One dropdown: Off, Keep It Tight or Spread. on and DRIFT_<G>_FROM follow it.
            name = f"DRIFT_{group.upper()}"
            frm = "close" if p.env.get(f"{name}_FROM", "spread").strip().lower() == "close" else "spread"
            p.vars[f"{name}_FROM"] = tk.StringVar(value=frm)
            short = where.get("finished")   # The Finished Playlist asks it as a question (Ben, 2 Dec 2026)
            opts = SHORT_OPTIONS if short else DRIFT_MODE_OPTIONS
            drift_mode_var = tk.StringVar(value=option_label(opts, frm if cfg["on"] else "off"))
            top = tk.Frame(box)
            if short:
                question = tk.Label(top, text=t("If It Comes Up Short"), font=LABEL_FONT)
                question.pack(side="left")
                help_mark(top, note + "\n\n" + t(DRIFT_MODE_HELP), on=question)   # the Drift section's note, and its choices
            else:
                tk.Label(top, text=t("Drift")).pack(side="left")
            drift_mode_cb = TCombobox(top, textvariable=drift_mode_var, state="readonly", width=24 if short else 14,
                                         values=[s for _, s in opts])
            drift_mode_cb.pack(side="left", padx=(10 if short else 6, 0))

            def mode_chosen(_e=None, cb=drift_mode_cb, var=drift_mode_var, key=f"{name}_FROM", on=on):
                cb.selection_clear()
                code = option_code(opts, var.get())
                on.set(code != "off")
                if code != "off":
                    p.vars[key].set(code)
                toggled()
            drift_mode_cb.bind("<<ComboboxSelected>>", mode_chosen)
            if not short:
                help_mark(top, t(DRIFT_MODE_HELP)).pack(side="left", padx=(8, 0))
            place(top, pady=(0, 4))
            if not hasattr(p, "drift_modes"):
                p.drift_modes = {}
            p.drift_modes[group] = drift_mode_var
            row = tk.Frame(box)
            tk.Label(row, text=t("Drift using")).pack(side="left")
            choices = drift_using_options(group)
            using_cb = TCombobox(row, textvariable=using, values=[shown for _, shown in choices],
                                    state="readonly", width=max(22 if group == "vibe" else 14,
                                                                max(len(t(shown)) for _, shown in choices) + 1))
            using_cb.pack(side="left", padx=(6, 18))
            tk.Label(row, text=t("Rounds")).pack(side="left")
            rounds_cb = TCombobox(row, textvariable=rounds, values=[str(n) for n in range(1, 7)],
                                     state="readonly", width=3)
            rounds_cb.pack(side="left", padx=(6, 0))
            for cb in (using_cb, rounds_cb):
                cb.bind("<<ComboboxSelected>>", p.save)
            place(row, pady=(0, 4))
            drift_mod_cb = None
            if group != "vibe":   # AI Playlist has its own, below
                dm_row = tk.Frame(box)
                tk.Label(dm_row, text=t("Moderator on Drift tracks"), fg=PALETTE["ai_purple"]).pack(side="left")
                p.vars[f"{name}_MODERATOR"] = tk.StringVar(value=option_label(
                    DRIFT_MODERATOR_OPTIONS, p.env.get(f"{name}_MODERATOR", "same").strip().lower()))
                drift_mod_cb = TCombobox(dm_row, textvariable=p.vars[f"{name}_MODERATOR"],
                                            values=[s for _, s in DRIFT_MODERATOR_OPTIONS], state="readonly",
                                            width=14)
                drift_mod_cb.pack(side="left", padx=(6, 0))

                def dm_chosen(e, cb=drift_mod_cb, key=f"{name}_MODERATOR"):
                    cb.selection_clear()
                    if option_code(DRIFT_MODERATOR_OPTIONS, p.vars[key].get()) not in ("same", "off"):
                        warn_moderator_once(self)
                    p.save()
                drift_mod_cb.bind("<<ComboboxSelected>>", dm_chosen)
                help_mark(dm_row, t("Checks the tracks each Drift round adds. Same as build uses the Moderator level of the build itself; a stronger level here checks Drift harder than the first round. When most of what one seed brought in is off course, the rest of it goes too and Drift doesn't seed from that chain again.") + "\n" + t(MODERATOR_LEVELS_HELP)).pack(side="left", padx=(8, 0))
                Tooltip(drift_mod_cb, t(NO_KEY_TEXT), when=lambda: not self._ai_set_up())
                place(dm_row, pady=(0, 4))
            # Drift sources: the same as Settings > Sources, or Custom Sources of its own
            name = f"DRIFT_{group.upper()}"
            mode = tk.StringVar(value=option_label(
                DRIFT_SOURCE_MODES, p.env.get(f"{name}_SOURCES_MODE", "same").strip().lower()))
            p.vars[f"{name}_SOURCES_MODE"] = mode
            mode_row = tk.Frame(box)
            tk.Label(mode_row, text=t("Drift sources")).pack(side="left")
            mode_cb = TCombobox(mode_row, textvariable=mode, values=[s for _, s in DRIFT_SOURCE_MODES],
                                   state="readonly", width=26)
            mode_cb.pack(side="left", padx=(6, 0))
            help_mark(mode_row, t(DRIFT_SOURCES_HELP)).pack(side="left", padx=(8, 0))
            place(mode_row, pady=(0, 4))
            if group in ("artists", "tracks"):   # an empty build is only picked up with Custom Sources
                warn = tk.Label(box, text=t(DRIFT_SAME_WARNING), fg=PALETTE["text_secondary"], font=HELP_FONT,
                                wraplength=scaled(box, 440), justify="left")
                place(warn, pady=(0, 4))
                warn.grid_configure(padx=(16, 0))
                follow_width(warn, box, minimum=440)
                p.drift_warn[group] = warn
            panel = tk.Frame(box)
            frames = {}
            for kind, names, agree_values, main in (
                    ("ARTIST", DRIFT_ARTIST_SOURCE_NAMES, [N_("Off"), "2", "3", "4"],
                     [c for c in engine.SIMILAR_SOURCES if c != "ai"]),
                    ("TRACK", [s for s in TRACK_SOURCE_NAMES if s[0] != "ai"], [N_("Off"), "2", "3"],
                     [c for c in engine.SIMILAR_TRACK_SOURCES if c != "ai"])):
                frame = tk.Frame(panel)
                tk.Label(frame, text=t("Similar artists from") if kind == "ARTIST" else t("Similar tracks from"),
                         fg=PALETTE["text_secondary"]).pack(anchor="w")
                ticks = tk.Frame(frame)
                ticks.pack(anchor="w", pady=(2, 2))
                saved = p.env.get(f"{name}_{kind}_SOURCES", "")
                chosen = ([x.strip().lower() for x in saved.split(",") if x.strip()] if saved.strip()
                          else list(main))   # nothing saved yet: start from Settings > Sources
                p.vars[f"{name}_{kind}_SOURCES"] = {}
                for code, label in names:
                    var = tk.BooleanVar(value=code in chosen)
                    p.vars[f"{name}_{kind}_SOURCES"][code] = var
                    ttk.Checkbutton(ticks, text=label, variable=var, command=p.save).pack(side="left", padx=(0, 12))
                agree_row = tk.Frame(frame)
                agree_row.pack(anchor="w", pady=(2, 0))
                tk.Label(agree_row, text=t("Sources that must agree")).pack(side="left")
                start = p.env.get(f"{name}_{kind}_AGREE", "1").strip() or "1"
                agree = tk.StringVar(value="Off" if start in ("0", "1") else start)
                p.vars[f"{name}_{kind}_AGREE"] = agree
                agree_cb = TCombobox(agree_row, textvariable=agree, values=agree_values, state="readonly",
                                        width=6)
                agree_cb.pack(side="left", padx=(6, 0))
                agree_cb.bind("<<ComboboxSelected>>", p.save)
                help_mark(agree_row, t("How many of the ticked sources must agree before Drift uses a suggestion. "
                                     "It can't be more than the sources that answer.")).pack(side="left", padx=(8, 0))
                frames[kind] = frame
            place(panel, pady=(0, 4))
            panel.grid_configure(padx=(16, 0))
            p.drift[group] = (on, using, rounds, tuple(cb for cb in (using_cb, rounds_cb, mode_cb, drift_mod_cb)
                                                                if cb is not None))
            p.drift_src[group] = (mode, mode_row, panel, frames)
            if short:   # its rows show only while it drifts (sync_drift)
                if not hasattr(p, "drift_hide"):
                    p.drift_hide = {}
                p.drift_hide[group] = ([w for w in (row, dm_row if group != "vibe" else None) if w is not None],
                                       [w for w in (mode_row, panel, p.drift_warn.get(group)) if w is not None])

            def sources_changed(*_):
                mode_cb.selection_clear()
                sync_drift(p)
                p.save()
            mode_cb.bind("<<ComboboxSelected>>", sources_changed)
            using_cb.bind("<<ComboboxSelected>>", lambda e: sync_drift(p), add="+")
            if group == "vibe":   # AI Playlist: a Moderator for what Drift adds from the sources
                mod_row = tk.Frame(box)
                tk.Label(mod_row, text=t("Moderator on Drift tracks"), fg=PALETTE["ai_purple"]).pack(side="left")
                p.vars["AI_MODERATOR_VIBE"] = tk.StringVar(
                    value=engine.moderator_settings(p.env.get)["vibe"].title())
                mod_cb = TCombobox(mod_row, textvariable=p.vars["AI_MODERATOR_VIBE"], values=MODERATOR_CHOICES,
                                      state="readonly", width=9)
                mod_cb.pack(side="left", padx=(6, 0))

                def mod_chosen(*_):
                    if p.vars["AI_MODERATOR_VIBE"].get() != "Off":
                        warn_moderator_once(self)
                    mod_cb.selection_clear()
                    p.save()
                mod_cb.bind("<<ComboboxSelected>>", mod_chosen)
                using_cb.bind("<<ComboboxSelected>>", lambda e: sync_drift(p), add="+")
                help_mark(mod_row, t("Checks the tracks Drift adds from similar artists or similar tracks against your description, and removes any that clash. The AI's own picks are never checked. Only works when Drift is on and not using the AI.") + "\n" + t(MODERATOR_LEVELS_HELP)).pack(side="left", padx=(8, 0))
                Tooltip(mod_cb, t(NO_KEY_TEXT), when=lambda: not self._ai_set_up())
                place(mod_row, pady=(0, 4))
                p.vibe_mod_cb = mod_cb
                if short:
                    p.drift_hide[group][0].append(mod_row)

        def deep_cuts(group):
            """The Deep Cuts section: the switch (Off, Spaced or Shuffled) and how much to top up by."""
            g = group.upper()
            try:
                share = min(100, max(10, int(p.env.get(f"DEEP_CUTS_{g}_SHARE") or 10) // 10 * 10))
            except ValueError:
                share = 10
            begin(group, t("Deep Cuts"), tour.note_for("Deep Cuts"))
            row = tk.Frame(where["box"])
            mode = (p.env.get(f"DEEP_CUTS_{g}") or "off").strip().lower()
            as_row = getattr(where["box"], "filter_code", None) == "deep"   # a row in the Filters section
            if not as_row:
                tk.Label(row, text=t("Deep Cuts")).pack(side="left")
            p.vars[f"DEEP_CUTS_{g}"] = tk.StringVar(
                value=option_label(DEVICE_DEEP_CUTS, mode if mode in engine.DEEP_CUT_MODES else "off"))
            mode_cb = TCombobox(row, textvariable=p.vars[f"DEEP_CUTS_{g}"], state="readonly", width=12,
                                values=[shown for code, shown in DEVICE_DEEP_CUTS if not as_row or code != "off"])
            mode_cb.pack(side="left", padx=(6, 24))
            title = tk.Label(row, text=t("Add Deep Cuts by"))
            title.pack(side="left")
            Tooltip(title, t("How many deep cuts, as a share of the playlist, added on top of it: 10% of "
                           "30 tracks adds 3; 100% adds as many again, an even mix."))
            p.vars[f"DEEP_CUTS_{g}_SHARE"] = tk.StringVar(value=str(share))
            share_sb = tk.Spinbox(row, from_=10, to=100, increment=10, width=5, state="readonly",
                                  textvariable=p.vars[f"DEEP_CUTS_{g}_SHARE"], command=p.save)
            share_sb.pack(side="left", padx=(6, 0))
            tk.Label(row, text="%").pack(side="left", padx=(2, 0))
            if mode_cb is not None:
                def chosen(_e=None, cb=mode_cb, sb=share_sb, key=f"DEEP_CUTS_{g}"):
                    cb.selection_clear()
                    off = option_code(DEVICE_DEEP_CUTS, p.vars[key].get()) == "off"
                    sb.config(state="disabled" if off else "readonly")
                mode_cb.bind("<<ComboboxSelected>>", lambda e: (chosen(), p.save()))
                chosen()
            place(row, pady=(0, 4))
            if as_row:
                def turn(on, key=f"DEEP_CUTS_{g}"):
                    p.vars[key].set(option_label(DEVICE_DEEP_CUTS, "spaced" if on else "off"))
                    chosen()
                    p.save()
                self._filter_register("deep", lambda key=f"DEEP_CUTS_{g}": option_code(DEVICE_DEEP_CUTS, p.vars[key].get()) != "off", turn)

        def nonstop(group):
            """The Non-stop section: its tick box, then how this option's playlists carry on."""
            g, cfg = group.upper(), nonstop_cfg[group]
            begin(group, t("Non-stop"), tour.note_for("Non-stop"))
            box = where["box"]
            p.vars[f"NONSTOP_{g}"] = tk.BooleanVar(value=cfg["on"])
            p.vars[f"NONSTOP_{g}_MODE"] = tk.StringVar(value=cfg.get("mode", "journey"))

            def toggled():
                sync_nonstop(p)
                p.save()
            # One dropdown: Off, Keep It Tight or Wander
            ends = fhost is not None   # a playlist's page asks it as a question: When This Playlist Ends
            opts = ENDS_OPTIONS if ends else NONSTOP_MODE_OPTIONS
            ns_var = tk.StringVar(value=option_label(opts, cfg.get("mode", "journey") if cfg["on"] else "off"))
            top_row = tk.Frame(box)
            if ends:
                tk.Label(top_row, text=t("When This Playlist Ends"), font=LABEL_FONT).pack(side="left")
            else:
                tk.Label(top_row, text=t("Non-stop")).pack(side="left")
            ns_cb = TCombobox(top_row, textvariable=ns_var, values=[s for _, s in opts],
                                 state="readonly", width=24)
            ns_cb.pack(side="left", padx=(10 if ends else 6, 0))
            p.ends_choice = ns_cb

            def ns_chosen(_e=None, cb=ns_cb, var=ns_var, g=g):
                cb.selection_clear()
                code = option_code(opts, var.get())
                p.vars[f"NONSTOP_{g}"].set(code != "off")
                if code != "off":
                    p.vars[f"NONSTOP_{g}_MODE"].set(code)
                toggled()
            ns_cb.bind("<<ComboboxSelected>>", ns_chosen)
            help_mark(top_row, t(NONSTOP_MODE_HELP)).pack(side="left", padx=(8, 0))
            place(top_row, pady=(0, 2))
            if not hasattr(p, "nonstop_modes"):
                p.nonstop_modes = {}
            p.nonstop_modes[g] = ns_var
            body = tk.Frame(box)
            place(body, pady=(0, 4))
            rows = {"r": 0}

            def option(label, key, options, current, help_text):
                r = rows["r"]
                tk.Label(body, text=label, anchor="w").grid(row=r, column=0, sticky="w", pady=4)
                p.vars[key] = tk.StringVar(value=option_label(options, current))
                cell = tk.Frame(body)
                cell.grid(row=r, column=1, sticky="w", padx=(12, 0))
                cb = TCombobox(cell, textvariable=p.vars[key], values=[shown for _, shown in options],
                                  state="readonly", width=22)
                cb.pack(side="left")
                cb.bind("<<ComboboxSelected>>", p.save)
                help_mark(cell, help_text).pack(side="left", padx=(8, 0))
                rows["r"] += 1
                return cb

            rest_cb = None
            if group == "top":
                row = tk.Frame(body)
                row.grid(row=rows["r"], column=0, columnspan=2, sticky="w", pady=(2, 4))
                rows["r"] += 1
                p.vars["NONSTOP_TOP_REST"] = tk.BooleanVar(
                    value=p.env.get("NONSTOP_TOP_REST", "1") in ("1", "true", "yes"))
                count = p.env.get("NONSTOP_TOP_REST_COUNT", "20").strip()
                p.vars["NONSTOP_TOP_REST_COUNT"] = tk.StringVar(
                    value="Unlimited" if count.lower() == "unlimited" else count)

                def rest_toggled():
                    sync_nonstop(p)
                    p.save()
                ttk.Checkbutton(row, text=t("First, the rest of the artist, up to"),
                                variable=p.vars["NONSTOP_TOP_REST"], command=rest_toggled).pack(side="left")
                rest_cb = TCombobox(row, textvariable=p.vars["NONSTOP_TOP_REST_COUNT"],
                                       values=["10", "20", "30", "50", "100", N_("Unlimited")],
                                       state="readonly", width=10)
                rest_cb.pack(side="left", padx=(6, 6))
                rest_cb.bind("<<ComboboxSelected>>", p.save)
                tk.Label(row, text=t("songs")).pack(side="left")
                help_mark(row, t("When the top tracks finish, the artist's other songs in your library play "
                               "next, shuffled. After that, their most popular track seeds a new playlist. "
                               "Unticked, it goes straight to the new playlist.")).pack(side="left", padx=(8, 0))
            if group == "vibe":
                option(t("Continues with"), "NONSTOP_VIBE_WITH", NONSTOP_WITH_OPTIONS, cfg["with"],
                       t("More from the AI asks the AI again with the original description (a little "
                       "AI credit each time, none with Ollama). Similar artists or Similar tracks carry on "
                       "from the "
                       "music, with no credit used."))
            else:
                option(t("Then play using") if group == "top" else t("Play using"), f"NONSTOP_{g}_USING",
                       NONSTOP_USING_OPTIONS, cfg["using"], t("What Non-stop builds with each time it adds more."))
            reseed_cb = option(t("Reseed from"), f"NONSTOP_{g}_RESEED", NONSTOP_RESEED_OPTIONS, cfg["reseed"],
                               t("For Wander. Last track: each time Non-stop adds more, it follows on from where "
                               "the music has got to, so it wanders as the evening goes on.\nSecond track: each "
                               "time Non-stop adds more, it seeds from the first pick after the original seed, so it stays closer to "
                               "how it started. Keep It Tight doesn't use this."))
            p.nonstop_parts[g] = (body, rest_cb)
            if ends:
                if not hasattr(p, "nonstop_hide"):
                    p.nonstop_hide = set()
                p.nonstop_hide.add(g)
            if not hasattr(p, "nonstop_reseed"):
                p.nonstop_reseed = {}
            p.nonstop_reseed[g] = reseed_cb

        def hidden(group):
            """The Hidden Tracks section for one Play option."""
            g = group.upper()
            mode, minutes = closer_cfg[group]
            begin(group, t("Hidden Tracks"), tour.note_for("Hidden Tracks"))
            row = tk.Frame(where["box"])
            # one drop-down (Ben, 13 Nov 2026): Listen for Them scans a long closer and cuts it where its hidden
            # track's silence starts (hidden.py); Over Minutes is the old rule, every closer over the minutes left out
            tk.Label(row, text=t("Hidden Tracks"), anchor="w").pack(side="left")
            p.vars[f"SKIP_LONG_CLOSERS_{g}"] = tk.StringVar(value=option_label(CLOSER_MODE_OPTIONS, mode))
            cb = TCombobox(row, textvariable=p.vars[f"SKIP_LONG_CLOSERS_{g}"],
                           values=[shown for _, shown in CLOSER_MODE_OPTIONS], state="readonly", width=16)
            cb.pack(side="left", padx=(12, 0))
            cell = tk.Frame(row)
            p.vars[f"LONG_CLOSER_MINUTES_{g}"] = tk.StringVar(value=str(minutes))
            sb = tk.Spinbox(cell, from_=3, to=30, textvariable=p.vars[f"LONG_CLOSER_MINUTES_{g}"], width=3,
                            command=p.save)
            sb.pack(side="left")
            tk.Label(cell, text=t("minutes: leave out an album's last track longer than this")).pack(
                side="left", padx=(6, 0))
            p.vars[f"LONG_CLOSER_MINUTES_{g}"].trace_add("write", p.save)
            p.closer_sbs[g] = cell
            help_mark(row, t(tour.SECTION_NOTES["Hidden Tracks"])).pack(side="right", padx=(8, 0))

            def picked(_e=None):
                sync_long_closers(p)
                p.save()
            cb.bind("<<ComboboxSelected>>", picked)
            sync_long_closers(p)
            place(row)

        def fallback(group):
            """The If All Else Fails section: when a build finds nothing, shuffle, run a file or play a playlist."""
            key = f"IF_ALL_ELSE_FAILS_{group.upper()}"
            begin(group, t("If All Else Fails"), tour.note_for("If All Else Fails"))
            p.vars[key] = tk.BooleanVar(value=str(p.env.get(key, "0")).strip().lower() in ("1", "true", "yes"))
            mode = tk.StringVar(value=option_label(FALLBACK_MODE_OPTIONS,
                                                   p.env.get(f"{key}_MODE", "shuffle").strip().lower()))
            p.vars[f"{key}_MODE"] = mode
            for part in ("PATH", "PLAYLIST", "PLAYLIST_NAME"):
                p.vars[f"{key}_{part}"] = tk.StringVar(value=p.env.get(f"{key}_{part}", ""))
            shown = tk.StringVar(value=p.vars[f"{key}_PLAYLIST_NAME"].get() or t(NO_PLAYLIST))
            row = tk.Frame(where["box"])
            ttk.Checkbutton(row, text=t("If nothing is found"), variable=p.vars[key],
                            command=lambda: changed()).pack(side="left")
            mode_cb = TCombobox(row, textvariable=mode, values=[s for _, s in FALLBACK_MODE_OPTIONS],
                                   state="readonly", width=14)
            mode_cb.pack(side="left", padx=(8, 0))
            help_mark(row, t(FALLBACK_HELP)).pack(side="left", padx=(8, 0))
            place(row)
            file_row = tk.Frame(where["box"])
            entry = tk.Entry(file_row, textvariable=p.vars[f"{key}_PATH"], width=48)
            entry.pack(side="left", padx=(0, 4))
            entry.bind("<FocusOut>", p.save)

            def browse():
                path = filedialog.askopenfilename(
                    parent=self, title=t("If All Else Fails"),
                    filetypes=[(t("Programs and scripts"), "*.bat *.cmd *.exe *.ps1 *.py *.pyw"), (t("All files"), "*.*")])
                if path:
                    p.vars[f"{key}_PATH"].set(os.path.normpath(path))
                    p.save()
            ttk.Button(file_row, text=t("Browse..."), command=browse).pack(side="left")
            place(file_row, pady=(0, 4))
            file_row.grid_configure(padx=(16, 0))
            list_row = tk.Frame(where["box"])
            tk.Label(list_row, textvariable=shown).pack(side="left", padx=(0, 8))

            def picked(item):
                p.vars[f"{key}_PLAYLIST"].set(str(item["ID"]))
                p.vars[f"{key}_PLAYLIST_NAME"].set(item["Name"])
                shown.set(item["Name"])
                p.save()
            ttk.Button(list_row, text=t("Choose..."), command=lambda: choose_playlist(self, picked)).pack(side="left")
            place(list_row, pady=(0, 4))
            list_row.grid_configure(padx=(16, 0))
            if "FALLBACK_SPOKEN" not in p.vars:   # one setting, shown in each playlist type's section
                p.vars["FALLBACK_SPOKEN"] = tk.BooleanVar(
                    value=str(p.env.get("FALLBACK_SPOKEN", "0")).strip().lower() in ("1", "true", "yes"))
            spoken_row = tk.Frame(where["box"])
            spoken_tick = ttk.Checkbutton(spoken_row, text=t("Say why in the room first"),
                                          variable=p.vars["FALLBACK_SPOKEN"], command=lambda: p.save())
            spoken_tick.pack(side="left")
            help_mark(spoken_row, t(SPOKEN_HELP)).pack(side="left", padx=(8, 0))
            place(spoken_row, pady=(0, 4))
            spoken_row.grid_configure(padx=(16, 0))

            def sync():
                on, code = p.vars[key].get(), option_code(FALLBACK_MODE_OPTIONS, mode.get())
                mode_cb.config(state="readonly" if on else "disabled")
                spoken_tick.config(state="normal" if on else "disabled")
                file_row.grid() if on and code == "file" else file_row.grid_remove()
                list_row.grid() if on and code == "playlist" else list_row.grid_remove()

            def changed(*_):
                mode_cb.selection_clear()
                sync()
                p.save()
            mode_cb.bind("<<ComboboxSelected>>", changed)
            sync()

        def run_after(group):
            """The Run After Building section: a file to run once the playlist is in JRiver."""
            key = f"RUN_AFTER_{group.upper()}"
            begin(group, t("Run After Building"), tour.note_for("Run After Building"))
            p.vars[key] = tk.BooleanVar(value=p.env.get(key, "0") in ("1", "true", "yes"))
            p.vars[f"{key}_PATH"] = tk.StringVar(value=p.env.get(f"{key}_PATH", ""))
            row = tk.Frame(where["box"])
            ttk.Checkbutton(row, text=t("Run this file after building"), variable=p.vars[key],
                            command=p.save).pack(side="left")
            entry = tk.Entry(row, textvariable=p.vars[f"{key}_PATH"], width=48)
            entry.pack(side="left", padx=(8, 4))
            entry.bind("<FocusOut>", p.save)

            def browse():
                path = filedialog.askopenfilename(
                    parent=self, title=t("Run after building"),
                    filetypes=[(t("Programs and scripts"), "*.bat *.cmd *.exe *.ps1 *.py *.pyw"), (t("All files"), "*.*")])
                if path:
                    p.vars[f"{key}_PATH"].set(os.path.normpath(path))
                    p.vars[key].set(True)
                    p.save()
            ttk.Button(row, text=t("Browse..."), command=browse).pack(side="left")
            help_mark(row, t("Runs the file once the playlist is in JRiver, added playlists included, and only "
                           "if the build worked. It runs in the background and isn't told anything about the "
                           "playlist. A .bat, .exe, PowerShell or Python script all work. It doesn't run "
                           "when Non-stop adds more.")).pack(side="left", padx=(8, 0))
            place(row)

        # --- Similar Artists ---
        if kind == "artists":
            begin("artists", t("Playlist Selection"), tour.note_for("Playlist Selection"))
            codes = source_codes(p.env.get("SIMILAR_SOURCES", ""))
            radio = fhost is not None and codes == [engine.DEEZER_RADIO]
            cap = artist_cap(codes)
            if radio:
                # Deezer Radio alone (B6, 2 Dec 2026): it gives songs, not artists, so its sentence is a number of
                # tracks and at most so many by one artist; the build's own keys, so nothing moves when it's changed
                current = [("tick", "SIMILAR_ARTIST_TRACK_LIMIT", "1"), t("Limit To"),
                           ("SIMILAR_ARTIST_TRACK_COUNT", str(engine.DEEZER_RADIO_TRACKS), 5, engine.DEEZER_RADIO_MOST),
                           t("tracks from the seed artist's radio, at most"), ("TRACKS_PER_ARTIST_PICK", "3", 1, 20),
                           t("by one artist")]
                pn = [("tick", "PN_SIMILAR_ARTIST_TRACK_LIMIT", "1"), t("Limit To"),
                      ("PN_SIMILAR_ARTIST_TRACK_COUNT", str(engine.DEEZER_RADIO_TRACKS), 5, engine.DEEZER_RADIO_MOST),
                      t("tracks, sample"),
                      ("PN_SAMPLE_ARTISTS", "5", 1, 20), t("artists from Playing Now, at most"),
                      ("PN_TRACKS_PER_ARTIST_PICK", "3", 1, 20), t("by one artist")]
            else:
                current = [("tick", "SIMILAR_ARTIST_TRACK_LIMIT", "1"), t("Limit To"), ("SIMILAR_ARTIST_TRACK_COUNT", "30", 5, 100),
                           t("tracks, from"), ("SIMILAR_ARTIST_LIMIT", "20", 1, cap), t("artists, pick"),
                           ("TRACKS_PER_ARTIST_PICK", "3", 1, 20), t("of each artist's top"), ("TRACKS_PER_ARTIST_POOL", "5", 1, 20),
                           t("tracks")]
                pn = [("tick", "PN_SIMILAR_ARTIST_TRACK_LIMIT", "1"), t("Limit To"), ("PN_SIMILAR_ARTIST_TRACK_COUNT", "30", 5, 100),
                      t("tracks, sample"), ("PN_SAMPLE_ARTISTS", "5", 1, 20), t("artists from Playing Now, take"),
                      ("PN_ARTISTS_PER_SAMPLE", "4", 1, min(20, cap)), t("similar artists each, pick"),
                      ("PN_TRACKS_PER_ARTIST_PICK", "3", 1, 20), t("of each artist's top"), ("PN_TRACKS_PER_ARTIST_POOL", "5", 1, 20),
                      t("tracks")]
            p.seed_boxes["current"] = seed_line(t("When Seed is Current Track"), PALETTE["text"], current, pady=(0, 0),
                                                note=t(RADIO_LINE_HELP) if radio else
                                                t(LIMIT_HELP) + "\n\n" + t("Top tracks come from your Top-track sources (Last.fm, "
                                                "Deezer and so on), for the seed artist and each similar artist. Picking fewer than the "
                                                "top (say 3 of 5) means the same seed gives a different playlist each run, as the pick "
                                                "is random. An artist only counts once it gives a track from your library; one that "
                                                "doesn't is skipped and the next one down the sources' lists is read instead."))
            p.pick_sb = p.seed_boxes["current"]["TRACKS_PER_ARTIST_PICK"]
            if not radio:
                p.vars["TRACKS_PER_ARTIST_POOL"].trace_add("write", lambda *a: sync_pick_limit(p))
            if pn_line():
                p.seed_boxes["pn"] = seed_line(t("When Seed is Playing Now"), seed_fg, pn, store=pn_store(),
                                               note=t(RADIO_PN_HELP) if radio else
                                               t("The Play tab's Seed set to Playing Now: a few artists are picked at "
                                                 "random from the whole list, and each in turn brings its own share of "
                                                 "similar artists, so the results are usually broader than Current "
                                                 "Track. Tracks already in Playing Now are left out."))
            adaptive()
            recent("artists")
            tempo("artists")
            same_genre("artists")
            review_block("artists", [("review_current", t("When Seed is Current Track"), current),
                                  ("review_pn", t("When Seed is Playing Now"), pn)])
            drift("artists")
            deep_cuts("artists")
            nonstop("artists")
            hidden("artists")
            fallback("artists")
            run_after("artists")
            if fhost is not None:   # once Review Mode's lines are built too, so their caps follow
                self._source_shape(p, radio)

        # --- Radio: each round's pick, Skip played, Deep Cuts; the rest built out of sight so the values stay whole
        if kind == buttons.RADIO:
            pages["artists"] = tab
            begin("artists", t("Playlist Selection"), tour.note_for("Playlist Selection"))
            each = [t("Pick"), ("TRACKS_PER_ARTIST_PICK", "3", 1, 20), t("of each artist's top"),
                    ("TRACKS_PER_ARTIST_POOL", "5", 1, 20), t("tracks")]
            p.seed_boxes["current"] = seed_line(t("Each Round"), PALETTE["text"], each, pady=(0, 0),
                                                note=t("Each round takes a few of the station's best-known artists and the "
                                                       "artists their lists agree on. For each of those, this many of "
                                                       "their top tracks that you own, picked at random from that many "
                                                       "of their best known. The well-known artists themselves give "
                                                       "two of their best-known songs."))
            p.pick_sb = p.seed_boxes["current"]["TRACKS_PER_ARTIST_PICK"]
            p.vars["TRACKS_PER_ARTIST_POOL"].trace_add("write", lambda *a: sync_pick_limit(p))
            adaptive()
            recent("artists")
            tempo("artists")   # near the BPM of the pillar song that starts each round (1 Dec 2026)
            deep_cuts("artists")
            nonstop("artists")
            hidden("artists")
            run_after("artists")

        # --- Similar Tracks ---
        if kind == "tracks":
            begin("tracks", t("Playlist Selection"), tour.note_for("Playlist Selection"))
            # the same words as Artist Matching's (Ben, 2 Dec 2026: one config shape, our defaults make the kinds)
            current = [t("Limit To"), ("SIMILAR_TRACK_COUNT", "30", 5, 100), t("tracks like the seed track, at most"),
                       ("SIMILAR_TRACK_PER_ARTIST", "3", 1, 20), t("by one artist")]
            pn = [t("Sample"), ("PN_SAMPLE_TRACKS", "5", 1, 20), t("tracks from Playing Now, take"), ("PN_TRACKS_PER_SAMPLE", "6", 1, 50),
                  t("similar tracks each, at most"), ("PN_SIMILAR_TRACK_PER_ARTIST", "3", 1, 20), t("by one artist")]
            p.seed_boxes["current"] = seed_line(t("When Seed is Current Track"), PALETTE["text"], current, pady=(0, 0),
                                                note=t(TARGET_HELP) + "\n\n" + t("At most: includes the seed artist. Under Playing "
                                                                                 "Now it counts across the whole new list."))
            if pn_line():
                p.seed_boxes["pn"] = seed_line(t("When Seed is Playing Now"), seed_fg, pn, store=pn_store(),
                                               note=t("The Play tab's Seed set to Playing Now: a few tracks are picked at random "
                                                      "from the whole list, each from a different artist while there are artists "
                                                      "left, and each in turn finds its share of similar tracks."))
            variety()   # a filter you add (2 Dec 2026), its own row under the sentence before
            order("SIMILAR_TRACK_ORDER", "shuffled", [N_("shuffled"), N_("similar first")],
                  t("Similar first keeps the order the sources agreed on, strongest matches first. Under Playing "
                    "Now, each sampled track's best match comes first, then each one's second best, and so on. "
                    "Shuffled mixes them up."))
            recent("tracks")
            tempo("tracks")
            same_genre("tracks")
            review_block("tracks", [("review_current", t("When Seed is Current Track"), current),
                                  ("review_pn", t("When Seed is Playing Now"), pn)])
            drift("tracks")
            deep_cuts("tracks")
            nonstop("tracks")
            hidden("tracks")
            fallback("tracks")
            run_after("tracks")

        # --- Artist's Top Tracks ---
        if kind == "top":
            begin("top", t("Playlist Selection"), tour.note_for("Playlist Selection"))
            # a sentence like the other kinds' (2 Dec 2026; "Number of tracks (1-20)" and Order rows before)
            p.seed_boxes["current"] = seed_line(t("From the Seed's Artist"), PALETTE["text"],
                                                [t("Limit To"), ("TOP_TRACKS_COUNT", "10", 1, 20), t("of the artist's top tracks")],
                                                pady=(0, 0), note=t(TOP_TARGET_HELP))
            p.top_count_sb = p.seed_boxes["current"]["TOP_TRACKS_COUNT"]
            order("TOP_TRACKS_ORDER", "popular", [N_("popular"), N_("reverse"), N_("random")],
                  t("popular: most played first\nreverse: least played first\nrandom: shuffled"))
            adaptive("ADAPTIVE_TOP")
            recent("top")
            review_block("top", [("review_current", t("Review Mode"), [t("Number of tracks"), ("TOP_TRACKS_COUNT", "10", 1, 20)])])
            nonstop("top")
            hidden("top")
            fallback("top")
            run_after("top")

        # --- Vibe Playlist ---
        if kind == "vibe":
            begin("vibe", t("Playlist Selection"), tour.note_for("Playlist Selection"))
            spin(t("Number of tracks"), "VIBE_TRACK_COUNT", "20", 5, 100, t(TARGET_HELP))
            spin(t("Most tracks per artist"), "VIBE_PER_ARTIST", "3", 1, 20,
                 t("The AI often suggests several songs by one artist. Once an artist has this many, the rest "
                   "of theirs are left out and the other suggestions fill the playlist. Drift keeps to it too."))
            recent("vibe")
            drift("vibe")
            deep_cuts("vibe")
            nonstop("vibe")
            hidden("vibe")
            fallback("vibe")
            run_after("vibe")

        p.resync = lambda: (sync_pick_limit(p), sync_drift(p), sync_long_closers(p), sync_played(p),
                            sync_nonstop(p))
        p.resync()
        p.loading = False
        self._refold_page()   # the sections read their state now the values are in

    def _build_keys(self, nb):
        tab = self._scroll_tab(nb, N_("Keys"))
        box = section(tab, t("Keys and passwords"))
        r = 0
        for key in (k for k in KEY_FIELDS if k not in AI_KEY_FIELDS):
            self._key_row(box, r, key)
            r += 1
            if key == "TIDAL_CLIENT_SECRET":   # the Tidal account sits under its two keys
                self._tidal_account_row(box, r)
                r += 1

        # --- AI: the provider and what it needs, in its own box, with what the AI has used under it ---
        box = section(tab, "AI",
                      t("Which AI 24bit7's AI features use, and the tokens they have used since you last "
                      "cleared the count, with an estimated cost. Providers bill by tokens, and output tokens "
                      "cost several times more than input. Answers reused from the cache cost nothing and "
                      "aren't counted. Your provider's own console has your actual bill. Anthropic is the "
                      "one fully tested; OpenAI, Google Gemini and Ollama should work, and reports on how "
                      "they do are welcome."),
                      title_fg=PALETTE["ai_purple"])
        self._build_ai_provider(box)
        use = tk.Frame(box)
        use.grid(row=2, column=0, columnspan=4, sticky="w", pady=(10, 0))
        use_title = tk.Label(use, text=t("Use AI"), font=LABEL_FONT, fg=PALETTE["ai_purple"])
        use_title.pack(side="left", padx=(0, 12))
        help_mark(use, t("Off pauses everything that spends AI credits, without removing your key: AI Playlist, "
                       "the Moderator, the AI as a source, Drift using the AI, Console Query and Assess Tone "
                       "all stand down, and the console says so once per build. Switch back On and every "
                       "setting is as you left it. Part of Profiles, so a No AI profile is one Load away."),
                  on=use_title)
        self.use_ai_var = tk.StringVar(value="Off" if self.env.get("USE_AI", "1").strip().lower()
                                       in ("0", "false", "no", "off") else "On")
        for choice in (N_("On"), N_("Off")):
            ttk.Radiobutton(use, text=t(choice), value=choice, variable=self.use_ai_var,
                            command=self._use_ai_changed).pack(side="left", padx=(0, 10))
        usage = tk.Frame(box)
        usage.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        tk.Label(usage, text=t("AI Usage"), font=LABEL_FONT, fg=PALETTE["ai_purple"]).grid(row=0, column=0, sticky="w")
        self.usage_total = tk.Label(usage, text="", anchor="w", justify="left")
        self.usage_total.grid(row=1, column=0, sticky="w", pady=(4, 8))
        self._wrap_to_width(usage, [self.usage_total])
        self.usage_table = tk.Frame(usage)
        self.usage_table.grid(row=2, column=0, sticky="w")
        buttons = tk.Frame(usage)
        buttons.grid(row=3, column=0, sticky="w", pady=(10, 0))
        tk.Button(buttons, text=t("Clear"), width=8, command=self._usage_clear).pack(side="left")
        tk.Button(buttons, text=t("Query"), width=8, command=self._usage_query).pack(side="left", padx=(8, 0))
        self.usage_note = tk.Label(buttons, text="", fg=PALETTE["help_fg"], font=HELP_FONT)
        self.usage_note.pack(side="left", padx=(12, 0))
        show = tk.Frame(usage)
        show.grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.usage_np_var = tk.BooleanVar(value=self.env.get("AI_USAGE_NOW_PLAYING", "0") == "1")
        ttk.Checkbutton(show, text=t("Show in Now Playing"), variable=self.usage_np_var,
                        command=self._usage_np_toggled).pack(side="left")
        tk.Label(show, text=t("as")).pack(side="left", padx=(12, 6))
        unit = self.env.get("AI_USAGE_NP_UNIT", "dollars").strip().lower()
        self.usage_unit_var = tk.StringVar(value="Tokens" if unit == "tokens" else "Dollars")
        unit_cb = TCombobox(show, textvariable=self.usage_unit_var, values=[N_("Dollars"), N_("Tokens")],
                               state="readonly", width=9)
        unit_cb.pack(side="left")
        unit_cb.bind("<<ComboboxSelected>>", lambda e: (unit_cb.selection_clear(), self._usage_unit_chosen()))
        help_mark(show, t("Clicking the total in Now Playing also switches between dollars and tokens.")).pack(
            side="left", padx=(8, 0))

        tk.Label(usage, text=t("Guide"), font=LABEL_FONT, fg=PALETTE["ai_purple"]).grid(
            row=5, column=0, sticky="w", pady=(18, 0))
        self.usage_dollar = tk.Label(usage, text="", anchor="w", justify="left")
        self.usage_dollar.grid(row=6, column=0, sticky="w", pady=(4, 8))
        self.usage_guide = tk.Frame(usage)
        self.usage_guide.grid(row=7, column=0, sticky="w")
        self.usage_legend = tk.Label(usage, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self.usage_legend.grid(row=8, column=0, sticky="w", pady=(6, 0))
        rates = self.usage_rates = tk.Label(usage, text=ai_usage.rates_line(), fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w",
                         justify="left")
        rates.grid(row=9, column=0, sticky="w", pady=(10, 0))
        self._wrap_to_width(usage, [self.usage_dollar, rates])
        link = self.usage_link = tk.Label(usage, text="", fg=PALETTE.get("link", PALETTE["section_fg"]),
                                          cursor="hand2", font=("Segoe UI", 9, "underline"))
        link.grid(row=10, column=0, sticky="w", pady=(2, 0))
        link.bind("<Button-1>", lambda e: ai_usage.pricing_page(self._ai_provider()) and
                  webbrowser.open_new_tab(ai_usage.pricing_page(self._ai_provider())))
        self._sync_pricing_note()
        tab.bind("<<Shown>>", lambda e: self._fill_usage(), add="+")
        self._fill_usage()

    def _build_ai_provider(self, box):
        """The Provider dropdown, and under it the chosen provider's key (or Ollama's address and model)."""
        purple = PALETTE["ai_purple"]
        row = tk.Frame(box)
        row.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        title = tk.Label(row, text=t("Provider"), font=LABEL_FONT, fg=purple)
        title.pack(side="left", padx=(0, 12))
        self.ai_provider_var = tk.StringVar(value=option_label(engine.AI_PROVIDERS, engine.AI_PROVIDER))
        cb = TCombobox(row, textvariable=self.ai_provider_var, state="readonly", width=18,
                          values=[name for _, name in engine.AI_PROVIDERS])
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: (cb.selection_clear(), self._ai_provider_chosen()))
        help_mark(row, t("The AI that AI Playlist, the Moderator, the AI as a source, Steer, Assess Tone and "
                       "the Queries use. Anthropic (Claude) is the one fully tested. OpenAI and Google Gemini "
                       "need their own key and should work the same way. Ollama runs a model on your own PC "
                       "for free; smaller models give rougher results, and Console Query isn't available with "
                       "it. Keys for every provider stay saved, so switching back loses nothing."),
                  on=title).pack(side="left", padx=(8, 0))
        self.ai_untested = tk.Label(row, text=t(UNTESTED_NOTE), fg=PALETTE["help_fg"], font=HELP_FONT)
        self.ai_untested.pack(side="left", padx=(12, 0))
        self.ai_field_frames = {}
        for provider, fields in AI_FIELDS.items():
            frame = tk.Frame(box)
            frame.grid(row=1, column=0, columnspan=4, sticky="w")
            if provider == "ollama":
                self._ollama_rows(frame)
            else:
                self._key_row(frame, 0, fields[0])
            self.ai_field_frames[provider] = frame
        self._show_ai_fields()

    def _ollama_rows(self, frame):
        """Ollama: its address, the model (filled from what Ollama has installed) and Refresh."""
        purple = PALETTE["ai_purple"]
        tk.Label(frame, text="OLLAMA_URL", anchor="w", fg=purple).grid(row=0, column=0, sticky="w", pady=4)
        url = tk.StringVar(value=self.env.get("OLLAMA_URL", "") or engine.OLLAMA_DEFAULT_URL)
        self.vars["OLLAMA_URL"] = url
        entry = tk.Entry(frame, textvariable=url, width=32)
        entry.grid(row=0, column=1, padx=(8, 4))
        entry.bind("<FocusOut>", self._save)
        button = tk.Button(frame, text="?", width=2, command=lambda: self._show_help("OLLAMA_URL"))
        button.grid(row=0, column=3, padx=(4, 0))
        Tooltip(button, t(KEY_HELP["OLLAMA_URL"][1]).replace("\n", " ") + "\n" + t("Click for these steps in a window."))
        tk.Label(frame, text="OLLAMA_MODEL", anchor="w", fg=purple).grid(row=1, column=0, sticky="w", pady=4)
        model = tk.StringVar(value=self.env.get("OLLAMA_MODEL", ""))
        self.vars["OLLAMA_MODEL"] = model
        self.ollama_cb = ttk.Combobox(frame, textvariable=model, width=30)
        self.ollama_cb.grid(row=1, column=1, padx=(8, 4))
        self.ollama_cb.bind("<<ComboboxSelected>>", lambda e: (self.ollama_cb.selection_clear(), self._save(),
                                                                self._sync_play_ai()))
        self.ollama_cb.bind("<FocusOut>", lambda e: (self._save(), self._sync_play_ai()))
        tk.Button(frame, text=t("Refresh"), width=8, command=self._ollama_refresh).grid(row=1, column=2, padx=(4, 0))
        self.ollama_note = tk.Label(frame, text=t("Refresh lists the models Ollama has installed."),
                                    fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self.ollama_note.grid(row=2, column=1, columnspan=3, sticky="w")

    def _ollama_refresh(self):
        """Asks Ollama which models it has, and offers them in the Model list."""
        url = self.vars["OLLAMA_URL"].get().strip() or engine.OLLAMA_DEFAULT_URL
        names = engine.ollama_models(url)
        if names is None:
            self.ollama_note.config(text=t("Ollama isn't answering at {url}. Is it running?", url=url))
            return
        self.ollama_cb.config(values=names)
        if not names:
            self.ollama_note.config(text=t("Ollama is running but has no models yet. Try: ollama pull gemma3:4b"))
            return
        self.ollama_note.config(text=tn("{count} model installed in Ollama.", "{count} models installed in Ollama.",
                                          len(names)))
        if not self.vars["OLLAMA_MODEL"].get().strip():
            self.vars["OLLAMA_MODEL"].set(names[0])
            self._save()
            self._sync_play_ai()

    def _show_ai_fields(self):
        provider = self._ai_provider()
        for name, frame in self.ai_field_frames.items():
            if name == provider:
                frame.grid()
            else:
                frame.grid_remove()
        if provider == "anthropic":
            self.ai_untested.pack_forget()
        elif not self.ai_untested.winfo_manager():
            self.ai_untested.pack(side="left", padx=(12, 0))

    def _sync_pricing_note(self):
        """The rates line and the pricing link follow the chosen provider (Ollama has no prices)."""
        provider = self._ai_provider()
        if getattr(self, "usage_rates", None) is not None:
            self.usage_rates.config(text=ai_usage.rates_line(provider))
        link = getattr(self, "usage_link", None)
        if link is not None:
            if ai_usage.pricing_page(provider):
                link.config(text=t("{provider}'s pricing page", provider=engine.ai_provider_name(provider)))
                link.grid()
            else:
                link.grid_remove()

    def _ai_provider_chosen(self):
        """A new provider: show what it needs, save, and bring the costs and the Play tab up to date."""
        self._show_ai_fields()
        self._save()
        engine.refresh_settings_if_changed()
        if self._ai_provider() == "ollama" and not self.ollama_cb.cget("values"):
            self._ollama_refresh()
        self._sync_pricing_note()
        if getattr(self, "usage_table", None) is not None:
            self._fill_usage()
        if self._ai_provider() == "ollama" and self.vars.get("CONSOLE_QUERY") is not None \
                and self.vars["CONSOLE_QUERY"].get():
            self.vars["CONSOLE_QUERY"].set(False)   # not available with a local model
            self._save()
        self._sync_play_ai()

    def _use_ai_changed(self):
        """Settings > Keys > Use AI: saved at once; the Play tab greys its AI pieces out or back in."""
        write_env({"USE_AI": "1" if self.use_ai_var.get() == "On" else "0"})
        self._sync_play_ai()

    def _sync_play_ai(self):
        """The Play tab greys its AI pieces out or back in, after Use AI or the provider changes."""
        engine.refresh_settings_if_changed()
        if self._button_page is not None:
            self._sync_moderator_box(self._button_page)
        play = getattr(self, "play", None)
        if play is not None and hasattr(play, "sync_moderator"):
            try:
                play.sync_moderator()
                play.sync_console_buttons()   # the Query button comes and goes with Use AI
                if not engine.console_query_ready() and play.query_panel.winfo_manager():
                    play._close_query()
            except Exception:
                pass

    def _key_row(self, box, r, key):
        """One key: its name, the hidden entry, Show, and the ? with where to get it."""
        tk.Label(box, text=key, anchor="w",
                 **({"fg": PALETTE["ai_purple"]} if key in AI_KEY_FIELDS else {})
                 ).grid(row=r, column=0, sticky="w", pady=4)
        var = tk.StringVar(value=self.env.get(key, ""))
        self.vars[key] = var
        entry = tk.Entry(box, textvariable=var, show="\u2022", width=32)
        entry.grid(row=r, column=1, padx=(8, 4))
        entry.bind("<FocusOut>", self._save)   # save when leaving the field
        self._add_show_toggle(box, entry, r)
        if key in KEY_HELP:
            button = tk.Button(box, text="?", width=2, command=lambda k=key: self._show_help(k))
            button.grid(row=r, column=3, padx=(4, 0))
            Tooltip(button, t(KEY_HELP[key][1]).replace("\n", " ") + "\n" + t("Click for these steps in a window."))

    def _tidal_account_row(self, box, r):
        """Tidal account: signed in or not, and Sign In to Tidal / Sign Out (for Output to Tidal)."""
        tk.Label(box, text=t("Tidal account"), anchor="w").grid(row=r, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=r, column=1, columnspan=2, sticky="w", padx=(8, 4))
        self._tidal_button = FlatButton(cell, text=t("Sign In to Tidal"), command=self._tidal_account_pressed, quiet=True)
        self._tidal_button.pack(side="left")
        self._tidal_status = tk.Label(cell, fg=PALETTE["help_fg"], font=HELP_FONT)
        self._tidal_status.pack(side="left", padx=(8, 0))
        button = tk.Button(box, text="?", width=2, command=lambda: self._show_help("TIDAL_ACCOUNT"))
        button.grid(row=r, column=3, padx=(4, 0))
        Tooltip(button, t(KEY_HELP["TIDAL_ACCOUNT"][1]).replace("\n", " ") + "\n" + t("Click for these steps in a window."))
        self._tidal_waiting = None   # a threading.Event while a sign-in is waiting on the browser
        self._show_tidal_account()

    def _show_tidal_account(self):
        if self._tidal_waiting is not None:
            self._tidal_button.config(text=t("Cancel"))
            self._tidal_status.config(text=t("Waiting for Tidal in your browser..."))
        elif engine.tidal_signed_in():
            self._tidal_button.config(text=t("Sign Out"))
            self._tidal_status.config(text=t("Signed in"))
        else:
            self._tidal_button.config(text=t("Sign In to Tidal"))
            self._tidal_status.config(text=t("Not signed in. Only needed to send playlists to Tidal."))
        self._sync_output_parts()   # Settings > Other > Additional Outputs says it too

    def _tidal_account_pressed(self):
        if self._tidal_waiting is not None:   # Cancel
            self._tidal_waiting.set()
            return
        if engine.tidal_signed_in():
            if messagebox.askyesno("Tidal", t("Sign out of Tidal? Output to Tidal won't work until you sign in "
                                            "again."), parent=self):
                write_env({"TIDAL_REFRESH_TOKEN": None, "TIDAL_USER_ID": None})
                engine.tidal_sign_out()
                engine.refresh_settings_if_changed()
                self._show_tidal_account()
            return
        self._save()   # Client ID and Secret just typed, without leaving the field
        engine.refresh_settings_if_changed()
        cancelled = threading.Event()
        self._tidal_waiting = cancelled
        outcome = {}

        def run():
            try:
                outcome["login"] = engine.tidal_sign_in(cancelled=cancelled)
            except Exception as e:   # TidalSignInError carries a message for the user
                outcome["error"] = str(e)

        def finish():
            if not self.winfo_exists():
                return
            if not outcome:
                self.after(300, finish)
                return
            self._tidal_waiting = None
            login = outcome.get("login")
            if login:
                write_env({"TIDAL_REFRESH_TOKEN": login["refresh_token"], "TIDAL_USER_ID": login["user_id"] or None})
                engine.refresh_settings_if_changed()
            elif not cancelled.is_set():
                messagebox.showwarning("Tidal", outcome.get("error") or t("Tidal didn't sign you in."), parent=self)
            self._show_tidal_account()

        threading.Thread(target=run, daemon=True).start()
        self._show_tidal_account()
        self.after(300, finish)

    def _wrap_to_width(self, frame, labels):
        """
        Text lines wrap to the visible width of the Settings page they're on, not to
        their own frame: a wide table beside them makes that frame wider than the window.
        """
        page = frame
        while page.master is not None and not isinstance(page.master, tk.Canvas):
            page = page.master

        def fit(_event=None):
            right = page.winfo_rootx() + page.winfo_width()
            for lab in labels:
                width = max(300, right - lab.winfo_rootx() - 24)
                if int(float(str(lab.cget("wraplength")) or 0)) != width:
                    lab.config(wraplength=width)
        page.bind("<Configure>", fit, add="+")
        frame.bind("<Configure>", fit, add="+")

    def _usage_grid(self, frame, headings, rows, left=(0,)):
        """
        A table: a bold grey heading row with a rule under it, even rows, every other row a
        shade off, numbers right-aligned. rows: [[(text, kind), ...]]; kind "" is plain, "dot"
        is a magenta marker (your own average), "note" is left-aligned text.
        left: the columns that align left (the rest align right).
        """
        for child in frame.winfo_children():
            child.destroy()
        stripe = PALETTE.get("field_bg") or PALETTE.get("window_bg")
        pad = dict(padx=10, pady=4)   # inside each cell, so a shaded row is one unbroken band
        for c, heading in enumerate(headings):
            tk.Label(frame, text=t(heading), fg=PALETTE["help_fg"], font=("Segoe UI", 9, "bold"), anchor="w" if
                     (c in left or heading == "Note") else "e", **pad).grid(row=0, column=c, sticky="ew")
        tk.Frame(frame, bg=PALETTE["line"], height=1).grid(row=1, column=0, columnspan=len(headings), sticky="ew")
        for r, row in enumerate(rows, start=2):
            bg = stripe if r % 2 else None
            for c, (text, kind) in enumerate(row):
                kw = dict(anchor="w" if (c in left or kind == "note") else "e", **pad)
                if kind == "dot":
                    kw.update(fg=PALETTE["ai_purple"], font=("Segoe UI", 8))
                if bg:
                    kw["bg"] = bg
                tk.Label(frame, text=text, **kw).grid(row=r, column=c, sticky="nsew")
        for c in range(len(headings)):
            frame.grid_columnconfigure(c, weight=1 if headings[c] == "Note" else 0)

    def _fill_usage(self):
        """The AI Usage total and breakdown (heaviest first), then the per-run guide."""
        totals = ai_usage.totals()
        self.usage_total.config(text=ai_usage.headline(totals))
        rows = [((t(f), ""), (f"{n:,}", ""), (f"{i:,}", ""), (f"{o:,}", ""), (self._cost(c), ""))
                for f, n, i, o, c in totals["by_feature"]]
        if rows:
            self._usage_grid(self.usage_table, (N_("Feature"), N_("Requests"), N_("Input tokens"), N_("Output tokens"),
                                                N_("Est. cost")),
                             rows)
        else:
            for child in self.usage_table.winfo_children():
                child.destroy()
        guide = ai_usage.guide()
        dollar = ai_usage.dollar_line(guide)
        self.usage_dollar.config(text=dollar)
        if dollar:
            self.usage_dollar.grid()
        else:
            self.usage_dollar.grid_remove()   # no gap when there's nothing to say yet
        provider = self._ai_provider()

        def note_for(feature, note):   # Console Query's caching note is Anthropic's; Ollama can't run it
            if feature != "Console Query" or provider == "anthropic":
                return note or ""
            return t("not available with Ollama") if provider == "ollama" else t("per question")
        self._usage_grid(self.usage_guide, (N_("Feature"), N_("Tokens per run"), "", N_("Cost per run"), N_("Note")),
                         [((t(f), ""), (t("about {tokens}", tokens=f"{tokens:,}"), ""), ("\u25cf" if yours else "", "dot"),
                           (t("Free") if provider == "ollama" else self._cost(c), ""), (t(note_for(f, note)), "note"))
                          for f, tokens, c, note, yours in guide])
        self.usage_legend.config(text=t("\u25cf  your own average, from your recorded runs")
                                 if any(yours for *_, yours in guide) else "")

    @staticmethod
    def _cost(dollars):
        return ai_usage.cost_phrase(dollars)

    def _usage_clear(self):
        if messagebox.askyesno(t("Clear AI Usage"), t("Clear the token count? It starts again from now."), parent=self):
            ai_usage.clear()
            self._fill_usage()
            self.usage_note.config(text="")
            ai_usage.refresh_panel()

    def _usage_query(self):
        self._save()   # a key just typed counts
        engine.refresh_settings_if_changed()
        if not engine.ai_configured():
            messagebox.showinfo(t("AI Usage"), t(NO_KEY_TEXT), parent=self)
            return
        if ai_usage.query():
            self.usage_note.config(text=t("The answer is in the console on the Play tab."))
        else:
            ai_usage.ask(lambda answer, error: self.after(0, lambda: messagebox.showinfo(
                t("AI Usage"), answer or t("Query didn't come back: {error}", error=error), parent=self)))

    def _usage_np_toggled(self):
        try:
            write_env({"AI_USAGE_NOW_PLAYING": "1" if self.usage_np_var.get() else "0"})
            ai_usage.refresh_panel()
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    def _usage_unit_chosen(self):
        try:
            write_env({"AI_USAGE_NP_UNIT": self.usage_unit_var.get().lower()})
            ai_usage.refresh_panel()
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    def _add_show_toggle(self, parent, entry, row):
        show = tk.BooleanVar(value=False)
        def toggle():
            entry.config(show="" if show.get() else "\u2022")
        ttk.Checkbutton(parent, text=t("Show"), variable=show, command=toggle).grid(
            row=row, column=2, sticky="w")

    def _clear_cache(self):
        """Clear Cache: older than a month, older than a year, or everything, each with its count."""
        counts = engine.cache_counts()
        win = tk.Toplevel(self)
        win.withdraw()
        win.title(t("Clear Cache"))
        win.transient(self.winfo_toplevel())
        win.resizable(False, False)
        body = tk.Frame(win, padx=20, pady=16)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=t("Clear saved answers from the music sources and the AI:"), anchor="w").pack(
            anchor="w", pady=(0, 8))
        choice = tk.StringVar(value="month")
        for code, label in CLEAR_CACHE_OPTIONS:
            ttk.Radiobutton(body, text=f"{t(label)} ({counts[code]:,})", variable=choice, value=code).pack(
                anchor="w", pady=2)
        tk.Label(body, text=t("Anything cleared is fetched again next time it's needed, and AI answers use "
                            "credits again."), fg=PALETTE["help_fg"], font=HELP_FONT, justify="left",
                 wraplength=scaled(body, 380)).pack(anchor="w", pady=(10, 12))
        buttons = tk.Frame(body)
        buttons.pack(anchor="e")

        def clear():
            n = engine.cache_clear(choice.get())
            win.destroy()
            line = tn("Cleared {count} cached answer.", "Cleared {count} cached answers.", n).replace(str(n), f"{n:,}", 1)
            self.cache_note.config(text=line)
            print(line)
        tk.Button(buttons, text=t("Clear"), width=10, command=clear).pack(side="left")
        tk.Button(buttons, text=t("Cancel"), width=10, command=win.destroy).pack(side="left", padx=(8, 0))
        win.bind("<Escape>", lambda e: win.destroy())
        win.update_idletasks()
        top = self.winfo_toplevel()
        x = top.winfo_rootx() + max(0, (top.winfo_width() - win.winfo_reqwidth()) // 2)
        y = top.winfo_rooty() + max(0, (top.winfo_height() - win.winfo_reqheight()) // 3)
        win.geometry(f"+{x}+{y}")
        win.deiconify()
        win.focus_force()
        self._clear_cache_win = win
        return win

    # --- Profiles (Settings > Other) ---

    def _build_profiles(self, tab):
        import profiles
        box = section(tab, t("Profiles"),
                      t("Save your settings as a profile, such as DJ, Explore or No AI, and switch between them. "
                      "A profile holds your buttons and their settings, the zones' choices, Filters, Playlists & "
                      "Albums, the Play tab options and Add Playlist rows, the Preview zone, the Default zone "
                      "and the shortcut zone, cache and console settings. Keys, the JRiver connection, which "
                      "zones are shown, Alexa devices, keyboard shortcuts and appearance stay as they are. "
                      "Loading restarts 24bit7; JRiver keeps playing. Each profile can have a shortcut of its "
                      "own under Keyboard Shortcuts."))
        row = tk.Frame(box)
        row.grid(row=0, column=0, sticky="w", pady=4)
        tk.Label(row, text=t("Profile"), anchor="w").pack(side="left", padx=(0, 12))
        self.profile_var = tk.StringVar()
        self.profile_cb = ttk.Combobox(row, textvariable=self.profile_var, state="readonly", width=24)
        self.profile_cb.pack(side="left")
        self.profile_cb.bind("<<ComboboxSelected>>", lambda e: self.profile_cb.selection_clear())
        for text, command, width in ((t("Load"), self._profile_load, 9), (t("Save As..."), self._profile_save_as, 14),
                                     (t("Delete"), self._profile_delete, 9)):
            tk.Button(row, text=text, width=width, command=command).pack(side="left", padx=(10, 0))
        self.profile_status = tk.Label(box, text="", anchor="w", fg=PALETTE["help_fg"], font=HELP_FONT)
        self.profile_status.grid(row=1, column=0, sticky="w", pady=(2, 0))
        # Enable Switch To: the profiles the Switch Profiles shortcut steps through
        self.profile_switch_row = tk.Frame(box)
        self.profile_switch_row.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self._fill_profiles(profiles.current())
        self.after(2000, self._poll_profile_status)

    def _fill_profiles(self, select=None):
        import profiles
        names = profiles.names()
        self.profile_cb.config(values=names)
        if select in names:
            self.profile_var.set(select)
        elif self.profile_var.get() not in names:
            self.profile_var.set(names[0] if names else "")
        self._show_profile_status()
        self._fill_profile_switch(names)
        self._fill_profile_shortcuts()

    def _fill_profile_switch(self, names):
        """One tick per profile: the ones the Switch Profiles shortcut steps through."""
        import profiles
        row = getattr(self, "profile_switch_row", None)
        if row is None:
            return
        for child in row.winfo_children():
            child.destroy()
        if not names:
            return
        tk.Label(row, text=t("Enable Switch To"), anchor="w").pack(side="left", padx=(0, 12))
        for name in names:
            var = tk.BooleanVar(value=profiles.in_switch(name))
            ttk.Checkbutton(row, text=name, variable=var,
                            command=lambda n=name, v=var: profiles.set_in_switch(n, v.get())).pack(
                side="left", padx=(0, 12))
        help_mark(row, t("The profiles the Switch Profiles keyboard shortcut steps through, A to Z "
                       "(Settings > Other > Keyboard Shortcuts). With two ticked it flips between them. "
                       "A switch during a build waits for the build to finish.")).pack(side="left")

    def _show_profile_status(self):
        import profiles
        try:
            cur = profiles.current()
            if not cur:
                text = t("Current: None")
            elif profiles.changed(cur):
                text = t("Current: {name} (changed)", name=cur)
            else:
                text = t("Current: {name}", name=cur)
        except Exception as e:
            text = t("Problem: couldn't read the profiles ({error}).", error=e)
        self.profile_status.config(text=text)

    def _poll_profile_status(self):
        """Keeps "(changed)" honest while the Other page is on screen."""
        try:
            if self.profile_status.winfo_viewable():
                self._show_profile_status()
            self.after(2000, self._poll_profile_status)
        except tk.TclError:
            pass

    def _profile_save_as(self):
        import profiles
        name = tabs.ask_name(self, t("Save Profile"), t("Name for this profile:"),
                             profiles.current() or self.profile_var.get())
        name = re.sub(r"[^\w\- ]+", "", name or "").strip()
        if not name:
            return
        if profiles.exists(name) and not messagebox.askyesno(
                t("Save Profile"), t('There\'s already a profile called "{name}". Replace it with your current settings?', name=name),
                parent=self):
            return
        profiles.save(name)
        self._fill_profiles(name)

    def _profile_load(self):
        import profiles
        name = self.profile_var.get()
        if not name:
            return
        cur = profiles.current()
        if cur == name and not profiles.changed(name):
            self.profile_status.config(text=t("Current: {name} (already loaded)", name=name))
            return
        if cur and profiles.changed(cur):
            warn = t('You\'ve changed settings since "{name}" was loaded or saved. Those changes will be lost.',
                     name=cur) + "\n\n"
        elif not cur:
            warn = t("Your current settings aren't saved as a profile, so they'll be replaced.") + "\n\n"
        else:
            warn = ""
        if not messagebox.askyesno(t("Load Profile"), warn + t('Load "{name}"? 24bit7 restarts to apply it; JRiver keeps playing.', name=name), parent=self):
            return
        try:
            profiles.queue_load(name)
        except Exception as e:
            messagebox.showerror(t("Load Profile"), t("Couldn't load it: {error}", error=e), parent=self)
            return
        self._loading = True   # nothing saves over it on the way out
        self.winfo_toplevel().event_generate("<<Restart24bit7>>")

    def _profile_delete(self):
        import profiles
        name = self.profile_var.get()
        if not name or not messagebox.askyesno(t("Delete Profile"), t('Delete the profile "{name}"? Your current settings aren\'t changed.', name=name), parent=self):
            return
        profiles.delete(name)
        self.profile_var.set("")
        self._fill_profiles()
        self._hotkey_restart()   # the deleted profile's shortcut is released

    def _build_other(self, nb):
        tab = self._scroll_tab(nb, N_("Other"))
        self._build_profiles(tab)

        # --- General ---
        box = section(tab, t("General"))
        tk.Label(box, text=t("Keep Cache For"), anchor="w").grid(row=0, column=0, sticky="w", pady=4)
        self.vars["CACHE_KEEP"] = tk.StringVar(value=option_label(CACHE_KEEP_OPTIONS, engine.CACHE_KEEP))
        cache_row = tk.Frame(box)
        cache_row.grid(row=0, column=1, sticky="w", padx=(12, 0))
        keep_cb = TCombobox(cache_row, textvariable=self.vars["CACHE_KEEP"], state="readonly", width=10,
                               values=[s for _, s in CACHE_KEEP_OPTIONS])
        keep_cb.pack(side="left")
        keep_cb.bind("<<ComboboxSelected>>", lambda e: (keep_cb.selection_clear(), self._save()))
        tk.Button(cache_row, text=t("Clear Cache..."), width=13, command=self._clear_cache).pack(
            side="left", padx=(12, 0))
        help_mark(cache_row, t("How long answers from the music sources and the AI are reused before they're "
                             "asked for again. Longer is quicker and saves AI credits; Permanent keeps them until "
                             "you clear them. Answers that MusicBrainz doesn't know an artist are always "
                             "rechecked after a month.")).pack(side="left", padx=(8, 0))
        self.cache_note = tk.Label(cache_row, text="", fg=PALETTE["help_fg"], font=HELP_FONT)
        self.cache_note.pack(side="left", padx=(12, 0))

        tk.Label(box, text=t("JRiver host"), anchor="w").grid(row=1, column=0, sticky="w", pady=4)
        self.vars["JRIVER_HOST"] = tk.StringVar(value=self.env.get("JRIVER_HOST", "127.0.0.1:52199"))
        e = tk.Entry(box, textvariable=self.vars["JRIVER_HOST"], width=22)
        e.grid(row=1, column=1, sticky="w", padx=(12, 0))
        e.bind("<FocusOut>", self._save)

        # Restore JRiver (17 Nov 2026): Off, Start If Closed (the default), or Restart If Hung as well
        tk.Label(box, text=t("Restore JRiver"), anchor="w").grid(row=2, column=0, sticky="nw", pady=4)
        self.vars["JRIVER_RESTORE"] = tk.StringVar(value=option_label(RESTORE_OPTIONS, engine.JRIVER_RESTORE))
        cell = tk.Frame(box)
        cell.grid(row=2, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=4)
        line = tk.Frame(cell)
        line.pack(anchor="w")
        restore_cb = TCombobox(line, textvariable=self.vars["JRIVER_RESTORE"], state="readonly", width=30,
                               values=[s for _, s in RESTORE_OPTIONS])
        restore_cb.pack(side="left")
        restore_cb.bind("<<ComboboxSelected>>", lambda e: (restore_cb.selection_clear(), self._restore_changed()))
        help_mark(line, t("What 24bit7 does when a voice request or a build finds JRiver on this PC not answering. "
                          "Off: it tells you, and nothing more. Start If Closed: it starts JRiver's Media Server, "
                          "the part 24bit7, JRemote and other PCs use, and carries on with the request. Restart If "
                          "Hung as well: a JRiver that's running but hasn't answered for ten seconds is closed and "
                          "started again, never one started less than two minutes ago and never twice in ten "
                          "minutes."), on=box.grid_slaves(row=2, column=0)[0]).pack(side="left")
        self.restore_note = tk.Label(cell, text="", justify="left", anchor="w", font=HELP_FONT,
                                     wraplength=scaled(self, 520))
        self.restore_note.pack(anchor="w", pady=(4, 0))
        self._restore_changed(save=False)

        # Language: the offered ones, plus where to ask for another. Applied when 24bit7 restarts.
        tk.Label(box, text=t("Language"), anchor="w").grid(row=3, column=0, sticky="w", pady=4)
        names = dict(i18n.LANGUAGES)
        current = engine.UI_LANGUAGE if engine.UI_LANGUAGE in i18n.OFFERED else "en"
        self.vars["UI_LANGUAGE"] = tk.StringVar(value=names[current])
        cell = tk.Frame(box)
        cell.grid(row=3, column=1, columnspan=2, sticky="w", padx=(12, 0))
        lang_cb = ttk.Combobox(cell, textvariable=self.vars["UI_LANGUAGE"], state="readonly", width=10,
                               values=[names[c] for c in i18n.OFFERED])
        lang_cb.pack(side="left")
        lang_cb.bind("<<ComboboxSelected>>", self._on_language_changed)
        help_mark(cell, t("The language 24bit7's screens and console use. Changing it restarts 24bit7. "
                          "Song, artist and album names are never translated.")).pack(side="left", padx=(8, 0))
        tk.Label(cell, text=t("Another language? Ask for it on the"), fg=PALETTE["help_fg"],
                 font=HELP_FONT).pack(side="left", padx=(16, 4))
        for i, (text, url) in enumerate(((t("JRiver Forum"), FORUM_URL), ("GitHub", REPO_URL + "/issues"))):
            if not url:
                continue
            if i:
                tk.Label(cell, text=t("or on"), fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left", padx=4)
            link = tk.Label(cell, text=text, fg=PALETTE["section_fg"], cursor="hand2",
                            font=("Segoe UI", 9, "underline"))
            link.pack(side="left")
            link.bind("<Button-1>", lambda e, u=url: webbrowser.open_new_tab(u))

        tk.Label(box, text=t("Theme"), anchor="w").grid(row=4, column=0, sticky="w", pady=4)
        self.vars["THEME"] = tk.StringVar(
            value="Dark" if self.env.get("THEME", "light").strip().lower() == "dark" else "Light")
        cell = tk.Frame(box)
        cell.grid(row=4, column=1, sticky="w", padx=(12, 0))
        theme_cb = TCombobox(cell, textvariable=self.vars["THEME"], values=[N_("Light"), N_("Dark")],
                                state="readonly", width=8)
        theme_cb.pack(side="left")
        help_mark(cell, t('Light or dark colours for the whole app. The theme is applied when 24bit7 starts, so changing it offers a restart straight away.')).pack(side="left", padx=(8, 0))
        theme_cb.bind("<<ComboboxSelected>>", self._on_theme_changed)
        self.vars["WINDOWS_TITLE_BAR"] = tk.BooleanVar(
            value=self.env.get("WINDOWS_TITLE_BAR", "0").strip().lower() in ("1", "true", "yes"))
        ttk.Checkbutton(cell, text=t("Use the Windows title bar"), variable=self.vars["WINDOWS_TITLE_BAR"],
                        command=self._on_title_bar_toggled).pack(side="left", padx=(24, 0))
        help_mark(cell, t("Unticked, 24bit7 draws its own title bar: the Play, Discover and Settings strip runs to "
                        "the top of the window, with minimise, maximise and close at the right. Drag the strip to "
                        "move the window, double-click it to maximise. Tick this for Windows' usual title bar "
                        "instead. Either way takes effect when 24bit7 restarts.")).pack(side="left", padx=(8, 0))

        # Accent Colour: the dark theme's colour and the console's, with a preview to choose by
        tk.Label(box, text=t("Accent Colour"), anchor="w").grid(row=5, column=0, sticky="nw", pady=4)
        saved = self.env.get("ACCENT_COLOUR", "").strip()
        self.vars["ACCENT_COLOUR"] = tk.StringVar(value=tabs.tidy_accent(saved) if saved else "")
        cell = tk.Frame(box)
        cell.grid(row=5, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=4)
        line = tk.Frame(cell)
        line.pack(anchor="w")
        self.accent_swatch = tk.Frame(line, width=scaled(self, 18), height=scaled(self, 18),
                                      highlightthickness=1, highlightbackground=PALETTE["line"])
        self.accent_swatch.pack(side="left")
        self.accent_code = tk.Label(line, text="", width=8, anchor="w")
        self.accent_code.pack(side="left", padx=(6, 8))
        FlatButton(line, text=t("Choose Colour"), command=self._choose_accent, quiet=True).pack(side="left")
        FlatButton(line, text=t("Use the Default"), command=lambda: self._set_accent(""),
                   quiet=True).pack(side="left", padx=(8, 0))
        help_mark(line, t("The colour of the dark theme's tabs, buttons and titles, and of the console in either "
                          "theme. The preview shows it in the dark theme. A colour too dark to read is made lighter, "
                          "and one close to magenta is moved away from it, as magenta marks anything that uses AI "
                          "credits. It's applied when 24bit7 starts, so changing it offers a restart.")
                  ).pack(side="left", padx=(8, 0))
        self.accent_preview = tk.Canvas(cell, width=scaled(self, 520), height=scaled(self, 146),
                                        highlightthickness=0, bd=0)
        self.accent_preview.pack(anchor="w", pady=(8, 0))
        self.accent_note = tk.Label(cell, text="", fg=PALETTE["help_fg"], font=HELP_FONT)   # shown when a pick is changed
        self._draw_accent_preview()

        row = tk.Frame(box)
        row.grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))
        # Console Query: magenta, as it uses AI credits. Off by default; ticking it asks first.
        self.vars["CONSOLE_QUERY"] = tk.BooleanVar(
            value=self.env.get("CONSOLE_QUERY", "0").strip().lower() in ("1", "true", "yes"))
        ttk.Checkbutton(row, variable=self.vars["CONSOLE_QUERY"],
                        command=self._on_console_query_toggled).pack(side="left")
        cq_label = tk.Label(row, text=t("Enable Console Query"), fg=PALETTE["ai_purple"], cursor="hand2")
        cq_label.pack(side="left")

        def label_clicked(_e):
            self.vars["CONSOLE_QUERY"].set(not self.vars["CONSOLE_QUERY"].get())
            self._on_console_query_toggled()
        cq_label.bind("<Button-1>", label_clicked)
        help_mark(row, t("Adds Query to the console's Copy and Clear strip. Ask the AI why a playlist came "
                       "out the way it did, and get suggested setting changes. Each question sends the "
                       "console, your settings (without keys) and 24bit7's manual, so it uses more AI "
                       "credit than the Moderator. Not available with Ollama.")
                  ).pack(side="left", padx=(8, 0))

        # Show Credits: the playing track's credits or every track's, and which list comes first
        tk.Label(box, text=t("Show Credits"), anchor="w").grid(row=7, column=0, sticky="w", pady=(8, 4))
        cell = tk.Frame(box)
        cell.grid(row=7, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(8, 4))
        self.vars["CREDITS_SCOPE"] = tk.StringVar(value=option_label(CREDITS_SCOPE_OPTIONS, engine.CREDITS_SCOPE))
        scope_cb = TCombobox(cell, textvariable=self.vars["CREDITS_SCOPE"], state="readonly", width=20,
                                values=[s for _, s in CREDITS_SCOPE_OPTIONS])
        scope_cb.pack(side="left")
        scope_cb.bind("<<ComboboxSelected>>", lambda e: (scope_cb.selection_clear(), self._save()))
        tk.Label(cell, text=t("Show First")).pack(side="left", padx=(16, 6))
        self.vars["CREDITS_FIRST"] = tk.StringVar(value=option_label(CREDITS_FIRST_OPTIONS, engine.CREDITS_FIRST))
        first_cb = TCombobox(cell, textvariable=self.vars["CREDITS_FIRST"], state="readonly", width=8,
                                values=[s for _, s in CREDITS_FIRST_OPTIONS])
        first_cb.pack(side="left")
        first_cb.bind("<<ComboboxSelected>>", lambda e: (first_cb.selection_clear(), self._save()))
        help_mark(cell, t("What the Show Credits button lists from Discogs. Album/Current Track shows the "
                        "playing track's credits and the album's. Album/All Tracks lists every track that has "
                        "credits of its own, under its number and title, then the album's. Track credits "
                        "include album credits marked for that track, such as a drummer on tracks 2 to 4. "
                        "Show First picks which list comes first.")).pack(side="left", padx=(8, 0))

        # Devices (Ben, 25 Nov 2026, as drawn): whether the Devices tab comes up by itself, and a way to it to add a
        # phone before anything has been saved to one
        tk.Label(box, text=t("Devices"), anchor="w").grid(row=8, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=8, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=4)
        self.vars["DEVICES_TAB"] = tk.StringVar(value=N_("On") if engine.DEVICES_TAB else N_("Off"))
        devices_cb = TCombobox(cell, textvariable=self.vars["DEVICES_TAB"], values=[N_("On"), N_("Off")],
                               state="readonly", width=8)
        devices_cb.pack(side="left")
        devices_cb.bind("<<ComboboxSelected>>", lambda e: (devices_cb.selection_clear(), self._devices_changed()))
        FlatButton(cell, text=t("+ Add a Device..."), command=self._add_device, quiet=True).pack(side="left",
                                                                                                padx=(12, 0))
        help_mark(cell, t("On, a Devices tab shows after Settings while a phone answers: plugged in by USB, or with "
                          "the 24bit7 app open on the WiFi. Off, it never comes up by itself, so a phone charging "
                          "by USB doesn't bring it up; Save's Copy Tracks To still works. Add a Device opens the "
                          "tab, where you can add a phone over WiFi.")).pack(side="left", padx=(8, 0))

        self._build_recent(tab)
        self._build_phone_remote(tab)
        self._build_additional_outputs(tab)

        # --- Zones: which JRiver zones appear in the Play tab's Zone and Output lists ---
        # Filled when the tab is first shown, so a slow JRiver never delays startup.
        box = section(tab, t("Zones"),
                      t("Show: untick a zone to hide it from the Zone and Output lists on the Play tab.\n"
                      "Default: the zone Now Playing opens on when 24bit7 starts. Picking a zone by hand "
                      "always wins.\n"
                      "Follow: Now Playing tracks whichever zone JRiver has active, so Default is greyed out.\n"
                      "A DLNA speaker such as a Sonos only appears once DLNA Controller is ticked in JRiver "
                      "(Tools > Options > Media Network > Advanced). Press Rescan after ticking it."))
        self.zone_frame = tk.Frame(box)
        self.zone_frame.grid(row=0, column=0, sticky="w")
        tk.Button(box, text=t("Rescan"), width=10, command=self._fill_zone_boxes).grid(
            row=0, column=1, sticky="nw", padx=(24, 0))
        self.follow_var = tk.BooleanVar(value=engine.FOLLOW_ACTIVE_ZONE)
        ttk.Checkbutton(box, text=t("Follow JRiver's active zone"), variable=self.follow_var,
                        command=self._save_zone_settings).grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.zone_vars, self.zone_radios = {}, {}
        self.default_zone_var = tk.StringVar(value=engine.DEFAULT_ZONE)
        self._zones_filled = False
        tab.bind("<<Shown>>", lambda e: None if self._zones_filled else self._fill_zone_boxes())

        self._build_multiroom(tab)

        # --- Windows: start with Windows, start hidden in the tray, and close to the tray ---
        box = section(tab, t("Windows"),
                      t("Voice Commands need 24bit7 running, so for voice after a restart, tick Start with "
                      "Windows and set JRiver Media Center or Media Server to start with Windows as well."))
        self.startup_var = tk.BooleanVar(value=tray.startup_command() is not None)
        startup_box = ttk.Checkbutton(box, text=t("Start with Windows"), variable=self.startup_var,
                                      command=self._startup_toggled)
        startup_box.grid(row=0, column=0, sticky="w")
        self.vars["START_IN_TRAY"] = tk.BooleanVar(value=self.env.get("START_IN_TRAY", "1") in ("1", "true", "yes"))
        ttk.Checkbutton(box, text=t("Start in the tray (hidden, when Windows starts it)"),
                        variable=self.vars["START_IN_TRAY"], command=self._save).grid(row=1, column=0, sticky="w")
        self.vars["CLOSE_TO_TRAY"] = tk.BooleanVar(value=self.env.get("CLOSE_TO_TRAY", "0") in ("1", "true", "yes"))
        ttk.Checkbutton(box, text=t("Close to tray (the X hides 24bit7; Quit from the tray icon)"),
                        variable=self.vars["CLOSE_TO_TRAY"], command=self._save).grid(row=2, column=0, sticky="w")
        # Only shown when something needs doing: another copy starts with Windows, or the tray can't load
        self.startup_note = tk.Label(box, text="", fg="#a33", font=HELP_FONT, justify="left")
        self.startup_note.grid(row=3, column=0, sticky="w", pady=(4, 0))
        self._show_startup_note()
        if not sys.platform.startswith("win"):
            startup_box.state(["disabled"])

        # --- Keyboard Shortcuts: global keys a remote can send, even with 24bit7 in the tray ---
        box = section(tab, t("Keyboard Shortcuts"),
                      t("Shortcuts work anywhere in Windows, even while 24bit7 is minimised or in the tray, so a "
                      "remote that sends key presses (a Flirc, a Harmony, a phone app) can start a playlist.\n"
                      "Click a box and press the keys you want; Esc cancels. Letters and numbers need Ctrl, Alt, "
                      "Shift or Win with them; F-keys and media keys can be used on their own.\n"
                      "Each shortcut seeds from the zone's current track (paused or stopped counts), or from the "
                      "last track played when its Playing Now is empty, and plays to that zone.\n"
                      "A button's shortcut is set on its page under Buttons."))
        self._build_shortcuts(box)
        self._build_reset_section(tab)

    # --- Reset: back to factory settings, keeping what you tick, and back again (Ben, 3 Dec 2026) ----------

    def _build_reset_section(self, tab):
        import reset
        box = section(tab, t("Reset"),
                      t("Reset to Factory Settings puts 24bit7 back as a fresh download, keeping the parts you tick. "
                        "Your settings are saved as a profile first, and a full copy is kept, so Restore From a Reset "
                        "can bring any part back. JRiver and your music aren't touched."))
        row = tk.Frame(box)
        row.grid(row=0, column=0, sticky="w")
        self.reset_button = FlatButton(row, text=t("Reset to Factory Settings..."), command=self._open_reset)
        self.reset_button.pack(side="left")
        self.restore_button = FlatButton(row, text=t("Restore From a Reset..."), command=self._open_restore, quiet=True)
        self.restore_button.pack(side="left", padx=(10, 0))
        if not reset.resets():
            self.restore_button.config(state="disabled")
            Tooltip(self.restore_button, t("Nothing to restore yet: each reset keeps a copy to restore from."))

    def _reset_window(self, title, lead):
        win = tk.Toplevel(self)
        win.title(title)
        win.transient(self.winfo_toplevel())
        win.resizable(False, False)
        body = tk.Frame(win, padx=16, pady=12)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=lead, wraplength=scaled(body, 460), justify="left", anchor="w").pack(anchor="w", fill="x")
        return win, body

    def _reset_ticks(self, body, parts, details):
        """A tick per part, all ticked, each with its line under it. Returns {part: BooleanVar}."""
        import reset
        ticks = {}
        for part in parts:
            v = tk.BooleanVar(value=True)
            ticks[part] = v
            line = tk.Frame(body)
            line.pack(anchor="w", fill="x", pady=(6, 0))
            ttk.Checkbutton(line, text=t(reset.NAMES[part]), variable=v).pack(anchor="w")
            tk.Label(line, text=details[part], font=HELP_FONT, fg=PALETTE["help_fg"], wraplength=scaled(body, 430),
                     justify="left", anchor="w").pack(anchor="w", padx=(24, 0))
        return ticks

    def _reset_details(self):
        import phone
        import reset
        answers, size = reset.cache_size()
        return {
            "keys": t("Settings > Keys, JRiver's address, user and password, the Tidal sign-in, and Alexa's key "
                      "with Voice Commands on or off."),
            "devices": t("Alexa devices' names, zones and Enable Switch To; phones, their codes, folders and what "
                         "was copied; This PC's folder."),
            "zones": t("Zones shown, the default zone and Follow; Multiroom and its calibration; Start with Windows "
                       "and the tray."),
            "shortcuts": t("Switch Zones, Switch Profiles, Keep It Going and the rest, and the keys on shipped "
                           "playlists."),
            "look": t("Language, Theme and Accent Colour."),
            "cache": t("What the sources have already answered ({size}, {answers} answers), and Radio's genres for "
                       "your artists, so your stations stay put.", size=phone.size_text(size), answers=f"{answers:,}"),
            "playlists": t("Your playlists, Global Filters, Playlists & Albums, the Play tab's choices, and each "
                           "device's Own Settings and Use."),
            "radio": t("Your station names and Edit Pillars changes."),
            "hidden": t("The tracks you've hidden."),
            "history": t("Discover's sessions and the Log of builds."),
        }

    def _open_reset(self):
        import reset
        win, body = self._reset_window(t("Reset to Factory Settings"),
                                       t("Puts 24bit7 back as it was when you first downloaded it, keeping what you "
                                         "tick. JRiver, your library and your music aren't touched."))
        quick = tk.Frame(body)
        quick.pack(anchor="w", pady=(10, 0))
        ticks = self._reset_ticks(body, reset.PC_PARTS, self._reset_details())
        warn = tk.Label(body, text="", fg=PALETTE["amber"], wraplength=scaled(body, 460), justify="left", anchor="w")
        warn.pack(anchor="w", fill="x", pady=(12, 0))
        foot = tk.Frame(body)
        foot.pack(fill="x", pady=(12, 0))
        name = reset.backup_profile_name()

        def show(*_):
            none = not any(v.get() for v in ticks.values())
            warn.config(text=(t("Everything goes. ") if none else "") + t(
                "First your settings are saved as the profile {profile}, and a full copy goes into backups for "
                "Restore. Then 24bit7 restarts as a fresh install.", profile=name))
            go.config(text=t("Reset Everything and Restart") if none else t("Reset and Restart"))

        def set_all(on):
            for v in ticks.values():
                v.set(on)

        def go_ahead():
            reset.queue_reset([p for p, v in ticks.items() if v.get()])
            win.destroy()
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")
        for v in ticks.values():
            v.trace_add("write", show)
        ttk.Button(quick, text=t("Keep All of These"), command=lambda: set_all(True)).pack(side="left")
        ttk.Button(quick, text=t("Reset Everything"), command=lambda: set_all(False)).pack(side="left", padx=(6, 0))
        go = ttk.Button(foot, text="", command=go_ahead)
        go.pack(side="right")
        ttk.Button(foot, text=t("Cancel"), command=win.destroy).pack(side="right", padx=(0, 6))
        show()
        win.ticks, win.go, win.warn, win.go_ahead = ticks, go, warn, go_ahead   # for the tests
        self.reset_window = win
        return win

    def _open_restore(self):
        import reset
        found = reset.resets()
        if not found:
            return None
        win, body = self._reset_window(t("Restore From a Reset"),
                                       t("Brings back what you tick, as it was just before a reset. Anything you "
                                         "leave unticked stays as it is now."))
        top = tk.Frame(body)
        top.pack(anchor="w", pady=(10, 0))
        tk.Label(top, text=t("From"), font=LABEL_FONT).pack(side="left")
        labels = [reset.label(m) for _f, m in found]
        when = tk.StringVar(value=labels[0])
        TCombobox(top, textvariable=when, values=labels, state="readonly",
                  width=max(len(x) for x in labels) + 2).pack(side="left", padx=(8, 0))
        quick = tk.Frame(body)
        quick.pack(anchor="w", pady=(8, 0))
        details = self._reset_details()
        ticks = {}
        for heading, parts in ((t("This PC"), reset.PC_PARTS),
                               (t("What a profile also holds, and the rest"), reset.RESTORE_ONLY)):
            tk.Label(body, text=heading, font=HELP_FONT, fg=PALETTE["help_fg"]).pack(anchor="w", pady=(10, 0))
            ticks.update(self._reset_ticks(body, parts, details))
        warn = tk.Label(body, text="", fg=PALETTE["amber"], wraplength=scaled(body, 460), justify="left", anchor="w")
        warn.pack(anchor="w", fill="x", pady=(12, 0))
        foot = tk.Frame(body)
        foot.pack(fill="x", pady=(12, 0))

        def chosen():
            return [p for p, v in ticks.items() if v.get()]

        def show(*_):
            n = len(chosen())
            warn.config(text=t("{n} of {total} parts come back from {when}, replacing what's there now. A copy of "
                               "now is kept first, so this can be undone too. Then 24bit7 restarts.",
                               n=n, total=len(ticks), when=when.get()) if n else t("Tick at least one part to restore."))
            go.state(["!disabled"] if n else ["disabled"])

        def set_all(on):
            for v in ticks.values():
                v.set(on)

        def go_ahead():
            folder = found[labels.index(when.get())][0]
            reset.queue_restore(folder, chosen())
            win.destroy()
            self.winfo_toplevel().event_generate("<<Restart24bit7>>")
        for v in ticks.values():
            v.trace_add("write", show)
        when.trace_add("write", show)
        ttk.Button(quick, text=t("Tick All"), command=lambda: set_all(True)).pack(side="left")
        ttk.Button(quick, text=t("Untick All"), command=lambda: set_all(False)).pack(side="left", padx=(6, 0))
        go = ttk.Button(foot, text=t("Restore and Restart"), command=go_ahead)
        go.pack(side="right")
        ttk.Button(foot, text=t("Cancel"), command=win.destroy).pack(side="right", padx=(0, 6))
        show()
        win.ticks, win.go, win.warn, win.when, win.go_ahead = ticks, go, warn, when, go_ahead   # for the tests
        self.restore_window = win
        return win

    # --- About -------------------------------------------------------------------

    def _about_link(self, parent, text, target, row, blurb=None):
        """An underlined link in the section-title colour, with an optional grey line after it."""
        link = tk.Label(parent, text=text, fg=PALETTE["section_fg"], cursor="hand2",
                        font=("Segoe UI", 10, "underline"))
        link.grid(row=row, column=0, sticky="w", pady=2)
        if callable(target):
            link.bind("<Button-1>", lambda e: target())
        else:
            link.bind("<Button-1>", lambda e, u=target: webbrowser.open_new_tab(u))
        if blurb:
            tk.Label(parent, text=blurb, fg=PALETTE["help_fg"], font=HELP_FONT).grid(
                row=row, column=1, sticky="w", padx=(12, 0))
        return link

    def _open_manual(self):
        """The PDF beside the app if it's there, otherwise the manual on GitHub. In the chosen language's when there is one."""
        pdf, source = MANUAL_PDFS.get(i18n.LANGUAGE, (MANUAL_PDF, "MANUAL.md"))
        path = os.path.join(engine.APP_DIR, pdf)
        if os.path.exists(path):
            try:
                os.startfile(path)
                return
            except Exception:
                pass
        webbrowser.open_new_tab(REPO_URL + "/blob/main/docs/" + source)

    def _build_about(self, nb):
        """About: version, links, voice commands, credits and licence. Nothing here is saved."""
        tab = self._scroll_tab(nb, N_("About"))
        packaged = getattr(sys, "frozen", False)
        version = engine.VERSION
        # The packaged app points at its own release; the dev copy at main, as it may be ahead
        ref = f"v{version}" if packaged else "main"

        # --- Logo, tagline, version ---
        head = tk.Frame(tab)
        head.grid(row=0, column=0, sticky="w", pady=(0, 4))
        for part, colour in (("24", PALETTE["brand_blue"]), ("bit", PALETTE["logo_bit"]),
                             ("7", PALETTE["brand_blue"])):
            tk.Label(head, text=part, font=("Segoe UI", 18, "bold"), fg=colour).pack(side="left")
        tk.Label(head, text="/", font=("Segoe UI", 10), fg=PALETTE["text_muted"]).pack(
            side="left", anchor="s", padx=(12, 8), pady=(0, 5))
        tk.Label(head, text=t("Perfect Playlists and Music Discovery"), font=("Segoe UI", 10),
                 fg=PALETTE["text_muted"]).pack(side="left", anchor="s", pady=(0, 5))
        tk.Label(tab, text=t("Version {version}", version=version), font=LABEL_FONT).grid(row=1, column=0, sticky="w")
        tk.Label(tab, justify="left", wraplength=640, anchor="w",
                 text=t(ABOUT_INTRO)).grid(
            row=2, column=0, sticky="w", pady=(6, 14))

        # --- Links ---
        box = section(tab, t("Links"))
        links = [
            (t("User manual (PDF)"), self._open_manual, t("How everything in 24bit7 works.")),
            ("GitHub", REPO_URL, t("The code, issues and every release.")),
            ("README", f"{REPO_URL}/blob/{ref}/README.md", t("Overview, setup and what's new.")),
            (t("Release notes") if packaged else t("Releases"),
             f"{REPO_URL}/releases/tag/v{version}" if packaged else f"{REPO_URL}/releases",
             t("What changed in {version}.", version=version) if packaged else t("Every published version.")),
            (t("Reporting a problem"), f"{REPO_URL}/blob/{ref}/README.md#reporting-a-problem",
             t("What to send when something goes wrong.")),
        ]
        if FORUM_URL:
            links.append((t("JRiver forum thread"), FORUM_URL, t("Questions, ideas and feedback.")))
        for r, (text, target, blurb) in enumerate(links):
            self._about_link(box, text, target, r, blurb)

        # --- Voice Commands ---
        box = section(tab, t("Voice Commands"))
        note = tk.Frame(box)
        note.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        tk.Label(note, justify="left", wraplength=640, anchor="w",
                 text=(t("Voice commands only work with the needle drop Alexa skill, which you set up "
                       "yourself under a free Amazon developer account."))).pack(anchor="w")
        guide = tk.Frame(note)
        guide.pack(anchor="w", pady=(2, 0))
        tk.Label(guide, text=t("Full instructions:")).pack(side="left")
        g = tk.Label(guide, text=t("Setting up the Alexa skill"), fg=PALETTE["section_fg"], cursor="hand2",
                     font=("Segoe UI", 9, "underline"))
        g.pack(side="left", padx=(6, 0))
        g.bind("<Button-1>", lambda e: webbrowser.open_new_tab(f"{REPO_URL}/blob/{ref}/docs/MANUAL.md#setting-up-the-alexa-skill"))
        tk.Label(box, text=t('Say "Alexa, open needle drop", then a command, or all in one breath: '
                           '"Alexa, ask needle drop for music like Agnes Obel".'),
                 justify="left", wraplength=640, fg=PALETTE["help_fg"], font=HELP_FONT).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        for r, (say, get) in enumerate(VOICE_COMMAND_LIST, start=2):
            tk.Label(box, text=say, font=LABEL_FONT, anchor="w").grid(row=r, column=0, sticky="w", pady=1)
            tk.Label(box, text=t(get), anchor="w", justify="left", wraplength=420).grid(
                row=r, column=1, sticky="w", padx=(16, 0), pady=1)
        r = len(VOICE_COMMAND_LIST) + 2
        tk.Label(box, text=t("No command starts with \"play\": Alexa hands those to a music service instead."),
                 fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=r, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self._about_link(box, t("How Voice Commands work"), f"{REPO_URL}/blob/{ref}/docs/MANUAL.md#voice-commands",
                         r + 1, t("Every command, what you hear back, and how zones and devices fit together."))

        # --- Credits ---
        box = section(tab, t("Credits"))
        tk.Label(box, text=t("Recommendation data and playback come from:"), anchor="w").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        for r, (name, url) in enumerate(CREDITS, start=1):
            self._about_link(box, name, url, r)

        # --- Thanks ---
        box = section(tab, t("Thanks"))
        for r, (name, why) in enumerate(THANKS):
            tk.Label(box, text=name, font=LABEL_FONT, anchor="w").grid(row=r, column=0, sticky="nw", pady=1)
            tk.Label(box, text=t(why), anchor="w", justify="left", wraplength=420).grid(
                row=r, column=1, sticky="w", padx=(16, 0), pady=1)

        # --- Licence ---
        box = section(tab, t("Licence"))
        tk.Label(box, text=t("MIT Licence. Copyright (c) 2026 Ben Walker-Williams."), anchor="w").grid(
            row=0, column=0, sticky="w")
        self._about_link(box, t("Read the licence"), f"{REPO_URL}/blob/main/LICENSE", 1)

        # Wrapped text follows the window's width rather than a fixed number of pixels
        wrapped, todo = [], [tab]
        while todo:
            w = todo.pop()
            todo.extend(w.winfo_children())
            if isinstance(w, tk.Label) and int(float(str(w.cget("wraplength")) or 0)) > 0:
                wrapped.append(w)

        def rewrap(_e=None):
            right = tab.winfo_rootx() + tab.winfo_width()
            for label in wrapped:
                width = max(200, right - label.winfo_rootx() - 40)
                if int(float(str(label.cget("wraplength")))) != width:
                    label.config(wraplength=width)
        tab.bind("<Configure>", rewrap, add="+")

    # --- Keyboard Shortcuts ------------------------------------------------------

    def _build_shortcuts(self, box):
        if not hotkeys.AVAILABLE:
            tk.Label(box, text=t("Keyboard shortcuts need Windows."), fg=PALETTE["help_fg"],
                     font=HELP_FONT).grid(row=0, column=0, sticky="w")
            return
        tk.Label(box, text=t("Shortcuts apply to which zone:"), anchor="w").grid(row=0, column=0, sticky="w", pady=4)
        self.hotkey_zone_var = tk.StringVar(value=self.env.get("HOTKEY_ZONE", "") or hotkeys.NOW_PLAYING_ZONE)
        zone_cb = TCombobox(box, textvariable=self.hotkey_zone_var, state="readonly", width=28,
                            values=[hotkeys.NOW_PLAYING_ZONE])
        zone_cb.config(postcommand=lambda: zone_cb.config(
            values=[hotkeys.NOW_PLAYING_ZONE] + engine.zone_names(include_hidden=True)))
        zone_cb.grid(row=0, column=1, columnspan=3, sticky="w", padx=(12, 0))
        zone_cb.bind("<<ComboboxSelected>>", lambda e: self._hotkey_zone_changed(zone_cb))
        for r, (code, label) in enumerate(hotkeys.ACTIONS, start=1):
            self._shortcut_row(box, r, code, label, self.env.get(f"HOTKEY_{code}", ""))
        self.hotkey_box, self.profile_shortcut_widgets = box, []
        self._fill_profile_shortcuts()

    def _shortcut_row(self, box, r, code, label, value):
        """One shortcut: its title, the box that takes the keys, Clear, and a note for problems."""
        title = tk.Label(box, text=t(label), anchor="w")
        title.grid(row=r, column=0, sticky="w", pady=3)
        var = tk.StringVar(value=value)
        entry = tk.Entry(box, textvariable=var, width=24, state="readonly", cursor="hand2")
        entry.grid(row=r, column=1, sticky="w", padx=(12, 0))
        entry.bind("<Button-1>", lambda e: e.widget.focus_set())
        entry.bind("<FocusIn>", lambda e, c=code: self._hotkey_capture_start(c))
        entry.bind("<FocusOut>", lambda e, c=code: self._hotkey_capture_end(c))
        entry.bind("<KeyPress>", lambda e, c=code: self._hotkey_key(c, e, True))
        entry.bind("<KeyRelease>", lambda e, c=code: self._hotkey_key(c, e, False))
        clear = tk.Button(box, text=t("Clear"), width=7, command=lambda c=code: self._hotkey_clear(c))
        clear.grid(row=r, column=2, sticky="w", padx=(8, 0))
        note = tk.Label(box, text="", fg="#a33", font=HELP_FONT, anchor="w", justify="left")
        note.grid(row=r, column=3, sticky="w", padx=(10, 0))
        self.hotkey_vars[code], self.hotkey_notes[code] = var, note
        return [title, entry, clear, note]

    def _fill_profile_shortcuts(self):
        """A shortcut box per saved profile, "Load DJ", under the fixed shortcuts; rebuilt as profiles come and go."""
        box = getattr(self, "hotkey_box", None)
        if box is None:
            return
        for widget in self.profile_shortcut_widgets:
            widget.destroy()
        self.profile_shortcut_widgets = []
        for code in [c for c in self.hotkey_vars if hotkeys.is_profile(c)]:
            del self.hotkey_vars[code], self.hotkey_notes[code]
        env = read_env()
        for i, (code, _, name) in enumerate(hotkeys.profile_actions()):
            widgets = self._shortcut_row(box, len(hotkeys.ACTIONS) + 1 + i, code, t("Load {name}", name=name),
                                         env.get(f"HOTKEY_{code}", ""))
            if i == 0:
                widgets.append(help_mark(box, t("Each saved profile has a shortcut of its own that loads it, restarting "
                                              "24bit7 while JRiver keeps playing. A key that always lands on one profile "
                                              "suits a remote or an automation, where Switch Profiles' A to Z order can't "
                                              "be relied on. Pressed with that profile already loaded, it does nothing."),
                                         on=widgets[0]))
            self.profile_shortcut_widgets.extend(widgets)

    def refresh_hotkey_notes(self, problems=None):
        """Shows next to each box any shortcut Windows wouldn't take."""
        problems = hotkeys.errors() if problems is None else problems
        for code, note in getattr(self, "hotkey_notes", {}).items():
            note.config(text=problems.get(code, ""), fg="#a33")

    def _hotkey_restart(self):
        self.refresh_hotkey_notes(hotkeys.restart())

    def _hotkey_zone_changed(self, combo):
        value = self.hotkey_zone_var.get()
        try:
            write_env({"HOTKEY_ZONE": "" if value == hotkeys.NOW_PLAYING_ZONE else value})
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)
        combo.selection_clear()

    def _hotkey_save(self, code, combo):
        self.hotkey_vars[code].set(combo)
        if hotkeys.is_button(code):   # kept with the button, not in .env
            buttons.set_shortcut(code[len(hotkeys.BUTTON_PREFIX):], combo)
            return
        try:
            write_env({f"HOTKEY_{code}": combo})   # blank, not removed, so the change is picked up at once
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    def _hotkey_clear(self, code):
        self._hotkey_save(code, "")
        if self._hotkey_capturing is None:
            self._hotkey_restart()

    def _hotkey_capture_start(self, code):
        """While a box is being set, every shortcut is released, so pressing one doesn't start a playlist."""
        self._hotkey_capturing, self._hotkey_held = code, set()
        hotkeys.stop()
        self.hotkey_notes[code].config(text=t("Press the keys you want (Esc to cancel)"), fg=PALETTE["help_fg"])

    def _hotkey_capture_end(self, code):
        if self._hotkey_capturing != code:
            return
        self._hotkey_capturing, self._hotkey_held = None, set()
        self._hotkey_restart()

    def _hotkey_key(self, code, event, down):
        """Builds the shortcut from the keys held: modifiers first, then the key itself."""
        vk = event.keycode
        if vk in hotkeys.MODIFIER_VKS:
            (self._hotkey_held.add if down else self._hotkey_held.discard)(hotkeys.MODIFIER_VKS[vk])
            return "break"
        if not down:
            return "break"
        mods = set(self._hotkey_held)
        if event.state & 0x0001:
            mods.add("Shift")
        if event.state & 0x0004:
            mods.add("Ctrl")
        if event.state & 0x20000:
            mods.add("Alt")
        note = self.hotkey_notes[code]
        if event.keysym == "Escape" and not mods:
            self.focus_set()   # cancel: the box keeps what it had
            return "break"
        if event.keysym in ("Tab", "ISO_Left_Tab") and not mods:
            return None        # Tab still moves to the next control
        if hotkeys.key_name(vk) is None:
            note.config(text=t("That key can't be used for a shortcut."), fg="#a33")
            return "break"
        if not mods and hotkeys.needs_modifier(vk):
            note.config(text=t("Add Ctrl, Alt, Shift or Win to that key."), fg="#a33")
            return "break"
        combo = hotkeys.combo_text(mods, vk)
        for other, var in self.hotkey_vars.items():
            if other != code and var.get() == combo:
                note.config(text=t("Already used for {shortcut}.", shortcut=t(hotkeys.label(other))), fg="#a33")
                return "break"
        self._hotkey_save(code, combo)
        self.focus_set()   # done: leaving the box registers the shortcuts again
        return "break"

    def _startup_toggled(self):
        try:
            tray.set_startup(self.startup_var.get())
        except Exception as e:
            self.startup_var.set(tray.startup_command() is not None)
            messagebox.showerror(t("Start with Windows"), t("Couldn't change the startup setting: {error}", error=e), parent=self)
        self._show_startup_note()

    def _show_startup_note(self):
        lines = []
        current = tray.startup_command()
        if current and current != tray.launch_command():
            lines.append(t("Windows starts a different copy of 24bit7. Untick and tick again to start this one."))
        if not tray.available():
            lines.append(t("The tray needs pystray and Pillow: run  pip install pystray Pillow  and restart."))
        self.startup_note.config(text="\n".join(lines))
        if lines:
            self.startup_note.grid()
        else:
            self.startup_note.grid_remove()

    def _fill_zone_boxes(self):
        """Per zone: a Show tick (hidden zones drop off the Play tab) and a Default button."""
        self._zones_filled = True
        for child in self.zone_frame.winfo_children():
            child.destroy()
        engine.refresh_settings_if_changed()
        names = engine.zone_names(include_hidden=True)
        self.zone_vars, self.zone_radios = {}, {}
        if not names:
            tk.Label(self.zone_frame, text=t("No zones found: JRiver turned 24bit7 away. Set a login under "
                                             "Tools > Options > Media Network > Authentication in JRiver, "
                                             "and the same in Settings > Keys.") if engine.JRIVER_REFUSED[0] else
                     t("No zones found. Is JRiver running, with Media Network on?"),
                     fg=PALETTE["help_fg"], font=HELP_FONT, wraplength=scaled(self.zone_frame, 420),
                     justify="left").grid(row=0, column=0, sticky="w")
            return
        tk.Label(self.zone_frame, text=t("Show"), fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, sticky="w")
        tk.Label(self.zone_frame, text=t("Default"), fg=PALETTE["help_fg"], font=HELP_FONT).grid(
            row=0, column=1, sticky="w", padx=(24, 0))
        rb = ttk.Radiobutton(self.zone_frame, text=t("JRiver's active zone"), value="",
                             variable=self.default_zone_var, command=self._save_zone_settings)
        rb.grid(row=1, column=1, sticky="w", padx=(24, 0))
        self.zone_radios[""] = rb
        # A default zone JRiver can't see right now (speaker unplugged) still gets a row
        missing = [engine.DEFAULT_ZONE] if engine.DEFAULT_ZONE and engine.DEFAULT_ZONE not in names else []
        for r, name in enumerate(names + missing, start=2):
            if name in names:
                v = tk.BooleanVar(value=name not in engine.HIDDEN_ZONES)
                ttk.Checkbutton(self.zone_frame, text=name, variable=v,
                                command=self._save_zone_settings).grid(row=r, column=0, sticky="w")
                self.zone_vars[name] = v
            else:
                tk.Label(self.zone_frame, text=t("{name} (not found)", name=name), fg=PALETTE["help_fg"]).grid(row=r, column=0, sticky="w")
            rb = ttk.Radiobutton(self.zone_frame, value=name, variable=self.default_zone_var,
                                 command=self._save_zone_settings)
            rb.grid(row=r, column=1, sticky="w", padx=(24, 0))
            self.zone_radios[name] = rb
        self._sync_zone_controls()

    def _sync_zone_controls(self):
        """Default greys out while Follow is ticked, and for any hidden zone."""
        follow = self.follow_var.get()
        for name, rb in self.zone_radios.items():
            hidden = name in self.zone_vars and not self.zone_vars[name].get()
            rb.state(["disabled"] if follow or hidden else ["!disabled"])

    def _save_zone_settings(self):
        # Hiding the default zone puts the default back to JRiver's active zone
        default = self.default_zone_var.get()
        if default in self.zone_vars and not self.zone_vars[default].get():
            self.default_zone_var.set("")
        self._sync_zone_controls()
        # Zones hidden earlier but not in JRiver right now stay hidden
        hidden = {n for n, v in self.zone_vars.items() if not v.get()}
        hidden |= {n for n in engine.HIDDEN_ZONES if n not in self.zone_vars}
        try:
            write_env({"HIDDEN_ZONES": "|".join(sorted(hidden)),
                       "DEFAULT_ZONE": self.default_zone_var.get(),
                       "FOLLOW_ACTIVE_ZONE": "1" if self.follow_var.get() else "0"})
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    def _build_voice(self, nb):
        """Voice Commands: the listener switch, its key, New Playlists, the switch timing, and a test."""
        tab = self._scroll_tab(nb, N_("Voice Commands"))

        # --- Voice Commands: the switch and the key ---
        box = section(tab, t("Voice Commands"))
        self.voice_on = tk.BooleanVar(value=engine.VOICE_ENABLED)
        ttk.Checkbutton(box, text=t("Voice Commands (listen for commands from the Alexa skill)"),
                        variable=self.voice_on, command=self._voice_toggled).grid(
            row=0, column=0, columnspan=5, sticky="w")
        self.voice_status = tk.Label(box, text=self._voice_status_text(), fg=PALETTE["help_fg"], font=HELP_FONT,
                                     justify="left")
        self.voice_status.grid(row=1, column=0, columnspan=5, sticky="w")

        tk.Label(box, text=t("Key"), anchor="w").grid(row=2, column=0, sticky="w", pady=(12, 2))
        self.voice_key_var = tk.StringVar(value=engine.VOICE_KEY)
        key_box = tk.Frame(box)   # hidden like the other keys; Show is unticked every time Settings opens
        key_box.grid(row=2, column=1, sticky="w", padx=(12, 8), pady=(12, 2))
        key_entry = tk.Entry(key_box, textvariable=self.voice_key_var, width=40, state="readonly",
                             show="\u2022")
        key_entry.pack(side="left")
        show_key = tk.BooleanVar(value=False)
        ttk.Checkbutton(key_box, text=t("Show"), variable=show_key,
                       command=lambda: key_entry.config(show="" if show_key.get() else "\u2022")).pack(
            side="left", padx=(6, 0))
        tk.Button(box, text=t("Copy"), width=8, command=self._voice_copy_key).grid(row=2, column=2, sticky="w", pady=(12, 2))
        tk.Button(box, text=t("New key"), width=max(8, len(t("New key")) + 2), command=self._voice_new_key).grid(
            row=2, column=3, sticky="w", padx=(8, 0), pady=(12, 2))
        help_mark(box, t("The Alexa skill sends this key with every command; anything without it is refused. "
                       "24bit7 only listens on this PC. The tunnel set up for the skill connects it to Amazon.")
                  ).grid(row=2, column=4, sticky="w", padx=(8, 0), pady=(12, 2))

        new_title = tk.Label(box, text=t("New Playlists"), anchor="w")
        new_title.grid(row=3, column=0, sticky="w", pady=(8, 2))
        self.voice_new_var = tk.StringVar(value=option_label(VOICE_NEW_OPTIONS, engine.VOICE_NEW_PLAYLISTS))
        new_cb = TCombobox(box, textvariable=self.voice_new_var, values=[l for _, l in VOICE_NEW_OPTIONS],
                           state="readonly", width=16)
        new_cb.grid(row=3, column=1, sticky="w", padx=(12, 8), pady=(8, 2))
        new_cb.bind("<<ComboboxSelected>>", lambda e: write_env(
            {"VOICE_NEW_PLAYLISTS": option_code(VOICE_NEW_OPTIONS, self.voice_new_var.get())}))
        help_mark(box, t("After this track: the song playing finishes, what was queued after it is cleared, and "
                         "the new playlist follows. A stopped or paused zone starts straight away.\n"
                         "Play now: the new playlist takes over at once.\n"
                         "For playlists you ask for by voice or through the listener. Albums, songs, your JRiver "
                         "playlists and shuffles always play at once, and \"more like this\" always waits."),
                  on=new_title)

        # --- Switching: the devices themselves are under Settings > Devices (a tab again, 5 Nov 2026) ---
        box = section(tab, t("Switching"),
                      t("Each Alexa device, the zone it plays to and whether \"switch\" can move the music there "
                        "are set under Settings > Devices."))
        timing = tk.Frame(box)
        timing.grid(row=0, column=0, sticky="w")
        tk.Label(timing, text=t("Switch Timing Adjustment")).pack(side="left")
        self.switch_timing_var = tk.StringVar()
        spin = tk.Spinbox(timing, from_=-3.0, to=3.0, increment=0.25, format="%.2f", width=6,
                          textvariable=self.switch_timing_var, command=self._save_switch_timing)
        spin.pack(side="left", padx=(8, 4))
        self.switch_timing_var.set(f"{voice.switch_adjust_ms() / 1000:.2f}")
        spin.bind("<FocusOut>", self._save_switch_timing)
        spin.bind("<Return>", self._save_switch_timing)
        tk.Label(timing, text=t("seconds")).pack(side="left")
        help_mark(timing, t("Fine-tunes switching to a networked (DLNA) speaker such as a Sonos, which holds a "
                          "second or so of music before you hear it. If it repeats the last moment you heard in "
                          "the other room, move this towards minus; if it skips a little, towards plus. Switching "
                          "to a zone on this PC ignores it.")).pack(side="left", padx=(8, 0))

        # --- Test ---
        box = section(tab, t("Test"), t("Sends a pretend command, as if a device had heard it. "
                                   "The build itself shows in the Play tab log."))
        test = tk.Frame(box)
        test.grid(row=0, column=0, sticky="w")
        tk.Label(test, text=t("Music like")).pack(side="left")
        self.voice_test_artist = tk.Entry(test, width=24)
        self.voice_test_artist.insert(0, "Agnes Obel")
        self.voice_test_artist.pack(side="left", padx=(6, 12))
        tk.Label(test, text=t("on")).pack(side="left")
        self.voice_test_zone = ttk.Combobox(test, state="readonly", width=22,
                                            postcommand=lambda: self.voice_test_zone.config(values=engine.zone_names()))
        self.voice_test_zone.pack(side="left", padx=(6, 12))
        tk.Button(test, text=t("Send test"), width=10, command=self._voice_test).pack(side="left")
        self.voice_test_result = tk.Label(box, text="", fg=PALETTE["help_fg"], font=HELP_FONT, justify="left")
        self.voice_test_result.grid(row=1, column=0, sticky="w", pady=(6, 0))

        # --- Guides: links to the two Voice Commands documents on GitHub ---
        box = section(tab, t("Guides"))
        for r, (title, url, blurb) in enumerate(VOICE_DOCS):
            link = tk.Label(box, text=t(title), fg=PALETTE["section_fg"], cursor="hand2", font=("Segoe UI", 10, "underline"))
            link.grid(row=r, column=0, sticky="w", pady=2)
            link.bind("<Button-1>", lambda e, u=url: webbrowser.open_new_tab(u))
            tk.Label(box, text=t(blurb), fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=r, column=1, sticky="w", padx=(12, 0))

        tab.bind("<<Shown>>", lambda e: self.voice_status.config(text=self._voice_status_text()))

    @staticmethod
    def _voice_status_text(status=None):
        """The listener's status, and under it whether the skill that last called in is up to date (22 Nov 2026)."""
        skill = voice.skill_shown()
        return voice.status_shown(status) + ("\n" + skill if skill else "")

    def _voice_toggled(self):
        updates = {"VOICE_ENABLED": "1" if self.voice_on.get() else "0"}
        if self.voice_on.get() and not engine.VOICE_KEY:
            updates["VOICE_KEY"] = voice.new_key()
        try:
            write_env(updates)
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)
        self._voice_restart()

    def _voice_restart(self):
        self.voice_status.config(text=self._voice_status_text(voice.restart()))
        self.voice_key_var.set(engine.VOICE_KEY or "")

    def _voice_copy_key(self):
        self.clipboard_clear()
        self.clipboard_append(self.voice_key_var.get())

    def _voice_new_key(self):
        if engine.VOICE_KEY and not messagebox.askyesno(
                t("New key"), t("The Alexa skill will need the new key as well. Make a new one?"), parent=self):
            return
        try:
            write_env({"VOICE_KEY": voice.new_key()})
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)
        self._voice_restart()

    def _save_switch_timing(self, *_):
        """Saves the Switch Timing Adjustment, kept to quarter seconds between -3 and 3."""
        try:
            value = float(self.switch_timing_var.get())
        except ValueError:
            value = voice.switch_adjust_ms() / 1000
        value = max(-3.0, min(3.0, round(value * 4) / 4))
        self.switch_timing_var.set(f"{value:.2f}")
        try:
            write_env({"SWITCH_TIMING": f"{value:.2f}"})
        except Exception as e:
            messagebox.showerror(t("Save failed"), str(e), parent=self)

    def _voice_test(self):
        if not voice.status().startswith("Listening"):
            self.voice_test_result.config(text=t("Switch Voice Commands on first."))
            return
        zone = self.voice_test_zone.get()
        artist = self.voice_test_artist.get().strip()
        if not zone or not artist:
            self.voice_test_result.config(text=t("Type an artist and pick a zone to test with."))
            return
        self.voice_test_result.config(text=t("Sending..."))
        result = []
        # sent from a background thread, so the window never waits on the listener
        threading.Thread(target=lambda: result.append(voice.send_test(artist, zone)), daemon=True).start()

        def show():
            if result:
                self.voice_test_result.config(text=t("Alexa would {what}", what=result[0]))
            else:
                self.after(200, show)
        self.after(200, show)

    def _build_search_sites(self, nb):
        """Discover search sites: which stores and reference sites to open per row."""
        tab = self._scroll_tab(nb, N_("Discover"))
        ttk.Style(self).configure("Big.TCheckbutton", font="S24.body")   # the Settings size, like every other tick (3 Nov 2026)
        cols = 4

        def ticks(box, group, options, chosen):
            for c in range(cols):
                box.grid_columnconfigure(c, weight=1, uniform="sites")   # equal-width columns
            self.vars[group] = {}
            for i, (code, label) in enumerate(options):
                v = tk.BooleanVar(value=code in chosen)
                self.vars[group][code] = v
                ttk.Checkbutton(box, text=label, variable=v, command=self._save,
                                style="Big.TCheckbutton").grid(
                    row=i // cols, column=i % cols, sticky="w", padx=(0, 16), pady=2)

        # Carry over a pre-1.1.0 single DIGITAL_STORE if the new key isn't there yet.
        stores_raw = self.env.get("DIGITAL_STORES", self.env.get("DIGITAL_STORE", "bandcamp"))
        box = section(tab, t("Stores"),
                      t("Search by artist and track. Each ticked site gets its own button on the Discover tab. "
                      "At least one store must stay ticked."))
        ticks(box, "DIGITAL_STORES", engine.STORE_OPTIONS,
              [x.strip().lower() for x in stores_raw.split(",") if x.strip()])
        box = section(tab, t("Reference"), t("Search the artist, for a discography. Each ticked site gets its own "
                                        "button on the Discover tab."))
        ticks(box, "REFERENCE_SITES", engine.REFERENCE_OPTIONS, self._csv_list("REFERENCE_SITES", ""))
        # Record Label sits with the reference sites, but keeps its own setting (DISCOVER_LABEL), on unless unticked
        self.vars["DISCOVER_LABEL"] = tk.BooleanVar(
            value=self.env.get("DISCOVER_LABEL", "1").strip().lower() in ("1", "true", "yes"))
        n = len(engine.REFERENCE_OPTIONS)
        label_tick = ttk.Checkbutton(box, text=t("Record Label"), variable=self.vars["DISCOVER_LABEL"],
                                     command=self._save, style="Big.TCheckbutton")
        label_tick.grid(row=n // cols, column=n % cols, sticky="w", padx=(0, 16), pady=2)
        Tooltip(label_tick, t("Adds a Label button to the Discover tab. It finds who released the selected track "
                            "and opens the label on Bandcamp, so buying it supports the artist through their label."))
        box = section(tab, t("Listen"), t("Search by artist and track. Each ticked site gets its own button on the "
                                     "Discover tab."))
        ticks(box, "LISTEN_SITES", engine.LISTEN_OPTIONS, self._csv_list("LISTEN_SITES", "youtube"))
        box = section(tab, t("Create Playlist"),
                      t("Tick rows on the Discover tab, then make them into one playlist to listen through. Each "
                      "ticked service gets its own button there. YouTube opens them in your browser; Tidal puts "
                      "them in your playlist called 24bit7, in place of what was there (sign in under Settings > "
                      "Keys). This is for the Discover tab only: the Play tab's Output list is set under "
                      "Settings > Other > Additional Outputs."))
        ticks(box, "PLAYLIST_SITES", engine.PLAYLIST_OPTIONS, self._csv_list("PLAYLIST_SITES", "youtube"))

        box = section(tab, t("Custom sites"),
                      t("To add a site: search for anything on it, copy the address from your browser, then replace "
                      "your search words with {query}. Example: https://www.prestomusic.com/search?q={query}\n"
                      "Clear the button name to remove a site. Only links starting with http:// or https:// "
                      "are used."))
        box.grid_columnconfigure(1, weight=1)   # the link field takes whatever width is left
        for c, heading in enumerate((t("Button name"), t("Search link"), t("Search by"))):
            tk.Label(box, text=heading, fg=PALETTE["help_fg"], font=HELP_FONT).grid(
                row=0, column=c, sticky="w", padx=(0, 8))
        for n in range(1, engine.CUSTOM_SITE_SLOTS + 1):
            name_var = tk.StringVar(value=self.env.get(f"CUSTOM_SITE_{n}_NAME", ""))
            url_var = tk.StringVar(value=self.env.get(f"CUSTOM_SITE_{n}_URL", ""))
            artist_only = self.env.get(f"CUSTOM_SITE_{n}_MODE", "track").strip().lower() == "artist"
            mode_var = tk.StringVar(value="Artist only" if artist_only else "Artist and track")
            self.vars[f"CUSTOM_SITE_{n}_NAME"] = name_var
            self.vars[f"CUSTOM_SITE_{n}_URL"] = url_var
            self.vars[f"CUSTOM_SITE_{n}_MODE"] = mode_var
            name_entry = tk.Entry(box, textvariable=name_var, width=18)
            name_entry.grid(row=n, column=0, sticky="w", padx=(0, 8), pady=2)
            url_entry = tk.Entry(box, textvariable=url_var, width=20)
            url_entry.grid(row=n, column=1, sticky="ew", padx=(0, 8), pady=2)
            for entry in (name_entry, url_entry):
                entry.bind("<FocusOut>", self._save)   # save when leaving the field
            mode_cb = TCombobox(box, textvariable=mode_var, state="readonly", width=16,
                                   values=[N_("Artist and track"), N_("Artist only")])
            mode_cb.grid(row=n, column=2, sticky="w", pady=2)
            mode_cb.bind("<<ComboboxSelected>>", self._save)

    # --- helpers -----------------------------------------------------------

    # --- Multiroom (experimental, 9 Nov 2026) -------------------------------------------------------------

    def _build_multiroom(self, tab):
        """
        Settings > Other > Multiroom: the Speakers' DAC plays what the Sonos zone plays, in step, with JRiver's
        DSP. Off by default; ticked, Output on the Play tab gains Multiroom. The two zones are picked; the
        speaker, the DAC and the DLNA server are found (_multiroom_refresh, on a thread). The three numbers come
        from the profiles until typed over or nudged. Calibrate waits for stage three.
        """
        box = self._mr_box = section(
            tab, t("Multiroom"),
            t("The Speakers play what the Sonos plays, in step and with your Speakers DSP, so the two rooms sound "
              "as one. Tick Enable Multiroom and the Play tab's Output list gains Multiroom: a build goes to the "
              "leader zone and the Speakers follow it. Experimental: tested on one Sonos One and a Chord Hugo TT over "
              "ASIO. Two steps in JRiver first: see the note on DLNA server."))
        env = self.env
        tk.Label(box, text=t("experimental: tested on one Sonos One and a Chord Hugo TT over ASIO"),
                 fg=PALETTE["help_fg"], font=HELP_FONT).grid(row=0, column=0, columnspan=4, sticky="w")
        self.vars["MULTIROOM_ENABLED"] = tk.BooleanVar(value=env.get("MULTIROOM_ENABLED", "0") in ("1", "true", "yes"))
        tick = ttk.Checkbutton(box, text=t("Enable Multiroom"), variable=self.vars["MULTIROOM_ENABLED"],
                               command=self._multiroom_changed, style="Big.TCheckbutton")
        tick.grid(row=1, column=0, columnspan=4, sticky="w", pady=(4, 6))
        for key, default in (("MULTIROOM_LEADER", ""), ("MULTIROOM_FOLLOWER", ""), ("MULTIROOM_SERVER", "Multiroom"),
                             ("MULTIROOM_SPEAKER", ""), ("MULTIROOM_DEVICE", ""), ("MULTIROOM_START", "90"),
                             ("MULTIROOM_RESUME", "95"), ("MULTIROOM_DAC", "1660"), ("MULTIROOM_FROM", "profiles")):
            self.vars[key] = tk.StringVar(value=env.get(key, default) or default)
        parts = self._mr_parts = []
        self._mr_setting = False        # True while the code sets a number, so the trace doesn't call it typed
        self._mr_speaker_found = None   # the one Sonos found: ip, name, model, householdId, groupId
        self._mr_refreshing = False
        zones = engine.zone_names(include_hidden=True)

        def label(row, text, note):
            lab = tk.Label(box, text=text, font=LABEL_FONT, anchor="w")
            lab.grid(row=row, column=0, sticky="w", padx=(24, 0), pady=3)
            Tooltip(lab, note)
            parts.append(lab)
            return lab

        def zone_box(row, key):
            var = self.vars[key]
            shown = tk.StringVar(value=var.get() or t("Not set"))
            cb = TCombobox(box, textvariable=shown, state="readonly", width=18,
                           values=[t("Not set")] + zones + ([var.get()] if var.get() and var.get() not in zones else []))
            cb.grid(row=row, column=1, sticky="w", padx=(12, 0))

            def picked(_e=None):
                cb.selection_clear()
                var.set("" if shown.get() == t("Not set") else shown.get())
                self._multiroom_changed()
            cb.bind("<<ComboboxSelected>>", picked)
            parts.append(cb)
            return cb

        label(2, t("Leader"), t("The JRiver zone that plays to the speaker. A build with Output on Multiroom goes here, "
                                 "and the Speakers follow it."))
        self._mr_leader_cb = zone_box(2, "MULTIROOM_LEADER")
        label(3, t("Speaker"), t("The speaker found on the network, and the profile 24bit7 knows it by. Check Clock reads "
                                  "its clock for ten seconds while something plays and says whether it can be followed."))
        cell = tk.Frame(box)
        cell.grid(row=3, column=1, columnspan=3, sticky="w", padx=(12, 0))
        self._mr_speaker = tk.Label(cell, text=t("Not looked yet."), fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self._mr_speaker.pack(side="left")
        self._mr_speaker_entry = ttk.Entry(cell, textvariable=self.vars["MULTIROOM_SPEAKER"], width=14)   # more than one Sonos
        self.vars["MULTIROOM_SPEAKER"].trace_add("write", lambda *a: self._multiroom_text_changed())
        self._mr_check = tk.Button(cell, text=t("Check Clock"), width=12, command=self._multiroom_check_clock)
        self._mr_check.pack(side="left", padx=(16, 0))
        parts.extend([self._mr_speaker, self._mr_check])
        self._mr_clock = tk.Label(box, text="", font=HELP_FONT, anchor="w", justify="left", wraplength=scaled(box, 640))
        self._mr_clock.grid(row=4, column=1, columnspan=3, sticky="w", padx=(12, 0))
        label(5, t("Follower"), t("The zone whose DAC follows: the Speakers. 24bit7 stops this zone in JRiver while "
                                   "Multiroom plays, so the DAC is free."))
        self._mr_follower_cb = zone_box(5, "MULTIROOM_FOLLOWER")
        label(6, t("Plays through"), t("The output device: JRiver's device for the follower zone, matched to its ASIO "
                                        "driver. ASIO is recommended; WASAPI is untested. A box to type the device's "
                                        "name appears only if nothing matched."))
        cell = tk.Frame(box)
        cell.grid(row=6, column=1, columnspan=3, sticky="w", padx=(12, 0))
        self._mr_device = tk.Label(cell, text=t("Not looked yet."), fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self._mr_device.pack(side="left")
        self._mr_device_entry = ttk.Entry(cell, textvariable=self.vars["MULTIROOM_DEVICE"], width=26)   # shown when nothing matched
        self.vars["MULTIROOM_DEVICE"].trace_add("write", lambda *a: self._multiroom_text_changed())
        parts.append(self._mr_device)
        label(7, t("DLNA server"), t("JRiver's DLNA server the Speakers fetch the tracks from, with your Speakers DSP and "
                                      "24-bit. Set up once in JRiver: Tools > Options > Media Network > Add or configure "
                                      "DLNA servers, a server called Multiroom with Format PCM 24-bit; then save the "
                                      "Speakers zone's DSP as a preset and load it in the server's DSP Studio."))
        cell = tk.Frame(box)
        cell.grid(row=7, column=1, columnspan=3, sticky="w", padx=(12, 0))
        server = ttk.Entry(cell, textvariable=self.vars["MULTIROOM_SERVER"], width=14)
        server.pack(side="left")
        self.vars["MULTIROOM_SERVER"].trace_add("write", lambda *a: self._multiroom_text_changed())
        self._mr_server = tk.Label(cell, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self._mr_server.pack(side="left", padx=(10, 0))
        parts.extend([server, self._mr_server])
        tk.Label(box, text=t("Adjustments"), font=LABEL_FONT).grid(row=8, column=0, columnspan=4, sticky="w",
                                                                  padx=(24, 0), pady=(10, 2))
        numbers = (("MULTIROOM_START", t("Start"), t("ms"), 0, 500,
                    t("How far the speaker's sound runs behind its counter at the start of a track, and so everything "
                      "after. The rooms sound like an echo from the first note? Change this by ten and listen.")),
                   ("MULTIROOM_RESUME", t("Resume"), t("ms"), 0, 500,
                    t("The same after a jump within a track. Out of step only after a jump? Change this.")),
                   ("MULTIROOM_DAC", t("DAC delay"), t("samples"), 0, 20000,
                    t("The DAC's own delay, in samples, so it shrinks at higher rates: 1,660 is 38 ms at 44.1 kHz and "
                      "9 ms at 192. Worked out per track from its rate.")))
        for row, (key, title, unit, lo, hi, note) in enumerate(numbers, start=9):
            label(row, title, note)
            cell = tk.Frame(box)
            cell.grid(row=row, column=1, columnspan=3, sticky="w", padx=(12, 0))
            spin = tk.Spinbox(cell, from_=lo, to=hi, textvariable=self.vars[key], width=7)
            spin.pack(side="left")
            tk.Label(cell, text=unit, fg=PALETTE["help_fg"], font=HELP_FONT).pack(side="left", padx=(6, 0))
            self.vars[key].trace_add("write", lambda *a: self._multiroom_numbers_changed())
            parts.append(spin)
        label(12, t("Nudge"), t("While music plays in both rooms, moves Start by five milliseconds; the Speakers shift as "
                                 "you listen, and the number is saved as you go."))
        cell = tk.Frame(box)
        cell.grid(row=12, column=1, columnspan=3, sticky="w", padx=(12, 0))
        for text, ms in (("-5 ms", -5), ("+5 ms", 5)):
            b = tk.Button(cell, text=text, width=7, command=lambda ms=ms: self._multiroom_nudge(ms))
            b.pack(side="left", padx=(0, 8))
            parts.append(b)
        self._mr_from = tk.Label(box, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w", justify="left",
                                 wraplength=scaled(box, 760))
        self._mr_from.grid(row=13, column=0, columnspan=4, sticky="w", padx=(24, 0), pady=(4, 0))
        cal = self._mr_calibrate = tk.Button(box, text=t("Calibrate..."), width=12, command=self._multiroom_calibrate)
        cal.grid(row=14, column=0, sticky="w", padx=(24, 0), pady=(10, 0))
        Tooltip(cal, t("One phone recording, about three minutes, sitting where you listen, measures Start, Resume "
                       "and the DAC delay for your kit, and says whether two fresh starts agree."))
        parts.append(cal)
        self._mr_calib_win = None
        self._multiroom_set_from()
        self._sync_multiroom_parts()
        tab.bind("<<Shown>>", lambda e: self._multiroom_refresh(), add="+")

    def _multiroom_profiles(self):
        """(speaker profile, DAC profile) for what was found, Generic and unknown until then."""
        found = self._mr_speaker_found
        speaker = mr_profiles.pick_speaker("Sonos" if found else "", (found or {}).get("model", ""))
        dac = mr_profiles.pick_dac(getattr(self, "_mr_dac_hint", ""), getattr(self, "_mr_dac_name", ""))
        return speaker, dac

    def _multiroom_set_from(self):
        speaker, dac = self._multiroom_profiles()
        key, values = mr_profiles.source_key(self.vars["MULTIROOM_FROM"].get(), speaker, dac)
        self._mr_from.config(text=t(SOURCE_LINES[key], **values))

    def _sync_multiroom_parts(self):
        """Everything under the tick is greyed out while Multiroom is off."""
        on = self.vars["MULTIROOM_ENABLED"].get()
        for w in self._mr_parts:
            try:
                w.config(state=("readonly" if isinstance(w, ttk.Combobox) else "normal") if on else "disabled")
            except tk.TclError:
                pass
        if not on:
            self._mr_speaker.config(text=t("Multiroom is off."))
            self._mr_device.config(text=t("Multiroom is off."))
            self._mr_server.config(text="")
            self._mr_clock.config(text="")

    def _multiroom_changed(self):
        """The tick or a zone changed: save, the Play tab's Output list follows, and the follower restarts if it runs."""
        self._save()
        engine.refresh_settings_if_changed()
        self._sync_multiroom_parts()
        play = getattr(self, "play", None)
        if play is not None:
            play.outputs_changed()          # Multiroom unticked while Output is on it: back to Same zone
            if hasattr(play, "_sync_multiroom"):
                play._sync_multiroom()      # new zones reach a running follower
        self._multiroom_refresh()

    def _multiroom_text_changed(self):
        self._save()

    def _multiroom_numbers_changed(self):
        """A number typed by hand: the profiles no longer say where the numbers came from."""
        if self._mr_setting:
            return
        if self.vars["MULTIROOM_FROM"].get() != "typed":
            self.vars["MULTIROOM_FROM"].set("typed")
        self._save()
        self._multiroom_set_from()

    def _multiroom_set_numbers(self, start, resume, dac):
        self._mr_setting = True
        try:
            self.vars["MULTIROOM_START"].set(f"{start:g}")
            self.vars["MULTIROOM_RESUME"].set(f"{resume:g}")
            self.vars["MULTIROOM_DAC"].set(str(int(dac)))
        finally:
            self._mr_setting = False

    def _multiroom_nudge(self, ms):
        """Start moves by ms, saved, and the running follower shifts the Speakers as you listen."""
        try:
            start = float(self.vars["MULTIROOM_START"].get() or 0)
        except ValueError:
            start = 90.0
        self._mr_setting = True
        try:
            self.vars["MULTIROOM_START"].set(f"{start + ms:g}")
        finally:
            self._mr_setting = False
        self.vars["MULTIROOM_FROM"].set("typed")
        self._save()
        self._multiroom_set_from()
        play = getattr(self, "play", None)
        link = getattr(play, "multiroom", None)
        if link is not None:
            link.nudge(ms)

    def _multiroom_refresh(self):
        """Finds the speaker, the DAC and the DLNA server on a thread, then shows them."""
        if not self.vars["MULTIROOM_ENABLED"].get() or self._mr_refreshing:
            return
        self._mr_refreshing = True
        self._mr_speaker.config(text=t("Looking..."))
        self._mr_device.config(text=t("Looking..."))
        self._mr_server.config(text=t("Looking..."))
        room = self.vars["MULTIROOM_SPEAKER"].get().strip() or None
        server = self.vars["MULTIROOM_SERVER"].get().strip() or "Multiroom"
        follower = self.vars["MULTIROOM_FOLLOWER"].get().strip()
        typed_device = self.vars["MULTIROOM_DEVICE"].get().strip()

        def work():
            found = {"speakers": [], "server": None, "hint": "", "device": None, "problem": ""}
            try:
                found["speakers"] = mr_sonos.find(room)
            except Exception as e:
                found["problem"] = str(e)
            try:
                found["server"] = mr_fetch.find_server(server)
            except Exception:
                pass
            if follower:
                try:
                    hint = typed_device or mr_mcws.JRiver(env=engine.ENV_FILE).device(follower)[0]
                    found["hint"] = hint
                    idx = mr_output.find_device(hint)
                    if idx is not None:
                        found["device"] = mr_output._sd().query_devices(idx)["name"]
                except KeyError:
                    found["hint"] = ""
                except Exception as e:
                    found["problem"] = found["problem"] or str(e)
            try:
                self.after(0, lambda: self._multiroom_show_found(found))
            except (tk.TclError, RuntimeError):
                pass
        import threading
        threading.Thread(target=work, daemon=True, name="multiroom-find").start()

    def _multiroom_show_found(self, found):
        self._mr_refreshing = False
        try:
            if not self._mr_speaker.winfo_exists():
                return   # the page was torn down while the lookup ran (Settings reopened)
        except tk.TclError:
            return
        if not self.vars["MULTIROOM_ENABLED"].get():
            return
        speakers = found["speakers"]
        self._mr_speaker_found = speakers[0] if len(speakers) == 1 else None
        self._mr_speaker_entry.pack_forget()
        if not speakers:
            self._mr_speaker.config(text=t("No Sonos found on the network.") + (f" ({found['problem']})" if found["problem"] else ""))
        elif len(speakers) > 1:
            names = ", ".join(s["name"] for s in speakers)
            self._mr_speaker.config(text=t("More than one Sonos: {names}. Type the room you want:", names=names))
            self._mr_speaker_entry.pack(side="left", padx=(8, 0), before=self._mr_check)
        else:
            s = speakers[0]
            profile = mr_profiles.pick_speaker("Sonos", s.get("model", ""))
            self._mr_speaker.config(text=f"{s['name']} · {s.get('model') or 'Sonos'}  ·  "
                                    + t("profile: {name}", name=profile["name"])
                                    + ("" if profile["tested"] else "  " + t("(untested)")))
        self._mr_dac_hint, self._mr_dac_name = found["hint"], found["device"] or ""
        if not self.vars["MULTIROOM_FOLLOWER"].get().strip():
            self._mr_device.config(text=t("Pick the follower zone first."))
            self._mr_device_entry.pack_forget()
        elif found["device"]:
            dac = mr_profiles.pick_dac(found["hint"], found["device"])
            self._mr_device.config(text=f"{found['device']}  ·  " + t("profile: {name}", name=dac["name"] or t("unknown DAC")))
            self._mr_device_entry.pack_forget()
        else:
            self._mr_device.config(text=t("Nothing matches {hint}. Type the device's name:", hint=repr(found["hint"]))
                                   if found["hint"] else t("JRiver gave no device for the follower zone. Type the device's name:"))
            self._mr_device_entry.pack(side="left", padx=(8, 0))
        if found["server"]:
            self._mr_server.config(text=t("Found at {base}.", base=found["server"]))
        else:
            self._mr_server.config(text=t("Not found: is it on in JRiver's Media Network settings?"))
        if self.vars["MULTIROOM_FROM"].get() == "profiles":
            speaker, dac = self._multiroom_profiles()
            self._multiroom_set_numbers(speaker["start"], speaker["resume"], dac["dac"])
            self._save()
        self._multiroom_set_from()

    def _multiroom_check_clock(self):
        """Reads the speaker's clock for ten seconds on a thread and shows the verdict in its colour."""
        s = self._mr_speaker_found
        if s is None:
            self._mr_clock.config(text=t("Find the speaker first: it shows on the Speaker row once Multiroom is on."),
                                  fg=VERDICT_FG["amber"])
            return
        self._mr_check.config(state="disabled", text=t("Checking..."))
        self._mr_clock.config(text=t("Reading the clock for ten seconds..."), fg=PALETTE["help_fg"])

        def work():
            try:
                verdict = clockcheck.measure(s["ip"], s.get("householdId"), s.get("groupId"))
            except Exception as e:
                verdict = clockcheck.Verdict("red", t("Couldn't read the clock ({e}).", e=e), 0, False, None, None,
                                             None, {})
            try:
                self.after(0, lambda: self._multiroom_show_verdict(verdict))
            except (tk.TclError, RuntimeError):
                pass
        import threading
        threading.Thread(target=work, daemon=True, name="multiroom-clock").start()

    def _multiroom_show_verdict(self, verdict):
        try:
            self._mr_check.config(state="normal", text=t("Check Clock"))
            text = t(CLOCK_VERDICTS[verdict.key], **verdict.values) if verdict.key in CLOCK_VERDICTS else verdict.text
            self._mr_clock.config(text=text, fg=VERDICT_FG.get(verdict.colour, PALETTE["help_fg"]))
        except tk.TclError:
            pass   # the page was torn down while the clock was read

    # --- Calibrate (stage three, 9 Nov 2026) --------------------------------------------------------------
    def _multiroom_calibrate(self):
        """
        The Calibrate Multiroom window: three steps, Play Test Sound (the run, in both rooms, on a thread), Load
        Recording... (decode and solve on a thread), the result, Use These Numbers and Copy a Line for the Forum.
        The numbers are saved only on Use These Numbers (Ben, 9 Nov 2026).
        """
        from multiroom import calibrate as mr_calibrate
        win = self._mr_calib_win
        if win is not None and win.winfo_exists():
            win.lift()
            win.focus_set()
            return win
        win = self._mr_calib_win = tk.Toplevel(self)
        win.title(t("Calibrate Multiroom"))
        win.transient(self.winfo_toplevel())
        win.resizable(False, False)
        body = tk.Frame(win, padx=16, pady=12)
        body.pack(fill="both", expand=True)
        wrap = scaled(body, 560)
        steps = (t("Sit where you usually listen, with both rooms on. Start a voice recording on your phone."),
                 t("Press Play Test Sound. Clicks play in both rooms for about three minutes: a fresh start, a jump, a "
                   "stop and start again, then the DAC at 192 kHz. Stop the recording when the clicks stop."),
                 t("Get the recording onto this PC (Drive, email, a cable) and press Load Recording..."))
        for n, text in enumerate(steps, start=1):
            row = tk.Frame(body)
            row.pack(fill="x", pady=(0, 6))
            tk.Label(row, text=str(n), font=LABEL_FONT, fg=PALETTE["section_fg"], width=2, anchor="n").pack(side="left")
            tk.Label(row, text=text, justify="left", anchor="w", wraplength=wrap).pack(side="left", fill="x")
        buttons = tk.Frame(body)
        buttons.pack(fill="x", pady=(6, 4))
        self._mr_play_btn = tk.Button(buttons, text=t("Play Test Sound"), width=16, command=self._calibrate_play)
        self._mr_play_btn.pack(side="left")
        self._mr_load_btn = tk.Button(buttons, text=t("Load Recording..."), width=18, command=self._calibrate_load)
        self._mr_load_btn.pack(side="left", padx=(10, 0))
        self._mr_calib_status = tk.Label(body, text="", justify="left", anchor="w", wraplength=wrap, font=HELP_FONT,
                                         fg=PALETTE["help_fg"])
        self._mr_calib_status.pack(fill="x", pady=(4, 0))
        self._mr_calib_result = tk.Label(body, text="", justify="left", anchor="w", wraplength=wrap)
        self._mr_calib_result.pack(fill="x", pady=(6, 0))
        actions = tk.Frame(body)
        actions.pack(fill="x", pady=(8, 0))
        self._mr_use_btn = tk.Button(actions, text=t("Use These Numbers"), width=18, state="disabled",
                                     command=self._calibrate_use)
        self._mr_use_btn.pack(side="left")
        self._mr_copy_btn = tk.Button(actions, text=t("Copy a Line for the Forum"), width=24, state="disabled",
                                      command=self._calibrate_copy)
        self._mr_copy_btn.pack(side="left", padx=(10, 0))
        source = self.vars["MULTIROOM_FROM"].get()
        last = t("Last time: {date}.", date=source[len("recording:"):]) if source.startswith("recording:") else \
            t("Not calibrated yet: the numbers come from the profiles, or were typed.")
        tk.Label(body, text=last + " " + t("Redo it if you change the DAC, its driver settings or the Speakers' DSP."),
                 justify="left", anchor="w", wraplength=wrap, font=HELP_FONT, fg=PALETTE["help_fg"]).pack(fill="x", pady=(10, 0))
        self._mr_calib_result_data = None
        self._mr_calib_folder = os.path.join(engine.APP_DIR, "calibration")
        if not self.vars["MULTIROOM_ENABLED"].get() or self._mr_speaker_found is None:
            self._mr_play_btn.config(state="disabled")
            self._mr_calib_status.config(text=t("Turn Multiroom on and let it find the speaker first; Load Recording "
                                                "works without that."))
        return win

    def _calibrate_say(self, text, colour=None):
        """A line in the window's status, on Tk's thread."""
        def show():
            try:
                self._mr_calib_status.config(text=text, fg=colour or PALETTE["help_fg"])
            except tk.TclError:
                pass
        self.after(0, show)

    def _calibrate_play(self):
        from multiroom import calibrate as mr_calibrate
        play = getattr(self, "play", None)
        link = getattr(play, "multiroom", None)
        if link is None:
            self._mr_calib_status.config(text=t("The Play tab isn't up yet, so the test sound can't play."))
            return
        settings = engine.multiroom_settings()
        jr = mr_mcws.JRiver(env=engine.ENV_FILE)
        run = mr_calibrate.Run(jr, link, settings["leader"], settings, self._mr_calib_folder, say=self._calibrate_say)
        self._mr_play_btn.config(state="disabled")
        self._mr_load_btn.config(state="disabled")

        def work():
            try:
                run.go()
                self._calibrate_say(t("Done: stop the recording, get it onto this PC, then Load Recording..."))
            except Exception as e:
                self._calibrate_say(t("The run stopped: {e}", e=e), VERDICT_FG["red"])
            finally:
                def back():
                    try:
                        self._mr_play_btn.config(state="normal")
                        self._mr_load_btn.config(state="normal")
                    except tk.TclError:
                        pass
                self.after(0, back)
        import threading
        threading.Thread(target=work, daemon=True, name="multiroom-calibration").start()
        self._mr_calibrate_run = run   # the tests look at it

    def _calibrate_load(self, path=None):
        from tkinter import filedialog
        from multiroom import calibrate as mr_calibrate, calibrate_fit
        if path is None:
            path = filedialog.askopenfilename(parent=self._mr_calib_win, title=t("Load Recording"),
                                              filetypes=[(t("Recordings"), "*.m4a *.wav *.mp3 *.flac *.aac *.ogg *.wma"),
                                                         (t("All files"), "*.*")])
        if not path:
            return
        log_path = os.path.join(self._mr_calib_folder, mr_calibrate.LOG_NAME)
        if not os.path.isfile(log_path):
            self._mr_calib_status.config(text=t("There's no run to match the recording to: press Play Test Sound first."),
                                         fg=VERDICT_FG["amber"])
            return
        self._mr_calib_status.config(text=t("Reading the recording..."), fg=PALETTE["help_fg"])
        self._mr_load_btn.config(state="disabled")

        def work():
            try:
                wav = mr_calibrate.decode(path, out_dir=self._mr_calib_folder)
                result = calibrate_fit.solve(wav, log_path)
            except Exception as e:
                self.after(0, lambda: self._calibrate_show(None, str(e)))
                return
            self.after(0, lambda: self._calibrate_show(result, None))
        import threading
        threading.Thread(target=work, daemon=True, name="multiroom-solve").start()

    def _calibrate_show(self, result, error):
        try:
            self._mr_load_btn.config(state="normal")
        except tk.TclError:
            return
        if error:
            self._mr_calib_status.config(text=t("Couldn't read the recording: {e}", e=error), fg=VERDICT_FG["red"])
            return
        if not result.ok:
            lines = [t(CALIBRATION_PROBLEMS.get(key, "{passage}"), **values) for key, values in result.problems]
            self._mr_calib_status.config(text=t("The recording couldn't be trusted, so nothing is changed."),
                                         fg=VERDICT_FG["amber"])
            self._mr_calib_result.config(text="\n".join(lines) + "\n" + t("Try again with the phone nearer the middle "
                                                                          "of the two rooms, and quiet around it."),
                                         fg=VERDICT_FG["amber"])
            self._mr_calib_result_data = None
            self._mr_use_btn.config(state="disabled")
            self._mr_copy_btn.config(state="disabled")
            return
        self._mr_calib_result_data = result
        self._mr_calib_status.config(text=t("Read the recording: every passage found."), fg=PALETTE["help_fg"])
        text = t("Calibrated. Start {start} ms, Resume {resume} ms, DAC delay {dac} samples. Starts repeat within "
                 "{repeat} ms.", start=f"{result.start:g}", resume=f"{result.resume:g}", dac=result.dac,
                 repeat=f"{result.repeat:g}")
        if result.repeat > 20:
            text += " " + t("That's a big wobble between two starts: expect to hear it.")
        self._mr_calib_result.config(text=text, fg=VERDICT_FG["green"] if result.repeat <= 20 else VERDICT_FG["amber"])
        self._mr_use_btn.config(state="normal")
        self._mr_copy_btn.config(state="normal")

    def _calibrate_use(self):
        r = self._mr_calib_result_data
        if r is None:
            return
        self._multiroom_set_numbers(r.start, r.resume, r.dac)
        self.vars["MULTIROOM_FROM"].set(f"recording:{_today()}")
        self._save()
        self._multiroom_set_from()
        play = getattr(self, "play", None)
        if play is not None and hasattr(play, "_sync_multiroom"):
            play._sync_multiroom()   # a running follower takes the new numbers
        self._mr_calib_status.config(text=t("Saved. The follower uses these numbers from its next start."),
                                     fg=VERDICT_FG["green"])

    def _calibrate_copy(self):
        r = self._mr_calib_result_data
        if r is None:
            return
        speaker, dac = self._multiroom_profiles()
        found = self._mr_speaker_found or {}
        line = (f"Multiroom calibration: {found.get('model') or speaker.get('name') or 'speaker'}, "
                f"{getattr(self, '_mr_dac_name', '') or dac.get('name') or 'DAC'}, "
                f"Start {r.start:g} ms, Resume {r.resume:g} ms, DAC {r.dac} samples, starts within {r.repeat:g} ms, "
                f"{_today()}.")
        self.clipboard_clear()
        self.clipboard_append(line)
        self._mr_calib_status.config(text=t("Copied: {line}", line=line), fg=PALETTE["help_fg"])

    def _build_recent(self, tab):
        """
        Recent Playlists (sprint item 9, as drawn 9 Dec 2026): builds saved in JRiver's "24bit7 Recent" folder, the
        last so many kept, so JRemote or Panel on a phone can play them. Not in Profiles.
        """
        import recent
        box = section(tab, t("Recent Playlists"),
                      t("Builds saved as JRiver playlists in a folder of their own, Playlists > {folder}, so JRemote "
                        "or Panel on a phone can play them. 24bit7 only deletes what it saved there itself: move one "
                        "out of the folder and it's yours to keep.", folder=recent.FOLDER))
        env = lambda key: self.env.get(key, recent.DEFAULTS[key])
        on = lambda key: str(env(key)).strip().lower() in ("1", "true", "yes", "on")

        tk.Label(box, text=t("Keep the Last"), anchor="w").grid(row=0, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=0, column=1, sticky="w", padx=(12, 0), pady=4)
        keep = str(env("RECENT_KEEP")).strip().lower()
        self.vars["RECENT_KEEP"] = tk.StringVar(value="∞" if keep == "inf" else
                                                (keep if keep in recent.KEEP_CHOICES else "12"))
        keep_cb = TCombobox(cell, textvariable=self.vars["RECENT_KEEP"], state="readonly", width=4,
                            values=[c if c != "inf" else "∞" for c in recent.KEEP_CHOICES])
        keep_cb.pack(side="left")
        keep_cb.bind("<<ComboboxSelected>>", lambda e: (keep_cb.selection_clear(), self._save()))
        help_mark(cell, t("How many of 24bit7's playlists the folder holds, whoever saved them. When there are more, "
                          "the oldest goes. ∞ never deletes any: you tidy up in JRiver.")).pack(side="left",
                                                                                               padx=(8, 0))

        tk.Label(box, text=t("Save Every Build"), anchor="w").grid(row=1, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=1, column=1, sticky="w", padx=(12, 0), pady=4)
        self.vars["RECENT_EVERY"] = tk.BooleanVar(value=on("RECENT_EVERY"))
        ttk.Checkbutton(cell, text=t("Here too, as each one finishes"), variable=self.vars["RECENT_EVERY"],
                        command=self._save).pack(side="left")
        help_mark(cell, t("Off to start. On, every build that plays in a JRiver zone is saved here as it finishes, "
                          "voice builds included; not Review, YouTube or Tidal, or each round of Non-stop. The phone "
                          "remote's Save Playlist to JRiver always lands here.")).pack(side="left", padx=(8, 0))

        tk.Label(box, text=t("Name Starts With"), anchor="w").grid(row=2, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=2, column=1, sticky="w", padx=(12, 0), pady=4)
        self.vars["RECENT_PREFIX"] = tk.StringVar(value=env("RECENT_PREFIX"))
        tk.Entry(cell, textvariable=self.vars["RECENT_PREFIX"], width=16).pack(side="left")
        help_mark(cell, t("Yours to change, or leave empty. With nothing in it and nothing ticked below, every build "
                          "is called 24bit7, so each one replaces the last.")).pack(side="left", padx=(8, 0))

        tk.Label(box, text=t("Then"), anchor="w").grid(row=3, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=3, column=1, sticky="w", padx=(12, 0), pady=4)
        for key, label in (("RECENT_DATE", N_("Date")), ("RECENT_TIME", N_("Time")), ("RECENT_SEED", N_("Seed"))):
            self.vars[key] = tk.BooleanVar(value=on(key))
            ttk.Checkbutton(cell, text=t(label), variable=self.vars[key],
                            command=self._recent_changed).pack(side="left", padx=(0, 12))
        self.recent_example = tk.Label(box, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self.recent_example.grid(row=4, column=1, sticky="w", padx=(12, 0))
        self.vars["RECENT_PREFIX"].trace_add("write", lambda *_: self._recent_changed())
        self._recent_example()

    def _build_phone_remote(self, tab):
        """
        Phone Remote (sprint item 10, as drawn 9 Dec 2026): On or Off, the address with a QR code of it, and the code
        typed once on each phone. The buttons are picked on each phone, so there's nothing else to set here.
        """
        box = section(tab, t("Phone Remote"),
                      t("A page on your phone, on the home WiFi: what's playing, Stop and Skip Track, a search of "
                        "your library, up to six of your playlists, and Send To a zone or Save Playlist to JRiver. "
                        "Scan the code with the phone's camera, type the code once, then Add to Home screen from the "
                        "browser's menu. It only answers on the home network, and only while 24bit7 is running. The "
                        "first time it's switched on, Windows may ask whether 24bit7 may use the network: allow it "
                        "on private networks."))
        self._remote_box = box
        tk.Label(box, text=t("Phone Remote"), anchor="w").grid(row=0, column=0, sticky="w", pady=4)
        cell = tk.Frame(box)
        cell.grid(row=0, column=1, sticky="w", padx=(12, 0), pady=4)
        on = str(self.env.get("REMOTE_ON", "0")).strip().lower() in ("1", "true", "yes", "on")
        self.vars["REMOTE_ON"] = tk.StringVar(value=N_("On") if on else N_("Off"))
        remote_cb = TCombobox(cell, textvariable=self.vars["REMOTE_ON"], values=[N_("On"), N_("Off")],
                              state="readonly", width=8)
        remote_cb.pack(side="left")
        remote_cb.bind("<<ComboboxSelected>>", lambda e: (remote_cb.selection_clear(), self._remote_changed()))
        self._remote_rows = tk.Frame(box)
        self._remote_rows.grid(row=1, column=0, columnspan=3, sticky="w")
        self._remote_draw()

    def _remote_draw(self):
        """The address, its QR code and the code, while the remote is on."""
        import remote
        for w in self._remote_rows.winfo_children():
            w.destroy()
        if self.vars["REMOTE_ON"].get() not in ("On", t("On")):
            return
        rows = self._remote_rows
        tk.Label(rows, text=t("Address"), anchor="nw").grid(row=0, column=0, sticky="nw", pady=4)
        cell = tk.Frame(rows)
        cell.grid(row=0, column=1, sticky="w", padx=(12, 0), pady=4)
        url = remote.address()
        self._remote_qr = None
        try:
            import base64
            import io
            import segno
            buf = io.BytesIO()
            segno.make(url, error="m").save(buf, kind="png", scale=scaled(self, 4), border=2)
            self._remote_qr = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            tk.Label(cell, image=self._remote_qr, bd=0).pack(side="left", anchor="n")
        except Exception as e:   # no QR: the address alone still works
            engine.debug(f"Phone Remote: no QR code ({e})")
        words = tk.Frame(cell)
        words.pack(side="left", anchor="n", padx=(12, 0))
        shown = tk.Entry(words, width=len(url) + 2, relief="flat")
        shown.insert(0, url)
        shown.config(state="readonly")
        shown.pack(anchor="w")
        tk.Label(words, text=t("Point the phone's camera at the code and tap the link, or type the address. Then "
                               "Add to Home screen from the browser's menu. Home network only."),
                 fg=PALETTE["help_fg"], font=HELP_FONT, justify="left", wraplength=scaled(self, 300)).pack(
            anchor="w", pady=(6, 0))
        tk.Label(rows, text=t("Code"), anchor="w").grid(row=1, column=0, sticky="w", pady=4)
        cell = tk.Frame(rows)
        cell.grid(row=1, column=1, sticky="w", padx=(12, 0), pady=4)
        tk.Label(cell, text=" ".join(remote.code()), font=("Segoe UI", 12, "bold")).pack(side="left")
        tk.Label(cell, text=t("Typed once on each phone."), fg=PALETTE["help_fg"], font=HELP_FONT).pack(
            side="left", padx=(12, 0))
        tk.Label(rows, text=t("Buttons"), anchor="w").grid(row=2, column=0, sticky="w", pady=4)
        tk.Label(rows, text=t("Chosen on each phone, with the cog beside Your Buttons."), fg=PALETTE["help_fg"],
                 font=HELP_FONT).grid(row=2, column=1, sticky="w", padx=(12, 0), pady=4)

    def _remote_changed(self):
        """Switched on or off: a code made the first time, saved, and the listener started or stopped."""
        import remote
        on = self.vars["REMOTE_ON"].get() in ("On", t("On"))
        updates = {"REMOTE_ON": "1" if on else "0"}
        if on and not remote.code():
            updates["REMOTE_CODE"] = remote.new_code()
        write_env(updates)
        os.environ.update(updates)
        line = remote.restart()
        if line:
            messagebox.showwarning(t("Phone Remote"), line, parent=self)
        self._remote_draw()

    def _recent_example(self):
        import recent
        v = self.vars
        name = recent.name_for("Air", prefix=v["RECENT_PREFIX"].get(), date=v["RECENT_DATE"].get(),
                               clock=v["RECENT_TIME"].get(), with_seed=v["RECENT_SEED"].get())
        self.recent_example.config(text=t("A build from Air would be called: {name}", name=name))

    def _recent_changed(self):
        self._recent_example()
        self._save()

    def _build_additional_outputs(self, tab):
        """
        Additional Outputs: the streaming services the Play tab's Output list offers besides
        JRiver's zones, each with its own settings under it, greyed out while it's unticked.
        """
        box = section(tab, t("Additional Outputs"),
                      t("Besides your JRiver zones, the Play tab's Output list can send a playlist to these. "
                      "Untick one to take it out of the list. Discover's Create Playlist buttons are set "
                      "separately, under Settings > Discover."))
        chosen = self._csv_list("EXTRA_OUTPUTS", "youtube")
        self.vars["EXTRA_OUTPUTS"] = {code: tk.BooleanVar(value=code in chosen) for code, _ in engine.OUTPUT_OPTIONS}
        self._output_parts = {}   # code -> the widgets greyed out while it's unticked

        # YouTube, with the two settings it had under General before
        tick = ttk.Checkbutton(box, text="YouTube", variable=self.vars["EXTRA_OUTPUTS"]["youtube"],
                               command=self._extra_outputs_changed, style="Big.TCheckbutton")
        tick.grid(row=0, column=0, columnspan=3, sticky="w", pady=(2, 0))
        Tooltip(tick, t("Output on YouTube opens the playlist in your browser, as one YouTube playlist."))
        tk.Label(box, text=t("YouTube playlist length"), anchor="w").grid(row=1, column=0, sticky="w",
                                                                         padx=(24, 0), pady=4)
        self.vars["YOUTUBE_PLAYLIST_LENGTH"] = tk.StringVar(value=self.env.get("YOUTUBE_PLAYLIST_LENGTH", "50"))
        cell = tk.Frame(box)
        cell.grid(row=1, column=1, sticky="w", padx=(12, 0))
        spin = tk.Spinbox(cell, from_=5, to=50, textvariable=self.vars["YOUTUBE_PLAYLIST_LENGTH"], width=6,
                          command=self._save)
        spin.pack(side="left")
        help_mark(cell, t("How many videos a playlist holds when Output is set to YouTube (5 to 50). "
                        "50 is the most YouTube allows in one playlist link.")).pack(side="left", padx=(8, 0))
        self.vars["YOUTUBE_PLAYLIST_LENGTH"].trace_add("write", self._save)
        self.vars["PREFER_OFFICIAL_VIDEOS"] = tk.BooleanVar(
            value=self.env.get("PREFER_OFFICIAL_VIDEOS", "0") in ("1", "true", "yes"))
        cell = tk.Frame(box)
        cell.grid(row=2, column=0, columnspan=3, sticky="w", padx=(24, 0), pady=4)
        official = ttk.Checkbutton(cell, text=t("Prefer official music videos"),
                                   variable=self.vars["PREFER_OFFICIAL_VIDEOS"], command=self._save)
        official.pack(side="left")
        help_mark(cell, t("YouTube Music usually plays the audio-only version of a song, shown with the album cover. Tick this to play the artist's official music video instead, where one exists. Videos can run longer than the song because of intros and outros, and a few may not play in your region. Songs without an official video still play as audio.")).pack(side="left", padx=(8, 0))
        self._output_parts["youtube"] = [spin, official]

        # Tidal, with whether you're signed in
        tick = ttk.Checkbutton(box, text="Tidal", variable=self.vars["EXTRA_OUTPUTS"]["tidal"],
                               command=self._extra_outputs_changed, style="Big.TCheckbutton")
        tick.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        Tooltip(tick, t("Output on Tidal puts the playlist in your Tidal playlist called 24bit7, in place of "
                      "what was there. Rename it in Tidal to keep it."))
        self._tidal_output_note = tk.Label(box, text="", fg=PALETTE["help_fg"], font=HELP_FONT, anchor="w")
        self._tidal_output_note.grid(row=4, column=0, columnspan=3, sticky="w", padx=(24, 0), pady=4)
        title = tk.Label(box, text=t("Open In"), anchor="w")
        title.grid(row=5, column=0, sticky="w", padx=(24, 0), pady=4)
        Tooltip(title, t("Where the playlist opens once it's filled: the Tidal app, or Tidal's website in your "
                       "browser. If the app isn't installed, it opens on the website. The console offers the "
                       "other one too."))
        self.vars["TIDAL_OPEN"] = tk.StringVar(
            value="Tidal Web" if self.env.get("TIDAL_OPEN", "app").strip().lower() == "web" else "Tidal App")
        open_cb = TCombobox(box, textvariable=self.vars["TIDAL_OPEN"], values=[N_("Tidal App"), N_("Tidal Web")],
                               state="readonly", width=12)
        open_cb.grid(row=5, column=1, sticky="w", padx=(12, 0))
        open_cb.bind("<<ComboboxSelected>>", lambda e: (open_cb.selection_clear(), self._save()))
        self._output_parts["tidal"] = [self._tidal_output_note, open_cb]
        self._sync_output_parts()

    def _sync_output_parts(self):
        """Greys out an unticked service's own settings, and says whether you're signed in to Tidal."""
        if not hasattr(self, "_output_parts"):
            return
        self._tidal_output_note.config(
            text=t("Signed in to Tidal.") if engine.tidal_signed_in()
            else t("Not signed in yet: Settings > Keys, Sign In to Tidal."))
        for code, parts in self._output_parts.items():
            on = self.vars["EXTRA_OUTPUTS"][code].get()
            for w in parts:
                try:
                    w.config(state=("readonly" if isinstance(w, ttk.Combobox) else "normal") if on else "disabled")
                except tk.TclError:
                    pass

    def _extra_outputs_changed(self):
        self._save()
        engine.refresh_settings_if_changed()
        self._sync_output_parts()
        play = getattr(self, "play", None)
        if play is not None:
            play.outputs_changed()   # an Output that's been unticked goes back to Same zone

    def _csv_list(self, key, default):
        return [x.strip().lower() for x in self.env.get(key, default).split(",") if x.strip()]

    def _show_help(self, key):
        title, body = KEY_HELP[key]
        messagebox.showinfo(t(title), t(body), parent=self)