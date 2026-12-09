import os
import sys
import requests
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
import time
import random
import re
import csv
import unicodedata
import json
import contextlib
import types as _types
import sqlite3
from datetime import datetime, timedelta

import i18n
from i18n import N_, t, tn


def app_dir():
    """
    The folder the app lives in, whether running as plain Python or as a
    frozen (PyInstaller) build. All data files (.env, database, legacy CSV)
    are anchored here, so launching from a shortcut, the taskbar or another
    working directory always finds the same files.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = app_dir()
VERSION = "1.47.3"


def git_branch(folder):
    """
    The branch a source checkout in folder is on, read from its .git (a folder, or a worktree's file pointing
    at one), without running git. '' for no checkout, a detached HEAD or anything unreadable.
    """
    git = os.path.join(folder, ".git")
    try:
        if os.path.isfile(git):
            with open(git, encoding="utf-8") as f:
                line = f.read().strip()
            if not line.startswith("gitdir:"):
                return ""
            gitdir = line[len("gitdir:"):].strip()
            gitdir = gitdir if os.path.isabs(gitdir) else os.path.join(folder, gitdir)
        elif os.path.isdir(git):
            gitdir = git
        else:
            return ""
        with open(os.path.join(gitdir, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
    except OSError:
        return ""
    prefix = "ref: refs/heads/"
    return head[len(prefix):] if head.startswith(prefix) else ""


def dev_copy():
    """
    True for a copy run from source on a branch other than main, such as Ben's dev folder, so the window can
    say so and he can tell which 24bit7 is running (11 Nov 2026). The packaged app and a main checkout: False.
    """
    if getattr(sys, "frozen", False):
        return False
    branch = git_branch(APP_DIR)
    return bool(branch) and branch != "main"
ENV_FILE = os.path.join(APP_DIR, ".env")
ACTIVE_ZONE = "-1"      # MCWS shorthand for whichever zone JRiver has active
SEED_ZONE_NAME = None   # the Now Playing tab's Zone choice; None = active zone. Set by the GUI, never saved
OUTPUT_OVERRIDE = None  # a zone name that beats the Output setting for one run (voice commands)
VOICE_BUILD = False     # True while a build asked for by voice runs: it plays in the room of the Echo that heard it
OUTPUT_DROPPED = None   # "multiroom", "youtube" or "tidal": what Output asks for in .env while it isn't switched on
MULTIROOM_NAME = "Multiroom"   # the feature's entry in the Output and Zone lists; a feature name, never translated
MODERATOR_OVERRIDE = None  # True/False beats the AI_MODERATOR setting for one run
PROFILE = {}               # a button's settings (buttons.run), laid over .env for the build in progress
RELEASES_API = "https://api.github.com/repos/24bit7/24bit7/releases?per_page=100"
RELEASES_PAGE = "https://github.com/24bit7/24bit7/releases/"
WHATS_NEW_MOST = 10   # releases listed by name in the new-version note; older ones are counted


def _version_numbers(text):
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def release_headline(body):
    """
    The release notes' bold first sentence, as plain text (12 Nov 2026): every release's notes open with one.
    '' when the notes don't, so the line falls back to version and link.
    """
    m = re.match(r"\s*\*\*(.+?)\*\*", str(body or ""), re.S)
    if not m:
        return ""
    text = " ".join(m.group(1).replace("*", "").split())
    return text if 0 < len(text) <= 300 else ""


def whats_new():
    """
    Every published 24bit7 newer than this one, asked once at start-up (30 Oct 2026, in place of an updater; the
    whole list since 17 Nov 2026, Ben: so you can tell whether it's worth updating). A dict: "latest" and "link" (the
    newest and its release page, only ever ours), "releases" [(version, headline)] newest first, and "zip" and
    "sha256", the newest's download and its fingerprint ("" unless both are on our own release). None when up to
    date, offline, or GitHub says anything odd.
    """
    try:
        r = requests.get(RELEASES_API, timeout=10, headers={"Accept": "application/vnd.github+json"})
        r.raise_for_status()
        rows = []
        for rel in r.json():
            if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
                continue
            version = str(rel.get("tag_name") or "").lstrip("vV")
            if re.fullmatch(r"\d+\.\d+\.\d+", version) and _version_numbers(version) > _version_numbers(VERSION):
                rows.append((_version_numbers(version), version, rel))
        if not rows:
            return None
        rows.sort(key=lambda row: row[0], reverse=True)
        _, latest, rel = rows[0]
        link = str(rel.get("html_url") or "")
        if not link.startswith(RELEASES_PAGE):   # only ever our own release page
            link = f"{RELEASES_PAGE}tag/v{latest}"
        assets = {str(a.get("name")): str(a.get("browser_download_url") or "")
                  for a in rel.get("assets") or [] if isinstance(a, dict)}
        name = f"24bit7-v{latest}-windows.zip"
        ours = f"{RELEASES_PAGE}download/v{latest}/"
        zip_url, sha_url = assets.get(name, ""), assets.get(name + ".sha256", "")
        if not (zip_url.startswith(ours) and sha_url.startswith(ours)):
            zip_url = sha_url = ""
        return {"latest": latest, "link": link, "zip": zip_url, "sha256": sha_url,
                "releases": [(version, release_headline(rel.get("body"))) for _, version, rel in rows]}
    except Exception:
        return None


def newer_release():
    """(version, link, headline) of the newest 24bit7 when it's newer than this one, else None."""
    info = whats_new()
    return (info["latest"], info["link"], info["releases"][0][1]) if info else None


def whats_new_lines(info):
    """The new-version note: a heading, then each newer release's headline, newest first, the oldest counted."""
    import library   # here rather than at the top: library imports engine
    lines = [t("Note: 24bit7 {latest} is out (you have {version}). New since yours:",
               latest=info["latest"], version=VERSION)]
    shown = info["releases"][:WHATS_NEW_MOST]
    lines += [f"  {version}  {headline}".rstrip() for version, headline in shown]
    rest = len(info["releases"]) - len(shown)
    if rest:
        lines.append("  " + (t("and one older release") if rest == 1 else
                             t("and {n} older releases", n=library.number_words(rest) if i18n.LANGUAGE == "en" else rest)))
    return lines


def say_if_newer(report=print):
    """The new-version note, as plain lines with the link, for a console with no buttons. Runs off the main thread."""
    info = whats_new()
    if info:
        for line in whats_new_lines(info):
            report(line)
        report("  " + t("Download: {link}", link=info["link"]))


# --- Update Now (17 Nov 2026) ---
# Ben asked again for updating from inside the app, now the note says what's new. 24bit7 itself downloads the
# release zip and its fingerprint, checks one against the other and unpacks the zip beside its own folder, so the
# swap is a rename on the same drive. update.ps1 then waits for 24bit7 to close, keeps the old copy as
# "<folder> <old version> backup", puts the new one in its place, copies across everything of yours the new one
# doesn't ship (.env, 24bit7.db, profiles, logs) and starts it; anything going wrong puts the old copy back. It
# leaves update_result.txt for the next start to say how it went. Only for the built program.

UPDATE_SCRIPT = "update.ps1"
UPDATE_RESULT = "update_result.txt"
UPDATE_TEXTS = "update_texts.json"
# update.ps1's own lines, as it says them in English. It runs with 24bit7 closed, so launch_update hands it these
# in the language 24bit7 is set to (22 Nov 2026; English only before). tests/test_update_now.py holds the two lists
# together: a line in the script that isn't here would stay English for everyone.
UPDATE_LINES = [N_("Updating 24bit7 to {new}"),
                N_("Updating 24bit7 from {old} to {new}."),
                N_("Waiting for 24bit7 to close..."),
                N_("The update didn't start: {why}"),
                N_("Your old copy is kept as {folder}."),
                N_("Your settings, history and profiles are copied across."),
                N_("The update didn't finish: {why}"),
                N_("Putting your old copy back."),
                N_("It couldn't be put back ({why}). Your old copy is in {folder}."),
                N_("Starting 24bit7 {new}.")]
UPDATE_PENDING = None   # (unpacked folder, version) once Update Now has a release ready: run on closing


def can_update(info):
    """Whether Update Now can be offered: the built program, and a release with its zip and fingerprint."""
    return bool(info and info.get("zip") and info.get("sha256") and getattr(sys, "frozen", False))


def update_folder(latest):
    """Where a new release is downloaded and unpacked: beside 24bit7's own folder, on the same drive."""
    parent, leaf = os.path.split(os.path.normpath(APP_DIR))
    return os.path.join(parent, f"{leaf} update {latest}")


def _download(url, path):
    with requests.get(url, stream=True, timeout=30) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)


def _download_text(url):
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    return r.text


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_update(info, report=print):
    """
    Downloads the newest release beside this copy, checks it against its fingerprint and unpacks it. The unpacked
    24bit7 folder, or None with the reason in the console and nothing left behind. Runs off the main thread.
    """
    import shutil
    import zipfile
    work = update_folder(info["latest"])
    try:
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        archive = os.path.join(work, f"24bit7-v{info['latest']}-windows.zip")
        report(t("Downloading 24bit7 {latest}...", latest=info["latest"]))
        _download(info["zip"], archive)
        wanted = (_download_text(info["sha256"]).split() or [""])[0].strip().lower()
        if not wanted or wanted != _sha256(archive):
            raise ValueError(t("the download doesn't match the fingerprint published with it"))
        report(t("Checked: it's the release GitHub published."))
        unpacked = os.path.join(work, "new")
        with zipfile.ZipFile(archive) as z:
            root = os.path.realpath(unpacked)
            for name in z.namelist():   # nothing may land outside the folder it's unpacked into
                if not os.path.realpath(os.path.join(unpacked, name)).startswith(root + os.sep):
                    raise ValueError(t("the download holds a file that would land outside its folder"))
            z.extractall(unpacked)
        found = [os.path.dirname(os.path.join(dirpath, "24bit7.exe")) for dirpath, _, files in os.walk(unpacked)
                 if "24bit7.exe" in files]
        if not found:
            raise ValueError(t("the download has no 24bit7.exe in it"))
        return min(found, key=len)
    except Exception as e:
        shutil.rmtree(work, ignore_errors=True)
        report(t("Problem: the update couldn't be got ready ({e}). Nothing was changed.", e=e))
        return None


def write_update_texts(folder):
    """update.ps1's lines in the chosen language, as a file for it to read. Its path, or "" if it couldn't be written
    (the script then speaks English)."""
    try:
        path = os.path.join(folder, UPDATE_TEXTS)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({line: t(line) for line in UPDATE_LINES}, f, ensure_ascii=False)
        return path
    except Exception as e:
        debug(f"The update window's lines couldn't be handed over: {e}")
        return ""


def launch_update(new_dir, latest):
    """Starts update.ps1, from a copy in the update folder, in a window of its own; 24bit7 then closes."""
    import shutil
    import subprocess
    script = os.path.join(update_folder(latest), UPDATE_SCRIPT)
    shutil.copyfile(os.path.join(getattr(sys, "_MEIPASS", APP_DIR), UPDATE_SCRIPT), script)
    texts = write_update_texts(update_folder(latest))
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script,
                      "-AppDir", os.path.normpath(APP_DIR), "-NewDir", new_dir, "-WorkDir", update_folder(latest),
                      "-Version", latest, "-OldVersion", VERSION, "-WaitPid", str(os.getpid()),
                      *(["-Texts", texts] if texts else [])],
                     cwd=os.path.dirname(os.path.normpath(APP_DIR)),
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def update_outcome():
    """
    How the last update went, from the note update.ps1 leaves (read once, then removed): ("ok", old version, the
    old copy's folder), ("failed", reason, ""), or None.
    """
    path = os.path.join(APP_DIR, UPDATE_RESULT)
    try:
        with open(path, encoding="utf-8-sig") as f:
            parts = f.read().strip().split("\t")
        os.remove(path)
    except OSError:
        return None
    if parts[0] == "ok" and len(parts) >= 3:
        return "ok", parts[1], parts[2]
    if parts[0] == "failed":
        return "failed", parts[1] if len(parts) > 1 else "", ""
    return None


def say_update_outcome(report=print):
    """The console line after an update: done, and where the old copy is; or what stopped it."""
    outcome = update_outcome()
    if not outcome:
        return
    if outcome[0] == "ok":
        report(t("Note: Updated to {version}. Your old copy is in {folder}: delete it once you're happy.",
                 version=VERSION, folder=outcome[2]))
    else:
        report(t("Problem: The update didn't finish ({why}), and your antivirus may have stopped it. Your old copy "
                 "is back. Download the new one from the release page instead: {link}",
                 why=outcome[1] or t("no reason given"), link=RELEASES_PAGE + "latest"))


# The settings a button carries its own copy of (Settings > Buttons), laid over .env by buttons.run
# Consensus per matching kind: (on, circle size, lists that must agree, fall back when short, fewer than how many
# tracks counts as short). Set by load_settings; see there.
INNER_CIRCLE = {"artists": (False, 3, 2, False, 10), "tracks": (False, 3, 2, False, 10)}
COMBINE_TRACE = None   # while a playlist of two or more configs builds: [(config index, keys sent)]; see buttons.run
COMBINE_INDEX = 0      # which config is building
HOSTS_PLAYED = False   # a later config of a mix whose first is Artist's Top Tracks: the seed artist's own are played
# A source stack (Ben, 2 Dec 2026: "count across the whole stack"): while a later source builds, artist key -> tracks
# the earlier sources already gave, so "at most N by one artist" means the whole playlist, not each tab. None alone.
STACK_PER = None


def stack_per():
    """The per-artist counts a build starts from: the earlier sources' in a stack, else none."""
    return dict(STACK_PER or {})


def stack_counts(keys):
    """Artist key (as tagged in the library) -> how many of these tracks are theirs."""
    out = {}
    for k in keys:
        owner = owner_key("", k)
        if owner:
            out[owner] = out.get(owner, 0) + 1
    return out

PROFILE_KEYS = {
    "sources": ["SIMILAR_SOURCES", "SIMILAR_MIN_AGREEMENT", "LISTENBRAINZ_ALGORITHM", "SIMILAR_TRACK_SOURCES",
                "SIMILAR_TRACK_MIN_AGREEMENT", "LISTENBRAINZ_TRACK_ALGORITHM", "TOP_TRACK_SOURCES", "AI_MODERATOR",
                "AI_MODERATOR_ARTISTS", "AI_MODERATOR_TRACKS"],
    "playlist": ["SIMILAR_ARTIST_TRACK_COUNT", "SIMILAR_ARTIST_TRACK_LIMIT", "SIMILAR_ARTIST_LIMIT",
                 "TRACKS_PER_ARTIST_POOL",
                 "TRACKS_PER_ARTIST_PICK", "SIMILAR_TRACK_COUNT", "SIMILAR_TRACK_PER_ARTIST", "SIMILAR_TRACK_ORDER",
                 "SIMILAR_TRACK_VARIETY",
                 "TOP_TRACKS_COUNT", "TOP_TRACKS_ORDER", "VIBE_TRACK_COUNT", "VIBE_PER_ARTIST",
                 "IF_ALL_ELSE_FAILS_ARTISTS", "IF_ALL_ELSE_FAILS_TRACKS", "IF_ALL_ELSE_FAILS_TOP",
                 "IF_ALL_ELSE_FAILS_VIBE", "FALLBACK_SPOKEN",
                 *[f"IF_ALL_ELSE_FAILS_{g}_{part}" for g in ("ARTISTS", "TRACKS", "TOP", "VIBE")
                   for part in ("MODE", "PATH", "PLAYLIST", "PLAYLIST_NAME")],
                 "DRIFT_ARTISTS", "DRIFT_ARTISTS_USING", "DRIFT_ARTISTS_ROUNDS",
                 "DRIFT_TRACKS", "DRIFT_TRACKS_USING", "DRIFT_TRACKS_ROUNDS",
                 "DRIFT_VIBE", "DRIFT_VIBE_USING", "DRIFT_VIBE_ROUNDS", "AI_MODERATOR_VIBE",
                 *[f"DEEP_CUTS_{g}{part}" for g in ("ARTISTS", "TRACKS", "VIBE") for part in ("", "_SHARE")],
                 *[f"DRIFT_{g}_{part}" for g in ("ARTISTS", "TRACKS", "VIBE")
                   for part in ("SOURCES_MODE", "ARTIST_SOURCES", "ARTIST_AGREE", "TRACK_SOURCES", "TRACK_AGREE",
                                "FROM", "MODERATOR")],
                 *[f"NONSTOP_{g}_MODE" for g in ("ARTISTS", "TRACKS", "TOP", "VIBE")],
                 # each playlist's own Playing Now figures (Ben, 3 Dec 2026), no longer one set for every playlist
                 "PN_SAMPLE_ARTISTS", "PN_ARTISTS_PER_SAMPLE", "PN_TRACKS_PER_ARTIST_POOL", "PN_TRACKS_PER_ARTIST_PICK",
                 "PN_SIMILAR_ARTIST_TRACK_COUNT", "PN_SIMILAR_ARTIST_TRACK_LIMIT",
                 "PN_SAMPLE_TRACKS", "PN_TRACKS_PER_SAMPLE", "PN_SIMILAR_TRACK_PER_ARTIST",
                 *[f"INNER_CIRCLE_{g}{part}" for g in ("ARTISTS", "TRACKS")
                   for part in ("", "_SIZE", "_AGREE", "_FALLBACK", "_FALLBACK_MIN")],
                 "SKIP_LONG_CLOSERS", "LONG_CLOSER_MINUTES",
                 "SKIP_PLAYED_ARTISTS", "SKIP_PLAYED_ARTISTS_DAYS", "SKIP_PLAYED_TRACKS", "SKIP_PLAYED_TRACKS_DAYS",
                 "MATCH_TEMPO_ARTISTS", "MATCH_TEMPO_TRACKS", "ADAPTIVE_ARTISTS", "ADAPTIVE_TOP",
                 "SAME_GENRE_ARTISTS", "SAME_GENRE_TRACKS",
                 "SKIP_PLAYED_TOP", "SKIP_PLAYED_TOP_DAYS", "SKIP_PLAYED_VIBE", "SKIP_PLAYED_VIBE_DAYS",
                 "NONSTOP", "NONSTOP_USING", "NONSTOP_RESEED", "NONSTOP_TOP_REST", "NONSTOP_TOP_REST_COUNT",
                 "NONSTOP_VIBE",
                 "NONSTOP_ARTISTS", "NONSTOP_ARTISTS_USING", "NONSTOP_ARTISTS_RESEED",
                 "NONSTOP_TRACKS", "NONSTOP_TRACKS_USING", "NONSTOP_TRACKS_RESEED",
                 "NONSTOP_TOP", "NONSTOP_TOP_USING", "NONSTOP_TOP_RESEED", "NONSTOP_VIBE_RESEED", "NONSTOP_VIBE_WITH",
                 "SKIP_LONG_CLOSERS_ARTISTS", "LONG_CLOSER_MINUTES_ARTISTS", "SKIP_LONG_CLOSERS_TRACKS",
                 "LONG_CLOSER_MINUTES_TRACKS", "SKIP_LONG_CLOSERS_TOP", "LONG_CLOSER_MINUTES_TOP",
                 "SKIP_LONG_CLOSERS_VIBE", "LONG_CLOSER_MINUTES_VIBE",
                 "RUN_AFTER_ARTISTS", "RUN_AFTER_ARTISTS_PATH", "RUN_AFTER_TRACKS", "RUN_AFTER_TRACKS_PATH",
                 "RUN_AFTER_TOP", "RUN_AFTER_TOP_PATH", "RUN_AFTER_VIBE", "RUN_AFTER_VIBE_PATH"],
}
BPM_CEILING = 400    # a BPM tag above this is a mistake (Ben's library has about forty), so it counts as untagged
DRIFT_ARTISTS_DEEPEST = 60   # how far down a seed's similar artists a Drift round reads, past the ones already used
TEMPO_BAND = 0.10    # Match Tempo's Strict: within ten per cent of the seed's BPM, as If All Else Fails uses
TEMPO_GROUPS = ("artists", "tracks")
MATCH_TEMPO = {g: "off" for g in TEMPO_GROUPS}
GENRE_GROUPS = ("artists", "tracks")   # Same Genre (3 Dec 2026): the two matching kinds, which have a seed track
SAME_GENRE = {g: "off" for g in GENRE_GROUPS}   # off, genre or family (genres.py)
ADAPTIVE_PICK = "down"  # Select From Hits (Most Played until 25 Nov 2026): off, down or both; see select_from_hits
ADAPTIVE_TOP = "off"    # Select From Hits on Artist's Top Tracks (23 Nov 2026): off by default, so Top 15 means fifteen
HITS_MODES = ("off", "down", "both")


def hits_mode(value):
    """A Select From Hits setting as off, down or both. Most Played's on (1, True) reads as down, so nobody's
    playlists change at the upgrade (25 Nov 2026)."""
    if value is True:
        return "down"
    v = str(value or "").strip().lower()
    if v in ("both", "up"):
        return "both"
    return "down" if v in ("down", "1", "true", "yes", "on") else "off"


def hits_cap(pick, mode):
    """How many an artist with plenty of hits gives: the pick, or with both half as many again, rounded up (5
    gives 8; Ben, 25 Nov 2026)."""
    return -(-pick * 3 // 2) if mode == "both" else pick
HIT_SHARE = 0.3        # a hit: a song with at least this share of the listens of the artist's biggest, on ListenBrainz
HIT_DEPTH = 50         # how many of an artist's ListenBrainz top songs are read to count them
HITS_NO_TOKEN_SAID = False   # this build: Select From Hits has said it needs the ListenBrainz token
PLAYED_GROUPS = ("artists", "tracks", "top", "vibe")
DEEP_CUT_GROUPS = ("artists", "tracks", "vibe")   # Top Tracks has no Deep Cuts: it's one artist's list
DEEP_CUT_MODES = ("off", "spaced", "shuffled")   # Similar Artists, Similar Tracks, Artist's Top Tracks, Vibe
CSV_FILE = os.path.join(APP_DIR, "FutureDiscoveries.csv")      # legacy log, imported once into the database
DB_FILE = os.path.join(APP_DIR, "24bit7.db")

_env_mtime = None   # modification time of .env when settings were last loaded

# Discover search sites. Stores are searched by artist + track; reference
# sites by artist only (for a discography). Listed alphabetically by label.
STORE_OPTIONS = [
    ("7digital",   "7digital"),
    ("amazon",     "Amazon"),
    ("bandcamp",   "Bandcamp"),
    ("beatport",   "Beatport"),
    ("bleep",      "Bleep"),
    ("discogs",    "Discogs marketplace"),
    ("hdtracks",   "HDtracks"),
    ("hiresaudio", "HighResAudio"),
    ("juno",       "Juno"),
    ("qobuz",      "Qobuz"),
]
REFERENCE_OPTIONS = [
    ("allmusic",    "AllMusic"),
    ("discogs_ref", "Discogs"),
    ("musicbrainz", "MusicBrainz"),
    ("wikipedia",   "Wikipedia"),
]
STORE_CODES = [c for c, _ in STORE_OPTIONS]
REFERENCE_CODES = [c for c, _ in REFERENCE_OPTIONS]
# "Listen" sites are searched by artist + track, like the stores, but aren't shops.
LISTEN_OPTIONS = [
    ("tidal", "Tidal"),
    ("youtube", "YouTube"),
]
LISTEN_CODES = [c for c, _ in LISTEN_OPTIONS]
# Create Playlist: the services Discover's ticked rows can be made into one playlist on
PLAYLIST_OPTIONS = [
    ("tidal", "Tidal"),
    ("youtube", "YouTube"),
]
# Additional Outputs (Settings > Other): the services offered in the Play tab's Output list
OUTPUT_OPTIONS = [
    ("tidal", "Tidal"),
    ("youtube", "YouTube"),
]
CUSTOM_SITE_SLOTS = 3   # rows offered under Settings > Discover > Custom sites


def _int_setting(name, default, lo, hi):
    """Reads an integer setting from .env, clamped to a range, falling back to the default."""
    raw = os.getenv(name, "").strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        print(t("Note: the setting {name}='{raw}' isn't a number, so {default} is used.", name=name, raw=raw, default=default))
        value = default
    return max(lo, min(hi, value))


def read_custom_sites():
    """
    The user's own Discover search sites, from CUSTOM_SITE_<n>_NAME / _URL / _MODE
    in .env. Read straight from the file (not the environment) so a row that has
    been cleared in Settings disappears without a restart. Only web links count.
    Returns [{"name", "url", "mode"}], mode being "track" or "artist".
    """
    try:
        from dotenv import dotenv_values
        values = dotenv_values(ENV_FILE)
    except Exception:
        values = {}
    sites = []
    for n in range(1, CUSTOM_SITE_SLOTS + 1):
        name = (values.get(f"CUSTOM_SITE_{n}_NAME") or "").strip()
        url = (values.get(f"CUSTOM_SITE_{n}_URL") or "").strip()
        mode = (values.get(f"CUSTOM_SITE_{n}_MODE") or "track").strip().lower()
        if name and url.lower().startswith(("http://", "https://")):
            sites.append({"name": name, "url": url, "mode": "artist" if mode == "artist" else "track"})
    return sites


YES = ("1", "true", "yes")
NO = ("0", "false", "no")


def nonstop_settings(get):
    """
    Non-stop per Play option, from a getter (os.getenv, or a dict's get):
    {group: {"on", "using", "reseed"}}, plus "with" for Vibe. The single
    Non-stop section of the first 1.6.0 build (NONSTOP, NONSTOP_USING,
    NONSTOP_RESEED, NONSTOP_VIBE) carries over as every option's starting value.
    """
    legacy_on = (get("NONSTOP", "0") or "0").strip().lower() in YES
    legacy_using = (get("NONSTOP_USING", "") or "").strip().lower()
    legacy_reseed = (get("NONSTOP_RESEED", "") or "").strip().lower()
    out = {}
    for group, own in (("artists", "artists"), ("tracks", "tracks"), ("top", "tracks"), ("vibe", "artists")):
        name = f"NONSTOP_{group.upper()}"
        raw = (get(name, "") or "").strip().lower()
        on = raw in YES if raw in YES + NO else legacy_on
        using = (get(f"{name}_USING", "") or legacy_using or own).strip().lower()
        reseed = (get(f"{name}_RESEED", "") or legacy_reseed or "last").strip().lower()
        mode = (get(f"{name}_MODE", "") or "").strip().lower()
        out[group] = {"on": on, "using": using if using in ("artists", "tracks") else own,
                      "reseed": "second" if reseed == "second" else "last",
                      "mode": "tight" if mode == "tight" else "journey"}   # Keep It Tight / Wander
    with_ = (get("NONSTOP_VIBE_WITH", "") or "").strip().lower()
    legacy_with = (get("NONSTOP_VIBE", "") or "").strip().lower()
    if not with_ and legacy_with in ("vibe", "artists", "tracks"):
        with_ = legacy_with
    out["vibe"]["with"] = with_ if with_ in ("vibe", "artists", "tracks") else "vibe"
    return out


CLOSER_MODES = ("off", "listen", "minutes")   # Hidden Tracks: Off, Listen for Them, Over Minutes (Ben, 13 Nov 2026)


def closer_mode_value(raw, fallback="listen"):
    """A stored Hidden Tracks setting as a mode. The old tick: on is Listen for Them (the scan), off is Off."""
    raw = (raw or "").strip().lower()
    if raw in YES or raw == "listen":
        return "listen"
    if raw in NO or raw == "off":
        return "off"
    return "minutes" if raw == "minutes" else fallback


def closer_settings(get):
    """The hidden-track check per Play option: {group: (mode, minutes)}, mode one of CLOSER_MODES. The old single
    setting is the starting value. Stored as 1 (Listen for Them, as the old tick was), 0 (Off) or minutes."""
    base_mode = closer_mode_value(get("SKIP_LONG_CLOSERS", "1") or "1")
    base_minutes = (get("LONG_CLOSER_MINUTES", "6") or "6").strip()
    out = {}
    for group in PLAYED_GROUPS:
        raw = get(f"SKIP_LONG_CLOSERS_{group.upper()}", "") or ""
        minutes = (get(f"LONG_CLOSER_MINUTES_{group.upper()}", "") or base_minutes).strip()
        minutes = min(30, max(3, int(minutes))) if minutes.isdigit() else 6
        out[group] = (closer_mode_value(raw, base_mode), minutes)
    return out


def closer_stored(mode):
    """How a mode is kept in .env: 1 and 0 as the old tick was, so an older copy reads Listen for Them as on."""
    return {"listen": "1", "off": "0"}.get(mode, "minutes")


MODERATOR_GROUPS = ("artists", "tracks")   # not Top Tracks (one artist) or Vibe (the AI picks every track)


MODERATOR_LEVELS = ("off", "relaxed", "balanced", "strict")


def moderator_level_value(raw, fallback="off"):
    """A stored moderator setting as a level. Older Yes/No values: Yes is Balanced, No is Off."""
    raw = (raw or "").strip().lower()
    if raw in MODERATOR_LEVELS:
        return raw
    if raw in YES:
        return "balanced"
    if raw in NO:
        return "off"
    return fallback


def moderator_settings(get):
    """The Moderator level per Play option: {group: level}. The old single tick is the starting value."""
    base = moderator_level_value(get("AI_MODERATOR", "0"))
    levels = {group: moderator_level_value(get(f"AI_MODERATOR_{group.upper()}", ""), base)
              for group in MODERATOR_GROUPS}
    levels["vibe"] = moderator_level_value(get("AI_MODERATOR_VIBE", ""))   # AI Playlist's Drift tracks only
    return levels


# --- AI providers (Settings > Keys > AI) -----------------------------------------
# Anthropic is the one fully tested; OpenAI, Google Gemini and Ollama (a local model)
# are offered untested, for people to try and report back. Each cloud provider has a
# main model (the AI as a source, AI Playlist, Steer, Assess Tone, Console Query) and a quick one
# (the Moderator and the usage Query), checked with ai_usage.PRICES before each release.
AI_PROVIDERS = [("anthropic", "Anthropic"), ("openai", "OpenAI"), ("gemini", "Google Gemini"),
                ("ollama", "Ollama (Local)")]
AI_PROVIDER_NAMES = dict(AI_PROVIDERS)
AI_MODELS = {   # provider: (main, quick)
    "anthropic": ("claude-sonnet-5", "claude-haiku-5-5"),   # quick: Haiku 5.5 from 12 Nov 2026
    "openai": ("gpt-6.1-sol", "gpt-6-luna"),
    "gemini": ("gemini-3.8-flash", "gemini-3.5-flash-lite"),
}
AI_REASONING = {   # reasoning_effort sent to OpenAI and Gemini: these calls recall names, which needs little
    ("openai", "main"): "low", ("openai", "quick"): "none",   # gpt-6.1-sol's lowest is "low"
    ("gemini", "main"): "low", ("gemini", "quick"): "low",    # Gemini 3 can't switch thinking off
}
AI_REASONING_ROOM = 4000   # extra output allowance for that reasoning, which counts against the limit
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
GEMINI_CHAT_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
OLLAMA_DEFAULT_URL = "http://127.0.0.1:11434"
OLLAMA_CONTEXT = 8192   # Ollama's working memory per request; its own default is too small for the Moderator
AI_TIMEOUT = 120        # seconds per request (a local model can take a while)
AI_PROVIDER, OPENAI_API_KEY, GEMINI_API_KEY = "anthropic", "", ""   # set by load_settings()
OLLAMA_URL, OLLAMA_MODEL = OLLAMA_DEFAULT_URL, ""



def _float_env(name, default):
    try:
        return float(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


def _int_env(name, default):
    try:
        return int(float(os.getenv(name, "").strip() or default))
    except ValueError:
        return default


def load_settings():
    """
    (Re)reads every setting from .env into module-level globals. Called once at
    import and again by refresh_settings_if_changed() whenever .env is edited,
    so both the GUI and the CLI pick up changes without a restart.
    """
    global AUTH, JRIVER_HOST, JRIVER_BASE, LASTFM_KEY, LISTENBRAINZ_TOKEN
    global TIDAL_CLIENT_ID, TIDAL_CLIENT_SECRET, TIDAL_REFRESH_TOKEN, TIDAL_USER_ID
    global DISCOGS_TOKEN, ANTHROPIC_API_KEY, AI_PROVIDER, OPENAI_API_KEY, GEMINI_API_KEY, OLLAMA_URL, OLLAMA_MODEL
    global SIMILAR_SOURCES, TOP_TRACK_SOURCES, LISTENBRAINZ_ALGORITHM_SETTING
    global DIGITAL_STORES, REFERENCE_SITES, DEBUG, SIMILAR_ARTIST_LIMIT, TRACKS_PER_ARTIST_POOL
    global SIMILAR_MIN_AGREEMENT
    global SIMILAR_TRACK_SOURCES, SIMILAR_TRACK_MIN_AGREEMENT, SIMILAR_TRACK_COUNT
    global SIMILAR_TRACK_PER_ARTIST, SIMILAR_TRACK_ORDER, SIMILAR_TRACK_VARIETY
    global LISTENBRAINZ_TRACK_ALGORITHM_SETTING
    global TRACKS_PER_ARTIST_PICK, TOP_TRACKS_COUNT, TOP_TRACKS_ORDER, CACHE_DAYS, CACHE_KEEP
    global TABLE_FONT_SIZE, VIBE_TRACK_COUNT, VIBE_PER_ARTIST
    global OUTPUT_TARGET, OUTPUT_DROPPED, YOUTUBE_PLAYLIST_LENGTH, HIDDEN_ZONES, DEFAULT_ZONE, FOLLOW_ACTIVE_ZONE
    global PREFER_OFFICIAL_VIDEOS, THEME, ACCENT_COLOUR, UI_LANGUAGE
    global VOICE_ENABLED, VOICE_KEY, VOICE_PORT, VOICE_NEW_PLAYLISTS
    global START_IN_TRAY, CLOSE_TO_TRAY
    global LISTEN_SITES, CUSTOM_SITES, PLAYLIST_SITES, EXTRA_OUTPUTS, TIDAL_OPEN
    global SKIP_LONG_CLOSERS, LONG_CLOSER_MINUTES
    global SIMILAR_ARTIST_TRACK_COUNT, SIMILAR_ARTIST_TRACK_LIMIT, DRIFT, DEEP_CUTS
    global JRIVER_RESTORE, DEVICES_TAB
    global AI_MODERATOR, MODERATOR_WARNED, SKIP_PLAYED, MATCH_TEMPO, ADAPTIVE_PICK, ADAPTIVE_TOP, SAME_GENRE
    global NONSTOP, NONSTOP_USING, NONSTOP_RESEED, NONSTOP_TOP_REST, NONSTOP_TOP_REST_COUNT, NONSTOP_VIBE
    global NONSTOP_BY, LONG_CLOSERS, AI_MODERATOR_BY, RUN_AFTER, INNER_CIRCLE
    global CONSOLE_QUERY, USE_AI, CREDITS_SCOPE, CREDITS_FIRST
    global MULTIROOM_ENABLED, MULTIROOM_LEADER, MULTIROOM_FOLLOWER, MULTIROOM_SERVER, MULTIROOM_SPEAKER
    global MULTIROOM_DEVICE, MULTIROOM_START, MULTIROOM_RESUME, MULTIROOM_DAC

    load_dotenv(ENV_FILE, override=True)
    os.environ.update(PROFILE)   # the button's settings, for the build in progress

    AUTH = (os.getenv("JRIVER_USER"), os.getenv("JRIVER_PASS"))
    JRIVER_HOST = os.getenv("JRIVER_HOST", "127.0.0.1:52199")
    JRIVER_BASE = f"http://{JRIVER_HOST}/MCWS/v1"
    restore = (os.getenv("JRIVER_RESTORE") or "start").strip().lower()
    JRIVER_RESTORE = restore if restore in ("off", "start", "restart") else "start"
    # Settings > Other > Devices (Ben, 25 Nov 2026): On, the Devices tab shows while a phone answers; Off, never
    # by itself (a phone charging by USB doesn't bring it up), though Save's Copy Tracks To still works
    DEVICES_TAB = (os.getenv("DEVICES_TAB") or "on").strip().lower() != "off"
    new_key = (os.getenv("LASTFM_API_KEY") or "").strip()   # the user's own (a release carries none since 2 Dec 2026)
    if new_key != globals().get("LASTFM_KEY"):
        globals()["LASTFM_REFUSED"] = None   # a new key is asked at once
    LASTFM_KEY = new_key
    LISTENBRAINZ_TOKEN = os.getenv("LISTENBRAINZ_TOKEN")
    DISCOGS_TOKEN = os.getenv("DISCOGS_TOKEN")
    TIDAL_CLIENT_ID = (os.getenv("TIDAL_CLIENT_ID") or "").strip()
    TIDAL_CLIENT_SECRET = (os.getenv("TIDAL_CLIENT_SECRET") or "").strip()
    # Signed in to a Tidal account (Settings > Keys > Sign In to Tidal), for Output to Tidal
    TIDAL_REFRESH_TOKEN = (os.getenv("TIDAL_REFRESH_TOKEN") or "").strip()
    TIDAL_USER_ID = (os.getenv("TIDAL_USER_ID") or "").strip()
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    # Settings > Keys > AI: which provider the AI features use, and what each one needs
    AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic").strip().lower()
    if AI_PROVIDER not in AI_PROVIDER_NAMES:
        AI_PROVIDER = "anthropic"
    OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
    GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
    OLLAMA_URL = ((os.getenv("OLLAMA_URL") or "").strip() or OLLAMA_DEFAULT_URL).rstrip("/")
    OLLAMA_MODEL = (os.getenv("OLLAMA_MODEL") or "").strip()

    SIMILAR_SOURCES = [x.strip().lower() for x in os.getenv("SIMILAR_SOURCES", SHIPPED_ARTIST_SOURCES).split(",") if x.strip()]
    TOP_TRACK_SOURCES = [x.strip().lower() for x in os.getenv("TOP_TRACK_SOURCES", "deezer").split(",") if x.strip()]
    LISTENBRAINZ_ALGORITHM_SETTING = os.getenv("LISTENBRAINZ_ALGORITHM", "alltime").strip().lower()
    # Discover search sites. DIGITAL_STORES replaced the single DIGITAL_STORE in
    # 1.1.0; an old .env with only DIGITAL_STORE is carried over.
    stores_raw = os.getenv("DIGITAL_STORES")
    if stores_raw is None:
        stores_raw = os.getenv("DIGITAL_STORE", "bandcamp")
    DIGITAL_STORES = [x.strip().lower() for x in stores_raw.split(",") if x.strip()]
    DIGITAL_STORES = [x for x in DIGITAL_STORES if x in STORE_CODES] or ["bandcamp"]
    REFERENCE_SITES = [x.strip().lower() for x in os.getenv("REFERENCE_SITES", "").split(",") if x.strip()]
    REFERENCE_SITES = [x for x in REFERENCE_SITES if x in REFERENCE_CODES]
    # Listen sites: YouTube is on unless it has been unticked (it needs no account)
    listen_raw = os.getenv("LISTEN_SITES")
    if listen_raw is None:
        listen_raw = "youtube"
    LISTEN_SITES = [x.strip().lower() for x in listen_raw.split(",") if x.strip().lower() in LISTEN_CODES]
    # Create Playlist and Additional Outputs: YouTube is on unless unticked, as it was before either existed
    PLAYLIST_SITES = [x.strip().lower() for x in os.getenv("PLAYLIST_SITES", "youtube").split(",")
                      if x.strip().lower() in dict(PLAYLIST_OPTIONS)]
    EXTRA_OUTPUTS = [x.strip().lower() for x in os.getenv("EXTRA_OUTPUTS", "youtube").split(",")
                     if x.strip().lower() in dict(OUTPUT_OPTIONS)]
    # Additional Outputs > Tidal > Open In: where a filled Tidal playlist opens, the app unless set to web
    TIDAL_OPEN = "web" if os.getenv("TIDAL_OPEN", "app").strip().lower() == "web" else "app"
    CUSTOM_SITES = read_custom_sites()
    DEBUG = True   # always recorded since 1.11.0: the console's Simple/Advanced switch shows or hides them
    CONSOLE_QUERY = os.getenv("CONSOLE_QUERY", "0").strip().lower() in ("1", "true", "yes")   # off by default
    USE_AI = os.getenv("USE_AI", "1").strip().lower() not in ("0", "false", "no", "off")   # Settings > Keys: Use AI
    # How many similar-artist sources must suggest an artist before it is used
    # (1 = off). Replaced the on/off SIMILAR_REQUIRE_AGREEMENT; an old .env
    # carries over as on -> 2, off -> 1.
    if os.getenv("SIMILAR_MIN_AGREEMENT", "").strip():
        SIMILAR_MIN_AGREEMENT = _int_setting("SIMILAR_MIN_AGREEMENT", 2, 1, 5)
    else:
        legacy_on = os.getenv("SIMILAR_REQUIRE_AGREEMENT", "1").strip().lower() in ("1", "true", "yes")
        SIMILAR_MIN_AGREEMENT = 2 if legacy_on else 1

    # Similar Tracks: its own sources (lastfm, listenbrainz, youtube), agreement and playlist settings
    SIMILAR_TRACK_SOURCES = [x.strip().lower() for x in
                             os.getenv("SIMILAR_TRACK_SOURCES", SHIPPED_TRACK_SOURCES).split(",")
                             if x.strip().lower() in ("ai", "lastfm", "listenbrainz", "tidal", "youtube")]
    SIMILAR_TRACK_MIN_AGREEMENT = _int_setting("SIMILAR_TRACK_MIN_AGREEMENT", SHIPPED_TRACK_AGREE, 1, 4)
    SIMILAR_TRACK_COUNT = _int_setting("SIMILAR_TRACK_COUNT", 30, 5, 100)
    SIMILAR_TRACK_PER_ARTIST = _int_setting("SIMILAR_TRACK_PER_ARTIST", 3, 1, 20)
    LISTENBRAINZ_TRACK_ALGORITHM_SETTING = os.getenv("LISTENBRAINZ_TRACK_ALGORITHM", "alltime").strip().lower()
    SIMILAR_TRACK_ORDER = os.getenv("SIMILAR_TRACK_ORDER", "shuffled").strip().lower()
    if SIMILAR_TRACK_ORDER not in ("shuffled", "similar first"):
        SIMILAR_TRACK_ORDER = "shuffled"
    # Variety: yes picks at random from a wider pool, no takes the closest matches in order
    SIMILAR_TRACK_VARIETY = os.getenv("SIMILAR_TRACK_VARIETY", "no").strip().lower() not in ("no", "0", "false")

    SIMILAR_ARTIST_LIMIT = _int_setting("SIMILAR_ARTIST_LIMIT", 20, 1, 50)
    # Consensus, per matching kind: (on, how many of the seed's closest make the circle, how many of
    # their lists a neighbour must be on). Fewer in the circle and more agreeing is tighter.
    INNER_CIRCLE = {g: (os.getenv(f"INNER_CIRCLE_{g.upper()}", "0").strip().lower() in YES,
                        _int_setting(f"INNER_CIRCLE_{g.upper()}_SIZE", 3, 3, 5),
                        _int_setting(f"INNER_CIRCLE_{g.upper()}_AGREE", 2, 2, 5),
                        # 2 Nov 2026 (Ben): finish with plain matching when Consensus finds fewer than N tracks
                        os.getenv(f"INNER_CIRCLE_{g.upper()}_FALLBACK", "0").strip().lower() in YES,
                        _int_setting(f"INNER_CIRCLE_{g.upper()}_FALLBACK_MIN", 10, 1, 100))
                    for g in ("artists", "tracks")}
    SIMILAR_ARTIST_TRACK_COUNT = _int_setting("SIMILAR_ARTIST_TRACK_COUNT", 30, 5, 100)
    # Limit total tracks to: unticked, every track found goes in
    SIMILAR_ARTIST_TRACK_LIMIT = os.getenv("SIMILAR_ARTIST_TRACK_LIMIT", "1").strip().lower() in ("1", "true", "yes")
    # Deep Cuts, per Play option: Off, Spaced or Shuffled, and how much to top up by (10 to 100%)
    DEEP_CUTS = {}
    for group in DEEP_CUT_GROUPS:
        mode = os.getenv(f"DEEP_CUTS_{group.upper()}", "off").strip().lower()
        share = _int_setting(f"DEEP_CUTS_{group.upper()}_SHARE", 10, 10, 100)
        DEEP_CUTS[group] = {"mode": mode if mode in DEEP_CUT_MODES else "off", "share": share - share % 10 or 10}

    # Drift, per Play mode group: on/off, what it drifts using, and how many rounds.
    # An older .env with Similar Tracks' "Top up from Similar Artists" ticked carries
    # over as Drift on for Similar Tracks, using similar artists, one round (the same thing).
    DRIFT = {}
    yes = ("1", "true", "yes")
    for group, own in (("artists", "artists"), ("tracks", "tracks"), ("vibe", "artists")):
        name = f"DRIFT_{group.upper()}"
        raw = os.getenv(name, "").strip().lower()
        using = os.getenv(f"{name}_USING", own).strip().lower()
        rounds = _int_setting(f"{name}_ROUNDS", 3, 1, 6)
        if raw:
            on = raw in yes
        elif group == "tracks" and os.getenv("SIMILAR_TRACK_TOPUP", "").strip().lower() in yes:
            on, using, rounds = True, "artists", 1
        else:
            on = False
        ok = ("artists", "tracks", "ai") if group == "vibe" else ("artists", "tracks")   # AI only for vibe
        DRIFT[group] = {"on": on, "using": using if using in ok else own, "rounds": rounds}
        # Drift From (where each round seeds from) and its own Moderator level
        frm = os.getenv(f"{name}_FROM", "spread").strip().lower()
        DRIFT[group]["from"] = "close" if frm == "close" else "spread"   # Keep It Tight; Last Round became Spread
        mod = os.getenv(f"{name}_MODERATOR", "same").strip().lower()
        DRIFT[group]["moderator"] = mod if mod in ("same",) + MODERATOR_LEVELS else "same"
        # Drift sources: the same as Settings > Sources, or Custom Sources of its own
        DRIFT[group]["custom"] = os.getenv(f"{name}_SOURCES_MODE", "same").strip().lower() == "custom"
        for kind, most in (("artist", 5), ("track", 3)):
            DRIFT[group][f"{kind}_sources"] = [
                x.strip().lower() for x in os.getenv(f"{name}_{kind.upper()}_SOURCES", "").split(",")
                if x.strip() and x.strip().lower() != "ai"]   # Drift from the sources never uses the AI
            DRIFT[group][f"{kind}_agree"] = _int_setting(f"{name}_{kind.upper()}_AGREE", 1, 1, most)
    TRACKS_PER_ARTIST_POOL = _int_setting("TRACKS_PER_ARTIST_POOL", 5, 1, 20)
    TRACKS_PER_ARTIST_PICK = _int_setting("TRACKS_PER_ARTIST_PICK", 3, 1, 20)
    TOP_TRACKS_COUNT = _int_setting("TOP_TRACKS_COUNT", 10, 1, 20)
    TOP_TRACKS_ORDER = os.getenv("TOP_TRACKS_ORDER", "popular").strip().lower()
    if TOP_TRACKS_ORDER not in ("popular", "reverse", "random"):
        print(t("Note: the setting TOP_TRACKS_ORDER='{top_tracks_order}' isn't recognised, so 'popular' is used.", top_tracks_order=TOP_TRACKS_ORDER))
        TOP_TRACKS_ORDER = "popular"
    # Guests (Artist's Top Tracks): "third" makes the build a Artist + Guests, a guest every third track
    # How long answers are reused: 1 Month, 1 Year or Permanent (an older CACHE_DAYS carries over)
    CACHE_KEEP = os.getenv("CACHE_KEEP", "").strip().lower()
    if CACHE_KEEP not in ("month", "year", "permanent"):
        CACHE_KEEP = "month" if _int_setting("CACHE_DAYS", 30, 1, 3650) <= 30 else "year"
    CACHE_DAYS = {"month": 30, "year": 365}.get(CACHE_KEEP)   # None: kept until cleared
    TABLE_FONT_SIZE = _int_setting("TABLE_FONT_SIZE", 9, 6, 16)   # Discover table font
    # Show Credits (Settings > Other): the playing track's credits or every track's, and which list comes first
    CREDITS_SCOPE = os.getenv("CREDITS_SCOPE", "current").strip().lower()
    if CREDITS_SCOPE not in ("current", "all"):
        CREDITS_SCOPE = "current"
    CREDITS_FIRST = os.getenv("CREDITS_FIRST", "track").strip().lower()
    if CREDITS_FIRST not in ("track", "album"):
        CREDITS_FIRST = "track"
    VIBE_TRACK_COUNT = _int_setting("VIBE_TRACK_COUNT", 20, 5, 100)  # target size for vibe playlists
    VIBE_PER_ARTIST = _int_setting("VIBE_PER_ARTIST", 3, 1, 20)     # most tracks any one artist gets in one
    # Hidden-track check: leave out an album's last track when it runs longer than this
    # Moderator (Play tab Yes/No) and whether its one-off credits warning has been shown
    AI_MODERATOR = moderator_level_value(os.getenv("AI_MODERATOR", "0"))
    MODERATOR_WARNED = os.getenv("MODERATOR_WARNED", "0").strip().lower() in ("1", "true", "yes")
    # Skip tracks played recently, per Play mode group: {group: (on, days)}
    SKIP_PLAYED = {}
    for group in PLAYED_GROUPS:
        name = f"SKIP_PLAYED_{group.upper()}"
        SKIP_PLAYED[group] = (os.getenv(name, "0").strip().lower() in ("1", "true", "yes"),
                              _int_setting(f"{name}_DAYS", 1, 1, 365))
    # Match Tempo, per config of Similar Artists and Similar Tracks: off, prefer or strict (5 Nov 2026)
    MATCH_TEMPO = {}
    for group in TEMPO_GROUPS:
        value = os.getenv(f"MATCH_TEMPO_{group.upper()}", "off").strip().lower()
        MATCH_TEMPO[group] = value if value in ("prefer", "strict") else "off"
    # Same Genre, per config of Artist Matching and Track Matching: off, genre or family (3 Dec 2026)
    SAME_GENRE = {}
    for group in GENRE_GROUPS:
        value = os.getenv(f"SAME_GENRE_{group.upper()}", "off").strip().lower()
        SAME_GENRE[group] = value if value in ("genre", "family") else "off"
    # Select From Hits (Most Played until 25 Nov 2026), per config: down unless a config says otherwise
    ADAPTIVE_PICK = hits_mode(os.getenv("ADAPTIVE_ARTISTS", "down"))
    ADAPTIVE_TOP = hits_mode(os.getenv("ADAPTIVE_TOP", "off"))
    # Non-stop (Settings > Playlist): top up a 24bit7 playlist when its last track starts
    NONSTOP = os.getenv("NONSTOP", "0").strip().lower() in ("1", "true", "yes")
    NONSTOP_USING = "artists" if os.getenv("NONSTOP_USING", "tracks").strip().lower() == "artists" else "tracks"
    NONSTOP_RESEED = "second" if os.getenv("NONSTOP_RESEED", "last").strip().lower() == "second" else "last"
    NONSTOP_TOP_REST = os.getenv("NONSTOP_TOP_REST", "1").strip().lower() in ("1", "true", "yes")
    raw_rest = os.getenv("NONSTOP_TOP_REST_COUNT", "20").strip().lower()
    NONSTOP_TOP_REST_COUNT = 0 if raw_rest == "unlimited" else (max(1, int(raw_rest)) if raw_rest.isdigit() else 20)
    NONSTOP_VIBE = os.getenv("NONSTOP_VIBE", "vibe").strip().lower()
    if NONSTOP_VIBE not in ("vibe", "artists", "tracks"):
        NONSTOP_VIBE = "vibe"
    SKIP_LONG_CLOSERS = closer_mode_value(os.getenv("SKIP_LONG_CLOSERS", "1"))
    LONG_CLOSER_MINUTES = _int_setting("LONG_CLOSER_MINUTES", 6, 3, 30)
    # Per Play option (the tabs under Settings > Sources and Playlist)
    NONSTOP_BY = nonstop_settings(os.getenv)
    LONG_CLOSERS = closer_settings(os.getenv)
    AI_MODERATOR_BY = moderator_settings(os.getenv)
    # Run After Building (Settings > Playlist): a file to run once a playlist is in JRiver
    RUN_AFTER = {g: (os.getenv(f"RUN_AFTER_{g.upper()}", "0").strip().lower() in ("1", "true", "yes"),
                     os.getenv(f"RUN_AFTER_{g.upper()}_PATH", "").strip().strip('"'))
                 for g in PLAYED_GROUPS}
    # Multiroom (Settings > Other, experimental): the Speakers' DAC follows the Sonos zone, in step. The zones,
    # what to find and the three numbers; the follower runs as a child process (multiroom.link). Kit settings,
    # like Zones, so not in Profiles (DECISIONS, 9 Nov 2026).
    MULTIROOM_ENABLED = os.getenv("MULTIROOM_ENABLED", "0").strip().lower() in ("1", "true", "yes")
    MULTIROOM_LEADER = os.getenv("MULTIROOM_LEADER", "").strip()
    MULTIROOM_FOLLOWER = os.getenv("MULTIROOM_FOLLOWER", "").strip()
    MULTIROOM_SERVER = os.getenv("MULTIROOM_SERVER", "Multiroom").strip() or "Multiroom"
    MULTIROOM_SPEAKER = os.getenv("MULTIROOM_SPEAKER", "").strip()
    MULTIROOM_DEVICE = os.getenv("MULTIROOM_DEVICE", "").strip()
    MULTIROOM_START = _float_env("MULTIROOM_START", 90.0)
    MULTIROOM_RESUME = _float_env("MULTIROOM_RESUME", 95.0)
    MULTIROOM_DAC = _int_env("MULTIROOM_DAC", 1660)
    if not (MULTIROOM_LEADER and MULTIROOM_FOLLOWER):
        MULTIROOM_ENABLED = False
    # Where finished playlists go: "jriver" = Same zone (the default), "zone:<name>"
    # = a named JRiver zone, "multiroom" (the leader zone, with the Speakers following), or
    # "youtube" (opens in the browser). Zone names keep their case, as JRiver's do.
    raw_output = os.getenv("OUTPUT_TARGET", "jriver").strip()
    OUTPUT_DROPPED = None
    if raw_output.lower().startswith("zone:") and raw_output[5:].strip():
        OUTPUT_TARGET = "zone:" + raw_output[5:].strip()
    else:
        OUTPUT_TARGET = raw_output.lower()
        if OUTPUT_TARGET not in ("jriver", "youtube", "tidal", "multiroom") or (
                OUTPUT_TARGET in ("youtube", "tidal") and OUTPUT_TARGET not in EXTRA_OUTPUTS) or (
                OUTPUT_TARGET == "multiroom" and not MULTIROOM_ENABLED):   # unticked
            if OUTPUT_TARGET in ("youtube", "tidal", "multiroom"):
                OUTPUT_DROPPED = OUTPUT_TARGET   # asked for but not switched on: the next build says so
            OUTPUT_TARGET = "jriver"
    # Zones hidden from the Play tab's Zone and Output lists (names separated by |)
    HIDDEN_ZONES = {x.strip() for x in os.getenv("HIDDEN_ZONES", "").split("|") if x.strip()}
    # The zone Now Playing opens on at launch; blank means JRiver's active zone.
    # FOLLOW_ACTIVE_ZONE=1 makes Now Playing track JRiver's active zone instead.
    DEFAULT_ZONE = os.getenv("DEFAULT_ZONE", "").strip()
    FOLLOW_ACTIVE_ZONE = os.getenv("FOLLOW_ACTIVE_ZONE", "0").strip().lower() in ("1", "true", "yes")
    # Voice commands (Settings > Voice): the listener only ever binds to 127.0.0.1
    VOICE_ENABLED = os.getenv("VOICE_ENABLED", "0").strip().lower() in ("1", "true", "yes")
    VOICE_KEY = os.getenv("VOICE_KEY", "").strip()
    VOICE_PORT = _int_setting("VOICE_PORT", 52180, 1024, 65535)
    # New Playlists (Settings > Voice Commands): a voice build waits for the playing track ("after"),
    # or takes the zone over at once ("now")
    VOICE_NEW_PLAYLISTS = "now" if os.getenv("VOICE_NEW_PLAYLISTS", "after").strip().lower() == "now" else "after"
    # Tray (Settings > Other > Windows): start hidden when Windows launches it, and X hides rather than quits
    START_IN_TRAY = os.getenv("START_IN_TRAY", "1").strip().lower() in ("1", "true", "yes")
    CLOSE_TO_TRAY = os.getenv("CLOSE_TO_TRAY", "0").strip().lower() in ("1", "true", "yes")
    YOUTUBE_PLAYLIST_LENGTH = _int_setting("YOUTUBE_PLAYLIST_LENGTH", 50, 5, 50)   # YouTube caps a link at 50
    # Settings > Other: use the artist's official music video instead of the audio-only upload
    PREFER_OFFICIAL_VIDEOS = os.getenv("PREFER_OFFICIAL_VIDEOS", "0").strip().lower() in ("1", "true", "yes")
    # Settings > Other: light or dark, applied when the app starts
    THEME = "dark" if os.getenv("THEME", "light").strip().lower() == "dark" else "light"
    # Settings > Other: the dark theme's colour and the console's, #rrggbb (blank = the default green)
    ACCENT_COLOUR = os.getenv("ACCENT_COLOUR", "").strip()
    # Settings > Other: the language of the screens and console, applied when the app starts (i18n.py)
    UI_LANGUAGE = os.getenv("UI_LANGUAGE", "en").strip().lower() or "en"


def use_profile(values=None):
    """
    Lays a button's settings over .env until called again with None: the build
    then reads them like any other setting. Builds run one at a time on the Play
    tab's worker, so only one profile is ever in use.
    """
    global PROFILE
    for key in PROFILE:
        os.environ.pop(key, None)   # .env's own value (if any) comes back with the reload
    PROFILE = {k: str(v) for k, v in (values or {}).items() if k in PROFILE_KEYS["sources"] + PROFILE_KEYS["playlist"]}
    load_settings()


REVIEW_SETTINGS = {   # Settings > Playlist's Review column: group -> the Play keys it can override
    "artists": ["SIMILAR_ARTIST_TRACK_COUNT", "SIMILAR_ARTIST_TRACK_LIMIT", "SIMILAR_ARTIST_LIMIT",
                "TRACKS_PER_ARTIST_POOL", "TRACKS_PER_ARTIST_PICK"],
    "tracks": ["SIMILAR_TRACK_COUNT", "SIMILAR_TRACK_PER_ARTIST"],
    "top": ["TOP_TRACKS_COUNT"],
}


def review_overrides():
    """
    The Review column's figures as a profile to lay over .env for a Review build:
    REVIEW_<key> for every section whose Same as Play is unticked. {} when none are.
    """
    from dotenv import dotenv_values
    try:
        env = {k: (v or "") for k, v in dotenv_values(ENV_FILE).items()}
    except Exception:
        return {}
    out = {}
    for group, keys in REVIEW_SETTINGS.items():
        if env.get(f"REVIEW_SAME_{group.upper()}", "1").strip().lower() in ("0", "false", "no"):
            for key in keys:
                value = env.get(f"REVIEW_{key}", "").strip()
                if not value and key == "SIMILAR_ARTIST_TRACK_LIMIT":
                    value = "1"   # the Review column's Limit tick starts ticked
                if value:
                    out[key] = value
    return out


def profile_values(kind):
    """Windows (Main)'s current settings of one kind, as .env strings (unset ones left out)."""
    return {k: os.environ[k] for k in PROFILE_KEYS[kind] if k in os.environ}


def refresh_settings_if_changed():
    """Reloads settings if .env has been edited since we last read it. Cheap timestamp check."""
    global _env_mtime
    try:
        mtime = os.path.getmtime(ENV_FILE)
    except OSError:
        return
    if mtime != _env_mtime:
        load_settings()
        _env_mtime = mtime


FIRST_RUN = False   # True when this launch created a fresh .env (new install)

# Track Matching as shipped (Ben, 2 Dec 2026, "Yes, make that the default"): ListenBrainz and YouTube, neither
# needing a key, with no agreement needed (the songs both name still come first). Measured on 62 of his seed
# tracks against Last.fm: a median of 26 owned to its 19 (research_notes/mix_measurement_2026-12-01/).
SHIPPED_TRACK_SOURCES = "listenbrainz"   # the shipped playlist adds YouTube as a tab of its own (buttons.SHIPPED_TRACK_STACK)
SHIPPED_TRACK_AGREE = 1
# Artist Matching as shipped: Deezer Radio alone, needing no key (buttons.SHIPPED_ARTIST_STACK; 1.46.0 stacked
# ListenBrainz with it, dropped in 1.46.1, Ben, 2 Dec 2026). The setting on its own, as Radio, Embellish and
# a new playlist read it, is ListenBrainz (Ben, 1 Dec 2026: "ListenBrainz is the default").
SHIPPED_ARTIST_SOURCES = "listenbrainz"

DEFAULT_ENV = """# 24bit7 settings. Edit through the app's Settings tab (recommended) or here.

# JRiver connection. Media Network must be enabled in JRiver
# (Tools > Options > Media Network). User/pass only if you set authentication.
JRIVER_HOST=127.0.0.1:52199
JRIVER_USER=
JRIVER_PASS=

# Service keys. Deezer, ListenBrainz and YouTube need no keys, so 24bit7 works out
# of the box. Since December 2026 Last.fm only answers keys on a Pro account.
# The notes in Settings > Keys explain how to get each of these (all free except
# the paid AI providers, which are pay-as-you-go; Ollama is free).
LASTFM_API_KEY=
LISTENBRAINZ_TOKEN=
DISCOGS_TOKEN=
TIDAL_CLIENT_ID=
TIDAL_CLIENT_SECRET=
ANTHROPIC_API_KEY=

# AI provider (Settings > Keys > AI): anthropic, openai, gemini or ollama.
# Only Anthropic has been fully tested; the others should work.
AI_PROVIDER=anthropic
OPENAI_API_KEY=
GEMINI_API_KEY=
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=

# Recommendation sources (comma-separated: lastfm, listenbrainz, deezer, tidal, ai, youtube)
# youtube is for SIMILAR_SOURCES only and needs no key.
# A fresh install's Artist Matching playlist has a tab for Deezer Radio and one
# for ListenBrainz, and Track Matching one for ListenBrainz and one for YouTube,
# none needing a key.
SIMILAR_SOURCES=listenbrainz
TOP_TRACK_SOURCES=deezer
LISTENBRAINZ_ALGORITHM=alltime
# How many similar-artist sources must agree on an artist (1 = off, up to 5)
SIMILAR_MIN_AGREEMENT=1
# Similar Tracks sources (lastfm, listenbrainz, youtube, ai) and how many must agree on a track
SIMILAR_TRACK_SOURCES=listenbrainz
SIMILAR_TRACK_MIN_AGREEMENT=1
LISTENBRAINZ_TRACK_ALGORITHM=alltime

# Playlist sizes and order
SIMILAR_ARTIST_LIMIT=20
SIMILAR_ARTIST_TRACK_COUNT=30
# Similar Artists: 1 stops at SIMILAR_ARTIST_TRACK_COUNT tracks, 0 keeps every track found
SIMILAR_ARTIST_TRACK_LIMIT=1
TRACKS_PER_ARTIST_POOL=5
TRACKS_PER_ARTIST_PICK=3
TOP_TRACKS_COUNT=10
TOP_TRACKS_ORDER=popular
VIBE_TRACK_COUNT=20
VIBE_PER_ARTIST=3
# Moderator: an AI check that drops tracks clashing with the seed's tone,
# energy and mood (set on the Play tab). Needs the AI set up in Settings > Keys > AI.
AI_MODERATOR=0
MODERATOR_WARNED=0
# Drift: when a playlist comes up short, search again from what was found.
# Per group: on (1) or off (0), using artists or tracks, rounds (1-6)
DRIFT_ARTISTS=0
DRIFT_ARTISTS_USING=artists
DRIFT_ARTISTS_ROUNDS=3
DRIFT_TRACKS=0
DRIFT_TRACKS_USING=tracks
DRIFT_TRACKS_ROUNDS=3
DRIFT_VIBE=0
DRIFT_VIBE_USING=artists
DRIFT_VIBE_ROUNDS=3
# Skip tracks JRiver has played in the last so many days, per Play mode (1 on, 0 off)
SKIP_PLAYED_ARTISTS=0
SKIP_PLAYED_ARTISTS_DAYS=1
SKIP_PLAYED_TRACKS=0
SKIP_PLAYED_TRACKS_DAYS=1
SKIP_PLAYED_TOP=0
SKIP_PLAYED_TOP_DAYS=1
SKIP_PLAYED_VIBE=0
SKIP_PLAYED_VIBE_DAYS=1
# Match Tempo for Similar Artists and Similar Tracks: off, prefer or strict
MATCH_TEMPO_ARTISTS=off
MATCH_TEMPO_TRACKS=off
SAME_GENRE_ARTISTS=off
SAME_GENRE_TRACKS=off
# Select From Hits for Similar Artists and Radio: off, down (fewer for an artist
# with fewer hits) or both (also up to half as many again for one with plenty)
ADAPTIVE_ARTISTS=down
# Select From Hits for Artist's Top Tracks: off, down or both
ADAPTIVE_TOP=off
# Every playlist: skip an album's last track when it's longer than this many
# minutes, as those files often carry a hidden track after a long silence
SKIP_LONG_CLOSERS=1
LONG_CLOSER_MINUTES=6
SIMILAR_TRACK_COUNT=30
SIMILAR_TRACK_PER_ARTIST=3
SIMILAR_TRACK_ORDER=shuffled
# Similar Tracks variety: yes picks at random (the closest the most likely), no takes the closest in order
SIMILAR_TRACK_VARIETY=no

# Discover search sites (comma-separated). Stores search artist + track, reference
# sites search the artist. One browser tab opens per site.
# Stores: bandcamp, discogs, qobuz, amazon, juno, hdtracks, hiresaudio, 7digital, bleep, beatport
# Reference: wikipedia, discogs_ref, allmusic, musicbrainz
DIGITAL_STORES=bandcamp
REFERENCE_SITES=
# Listen: youtube, tidal (search artist + track). Custom sites are added in Settings > Discover.
LISTEN_SITES=youtube
# Create Playlist: youtube, tidal (Discover's ticked rows as one playlist)
PLAYLIST_SITES=youtube

# Output: jriver (Same zone, the default), zone:<JRiver zone name>, youtube (opens an
# instant playlist in the browser, 5-50 videos) or tidal (fills your playlist called
# 24bit7). Set from the Play tab. Additional Outputs: the services the Play tab offers.
OUTPUT_TARGET=jriver
EXTRA_OUTPUTS=youtube
# Where a filled Tidal playlist opens: app (the Tidal app, the website if it isn't installed) or web
TIDAL_OPEN=app
YOUTUBE_PLAYLIST_LENGTH=50
# Use official music videos on YouTube where they exist, instead of audio with a cover image (1 or 0)
PREFER_OFFICIAL_VIDEOS=0
# Colour theme: light or dark (Settings > Other)
THEME=light
# Accent colour for the dark theme and the console, as #rrggbb; blank for the default (Settings > Other)
ACCENT_COLOUR=
# Language of the screens and console: en (English) or de (Deutsch) (Settings > Other)
UI_LANGUAGE=en
# JRiver zones hidden from the Play tab's lists, separated by | (Settings > Other)
HIDDEN_ZONES=
# Zone Now Playing opens on (blank = JRiver's active zone), and whether it follows
# JRiver's active zone instead (0 or 1). Both set in Settings > Other.
DEFAULT_ZONE=
FOLLOW_ACTIVE_ZONE=0

# Voice commands (Settings > Voice). The key is made when you switch it on.
VOICE_ENABLED=0
VOICE_KEY=
# Voice playlists: after (the playing track finishes first) or now (they take over at once)
VOICE_NEW_PLAYLISTS=after
VOICE_PORT=52180

# Tray (Settings > Other). Start with Windows itself is stored by Windows, not here.
START_IN_TRAY=1
CLOSE_TO_TRAY=0

# Other
CACHE_KEEP=month
TABLE_FONT_SIZE=9
CONSOLE_MODE=simple
"""


def ensure_env_exists():
    """Creates a commented starter .env on a fresh install and flags first run."""
    global FIRST_RUN
    if os.path.isfile(ENV_FILE):
        return
    FIRST_RUN = True
    try:
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            f.write(DEFAULT_ENV)
        print(t("Created a starter settings file: {env_file}", env_file=ENV_FILE))
    except OSError as e:
        print(t("Problem: couldn't create the settings file {env_file} ({e}).", env_file=ENV_FILE, e=e))


ensure_env_exists()
load_settings()
try:
    _env_mtime = os.path.getmtime(ENV_FILE)
except OSError:
    _env_mtime = None


# --- console output -----------------------------------------------------------
# gui.pyw points OUTPUT_HOOK at its console, so every print() in this module
# (status lines, [AI] messages, [debug] lines) shows in the app. Under pythonw
# there is no stdout, so without this they went nowhere.
OUTPUT_HOOK = None
_builtin_print = print
# gui.pyw points MULTIROOM_HOOK at the follower's link: called, with no arguments, once a playlist has gone to the
# leader zone with Output on Multiroom, so the Speakers follow it (a child already running is left be).
MULTIROOM_HOOK = None


def multiroom_settings():
    """What the follower needs to start, as multiroom.service takes it."""
    return {"leader": MULTIROOM_LEADER, "follower": MULTIROOM_FOLLOWER, "server": MULTIROOM_SERVER,
            "sonos": MULTIROOM_SPEAKER, "device": MULTIROOM_DEVICE, "start": MULTIROOM_START,
            "resume": MULTIROOM_RESUME, "dac": MULTIROOM_DAC, "env": ENV_FILE}


PHONE_ROOMS = None   # a phone remote build: "multiroom" when its Send To is Multiroom, else "single"


def _multiroom_sent(zone):
    """
    A playlist has gone to zone: if that's the leader with Output on Multiroom, the Speakers follow. Not for a
    build asked for by voice, which plays in the room of the Echo that heard it, nor for Non-stop adding to what's
    there, which leaves the rooms as they are (Ben, 10 Nov 2026: "music like Disturbed", asked at the Sonos, played
    in both rooms because the Play tab's Output had been left on Multiroom).
    """
    if VOICE_BUILD or NONSTOP_APPEND:
        return
    # the phone remote's Send To says for itself, whatever the Play tab's Output is (9 Dec 2026)
    wanted = OUTPUT_TARGET == "multiroom" if PHONE_ROOMS is None else PHONE_ROOMS == "multiroom"
    if MULTIROOM_HOOK is not None and wanted and zone == zone_id(MULTIROOM_LEADER):
        try:
            MULTIROOM_HOOK()
        except Exception as e:
            print(t("Problem: Multiroom couldn't start ({e}).", e=e))


def print(*args, **kwargs):   # shadows the builtin inside engine only
    if OUTPUT_HOOK is not None:
        try:
            OUTPUT_HOOK(" ".join(str(a) for a in args))
        except Exception:
            pass
    if sys.stdout is not None:
        try:
            _builtin_print(*args, **kwargs)
        except Exception:
            pass


def debug(msg):
    if DEBUG:
        print(f"    [debug] {msg}")


# Control characters XML can't hold at all (tab, line feed and carriage return are fine).
# A stray one in any tag, pasted in from a web page or left by old ripping software,
# would otherwise make a whole JRiver reply unreadable.
_XML_UNSAFE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")


def xml_safe(text):
    """A JRiver XML reply with the characters XML forbids turned into spaces, so it can be read."""
    return _XML_UNSAFE.sub(" ", text or "")


AI_LAST_ERROR = ""   # why the last AI request returned nothing, for the source result lines


def _redact_env_line(line):
    """A .env line with any key, secret, token or password value hidden."""
    if "=" not in line or line.lstrip().startswith("#"):
        return line
    name, value = line.split("=", 1)
    upper = name.strip().upper()
    if any(w in upper for w in ("KEY", "SECRET", "TOKEN", "PASS")):
        value = value.strip()
        return f"{name}={'set (' + str(len(value)) + ' chars)' if value else 'not set'}"
    return line


def diagnostics_text():
    """Version, machine, JRiver, library size and the settings (keys redacted)."""
    import platform
    lines = [f"24bit7 {VERSION}",
             f"Exported: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
             f"Python: {platform.python_version()}  {'frozen' if getattr(sys, 'frozen', False) else 'source'}",
             f"OS: {platform.platform()}",
             f"Folder: {APP_DIR}"]
    try:
        r = requests.get(f"{JRIVER_BASE}/Alive", auth=AUTH, timeout=3)
        if r.status_code in (401, 403):
            raise JRiverRefused(r.status_code)
        m = re.search(r'Name="ProgramVersion">([^<]+)', r.text)
        lines.append(f"JRiver: {m.group(1) if m else 'answered, version not read'}  ({JRIVER_BASE})")
    except Exception as e:
        lines.append(f"JRiver: refused 24bit7 (error {e.args[0]}), no login or a different one  ({JRIVER_BASE})"
                     if isinstance(e, JRiverRefused) else
                     f"JRiver: not reachable at {JRIVER_BASE} ({e.__class__.__name__})")
    try:
        import library
        with library._lock:
            lines.append(f"Library: {len(library._by_key)} tracks, {len(library._playlists)} playlists"
                         + ("" if library._loaded_at else " (not read yet)"))
    except Exception:
        lines.append("Library: not read")
    try:
        row = db().execute("SELECT COUNT(*) FROM cache").fetchone()
        lines.append(f"Provider cache: {row[0]} entries, kept "
                     + ("until cleared" if CACHE_DAYS is None else f"{CACHE_DAYS} days"))
    except Exception:
        pass
    lines.append("")
    lines.append("--- .env (keys and passwords hidden) ---")
    try:
        with open(ENV_FILE, encoding="utf-8") as f:
            for raw in f:
                raw = raw.rstrip("\n")
                if raw.strip():
                    lines.append(_redact_env_line(raw))
    except OSError:
        lines.append("(no .env file)")
    return "\n".join(lines)


def export_log(console_text):
    """Writes the diagnostics and the console to logs\\24bit7_<date>_<time>.txt; returns the path."""
    folder = os.path.join(APP_DIR, "logs")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"24bit7_{datetime.now().strftime('%Y-%m-%d_%H%M')}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(diagnostics_text())
        f.write("\n\n--- Console ---\n")
        f.write(console_text.rstrip() + "\n")
    return path


# ---------------------------------------------------------------------------
# Utility Functions
# ---------------------------------------------------------------------------

MULTI_VALUE_SEP = ";"   # JRiver's separator for multi-value fields (Artist, Genre etc.)


def split_values(field):
    """
    Splits a JRiver multi-value field into its parts. JRiver stores several
    values in one field separated by ';' ('Angus Stone;Dope Lemon'), and each
    shows up as its own entry in the column. Returns a list of the non-empty,
    stripped parts, so a plain single value comes back as a one-item list.
    """
    if not field:
        return []
    return [p.strip() for p in str(field).split(MULTI_VALUE_SEP) if p.strip()]


def seed_artists(seed_info):
    """The playing track's artist(s) as a list, one entry per multi-value part."""
    # Library sort-names ("XX, The", "Tribe Called Quest, A") are flipped to their
    # natural form so every source looks up the right act. Library matching is
    # unaffected: normalise_artist() strips the article either way.
    return [deinvert_the(a) for a in split_values(seed_info.get("Artist"))] or ["Unknown"]


# ---------------------------------------------------------------------------
# Database: provider cache, sessions and discoveries (SQLite, no install needed)
# ---------------------------------------------------------------------------

_db = None
import threading as _db_threading
_db_open_lock = _db_threading.RLock()   # sources asked at once mustn't see the connection before its tables


def db():
    """Opens the database on first use and creates tables if needed. Opening is locked, and the
    connection is only handed out once its tables exist, so threads starting together can't
    meet "no such table"."""
    global _db
    if _db is None:
        with _db_open_lock:
            if _db is None:
                con = sqlite3.connect(DB_FILE, check_same_thread=False)
                con.execute("""CREATE TABLE IF NOT EXISTS cache (
                    source TEXT, kind TEXT, key TEXT, payload TEXT, fetched_at REAL,
                    PRIMARY KEY (source, kind, key))""")
                con.execute("""CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT, mode TEXT,
                    seed_artist TEXT, seed_track TEXT, seed_album TEXT, sources TEXT, queued INTEGER)""")
                con.execute("""CREATE TABLE IF NOT EXISTS discoveries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER,
                    artist TEXT, track TEXT, sources TEXT, found INTEGER)""")
                con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
                if "seed" not in [c[1] for c in con.execute("PRAGMA table_info(discoveries)")]:
                    con.execute("ALTER TABLE discoveries ADD COLUMN seed TEXT")   # 1.17.0: the sample a row came from
                if "zone" not in [c[1] for c in con.execute("PRAGMA table_info(sessions)")]:
                    con.execute("ALTER TABLE sessions ADD COLUMN zone TEXT")       # 1.34.0: where it played
                    con.execute("ALTER TABLE sessions ADD COLUMN asked_by TEXT")   # ...and who asked for it
                    _backfill_session_zones(con)
                if "no_answer" not in [c[1] for c in con.execute("PRAGMA table_info(sessions)")]:
                    con.execute("ALTER TABLE sessions ADD COLUMN no_answer TEXT")   # 1.35.0: sources that didn't answer
                if not con.execute("SELECT 1 FROM meta WHERE key=?", (DEEZER_PAGES_KEY,)).fetchone():
                    # Deezer now picks the page whose songs you own (2 Dec 2026): answers kept from a namesake's page
                    # (a month, a year or for good) would otherwise stay, so Deezer's lists are asked for afresh once
                    con.execute("DELETE FROM cache WHERE lower(source)='deezer' AND kind IN "
                                "('similar', 'top_tracks', 'discography')")
                    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')", (DEEZER_PAGES_KEY,))
                if not con.execute("SELECT 1 FROM meta WHERE key='radio_tags_empties_cleared'").fetchone():
                    # From 1 Dec 2026 Last.fm turned keys away and Radio kept each refusal as "no tags" (2 Dec 2026):
                    # every empty entry goes once, so those artists are asked again
                    row = con.execute("SELECT value FROM meta WHERE key='radio_tags'").fetchone()
                    try:
                        tags = json.loads(row[0]) if row and row[0] else None
                    except ValueError:
                        tags = None
                    if isinstance(tags, dict):
                        con.execute("UPDATE meta SET value=? WHERE key='radio_tags'",
                                    (json.dumps({k: v for k, v in tags.items() if v}),))
                    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('radio_tags_empties_cleared', '1')")
                if not con.execute("SELECT 1 FROM meta WHERE key=?", (MB_NAMES_KEY,)).fetchone():
                    _forget_first_hit_ids(con)
                if not con.execute("SELECT 1 FROM meta WHERE key=?", (TIDAL_PAGES_KEY,)).fetchone():
                    # Tidal now picks the artist whose songs you own (6 Dec 2026): lists kept from a namesake
                    # (Pitch Black's were a hip-hop group's) would otherwise stay, so they're asked for afresh once
                    con.execute("DELETE FROM cache WHERE lower(source)='tidal' AND kind IN ('similar', 'top_tracks')")
                    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')", (TIDAL_PAGES_KEY,))
                con.commit()
                _db = con
                import_legacy_csv()
    return _db


def _forget_first_hit_ids(con):
    """
    Once, at the upgrade (5 Dec 2026): every MusicBrainz ID kept until now was MusicBrainz's first hit for the
    name, unread, and a found ID is kept for good, so "Beck" would stay Rufus Beck. They all go, and are found
    again as they're needed, with ListenBrainz's answers kept under them (similar artists, top tracks, the hits
    Select From Hits counts). Radio's genres are another matter: most were Last.fm's, which can't be asked again,
    so only the artists MusicBrainz gave no genres go now (many were a stranger or nobody), and the IDs behind
    the rest are set aside for radio.check_kept_names, which drops any that turn out to be someone else's.
    """
    ids = {}
    for known, payload in con.execute("SELECT key, payload FROM cache WHERE source='MusicBrainz' AND kind='mbid'"):
        try:
            ids[known] = json.loads(payload)
        except ValueError:
            pass
    row = con.execute("SELECT value FROM meta WHERE key='radio_tags'").fetchone()
    try:
        tags = json.loads(row[0]) if row and row[0] else None
    except ValueError:
        tags = None
    if isinstance(tags, dict):
        con.execute("UPDATE meta SET value=? WHERE key='radio_tags'",
                    (json.dumps({k: v for k, v in tags.items() if v}),))
        check = {k: ids[k] for k, v in tags.items() if v and ids.get(k)}
        if check:
            con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (MB_RADIO_CHECK_KEY, json.dumps(check)))
    con.execute("DELETE FROM cache WHERE source='MusicBrainz' AND kind='mbid'")
    con.execute("DELETE FROM cache WHERE source LIKE 'ListenBrainz%' AND kind IN ('similar', 'top_tracks', 'hits')")
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')", (MB_NAMES_KEY,))


MB_UNKNOWN_DAYS = 30   # "MusicBrainz doesn't know them" is rechecked after this, even on Permanent
CACHE_AGES = {"month": 30 * 86400, "year": 365 * 86400, "all": None}


def cache_counts():
    """Cached answers: {"month": older than a month, "year": older than a year, "all": every one}."""
    now, con = time.time(), db()
    out = {}
    for which, age in CACHE_AGES.items():
        if age is None:
            out[which] = con.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
        else:
            out[which] = con.execute("SELECT COUNT(*) FROM cache WHERE fetched_at < ?", (now - age,)).fetchone()[0]
    return out


def cache_clear(which):
    """Clears cached answers: "month" (older than a month), "year" (older than a year) or "all". Returns how many."""
    age, con = CACHE_AGES.get(which, 0), db()
    if age is None:
        cur = con.execute("DELETE FROM cache")
    else:
        cur = con.execute("DELETE FROM cache WHERE fetched_at < ?", (time.time() - age,))
    con.commit()
    if which == "all":
        _mbid_cache.clear()
    return cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0


import threading as _cache_threading
_cache_lock = _cache_threading.RLock()   # sources asked at once (source test, top-track prefetch) share one database


LASTFM_CACHE_DAYS = 30   # Last.fm's answers are reused for a month at most, even on 1 Year or Permanent (2 Dec 2026)


def cache_get(source, kind, key):
    """Returns the cached list for (source, kind, key) if younger than CACHE_DAYS (always, on Permanent), else None."""
    with _cache_lock:
        row = db().execute("SELECT payload, fetched_at FROM cache WHERE source=? AND kind=? AND key=?",
                           (source, kind, key)).fetchone()
    if not row:
        return None
    days = CACHE_DAYS
    if source == "Last.fm":   # its API terms: kept no longer than needed, so a month at most, whatever the setting
        days = min(days or LASTFM_CACHE_DAYS, LASTFM_CACHE_DAYS)
    if days is not None and time.time() - row[1] > days * 86400:
        return None
    return json.loads(row[0])


def cache_put(source, kind, key, items):
    with _cache_lock:
        db().execute("INSERT OR REPLACE INTO cache (source, kind, key, payload, fetched_at) VALUES (?,?,?,?,?)",
                     (source, kind, key, json.dumps(items), time.time()))
        db().commit()


def cached_call(source, kind, key, fetch_fn):
    """Serves from cache when possible, otherwise calls fetch_fn() and stores a non-empty result."""
    hit = cache_get(source, kind, key)
    if hit is not None:
        debug(f"{source} {kind} for '{key}' served from cache")
        return hit
    items = fetch_fn()
    if items:
        cache_put(source, kind, key, items)
    return items


# ---------------------------------------------------------------------------
# Non-stop: what 24bit7 sent to each zone, so nonstop.py can top it up
# ---------------------------------------------------------------------------
# Every playlist 24bit7 builds is remembered per zone: its tracks and what kind of
# build it was. When the last of those tracks starts, nonstop.py adds more. Music
# you start in JRiver yourself isn't in the list, so non-stop leaves it alone.

import itertools as _itertools
import threading as _threading

NONSTOP_KINDS = {"similar": "artists", "youtube_queue": "artists", "similar_tracks": "tracks",
                 "top_tracks": "top", "headliner": "top", "vibe": "vibe", "radio": "radio"}
NONSTOP_CONTEXT = {}     # the build in progress (set by session_start)
# RUN_AFTER: group -> (on, path), from Settings > Playlist > Run After Building. Set only by load_settings():
# a default here would undo the startup load.
NONSTOP_APPEND = False   # True while a non-stop top-up builds: it only ever adds, never repeats
FILTER_IDS = None        # the filters a build runs under (its config's, set by buttons.run); None: no playlist, so the Main Filter
BUILD_BUTTON = None      # the id of the button whose build is running (buttons.run), kept with its playlist for Non-stop
NONSTOP_ZONES = {}       # zone ID -> {"keys", "build", "kind", "vibe", "top_artist", "top_first", "stage", "fired"}
_nonstop_lock = _threading.Lock()
_nonstop_ids = _itertools.count(1)


def nonstop_begin(mode, seed_info=None):
    """Called as each build starts: remembers what kind of build it is."""
    global NONSTOP_CONTEXT
    _tempo_here.match = None   # a build of another kind on this thread doesn't inherit one
    seed_info = seed_info or {}
    NONSTOP_CONTEXT = {"build": next(_nonstop_ids), "kind": NONSTOP_KINDS.get(mode, "artists"),
                       "button": BUILD_BUTTON,
                       "vibe": seed_info.get("Name") if mode == "vibe" else None,
                       "top_artist": seed_artists(seed_info)[0] if mode in ("top_tracks", "headliner") else None}


def nonstop_record(zone, keys, append=False, **fields):
    """
    Notes tracks sent to a zone. A fresh playlist (or fields, from a voice shuffle)
    starts a new record; a Drift round or a non-stop top-up adds to it.
    """
    keys = {str(k) for k in keys if k}
    ctx = NONSTOP_CONTEXT
    with _nonstop_lock:
        entry = NONSTOP_ZONES.get(zone)
        fresh = (fields or entry is None or (not append and not NONSTOP_APPEND)
                 or (not NONSTOP_APPEND and entry.get("build") != ctx.get("build")))
        if COMBINE_TRACE is not None and COMBINE_INDEX > 0 and entry is not None and not fields:
            fresh = False   # a mix's later configs belong to the playlist the first one started
        if fresh:
            entry = {"keys": set(), "build": ctx.get("build"), "kind": ctx.get("kind"), "vibe": ctx.get("vibe"),
                     "button": ctx.get("button"), "top_artist": ctx.get("top_artist"), "top_first": ctx.get("top_first"),
                     "stage": "first", "fired": None, "original": set(), "seeded": set()}
            entry.update(fields)
            entry["origin"] = entry.get("kind")   # its Non-stop settings come from the button it started as
            if "own_nonstop" in ctx and not fields:   # Play & Embellish's Non-stop column (12 Nov 2026)
                entry.update(kind="saved", origin="saved", stage="after", saved_cfg=ctx["own_nonstop"])
            NONSTOP_ZONES[zone] = entry
        elif NONSTOP_APPEND and ctx.get("kind") and entry.get("build") != ctx.get("build"):
            # a top-up build: from here on the zone carries on as that kind of playlist
            entry.update(build=ctx["build"], kind=ctx["kind"], vibe=ctx.get("vibe") or entry.get("vibe"),
                         stage="after")
        entry["keys"] |= keys
        if not NONSTOP_APPEND:   # the original playlist (and its Drift), for Non-stop's Keep It Tight
            entry.setdefault("original", set()).update(keys)


NONSTOP_GRACE = 3        # seconds: a zone that stops sooner than this before its last track would have ended was stopped by hand
_clock = time.monotonic  # tests move time on


def nonstop_track_ends(info):
    """When the playing track will end on its own (on _clock), or None if JRiver didn't say."""
    try:
        left = int(info.get("DurationMS") or "") - int(info.get("PositionMS") or "0")
    except (TypeError, ValueError):
        return None
    return _clock() + max(0, left) / 1000


def nonstop_held(zone):
    """
    Why a Non-stop top-up shouldn't go in now, or None. JRiver starts a stopped zone when tracks
    are added to it, so a zone stopped or paused by hand gets nothing; a zone whose last track
    simply ran out before the top-up was ready carries on, as Non-stop is meant to.
    """
    info = get_playing_info(zone) or {}
    state = str(info.get("State") or "")
    if state == "1":
        return "paused"
    if state != "0":
        return None
    with _nonstop_lock:
        ends = (NONSTOP_ZONES.get(zone) or {}).get("ends_at")
    if ends is not None and _clock() < ends - NONSTOP_GRACE:
        return "stopped"
    return None


def nonstop_sent(zone):
    """Every track 24bit7 has sent to this zone since its playlist started."""
    with _nonstop_lock:
        entry = NONSTOP_ZONES.get(zone)
        return set(entry["keys"]) if entry else set()


def nonstop_forget(zone):
    """Something else now fills this zone (an album, a song, a saved playlist without Non-stop)."""
    with _nonstop_lock:
        NONSTOP_ZONES.pop(zone, None)


def playing_now_rows(zone):
    """A zone's Playing Now as [{Key, Name, Artist, Album}], in order. [] if unreadable."""
    try:
        r = requests.get(f"{JRIVER_BASE}/Playback/Playlist", params={"Zone": zone, "Fields": "Key,Name,Artist,Album"},
                         auth=AUTH, timeout=10)
        return [{f.get("Name"): f.text or "" for f in item.findall("Field")}
                for item in ET.fromstring(xml_safe(r.text)).findall(".//Item")]
    except Exception:
        return []


def seed_from_row(row, zone):
    """A library track shaped like a now-playing seed (left out of its own playlist)."""
    return {"Artist": row.get("Artist") or "Unknown", "Name": row.get("Name") or "Unknown",
            "Album": row.get("Album") or "", "FileKey": str(row.get("Key") or ""),
            "PlayingNowPosition": "0", "PlayingNowTracks": "0", "ZoneID": zone}


BUILD_STARTED = None   # set by the GUI as each build starts, for the Done line's time
LAST_OUTPUT = None     # where the build's tracks went: a zone name, "YouTube" or "Tidal"
STREAM_MISSES = 0      # tracks the streaming service (YouTube, Tidal) didn't have, for the Done line
LAST_OUTPUT_ID = None  # ...and that zone's JRiver ID, for Non-stop's chain in the console's Log
LAST_BUILD = None      # the finished build's mode, sources, tracks queued and misses, for buildlog
MODERATOR_RUN = {"level": None, "removed": 0, "ran": 0, "failed": 0}   # this build's Moderator (Drift rounds too)
CLOSERS_DROPPED = 0    # tracks the hidden-track check left out when sending, so the Done line counts what went
_SESSION_STARTED = {}
_CARRIED = {}   # session -> (tracks queued before this build, last discovery row before it): see session_start


CURRENT_SESSION = None   # the build in progress, for what's logged after its picks (Deep Cuts)


JOB_SESSIONS = []   # the sessions started since the last build was kept in the Log: they get its zone and asker


def _backfill_session_zones(con):
    """
    Sessions from before 1.34.0 learn their zone and who asked from the console's Log (Ben, 10 Nov 2026): the
    first build kept at or after the session started, within twenty minutes (a build is kept when it ends, and
    a mix starts several sessions for one build). One with no build to match gets "" (not known), so the next
    build doesn't claim it. The Log keeps the last few hundred builds a tab and began on 5 Oct 2026.
    """
    try:
        builds = con.execute("SELECT at, zone, from_label FROM builds ORDER BY at").fetchall()
    except sqlite3.OperationalError:   # no Log yet
        builds = []
    for sid, started in con.execute("SELECT id, started_at FROM sessions WHERE zone IS NULL").fetchall():
        zone = asked = ""
        try:
            begun = datetime.strptime(started or "", "%Y-%m-%d %H:%M")
        except ValueError:
            begun = None
        if begun:
            first, last = begun.strftime("%Y-%m-%d %H:%M:00"), (begun + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:00")
            hit = next(((z, f) for at, z, f in builds if first <= (at or "") < last), None)
            if hit:
                zone, asked = hit[0] or "", hit[1] or ""
        con.execute("UPDATE sessions SET zone=?, asked_by=? WHERE id=?", (zone, asked, sid))


def sessions_kept(zone, asked_by):
    """A build was kept in the Log: the sessions it started get its zone and who asked (buildlog.record_job)."""
    ids = list(JOB_SESSIONS)
    JOB_SESSIONS.clear()
    if not ids:
        return
    marks = ",".join("?" * len(ids))
    db().execute(f"UPDATE sessions SET zone=?, asked_by=? WHERE zone IS NULL AND id IN ({marks})",
                 (zone or "", asked_by or "", *ids))
    db().commit()


def session_start(mode, seed_info, sources="", carry=None):
    """
    A build starts. carry: an earlier session this build carries on (Radio's rounds back to back, 23 Nov 2026):
    its rows and count are added to, and the Done line still speaks for this build alone.
    """
    globals()["CLOSERS_DROPPED"] = 0
    ai_off_reset()
    nonstop_begin(mode, seed_info)
    if output_streaming():
        globals()["LAST_OUTPUT"] = output_streaming()
    globals().update(STREAM_MISSES=0, TIDAL_SENT=None, TIDAL_PLAYLIST_ID=None, TIDAL_OPENED=None)
    TIDAL_MISSED.clear()
    MODERATOR_RUN.update(level=None, removed=0, ran=0, failed=0)
    row = db().execute("SELECT queued, (SELECT COALESCE(MAX(id), 0) FROM discoveries) FROM sessions WHERE id=?",
                       (carry,)).fetchone() if carry else None
    if row:
        sid = carry
        _CARRIED[sid] = (row[0] or 0, row[1])   # its count so far, and the last row before this build
        SOURCE_TROUBLE.clear()
        globals()["LASTFM_REFUSED"] = None   # Last.fm is asked again once a build
        globals()["HITS_NO_TOKEN_SAID"] = False
    else:
        sid = session_open(mode, seed_info, sources)
    _SESSION_STARTED[sid] = time.time()
    globals()["CURRENT_SESSION"] = sid
    return sid


SOURCE_TROUBLE = set()   # the sources that didn't answer at least once in this build (no_answer)
SOURCE_MODES = ("similar", "similar_tracks", "top_tracks", "headliner", "radio", "embellish", "blend")
TROUBLE_BUILDS = 3       # in a row, before the start-up line says a source keeps failing


def no_answer(source, line):
    """A source's "Problem: ... didn't answer" line: shown as ever, and the source noted against this build."""
    SOURCE_TROUBLE.add(str(source))
    print(line)


def _keep_trouble(session_id):
    db().execute("UPDATE sessions SET no_answer=? WHERE id=?", (", ".join(sorted(SOURCE_TROUBLE)), session_id))


def failing_sources(builds=TROUBLE_BUILDS):
    """
    The sources that didn't answer in each of the last few builds that ask the sources (12 Nov 2026), most
    recent builds first. Builds from before 1.35.0 kept no record, so they never count.
    """
    marks = ",".join("?" * len(SOURCE_MODES))
    rows = db().execute(f"SELECT no_answer FROM sessions WHERE mode IN ({marks}) ORDER BY id DESC LIMIT ?",
                        (*SOURCE_MODES, builds)).fetchall()
    if len(rows) < builds or any(r[0] is None for r in rows):
        return []
    sets = [{x.strip() for x in r[0].split(",") if x.strip()} for r in rows]
    return sorted(set.intersection(*sets))


def say_failing_sources(report=print):
    """The start-up line when a source keeps failing. No setting: it says nothing while the sources answer."""
    try:
        failing = failing_sources()
    except Exception:
        return
    why = lastfm_refused() if LASTFM_KEY else None
    if why:   # said in its own words, not as trouble answering (2 Dec 2026)
        report(t("Problem: Last.fm turned your key away in your last build: since December 2026 its API answers "
                 "only keys on a Pro account.") if why == "pro" else
               t("Problem: Last.fm turned your key away in your last build, as it isn't a valid key. Settings > Keys"))
    for source in failing:
        if why and source == "Last.fm":
            continue
        report(t("Problem: {source} had trouble answering in each of your last three builds.",
                 source=source))


def session_open(mode, seed_info, sources=""):
    """
    A Discover session row and nothing else, for work done beside a build that's already playing (Blend, 12 Nov
    2026): Discover and the Log's zone see it, but Non-stop, the Moderator and the build in progress are left alone.
    """
    cur = db().execute(
        "INSERT INTO sessions (started_at, mode, seed_artist, seed_track, seed_album, sources, queued) "
        "VALUES (?,?,?,?,?,?,0)",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), mode,
         seed_info.get("Artist"), seed_info.get("Name"), seed_info.get("Album"), sources))
    db().commit()
    JOB_SESSIONS.append(cur.lastrowid)
    SOURCE_TROUBLE.clear()
    globals()["LASTFM_REFUSED"] = None   # Last.fm is asked again once a build
    globals()["HITS_NO_TOKEN_SAID"] = False
    return cur.lastrowid


def session_close(session_id, queued, sources=None):
    """The end of a session_open: how many went in, and the sources if they changed. No Done line, no Run After."""
    if sources is not None:
        db().execute("UPDATE sessions SET sources=? WHERE id=?", (sources, session_id))
    db().execute("UPDATE sessions SET queued=? WHERE id=?", (queued, session_id))
    _keep_trouble(session_id)
    db().commit()


def session_log(session_id, artist, track, sources, found, seed=None):
    """One track checked, hit or miss. seed: the Playing Now track it came from, shown in Discover's Seed."""
    if output_streaming() and not found:
        globals()["STREAM_MISSES"] = STREAM_MISSES + 1
        return   # nothing was checked against the library, so there is no miss to record
    db().execute("INSERT INTO discoveries (session_id, artist, track, sources, found, seed) VALUES (?,?,?,?,?,?)",
                 (session_id, artist, track, ", ".join(sources) if isinstance(sources, list) else sources,
                  1 if found else 0, seed))


def moderator_column():
    """
    The Log's Moderator column for this build, kept in English: 'Balanced, 3 removed', or 'Balanced, didn't
    run' when no check came back (12 Nov 2026: a month of failed checks had read '0 removed'). '' when off.
    """
    if not MODERATOR_RUN["level"]:
        return ""
    if MODERATOR_RUN["failed"] and not MODERATOR_RUN["ran"]:
        return f"{MODERATOR_RUN['level']}, didn't run"
    return f"{MODERATOR_RUN['level']}, {MODERATOR_RUN['removed']} removed"


def session_finish(session_id, queued, sources=None, report=print):
    save_new_mbids()   # MusicBrainz IDs learnt during this run
    queued = max(0, queued - CLOSERS_DROPPED)   # anything the final hidden-track check left out
    if LAST_OUTPUT == "Tidal":
        queued = TIDAL_SENT or 0   # what went into the playlist, not just what was found
    before, last_row = _CARRIED.pop(session_id, (0, 0))
    if sources is not None:
        db().execute("UPDATE sessions SET sources=? WHERE id=?", (sources, session_id))
    db().execute("UPDATE sessions SET queued=? WHERE id=?", (before + queued, session_id))
    _keep_trouble(session_id)
    db().commit()
    misses = db().execute("SELECT COUNT(*) FROM discoveries WHERE session_id=? AND found=0 AND id>?",
                          (session_id, last_row)).fetchone()[0]
    row = db().execute("SELECT mode, sources FROM sessions WHERE id=?", (session_id,)).fetchone() or ("", "")
    mod = moderator_column()
    globals()["LAST_BUILD"] = {"mode": row[0], "sources": row[1], "queued": queued, "misses": misses, "moderator": mod}
    report(done_line(queued, misses, _SESSION_STARTED.pop(session_id, None)))
    if not NONSTOP_APPEND:   # every finished build, matches or not (not a non-stop top-up)
        run_after_building(report)


def done_line(queued, misses=0, started=None):
    """The one closing line every build ends with: what went where, what was missing, how long it took."""
    started = BUILD_STARTED or started
    took = f", {max(0, round(time.time() - started))} s" if started else ""
    tracks = tn("{count} track", "{count} tracks", queued)
    if LAST_OUTPUT == "YouTube":
        return t("Done: {tracks} sent to YouTube{took}.", tracks=tracks, took=took)
    if LAST_OUTPUT == "Tidal":
        if TIDAL_SENT is None:
            return t("Done: nothing sent to Tidal{took}.", took=took)
        return t("Done: {tracks} sent to Tidal, {missed} not found on Tidal{took}.",
                 tracks=tn("{count} track", "{count} tracks", TIDAL_SENT), missed=STREAM_MISSES, took=took)
    if REVIEW_MODE and not VOICE_TAKEOVER:
        return t("Done: {tracks} ready in Review, nothing played. {misses} not in library{took}.", tracks=tracks,
                 misses=misses, took=took)
    if queued and LAST_OUTPUT:
        return t("Done: {tracks} queued in {zone}, {misses} not in library{took}.", tracks=tracks, zone=LAST_OUTPUT,
                 misses=misses, took=took)
    if queued:
        return t("Done: {tracks} queued, {misses} not in library{took}.", tracks=tracks, misses=misses, took=took)
    return t("Done: nothing queued, {misses} not in library{took}.", misses=misses, took=took)


def run_after_building(report=print):
    """
    Settings > Playlist > Run After Building: starts the chosen file in the
    background once the playlist is in JRiver. It isn't told anything about the
    playlist. A device with settings of its own uses its own (voice).
    """
    global FALLBACK_RAN_FILE
    if FALLBACK_RAN_FILE:   # If All Else Fails ran its own file instead
        FALLBACK_RAN_FILE = False
        if RUN_AFTER.get(NONSTOP_CONTEXT.get("kind"), (False, ""))[0]:
            report("  " + t("Run After Building skipped, as If All Else Fails ran a file instead."))
        return
    if REVIEW_MODE and not VOICE_TAKEOVER:
        return   # Review: nothing is in JRiver yet
    on, path = RUN_AFTER.get(NONSTOP_CONTEXT.get("kind"), (False, ""))
    if not on or not path:
        return
    run_file(path, report)


def run_file(path, report=print, label="Run After Building"):
    """Starts a file in the background, by its type. Returns True when it started."""
    if not os.path.isfile(path):
        report("  " + t("Problem: {label}: {path} wasn't found, so nothing ran.", label=label, path=path))
        return False
    import subprocess
    ext = os.path.splitext(path)[1].lower()
    folder = os.path.dirname(path) or None
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        if ext in (".bat", ".cmd"):
            subprocess.Popen(["cmd", "/c", path], cwd=folder, creationflags=hidden)
        elif ext == ".ps1":
            subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
                             cwd=folder, creationflags=hidden)
        elif ext in (".py", ".pyw"):
            subprocess.Popen(["py", path], cwd=folder, creationflags=hidden)
        elif ext == ".exe":
            subprocess.Popen([path], cwd=folder)
        else:
            os.startfile(path)   # anything else opens as Windows would open it
    except Exception as e:
        report("  " + t("Problem: {label}: {basename} didn't start ({e}).", label=label, basename=os.path.basename(path), e=e))
        return False
    report("  " + (t("Ran after building: {file}.", file=os.path.basename(path)) if label == "Run After Building"
                   else t("Ran {file} ({label}).", file=os.path.basename(path), label=t(label))))
    return True


def import_legacy_csv():
    """One-off import of the old FutureDiscoveries.csv, grouped into sessions by date and seed."""
    if _db.execute("SELECT value FROM meta WHERE key='csv_imported'").fetchone():
        return
    if os.path.isfile(CSV_FILE):
        with open(CSV_FILE, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        sessions = {}
        for r in rows:
            key = (r.get("Date", ""), r.get("Seed Artist", ""), r.get("Seed Track", ""))
            if key not in sessions:
                cur = _db.execute(
                    "INSERT INTO sessions (started_at, mode, seed_artist, seed_track, seed_album, sources, queued) "
                    "VALUES (?,?,?,?,?,?,0)",
                    (key[0], "legacy", key[1], key[2], "", r.get("Source", "") or "legacy CSV"))
                sessions[key] = cur.lastrowid
            _db.execute("INSERT INTO discoveries (session_id, artist, track, sources, found) VALUES (?,?,?,?,0)",
                        (sessions[key], r.get("Discovered Artist", ""), r.get("Discovered Track", ""),
                         r.get("Source", "")))
        print(t("Imported {rows_count} rows from {csv_file} into {db_file} ({sessions_count} sessions).", rows_count=len(rows), csv_file=CSV_FILE, db_file=DB_FILE, sessions_count=len(sessions)))
    _db.execute("INSERT INTO meta (key, value) VALUES ('csv_imported', ?)", (datetime.now().isoformat(),))
    _db.commit()


# --- Discover queries (read-only helpers for the Discover tab) --------------

def list_sessions():
    """Returns [(id, started_at, mode, seed_artist, seed_track)] newest first."""
    return db().execute(
        "SELECT id, started_at, mode, seed_artist, seed_track FROM sessions ORDER BY id DESC"
    ).fetchall()


def list_discoveries(found=None, session_id=None):
    """
    Returns discovery rows as dicts, newest session first.
    found: None for all, True for hits, False for misses.
    session_id: restrict to one session, or None for all.
    """
    q = ("SELECT d.artist, d.track, d.sources, d.found, s.started_at, d.session_id, "
         "s.seed_artist, s.seed_track, d.id, d.seed, s.mode "
         "FROM discoveries d JOIN sessions s ON s.id = d.session_id")
    conds, args = [], []
    if found is not None:
        conds.append("d.found = ?")
        args.append(1 if found else 0)
    if session_id is not None:
        conds.append("d.session_id = ?")
        args.append(session_id)
    if conds:
        q += " WHERE " + " AND ".join(conds)
    q += " ORDER BY d.session_id DESC, d.id ASC"
    rows = db().execute(q, args).fetchall()
    return [{"artist": r[0], "track": r[1], "sources": r[2], "found": bool(r[3]),
             "date": r[4], "session_id": r[5], "seed_artist": r[6], "seed_track": r[7], "id": r[8],
             "seed": r[9], "mode": r[10]}
            for r in rows]


def clear_discoveries(ids=None):
    """
    Deletes Discover history: every session and discovery when ids is None,
    otherwise just those discovery rows, plus any session they leave empty.
    The provider cache and the meta table are kept, so builds stay fast and
    the old FutureDiscoveries CSV is never imported again.
    Returns the number of discovery rows removed.
    """
    con = db()
    if ids is None:
        removed = con.execute("SELECT COUNT(*) FROM discoveries").fetchone()[0]
        con.execute("DELETE FROM discoveries")
        con.execute("DELETE FROM sessions")
        con.commit()
        return removed
    ids = [int(i) for i in ids if i is not None]
    removed, touched = 0, set()
    for start in range(0, len(ids), 500):   # SQLite caps the number of ? per statement
        chunk = ids[start:start + 500]
        marks = ",".join("?" * len(chunk))
        touched.update(r[0] for r in con.execute(
            f"SELECT DISTINCT session_id FROM discoveries WHERE id IN ({marks})", chunk))
        removed += con.execute(f"DELETE FROM discoveries WHERE id IN ({marks})", chunk).rowcount
    for sid in touched:
        if not con.execute("SELECT 1 FROM discoveries WHERE session_id=? LIMIT 1", (sid,)).fetchone():
            con.execute("DELETE FROM sessions WHERE id=?", (sid,))
    con.commit()
    return removed


_jriver_unreachable = []   # becomes non-empty after the first failed read
JRIVER_REFUSED = [False]   # the last read was turned away, for Settings' zone note


class JRiverRefused(Exception):
    """JRiver answered but turned 24bit7 away (401 or 403): no login set in JRiver, or a different one."""


def _jriver_xml(r):
    """The XML of a JRiver reply. Raises JRiverRefused rather than trying to read 'Access denied.' as XML."""
    JRIVER_REFUSED[0] = r.status_code in (401, 403)
    if JRIVER_REFUSED[0]:
        raise JRiverRefused(r.status_code)
    return ET.fromstring(xml_safe(r.text))


def jriver_problem(e):
    """
    One plain line for a failed JRiver read, saying what to fix (jkrichards, 26 Oct 2026: with no login
    in JRiver, the console said "JRiver isn't reachable (syntax error: line 1, column 0)").
    """
    if isinstance(e, JRiverRefused):
        return t("Problem: JRiver turned 24bit7 away (error {code}). Set a username and password in JRiver "
                 "(Tools > Options > Media Network > Authentication), then enter the same in Settings > Keys.",
                 code=e.args[0])
    if isinstance(e, requests.ConnectionError):
        return t("Problem: JRiver isn't answering at {host}. Is it running, with Media Network on "
                 "(Tools > Options > Media Network)? If JRiver is on another PC, put its address under "
                 "Settings > Other > JRiver host.", host=JRIVER_HOST)
    return t("Problem: JRiver isn't reachable ({e}). The Search tab with YouTube output works without it.", e=e)


def _say_jriver_problem(e):
    if not _jriver_unreachable:   # say it once; the GUI asks every few seconds
        _jriver_unreachable.append(True)
        print(jriver_problem(e))


# --- Restore JRiver: starting it when it has stopped (16 Nov 2026), restarting it when it's stuck (17 Nov 2026) ---
# JRiver crashed twice in a day on the media PC, and the kitchen's "happy go lucky" was told the Sonos zone couldn't
# be found. A voice request or a build that finds JRiver not answering does what Settings > Other > Restore JRiver
# says (JRIVER_RESTORE): "off", say so and do nothing; "start" (the default), start its Media Server if it isn't
# running; "restart", that and also close a JRiver that's running but stuck, by force if it won't close, then start
# it again. Only a JRiver on this PC. There is no watchdog: nothing happens until someone asks for music.

JRIVER_START_WAIT = 60       # seconds to wait for a started JRiver to answer
JRIVER_HUNG_AFTER = 10       # seconds more without an answer before a running JRiver counts as stuck
JRIVER_CLOSE_WAIT = 5        # seconds a gentle close is given before it's forced
JRIVER_YOUNG = 120           # a JRiver started less than this long ago may still be loading: never closed
JRIVER_FORCE_GAP = 600       # at most one restart this often, so a JRiver that keeps sticking isn't closed in a loop
RESTORE_CHOICES = ("off", "start", "restart")   # JRIVER_RESTORE itself is set by load_settings, further up
_jriver_started = [0.0]      # when 24bit7 last started it, so two requests in a row start it once
_jriver_restarted = [0.0]    # when 24bit7 last closed a stuck one


def jriver_answers(timeout=2):
    """Whether JRiver's web service answers at all. Alive needs no login, so a 401 still counts as answering."""
    try:
        requests.get(f"{JRIVER_BASE}/Alive", timeout=timeout)
        return True
    except requests.RequestException:
        return False


def jriver_is_local():
    """Whether JRIVER_HOST is this PC: the only JRiver 24bit7 can start."""
    host = JRIVER_HOST.strip().lower()
    if host.startswith("["):                  # [::1]:52199
        host = host[1:].split("]")[0]
    elif host.count(":") == 1:                # 127.0.0.1:52199
        host = host.split(":")[0]
    return host in ("127.0.0.1", "localhost", "::1")


def jriver_running():
    """Whether a JRiver process (Media Center NN.exe, or its launcher MCNN.exe) is running on this PC, answering or not."""
    try:
        out = _tasklist()
    except Exception:
        return True   # can't tell, so don't start a second one
    return jriver_in_tasklist(out)


def jriver_in_tasklist(out):
    """Whether tasklist's CSV lists JRiver: Media Center NN.exe, or MCNN.exe, the launcher its Media Server runs from."""
    return bool(jriver_pids_in(out))


def jriver_pids_in(out):
    """The process IDs of JRiver's programs in tasklist's CSV."""
    return [int(m.group(2)) for m in re.finditer(r'^"(Media Center \d+|MC\d+)\.exe","(\d+)"', out, re.I | re.M)]


def _tasklist():
    import subprocess
    return subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=10,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def jriver_pids():
    """JRiver's running processes on this PC, or [] (also when tasklist can't be read)."""
    try:
        return jriver_pids_in(_tasklist())
    except Exception:
        return []


def _process_age(pid):
    """Seconds since a process started, or None if Windows won't say."""
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if not k.GetProcessTimes(h, *(ctypes.byref(x) for x in times)):
                return None
            created = ((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime) / 1e7 - 11644473600
            return max(0.0, time.time() - created)
        finally:
            k.CloseHandle(h)
    except Exception:
        return None


def jriver_age():
    """How long the youngest JRiver process has been running, in seconds, or None if it can't be told."""
    ages = [a for a in (_process_age(p) for p in jriver_pids()) if a is not None]
    return min(ages) if ages else None


def jriver_state():
    """
    Why JRiver isn't answering, as far as 24bit7 can tell: "closed" (not running on this PC), "hung" (running here
    but not answering), or None (it's on another PC, so 24bit7 can't tell). Ask it once JRiver hasn't answered.
    """
    if not jriver_is_local():
        return None
    return "hung" if jriver_running() else "closed"


def jriver_exe():
    """The newest JRiver installed, from Windows' list of installed programs: its Media Center NN.exe, or None."""
    try:
        import winreg
    except ImportError:
        return None
    found = []
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0,
                                  winreg.KEY_READ | view)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                key = winreg.OpenKey(root, winreg.EnumKey(root, i))
                name = winreg.QueryValueEx(key, "DisplayName")[0]
                m = re.match(r"JRiver Media Center (\d+)", name or "")
                if m:
                    exe = os.path.join(winreg.QueryValueEx(key, "InstallLocation")[0], f"Media Center {m.group(1)}.exe")
                    if os.path.isfile(exe):
                        found.append((int(m.group(1)), exe))
            except OSError:
                pass
    return max(found)[1] if found else None


def jriver_server_command(exe):
    """
    How to start JRiver as Media Server, the way its own Start menu shortcut does (MCNN.exe /MediaServer): no window,
    and all 24bit7, JRemote and other PCs need (17 Nov 2026). Falls back to Media Center NN.exe /MediaServer.
    """
    folder, name = os.path.split(exe)
    m = re.match(r"Media Center (\d+)\.exe$", name, re.I)
    launcher = os.path.join(folder, f"MC{m.group(1)}.exe") if m else None
    return [launcher if launcher and os.path.isfile(launcher) else exe, "/MediaServer"]


def _launch_jriver(exe):
    """Starts JRiver's Media Server on its own, so it neither holds 24bit7's output nor closes with it."""
    import subprocess
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(jriver_server_command(exe), cwd=os.path.dirname(exe), creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def restore_plan():
    """
    What Restore JRiver will do about a JRiver that hasn't answered: "start", "restart", or None (24bit7 says so
    instead). Call it once JRiver hasn't answered.
    """
    refresh_settings_if_changed()   # the setting may have been changed a moment ago
    if JRIVER_RESTORE == "off" or not jriver_is_local():
        return None
    if time.time() - _jriver_started[0] < JRIVER_START_WAIT:
        return "start"            # still starting from a moment ago
    if not jriver_running():
        return "start" if jriver_exe() else None
    if JRIVER_RESTORE != "restart" or time.time() - _jriver_restarted[0] < JRIVER_FORCE_GAP:
        return None
    age = jriver_age()
    if age is None or age < JRIVER_YOUNG:   # may still be loading, or can't tell: left alone
        return None
    return "restart" if jriver_exe() else None


def start_jriver():
    """
    Starts JRiver's Media Server if Restore JRiver allows it, it's on this PC and it isn't running at all. True if it
    was started, or is still starting from a moment ago; False otherwise. Call it once JRiver hasn't answered.
    """
    if restore_plan() != "start":
        return False
    if time.time() - _jriver_started[0] < JRIVER_START_WAIT:
        return True
    if _start_server(N_("Problem: JRiver wasn't running, and 24bit7 couldn't start it ({e}).")):
        print(t("JRiver wasn't running, so 24bit7 started it."))
        say_jriver_crash()
        return True
    return False


# --- what Windows recorded when JRiver stopped (22 Nov 2026) --------------------------------------------
# Two crashes on 15 and 16 Nov 2026, both in ntdll.dll, cause unknown, and nothing in 24bit7's Log to go on.
# Windows keeps a record of every crash and hang, readable without admin rights, so when 24bit7 has had to start
# JRiver again, the newest one from the last day goes into the console and the Log beside it. No record, no line:
# JRiver was closed, not crashed. Read on a thread of its own, so a slow log never holds the music up.

JRIVER_CRASH_WINDOW = 24 * 3600
JRIVER_CRASH_SAID_KEY = "jriver_crash_said"   # meta: the time of the last record said, so it's said once
_jriver_crash_said = [0]   # the same, for this run


def jriver_crash_records(seconds):
    """
    JRiver's crashes and hangs in Windows' Application log over the last `seconds`, newest first:
    [(when as Unix seconds, "crash" or "hang", faulting module or "", exception code or "")]. [] if there are none
    or the log can't be read. The fields come from the record's own values, not its text, so any Windows language.
    """
    import subprocess
    script = (
        "$since = (Get-Date).AddSeconds(-%d); "
        "Get-WinEvent -FilterHashtable @{LogName='Application'; ProviderName='Application Error','Application Hang'; "
        "StartTime=$since} -ErrorAction SilentlyContinue | ForEach-Object { "
        "$p = @($_.Properties | ForEach-Object { [string]$_.Value }); "
        "if ($p[0] -match '^(Media Center \\d+|MC\\d+)\\.exe$') { "
        "$when = [int][double]::Parse((Get-Date $_.TimeCreated.ToUniversalTime() -UFormat %%s)); "
        "if ($_.ProviderName -eq 'Application Error') { \"$when`tcrash`t$($p[3])`t$($p[6])\" } "
        "else { \"$when`thang`t`t\" } } }" % int(seconds))
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                             text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        return []
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 4 and parts[0].strip().isdigit():
            code = parts[3].strip()
            rows.append((int(parts[0]), parts[1], parts[2].strip(), ("0x" + code) if code and not code.startswith("0x") else code))
    return sorted(rows, reverse=True)


def jriver_crash_line(records, now=None):
    """The console line for the newest record not said before, or "" (and remembers it was said)."""
    if not records:
        return ""
    when, kind, module, code = records[0]
    if when <= _jriver_crash_said[0]:
        return ""
    # Kept in the database too, so a restart of 24bit7 doesn't say an old crash again. Through a connection of its
    # own: this runs on its own thread, and a second writer on the shared one can lose the other's write (1.37.2).
    try:
        db()   # the tables exist
        con = sqlite3.connect(DB_FILE, timeout=10)
        try:
            row = con.execute("SELECT value FROM meta WHERE key=?", (JRIVER_CRASH_SAID_KEY,)).fetchone()
            if row and row[0] and int(float(row[0])) >= when:
                _jriver_crash_said[0] = int(float(row[0]))
                return ""
            con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (JRIVER_CRASH_SAID_KEY, str(when)))
            con.commit()
        finally:
            con.close()
    except Exception as e:
        debug(f"JRiver's crash record couldn't be marked as said: {e}")   # said all the same, once this run
    _jriver_crash_said[0] = when
    at = time.localtime(when)
    today = time.localtime(now or time.time())
    shown = time.strftime("%H:%M" if at[:3] == today[:3] else "%d/%m %H:%M", at)
    if kind == "hang":
        return t("Note: Windows recorded JRiver hanging at {when}.", when=shown)
    if module and code:
        return t("Note: Windows recorded JRiver crashing at {when}, in {module} ({code}).", when=shown, module=module,
                 code=code)
    return t("Note: Windows recorded JRiver crashing at {when}.", when=shown)


def say_jriver_crash():
    """After 24bit7 has started JRiver again: what Windows recorded, if anything, said once. Never waits."""
    def look():
        try:
            line = jriver_crash_line(jriver_crash_records(JRIVER_CRASH_WINDOW))
            if line:
                print(line)
        except Exception as e:
            debug(f"JRiver's crash record couldn't be read: {e}")
    _threading.Thread(target=look, daemon=True, name="jriver-crash").start()


def _start_server(problem):
    """Starts JRiver's Media Server; on failure says the problem (a text with {e}). True if it was started."""
    exe = jriver_exe()
    if not exe:
        return False
    try:
        _launch_jriver(exe)
    except Exception as e:
        print(t(problem, e=e))
        return False
    _jriver_started[0] = time.time()
    return True


def _kill(pids, force):
    import subprocess
    for pid in pids:
        try:
            subprocess.run(["taskkill", *(["/F"] if force else []), "/PID", str(pid)], capture_output=True,
                           timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass


def _close_jriver(pids):
    """Closes JRiver: gently first, by force if it's still there after JRIVER_CLOSE_WAIT. Returns (closed, forced)."""
    def gone(seconds):
        end = time.time() + seconds
        while True:
            if not set(pids) & set(jriver_pids()):
                return True
            if time.time() >= end:
                return False
            time.sleep(0.5)

    _kill(pids, False)
    if gone(JRIVER_CLOSE_WAIT):
        return True, False
    _kill(pids, True)
    return gone(JRIVER_CLOSE_WAIT), True


_restart_lock = _threading.Lock()


def restart_jriver():
    """
    For a JRiver that's running but not answering, with Restore JRiver on Restart If Hung: waits JRIVER_HUNG_AFTER
    seconds in case it was only busy, then closes it (by force if it won't close) and starts its Media Server. True
    once JRiver answers, whether it came back by itself or was restarted. Two requests at once restart it once.
    """
    if wait_for_jriver(JRIVER_HUNG_AFTER, step=0.5):
        return True
    with _restart_lock:
        if jriver_answers():
            return True
        plan = restore_plan()
        if plan == "start":           # restarted a moment ago by another request, or it has gone meanwhile
            return start_jriver() and wait_for_jriver()
        if plan != "restart":
            return False
        _jriver_restarted[0] = time.time()
        closed, forced = _close_jriver(jriver_pids())
        if not closed:
            print(t("Problem: JRiver had stopped answering, and 24bit7 couldn't close it. Restart it on the media PC."))
            return False
        if not _start_server(N_("Problem: JRiver had stopped answering, so 24bit7 closed it, but couldn't start it "
                                "again ({e}).")):
            return False
        print(t("JRiver had stopped answering, so 24bit7 closed it by force and started it again.") if forced else
              t("JRiver had stopped answering, so 24bit7 closed it and started it again."))
        say_jriver_crash()
    return wait_for_jriver()


def say_jriver_down():
    """The console line when JRiver isn't answering and Restore JRiver won't bring it back."""
    state = jriver_state()
    if state == "hung":
        print(t("Problem: JRiver is running but not answering, so it may be stuck. Restart it, or set "
                "Settings > Other > Restore JRiver to do it for you."))
    elif state == "closed" and JRIVER_RESTORE == "off":
        print(t("Problem: JRiver isn't running. Start it, or set Settings > Other > Restore JRiver to do it for you."))


def wait_for_jriver(seconds=None, step=1.0):
    """Waits for a started JRiver to answer. True once it does; False if it hasn't within the time."""
    end = time.time() + (JRIVER_START_WAIT if seconds is None else seconds)
    while True:
        if jriver_answers():
            _jriver_unreachable.clear()   # its next problem is new, so it's said again
            _zone_cache[0] = 0.0          # read the zones afresh
            _jriver_started[0] = 0.0      # it's up: no longer "starting" if it sticks again
            return True
        if time.time() >= end:
            return False
        time.sleep(step)


def ensure_jriver():
    """
    For a build: if JRiver isn't answering, does what Restore JRiver says and waits for it. True if it answers.
    Restarting a stuck one is said first, since it takes a few seconds.
    """
    if jriver_answers():
        return True
    plan = restore_plan()
    if plan == "start":
        return start_jriver() and wait_for_jriver()
    if plan == "restart":
        print(t("JRiver isn't answering. If it's still stuck in ten seconds, 24bit7 will restart it."))
        return restart_jriver()
    say_jriver_down()
    return False


def _read_zones():
    """JRiver's zones as [(id, name)] in JRiver's order, plus the active zone's ID. ([], None) if unreachable."""
    try:
        r = requests.get(f"{JRIVER_BASE}/Playback/Zones", auth=AUTH, timeout=5)
        items = {i.get("Name"): (i.text or "").strip() for i in _jriver_xml(r).findall("Item")}
        count = int(items.get("NumberZones") or 0)
    except Exception as e:
        _say_jriver_problem(e)
        return [], None
    zones = [(items.get(f"ZoneID{n}"), items.get(f"ZoneName{n}")) for n in range(count)]
    return [(i, n) for i, n in zones if i and n], items.get("CurrentZoneID")


ZONE_CACHE_SECONDS = 60
_zone_cache = [0.0, []]   # when read, [(id, name)]


def _zone_list(fresh=False):
    """JRiver's zones as [(id, name)], read at most once a minute unless fresh."""
    if not fresh and _zone_cache[1] and time.time() - _zone_cache[0] < ZONE_CACHE_SECONDS:
        return _zone_cache[1]
    zones, _ = _read_zones()
    if zones:
        _zone_cache[0], _zone_cache[1] = time.time(), zones
    return zones


def zone_names(include_hidden=False):
    """The zone names for the Play tab's lists, hidden ones left out unless asked for."""
    refresh_settings_if_changed()
    zones, _ = _read_zones()
    return [n for _, n in zones if include_hidden or n not in HIDDEN_ZONES]


def listed_zone_names():
    """
    zone_names() for the Play tab's Zone and Output lists. While Multiroom is on, a JRiver zone that shares its
    name is left out, so "Multiroom" in a list means one thing (10 Nov 2026: Ben's test zone of that name showed
    twice beside the feature's entry).
    """
    names = zone_names()
    return [n for n in names if n != MULTIROOM_NAME] if MULTIROOM_ENABLED else names


def multiroom_or_zone(choice):
    """
    How Output's pick of a name is kept in .env: "Multiroom" is the feature only while the feature is on. With it
    off, the only Multiroom in the list is a JRiver zone of that name, and that's where the playlist goes
    (10 Nov 2026: picked with the feature off, it was kept as the feature and fell back to Same zone unsaid).
    """
    return "multiroom" if choice == MULTIROOM_NAME and MULTIROOM_ENABLED else "zone:" + choice


def zone_id(name=None):
    """A zone's JRiver ID by name. No name means the active zone. None if a named zone can't be found."""
    if not name:
        _, current = _read_zones()   # JRiver's active zone can change at any moment
        return current or ACTIVE_ZONE
    for fresh in (False, True):   # a name not in the cached list gets one fresh read
        for zid, zname in _zone_list(fresh):
            if zname == name:
                return zid
    return None


def zone_label(zid):
    """A zone's name from its ID, for the log."""
    return next((n for i, n in _zone_list() if i == zid), f"zone {zid}")


def seed_zone():
    """The zone the Now Playing tab reads and seeds from. None if its chosen zone has gone."""
    return zone_id(SEED_ZONE_NAME) if SEED_ZONE_NAME else ACTIVE_ZONE


def get_playing_info(zone=None):
    """Gets the current artist, track name and Playing Now position from JRiver (the seed zone by default)."""
    try:
        zone = zone or seed_zone()
        if zone is None:
            return None
        r = requests.get(f"{JRIVER_BASE}/Playback/Info", params={"Zone": zone}, auth=AUTH, timeout=10)
        root = _jriver_xml(r)
        info = {"Artist": "Unknown", "Album": "Unknown", "Name": "Unknown",
                "PlayingNowPosition": "-1", "PlayingNowTracks": "0", "FileKey": "", "ZoneID": "",
                "State": "", "PositionMS": "", "DurationMS": "", "NextFileKey": "-1"}
        for item in root.findall('Item'):
            if item.get('Name') in info:
                info[item.get('Name')] = item.text
        return info
    except Exception as e:
        _say_jriver_problem(e)
        return None


def last_played_seed(zone=None, report=print):
    """
    The most recently played track in the library, shaped like a searched seed,
    for when Playing Now is empty (keyboard shortcuts and the Play tab buttons).
    Asks JRiver first, so a track played a minute ago counts; falls back to the
    library held in memory (up to half an hour old). zone: the zone ID it's for,
    so the playlist goes there. None if nothing has ever been played.
    """
    import library   # here rather than at the top: library imports engine
    best = None
    try:
        r = requests.get(f"{JRIVER_BASE}/Files/Search",
                         params={"Query": "[Media Type]=[Audio] ~sort=[Last Played]-d ~n=1", "Action": "JSON",
                                 "Fields": "Key,Name,Artist,Album,Last Played"}, auth=AUTH, timeout=30)
        for row in json.loads(r.text, strict=False):   # strict=False: control characters in tags are kept
            when = library.played_time(str(row.get("Last Played") or "").strip())
            if when and (best is None or when > best[0]):
                best = (when, {k: str(v) for k, v in row.items()})
    except Exception:
        pass
    if best is None:
        try:
            library.ensure_loaded()
            with library._lock:
                key = max(library._played, key=library._played.get) if library._played else None
                row = next((r for r in library._tracks if str(r.get("Key")) == key), None) if key else None
            if row:
                best = (0, row)
        except Exception:
            pass
    if best is None:
        return None
    row = best[1]
    seed = typed_seed_info(row.get("Artist") or "", row.get("Name") or "")
    seed.update({"Album": row.get("Album") or "", "FileKey": str(row.get("Key") or ""),
                 "LastPlayed": True, "ZoneID": zone or ""})
    return seed


def seed_or_last_played(zone=None, report=print):
    """
    The seed for a keyboard shortcut or a Play tab button: the zone's current
    track (paused or stopped counts), or the most recently played track when
    its Playing Now is empty. Logs which it used. None, after a log line, if neither.
    """
    zone = zone or seed_zone()
    if zone is None:
        report(t("Problem: the Now Playing zone isn't in JRiver. Pick another under Zone."))
        return None
    if zone == ACTIVE_ZONE:
        zone = zone_id()
    info = get_playing_info(zone)
    if info and info.get("PlayingNowPosition", "-1") != "-1" and info.get("PlayingNowTracks", "0") != "0":
        info["ZoneID"] = info.get("ZoneID") or zone
        return info
    seed = last_played_seed(zone, report)
    if not seed:
        report(t("Problem: nothing is playing and there's no last played track. Start a track in JRiver, or use the Search tab."))
        return None
    report("  " + t("Note: nothing is in Playing Now, so seeding from the last track played: {artist} - {name}.", artist=seed['Artist'], name=seed['Name']))
    return seed


def remove_from_playing_now(index, zone=ACTIVE_ZONE):
    """Removes a single track from a zone's Playing Now by 0-based index."""
    requests.get(
        f"{JRIVER_BASE}/Playback/EditPlaylist",
        params={"Zone": zone, "Action": "Remove", "Source": str(index)},
        auth=AUTH
    )


def clear_around_current(zone=ACTIVE_ZONE):
    """
    Strips a zone's Playing Now down to just the currently playing track,
    without interrupting playback. Removes everything after the current track
    (from the end backwards, so indices stay valid), then everything
    before it (index 0 repeatedly).
    """
    info = get_playing_info(zone)
    if not info:
        return
    try:
        current_pos = int(info["PlayingNowPosition"])
        count = int(info["PlayingNowTracks"])
    except (ValueError, TypeError):
        print("  " + t("Note: couldn't read the Playing Now position, so nothing was cleared."))
        return

    if current_pos < 0 or count <= 1:
        return

    after = count - 1 - current_pos
    before = current_pos
    debug(f"Clearing Playing Now: {before} before and {after} after the current track")

    for idx in range(count - 1, current_pos, -1):
        remove_from_playing_now(idx, zone)
        time.sleep(0.05)

    for _ in range(before):
        remove_from_playing_now(0, zone)
        time.sleep(0.05)


def queue_tracks(keys, zone=ACTIVE_ZONE):
    """Appends a list of file keys to the end of a zone's Playing Now in one call."""
    if not keys:
        return
    requests.get(
        f"{JRIVER_BASE}/Playback/PlayByKey",
        params={"Key": ",".join(str(k) for k in keys), "Location": "End", "Zone": zone},
        auth=AUTH
    )


VERSION_WORDS = r'(remaster|remastered|mix|master|edit|version|live|mono|stereo|demo|single|radio|acoustic|instrumental|soundtrack|ost)'


# Typographic characters that sources (MusicBrainz especially) use where a
# library is tagged with plain ASCII. 'alt‐J' with a Unicode hyphen looks
# identical to 'alt-J' but won't match it, so everything is folded to ASCII.
PUNCTUATION_MAP = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
    "\u2015": "-", "\u2212": "-",                       # hyphens, dashes, minus
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u2032": "'",   # single quotes
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2033": '"',   # double quotes
    "\u2026": "...",                                                # ellipsis
    "\u00a0": " ",                                                  # non-breaking space
})


def normalise_punctuation(s):
    """Folds typographic dashes, quotes and ellipses to their ASCII equivalents."""
    return s.translate(PUNCTUATION_MAP) if s else s


def clean_name(s):
    """Strips common variations from track names for fuzzy matching."""
    s = normalise_punctuation(s).lower().strip()
    s = re.sub(r'\(.*?\)|\[.*?\]', '', s)                       # (Live), [Remaster 2011] etc.
    s = re.sub(r'\s+-\s+from\s.*$', '', s)                        # " - From 'Casino Royale' Soundtrack"
    s = re.sub(rf'\s+-\s+[^-]*\b{VERSION_WORDS}\b[^-]*$', '', s)  # " - 2012 Mix/Master", " - Live at..."
    s = re.sub(r'\s*(feat\.|featuring|ft\.)\s.*', '', s)         # feat. credits
    s = fold_name_chars(s)                                       # accents, Travi$, "Girls & Boys" = "Girls And Boys"
    s = re.sub(r'[^\w\s]', '', s)                                # punctuation
    return re.sub(r'\s+', ' ', s).strip()


def normalise_artist(artist_name):
    """
    Strips 'The' prefix/suffix and trailing '& The X' / 'and the X'
    backing-band credits for cleaner searching, so Last.fm's fully-credited
    artist name (e.g. 'Ben Harper & The Criminals') still matches a library
    where the artist has been normalised down to just the main act
    ('Ben Harper'). Deliberately requires 'the' right after the conjunction,
    so true duo/group names like 'Simon & Garfunkel' or 'Hall & Oates' are
    left untouched.
    """
    search_term = artist_name.strip()
    search_term = re.sub(
        r'\s+(&|and)\s+the\s+.*$',
        '',
        search_term,
        flags=re.IGNORECASE
    ).strip()
    search_term = re.sub(r'^(The\s+)|(,\s+The)$', '', search_term, flags=re.IGNORECASE).strip()
    return search_term


_CREDIT_JOINERS = re.compile(
    r'\s+(?:&|and|feat\.?|ft\.?|featuring|with|x|vs\.?)\s+|\s*[,+/]\s*', re.IGNORECASE)


def primary_artist(artist_name):
    """
    The first-named act in a shared credit, or None when there's only one:
    'Paul McCartney & Wings' -> 'Paul McCartney', 'Mark Ronson feat. Amy
    Winehouse' -> 'Mark Ronson'. Only ever a fallback after the full credit
    misses, and the title must still match, so 'Simon & Garfunkel' can't pull
    in a Paul Simon song by accident.
    """
    name = deinvert_the(normalise_punctuation(artist_name or ""))
    first = _CREDIT_JOINERS.split(name, maxsplit=1)[0].strip()
    return first if first and first.lower() != name.lower() else None


def strip_accents(s):
    """'José González' -> 'Jose Gonzalez', 'Trüby Trio' -> 'Truby Trio'."""
    decomposed = unicodedata.normalize('NFKD', s)
    return ''.join(c for c in decomposed if not unicodedata.combining(c))


_DOLLAR_S = re.compile(r"(?<=[A-Za-z])\$|\$(?=[A-Za-z])")   # a $ touching a letter, not $5
_JOINER = re.compile(r"\s*[&+]\s*")


def fold_name_chars(s, joiner=" and "):
    """
    The character rules every name comparison in 24bit7 shares (library matching
    through library.norm, source against source, and Tidal and YouTube lookups),
    so two spellings of one name compare the same: accents fold away
    ('JAŸ-Z' = 'JAY-Z'), a '$' touching a letter is an 's' ('Travi$ Scott',
    'Ke$ha', 'A$AP'), and '&' and '+' are one joiner ('Halcyon + On + On' =
    'Halcyon And On And On'). Artist names keep '&' as their joiner (joiner=' & ').
    """
    s = s or ""
    if not s.isascii():   # each rule only when its character is there: the library runs every name through this
        s = strip_accents(s)
    if "$" in s:
        s = _DOLLAR_S.sub("s", s)
    if "&" in s or "+" in s:
        s = _JOINER.sub(joiner, s)
    return s


def strip_initial_dots(s):
    """
    Collapses dotted initials: 'U.N.K.L.E.' -> 'UNKLE', 'M.I.A.' -> 'MIA',
    'R.E.M.' -> 'REM'. Only touches dots between single letters, so
    'Mr. Scruff' and 'Jr.' are left alone.
    """
    # Repeatedly remove a dot that sits between two single letters (or after a
    # single letter at the end), which is the initials pattern.
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r'\b([A-Za-z])\.(?=[A-Za-z]\b|[A-Za-z]\.|\s|$)', r'\1', s)
    return s


def norm_artist_text(s):
    """Accent-free, dot-collapsed, ASCII-punctuation form used wherever two artist names are compared."""
    return fold_name_chars(strip_initial_dots(normalise_punctuation(s)), joiner=" & ")


def deinvert_the(name):
    """
    Turns a trailing ', The' into a leading 'The' so library-style names match
    canonical databases. 'Isley Brothers, The' -> 'The Isley Brothers'.
    Returns the name unchanged if there's no trailing ', The'.
    """
    m = re.match(r'^(.*),\s*(The|A|An)$', name.strip(), re.IGNORECASE)
    return f"{m.group(2)} {m.group(1)}" if m else name.strip()


def dotted_initials(term):
    """
    'UNKLE' -> 'U.N.K.L.E.' for short one-word names, else None. Sources often
    drop the dots a library keeps, and JRiver's search can't bridge the two.
    """
    if re.fullmatch(r"[A-Za-z]{2,8}", term or ""):
        return ".".join(term.upper()) + "."
    return None


def jriver_search_artist_items(artist_name):
    """
    Runs the JRiver library search for an artist and returns the matching
    MPL items plus the accent-free search term used for regex filtering.
    Queries with accents stripped first; if that returns nothing and the
    name had accents, queries again with the original spelling so libraries
    that keep accents still match.
    """
    term_original = normalise_artist(normalise_punctuation(artist_name))
    term_ascii = norm_artist_text(term_original)
    # Try the normalised form first (no accents, no dotted initials), then the
    # original spelling, so libraries tagged either way still match.
    queries = [term_ascii] if term_ascii == term_original else [term_ascii, term_original]
    # A source may drop the dots a library keeps ('UNKLE' vs 'U.N.K.L.E.'), so short
    # one-word names get a last try in dotted form.
    dotted = dotted_initials(term_ascii)
    if dotted and dotted not in queries:
        queries.append(dotted)
    # Every spelling is searched and the results merged (deduped by file key). No
    # single search can be trusted to be complete: 'UNKLE' finds a U.N.K.L.E. track
    # with the word in its title but not the rest of that artist's tracks.
    merged, seen_keys = [], set()
    for query in queries:
        r = requests.get(
            f"{JRIVER_BASE}/Files/Search",
            params={"Query": query, "Action": "MPL"},
            auth=AUTH
        )
        if r.status_code != 200 or not r.text:
            continue
        for item in ET.fromstring(xml_safe(r.text)).findall(".//Item"):
            key = next((f.text for f in item.findall("Field") if f.get("Name") == "Key"), None)
            if key is not None and key in seen_keys:
                continue
            seen_keys.add(key)
            merged.append(item)
    return merged, term_ascii


def artist_matches(pattern, fields):
    """
    Applies the artist regex to the normalised (accent-free, dot-collapsed)
    artist field. A multi-value field ('Angus Stone;Dope Lemon') is split and
    each part checked on its own, so the track matches if ANY of its artists
    matches, and a search for 'Angus Stone' can't accidentally match across
    the ';' boundary.
    """
    actual_artist = fields.get("Artist", "") or fields.get("Album Artist", "")
    return any(pattern.search(norm_artist_text(part)) for part in split_values(actual_artist))


# ---------------------------------------------------------------------------
# Recommendation Providers
# Each service exposes two functions with identical shapes:
#   similar(artist_name, limit) -> list of artist names
#   top_tracks(artist_name, limit) -> list of track names, most popular first
# A run uses one service only; no cross-service fallback.
# ---------------------------------------------------------------------------

USER_AGENT = "JRiverGenius/1.0 (personal playlist tool)"
# ListenBrainz Labs similar-artists algorithms. Two are offered on the menu;
# the others are known to exist and can be added to LISTENBRAINZ_ALGORITHMS later:
#   session_based_days_1825_session_300_contribution_3_threshold_10_limit_100_filter_True_skip_30  (5 years, per-listener cap)
#   session_based_days_1800_session_300_contribution_3_threshold_10_limit_100_filter_True_skip_30  (same, 1800 days)
#   session_based_days_7500_session_300_contribution_3_threshold_10_limit_100_filter_True_skip_30  (all time, per-listener cap)
#   session_based_days_9000_session_300_contribution_5_threshold_15_limit_50_skip_30               (all time, unfiltered, max 50)
# Recent (the last 75 days) went on 1 Dec 2026 (Ben: "ListenBrainz recent is garbage"): measured that day it
# gave fewer than five artists for 24 of 111 seed artists. A setting still saying recent reads as all time.
LISTENBRAINZ_ALGORITHMS = {
    "alltime": ("All time",
                "session_based_days_7500_session_300_contribution_5_threshold_10_limit_100_filter_True_skip_30"),
}
LISTENBRAINZ_DEFAULT = "alltime"


def listenbrainz_algorithm_from_settings():
    """Returns (label, algorithm string) for the LISTENBRAINZ_ALGORITHM setting."""
    key = LISTENBRAINZ_ALGORITHM_SETTING if LISTENBRAINZ_ALGORITHM_SETTING in LISTENBRAINZ_ALGORITHMS else LISTENBRAINZ_DEFAULT
    return LISTENBRAINZ_ALGORITHMS[key]


def canonicalise_conjunction(artist_name):
    """
    Normalises '+' and 'and' to '&' in artist names returned by any
    provider, so they match this library's '&' convention (e.g.
    'Florence and the Machine' -> 'Florence & the Machine') before the
    name is ever used as a JRiver search term.
    """
    name = normalise_punctuation(artist_name)
    name = re.sub(r'\s*\+\s*', ' & ', name)
    name = re.sub(r'\s+and\s+', ' & ', name, flags=re.IGNORECASE)
    return name


# --- Last.fm ---------------------------------------------------------------
# From 1 Dec 2026 Last.fm's API answers only keys on a Pro account (error 33). Every Last.fm call goes through
# lastfm(), which tells a refusal (33, a bad or suspended key) from an empty answer ("artist not found" and the
# like): a refusal is said once a build as one Problem line, never cached as nothing, and not asked again until
# the next build. It's also kept (meta LASTFM_REFUSED_KEY) for the start-up line, and cleared
# by the next answer Last.fm gives.

LASTFM_URL = "http://ws.audioscrobbler.com/2.0/"
LASTFM_REFUSALS = {10: "key", 26: "key", 33: "pro"}   # Invalid API key, Suspended API key, Pro Required
LASTFM_REFUSED_KEY = "lastfm_refused"
LASTFM_REFUSED = None   # this build: "pro" or "key" once Last.fm has turned the key away (cleared as a build starts)


class LastfmRefused(Exception):
    """Last.fm turned the key away; the Problem line has been said."""


def lastfm_refused_line(why):
    if why == "pro":
        return t("Problem: Last.fm turned the key away: since December 2026 its API answers only keys on a Pro "
                 "account. Builds carry on without Last.fm.")
    return t("Problem: Last.fm turned the key away, as it isn't a valid key. Builds carry on without Last.fm. "
             "Settings > Keys")


def lastfm_refused():
    """Why Last.fm last turned the key away ("pro" or "key"), or None, kept between runs."""
    try:
        row = db().execute("SELECT value FROM meta WHERE key=?", (LASTFM_REFUSED_KEY,)).fetchone()
    except Exception:
        return None
    return row[0] if row and row[0] else None


def _keep_refusal(why):
    if lastfm_refused() == why:
        return
    try:
        if why:
            db().execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (LASTFM_REFUSED_KEY, why))
        else:
            db().execute("DELETE FROM meta WHERE key=?", (LASTFM_REFUSED_KEY,))
        db().commit()
    except Exception as e:
        debug(f"Last.fm: couldn't keep the refusal ({e})")


def lastfm(params, timeout=20):
    """
    One Last.fm call: its JSON, {} for an empty answer, or LastfmRefused when the key is turned away (said once a
    build). Network trouble raises as before, for the caller's "didn't answer" line.
    """
    global LASTFM_REFUSED
    if LASTFM_REFUSED:
        raise LastfmRefused(LASTFM_REFUSED)
    r = requests.get(LASTFM_URL, params=dict(params, api_key=LASTFM_KEY, format="json"), timeout=timeout)
    data = r.json()
    try:
        code = int(data.get("error") or 0) if isinstance(data, dict) else 0
    except (TypeError, ValueError):
        code = 0
    if code in LASTFM_REFUSALS:
        LASTFM_REFUSED = LASTFM_REFUSALS[code]
        SOURCE_TROUBLE.add("Last.fm")
        print("  " + lastfm_refused_line(LASTFM_REFUSED))
        _keep_refusal(LASTFM_REFUSED)
        raise LastfmRefused(LASTFM_REFUSED)
    if code:
        debug(f"Last.fm: error {code} for {params.get('method')} ({data.get('message')})")
        return {}
    _keep_refusal(None)
    return data if isinstance(data, dict) else {}


def lastfm_alone(sources):
    """True when Last.fm turned the key away in this build and was the only source asked."""
    return bool(LASTFM_REFUSED) and list(sources or []) == ["lastfm"]


def nothing_suggested(kind):
    """A build's "nothing found" line: Last.fm's refusal when that's why, not the library (2 Dec 2026)."""
    asked = {"artists": SIMILAR_SOURCES, "tracks": SIMILAR_TRACK_SOURCES}.get(kind)
    if lastfm_alone(asked):
        return t("Problem: nothing was suggested, as Last.fm turned the key away.")
    return t("Problem: nothing suggested is {where_found}.", where_found=where_found(True))


def lastfm_similar(artist_name, limit=20):
    params = {"method": "artist.getsimilar", "artist": artist_name, "limit": limit}
    try:
        names = [a['name'] for a in lastfm(params).get('similarartists', {}).get('artist', [])]
        return [canonicalise_conjunction(n) for n in names]
    except LastfmRefused:
        return []
    except Exception as e:
        no_answer("Last.fm", "  " + t("Problem: Last.fm didn't answer for similar artists ({e}).", e=e))
        return []


def lastfm_top_tracks_with_counts(artist_name, limit=10, quiet=False):
    """Returns [(track name, playcount)] most popular first. quiet: a failure goes to the debug log only (Use
    Adaptive Selections asks for every artist, as a second opinion beside the playlist's own sources)."""
    params = {"method": "artist.gettoptracks", "artist": artist_name, "limit": limit}
    try:
        return [(tval['name'], int(tval.get('playcount', 0)))
                for tval in lastfm(params).get('toptracks', {}).get('track', [])]
    except LastfmRefused:
        return []
    except Exception as e:
        if quiet:
            debug(f"Last.fm counts for {artist_name}: no answer ({e})")
            return []
        no_answer("Last.fm", "  " + t("Problem: Last.fm didn't answer for {artist_name}'s top tracks ({e}).", artist_name=artist_name, e=e))
        return []


def lastfm_top_tracks(artist_name, limit=10):
    return [name for name, _ in lastfm_top_tracks_with_counts(artist_name, limit)]


# --- Deezer (public catalogue endpoints, no key) ---------------------------

_deezer_id_cache = {}


def _loose_name(name):
    """A name with case, accents and punctuation set aside: "P.O.D" and "P.O.D." are one. A name that's all
    punctuation ("!!!") keeps it, or every such name would be the same."""
    plain = (name or "").strip().lower()
    loose = re.sub(r"[\W_]+", "", strip_accents(plain))
    return loose or plain


DEEZER_PAGES_KEY = "deezer_pages_by_library"   # meta: Deezer's kept lists cleared once for the page rule below
DEEZER_SEARCH = 25   # pages asked for by name: Air has two same-name pages in Deezer's first ten, five in its first 25
DEEZER_CLEAR_WIN = 2   # owned songs (or albums) one page must lead by to count as the one you own


def _deezer_owned(artist_name, page_id):
    """(owned top songs, owned album titles) for one Deezer page, against the library."""
    import library
    try:
        top = requests.get(f"https://api.deezer.com/artist/{page_id}/top", params={"limit": 20}).json().get("data", [])
        albums = requests.get(f"https://api.deezer.com/artist/{page_id}/albums", params={"limit": 50}).json().get("data", [])
    except Exception:
        return 0, 0
    songs = sum(1 for x in top if library.find_track_key(artist_name, x.get("title") or ""))
    owned = library.album_titles(artist_name)
    return songs, sum(1 for a in albums if library.norm(a.get("title") or "") in owned)


def _deezer_by_library(artist_name, pages):
    """
    Of several same-name pages, the one whose songs you own (Ben, 1 Dec 2026, "let's go with your recommendation"):
    Deezer's most-fans page is a namesake for Pitch Black, Naomi and Kora, whose right pages' top songs matched the
    library 17 of 18, 16 of 20 and 6 of 11 and the wrong ones' none. Top songs first, owned albums second; a page
    has to lead clearly (DEEZER_CLEAR_WIN), else None and the fan count decides as before. Kept like other answers.
    """
    import library
    if not library._loaded_at:
        return None   # only with the library to hand: never loaded for this
    key = f"{artist_key(artist_name)}|" + ",".join(sorted(str(p["id"]) for p in pages))
    hit = cache_get("Deezer", "page", key)
    if hit is not None:
        return hit[0] if hit else None
    counts = {p["id"]: _deezer_owned(artist_name, p["id"]) for p in pages}
    chosen = None
    for which in (0, 1):   # songs, then albums
        ranked = sorted(counts.items(), key=lambda kv: -kv[1][which])
        if ranked[0][1][which] and ranked[0][1][which] - ranked[1][1][which] >= DEEZER_CLEAR_WIN:
            chosen = ranked[0][0]
            break
    cache_put("Deezer", "page", key, [chosen] if chosen else [])
    return chosen


def deezer_artist_id(artist_name, verbose=False):
    """
    Resolves an artist name to a Deezer ID. Deezer's search isn't ranked
    by popularity and common names return several artists, so prefer an
    exact name match; of several, the one whose songs you own, else the
    highest fan count.
    """
    if artist_name in _deezer_id_cache:
        return _deezer_id_cache[artist_name]
    artist_id = None
    try:
        r = requests.get("https://api.deezer.com/search/artist",
                         params={"q": artist_name, "limit": DEEZER_SEARCH})
        data = r.json().get("data", [])
        if data:
            # punctuation ignored (23 Nov 2026): Deezer files the real P.O.D. as "P.O.D" and an empty namesake as
            # "P.O.D.", so an exact match found the namesake; both count now and the fan count picks the band
            target = _loose_name(artist_name)
            exact = [a for a in data if _loose_name(a.get("name", "")) == target]
            pool = exact if exact else data
            best = max(pool, key=lambda a: a.get("nb_fan", 0))
            owned = _deezer_by_library(artist_name, exact) if len(exact) > 1 else None
            if owned is not None:
                best = next(a for a in exact if a["id"] == owned)
            artist_id = best["id"]
            if verbose:
                debug(f"Deezer: using '{best.get('name')}' (id {artist_id}, {best.get('nb_fan', 0)} fans"
                      f"{', the one whose songs you own' if owned is not None else ''}) from {len(data)} search hits")
    except Exception as e:
        no_answer("Deezer", "  " + t("Problem: Deezer didn't answer when searching for {artist_name} ({e}).", artist_name=artist_name, e=e))
    _deezer_id_cache[artist_name] = artist_id
    return artist_id


def deezer_similar(artist_name, limit=20):
    artist_id = deezer_artist_id(artist_name, verbose=True)
    if not artist_id:
        debug(f"Deezer: no artist match for {artist_name}")
        return []
    try:
        r = requests.get(f"https://api.deezer.com/artist/{artist_id}/related",
                         params={"limit": limit})
        names = [a["name"] for a in r.json().get("data", [])]
        return [canonicalise_conjunction(n) for n in names]
    except Exception as e:
        no_answer("Deezer", "  " + t("Problem: Deezer didn't answer for similar artists ({e}).", e=e))
        return []


def deezer_top_tracks(artist_name, limit=10):
    artist_id = deezer_artist_id(artist_name, verbose=True)
    if not artist_id:
        return []
    try:
        r = requests.get(f"https://api.deezer.com/artist/{artist_id}/top",
                         params={"limit": limit})
        return [tval["title"] for tval in r.json().get("data", [])]
    except Exception as e:
        no_answer("Deezer", "  " + t("Problem: Deezer didn't answer for {artist_name}'s top tracks ({e}).", artist_name=artist_name, e=e))
        return []


# --- Deezer Radio (1 Dec 2026): an artist's radio, which gives songs rather than artists ---------------
# Last.fm's API went behind Pro on 1 Dec 2026. Deezer's related artists stop at twenty; its artist radio reaches
# further: about a hundred songs each time it's asked, by fifty or so artists, and a different hundred each time.
# Measured that day over 110 of Ben's seed artists: four askings named a median of 197 songs, 79 of them owned.
# Deezer has no radio for a track or an album, so this is an Artist Matching source only.
DEEZER_RADIO = "deezer_radio"
DEEZER_RADIO_NAME = "Deezer Radio"
DEEZER_RADIO_ASKS = (2, 4)     # times one artist's radio is asked in a build: at least, and at most
DEEZER_RADIO_SHARED = (1, 2)   # the same when several artists seed (a sample of Playing Now, a multi-value artist)
DEEZER_RADIO_MOST = 50         # the most tracks a Deezer Radio build is asked for (Ben, 1 Dec 2026): four askings give plenty
DEEZER_RADIO_TRACKS = 42       # its Limit To when picked (Ben, 2 Dec 2026, "It's got to be 42"): four askings own a median
                               # of 79, and a build gathers twice what it wants, so the radio's ranking still decides


def deezer_radio(artist_name):
    """
    One asking of an artist's radio on Deezer: [(artist, title)] as given, about a hundred. [] when Deezer doesn't
    know the artist, has no radio for them, or didn't answer (said, and noted against the build). Never cached:
    a different answer each time is the point.
    """
    artist_id = deezer_artist_id(artist_name, verbose=True)
    if not artist_id:
        debug(f"Deezer Radio: no artist match for {artist_name}")
        return []
    try:
        data = _deezer_json(f"https://api.deezer.com/artist/{artist_id}/radio", {"limit": 100})
        return [((row.get("artist") or {}).get("name") or "", row.get("title") or "")
                for row in data.get("data") or [] if isinstance(row, dict)]
    except Exception as e:
        no_answer(DEEZER_RADIO_NAME, "  " + t("Problem: Deezer didn't answer for {artist_name}'s radio ({e}).",
                                              artist_name=artist_name, e=e))
        return []


def deezer_radio_similar(artist_name, limit=20):
    """
    Deezer Radio as a list of artists, for the places that need one (a Drift round, a blend with other sources):
    the artists in two askings of the radio, those with the most songs first, the seed artist left out.
    """
    counts, order, seed = {}, [], artist_key(artist_name)
    for _ in range(DEEZER_RADIO_ASKS[0]):
        for artist, _title in deezer_radio(artist_name):
            name = canonicalise_conjunction(artist)
            k = artist_key(name)
            if not name or k == seed:
                continue
            if k not in counts:
                counts[k] = [name, 0]
                order.append(k)
            counts[k][1] += 1
    return [counts[k][0] for k in sorted(order, key=lambda k: -counts[k][1])][:limit]


DISCOGRAPHY_MOST = 40   # albums and EPs read for one artist, oldest first: a few seconds at most


def _deezer_json(url, params=None):
    """Deezer's answer as JSON; its own errors (a quota, say) come back with a 200, so they're raised here."""
    data = requests.get(url, params=params or {}, timeout=15).json()
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(str(data["error"].get("message") or data["error"]))
    return data


def deezer_discography(artist):
    """
    An artist's albums and EPs on Deezer, oldest first, each {"title", "date", "tracks": [titles]}, for the album
    line in Discover > Missing Artists (Ben, 22 Nov 2026). Singles are left out. [] when Deezer doesn't know the
    artist, None when it didn't answer. The name is matched as the library matches names, so P.O.D and P.O.D.
    are one, and the best known of those wins. Network only: the caller caches.
    """
    import library   # here rather than at the top: library imports engine
    try:
        found = _deezer_json("https://api.deezer.com/search/artist", {"q": artist, "limit": 10}).get("data") or []
        same = [a for a in found if library.norm(a.get("name") or "") == library.norm(artist)]
        if not same:
            return []
        best = max(same, key=lambda a: a.get("nb_fan") or 0)
        albums = _deezer_json(f"https://api.deezer.com/artist/{best['id']}/albums", {"limit": 200}).get("data") or []
        albums = sorted((a for a in albums if a.get("record_type") in ("album", "ep")),
                        key=lambda a: a.get("release_date") or "9999")
        def read(a):
            tracks = _deezer_json(f"https://api.deezer.com/album/{a['id']}/tracks", {"limit": 200}).get("data") or []
            return {"title": a.get("title") or "", "date": a.get("release_date") or "",
                    "tracks": [x.get("title") or "" for x in tracks]}
        # four at a time: Sevendust's 24 albums took eleven seconds one by one, and Deezer allows fifty asks
        # in five seconds
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as pool:
            return list(pool.map(read, albums[:DISCOGRAPHY_MOST]))
    except Exception as e:
        debug(f"Deezer: no discography for {artist} ({e})")
        return None


# --- ListenBrainz (via MusicBrainz ID lookup, no key) ----------------------

_mbid_cache = {}              # artist_key -> MusicBrainz ID (None = MusicBrainz doesn't know them)
_mbid_pending = {}            # learnt this session, not yet written to the database
_mbid_confirmed_misses = set()   # names MusicBrainz answered for and had nobody (as opposed to a failed lookup)
_mbids_loaded = []            # becomes non-empty once the saved IDs have been read in


def load_known_mbids():
    """
    Reads the MusicBrainz IDs saved by earlier sessions into memory, once per
    app session. A found ID never expires (an artist's ID doesn't change). A
    saved "MusicBrainz doesn't know them" is honoured for CACHE_DAYS (a month at
    most, whatever the setting) and then tried again, in case they've been added since.
    """
    if _mbids_loaded:
        return
    _mbids_loaded.append(True)
    try:
        rows = db().execute("SELECT key, payload, fetched_at FROM cache "
                            "WHERE source='MusicBrainz' AND kind='mbid'").fetchall()
    except Exception as e:
        print("  " + t("Note: couldn't read the saved MusicBrainz IDs ({e}), so they'll be looked up again.", e=e))
        return
    now = time.time()
    for known, payload, fetched_at in rows:
        try:
            mbid = json.loads(payload)
        except ValueError:
            continue
        if mbid:
            _mbid_cache.setdefault(known, mbid)
        elif now - fetched_at <= min(CACHE_DAYS or MB_UNKNOWN_DAYS, MB_UNKNOWN_DAYS) * 86400:
            _mbid_cache.setdefault(known, None)
    debug(f"MusicBrainz: {len(_mbid_cache)} saved artist IDs loaded")


def save_new_mbids():
    """Writes IDs learnt this session to the database. Called from the main run, never from a lookup."""
    if not _mbid_pending:
        return
    pending = dict(_mbid_pending)
    _mbid_pending.clear()
    try:
        for known, mbid in pending.items():
            db().execute("INSERT OR REPLACE INTO cache (source, kind, key, payload, fetched_at) "
                         "VALUES (?,?,?,?,?)",
                         ("MusicBrainz", "mbid", known, json.dumps(mbid or ""), time.time()))
        db().commit()
        debug(f"MusicBrainz: {len(pending)} artist IDs saved")
    except Exception as e:
        print("  " + t("Note: couldn't save the new MusicBrainz IDs ({e}).", e=e))


import threading

MUSICBRAINZ_INTERVAL = 1.1     # seconds between the START of MusicBrainz requests (their rule: one a second)
_mb_next_slot = [0.0]
_mb_lock = threading.Lock()


def _musicbrainz_wait_turn():
    """Blocks until it is this caller's turn to ask MusicBrainz. Safe to call from any thread."""
    with _mb_lock:
        wait = _mb_next_slot[0] - time.time()
        if wait > 0:
            time.sleep(wait)
        _mb_next_slot[0] = time.time() + MUSICBRAINZ_INTERVAL


MB_HITS = 25         # hits read for a name: the artist asked for is often not MusicBrainz's first (Lead Belly for "Belly")
MB_SONGS = 3         # your own songs by an artist that ListenBrainz is asked about before the name alone is tried
MB_NAMESAKES = 4     # artists of one name whose albums are held against the library, the most listened to first
MB_CLEAR_WIN = 2     # owned albums one of them must lead by to count as the one you own (as DEEZER_CLEAR_WIN)
MB_NAMES_KEY = "musicbrainz_names_checked"   # meta: the IDs kept by the old first-hit lookup cleared once (db())
MB_RADIO_CHECK_KEY = "musicbrainz_radio_check"   # meta: {artist key: old ID} for Radio's genres, checked by name once


def _mb_fold(name):
    """
    A name as MusicBrainz's answers are held against the one asked for (5 Dec 2026): case, accents, punctuation
    and a leading The set aside, and & and + read as "and", so "Florence & The Machine" is "Florence + the
    Machine", "T.Rex" is "T. Rex" and "The Eagles" is "Eagles". A name with no letters or digits keeps what it has.
    """
    s = strip_accents(normalise_punctuation(deinvert_the(name or ""))).lower()
    s = re.sub(r"^the\s+", "", _JOINER.sub(" and ", s).strip())
    return re.sub(r"[\W_]+", "", s) or s.strip()


def _musicbrainz_get(path, params, name):
    """One MusicBrainz answer as its JSON, or None when it couldn't be asked (busy three times over, no internet)."""
    for attempt in range(3):
        _musicbrainz_wait_turn()   # MusicBrainz allows one request a second
        try:
            r = requests.get(f"https://musicbrainz.org/ws/2/{path}", timeout=20,
                             params=dict(params, fmt="json"), headers={"User-Agent": USER_AGENT})
            if r.status_code == 503:
                debug(f"MusicBrainz busy, retrying ({attempt + 1} of 3)")
                time.sleep(2.0)
                continue
            if r.status_code != 200:
                print("  " + t("Problem: MusicBrainz answered {status_code} for {name}.", status_code=r.status_code, name=name))
                debug(f"MusicBrainz reply: {r.text[:200]}")
                return None
            return r.json()
        except Exception as e:
            no_answer("MusicBrainz", "  " + t("Problem: MusicBrainz didn't answer for {name} ({e}).", name=name, e=e))
            return None
    return None


def _musicbrainz_search(query, name):
    """MusicBrainz's artists for a search, best first: [] when it has nobody, None when it couldn't be asked."""
    data = _musicbrainz_get("artist/", {"query": query, "limit": MB_HITS}, name)
    return None if data is None else (data.get("artists") or [])


def _mb_by_song(name):
    """
    The MusicBrainz ID of an artist you own, from one of your own songs by them (5 Dec 2026): ListenBrainz's lookup
    is asked for the artist and the song together, up to MB_SONGS songs, and the answer is taken when it is one
    artist and carries the name asked. A song settles what a name can't: "Girls" is past MusicBrainz's first
    twenty-five hits (Spice Girls, and twenty-two bands called The Girls), LUMP has fewer listens than a German
    act called Lump, and "Rag 'n' Bone Man" by name is a Scottish punk act; each came back right from a song, as
    did all eighteen owned artists tried. No waiting on MusicBrainz's one a second. None when you own nothing by
    them, the library isn't loaded (never loaded for this) or no song is found.
    """
    import library
    if not library._loaded_at:
        return None
    wanted = _mb_fold(name)
    for title in library.artist_songs(name, MB_SONGS):
        try:
            r = requests.get(f"{LABS}/acr-lookup/json", headers={"User-Agent": USER_AGENT}, timeout=20,
                             params={"artist_credit_name": name, "recording_name": title})
            rows = _labs_rows(r.json()) if r.status_code == 200 else []
        except Exception as e:
            debug(f"ListenBrainz: no answer for {name} - {title} ({e})")
            return None
        for row in rows:
            ids = row.get("artist_mbids") or []
            if len(ids) == 1 and _mb_fold(row.get("artist_credit_name")) == wanted:
                debug(f"MusicBrainz: {name} found by your copy of {title}")
                return ids[0]
    return None


def _mb_listens(ids):
    """{MusicBrainz ID: every listener's listens on ListenBrainz} for some artists, no token needed. {} if it won't say."""
    try:
        r = requests.post("https://api.listenbrainz.org/1/popularity/artist", timeout=20,
                          json={"artist_mbids": list(ids)}, headers={"User-Agent": USER_AGENT})
        rows = r.json() if r.status_code == 200 else []
        return {x.get("artist_mbid"): int(x.get("total_listen_count") or 0) for x in rows if isinstance(x, dict)}
    except Exception as e:
        debug(f"ListenBrainz: no listens for namesakes ({e})")
        return {}


def _mb_albums(mbid, name):
    """One MusicBrainz artist's albums and EPs as library.norm() titles (a hundred at most). Empty if it couldn't be asked."""
    import library
    data = _musicbrainz_get("release-group", {"artist": mbid, "type": "album|ep", "limit": 100}, name) or {}
    return {library.norm(g.get("title") or "") for g in data.get("release-groups") or []} - {""}


def _mb_namesake(name, named):
    """
    Of several MusicBrainz artists with the name asked for, the one whose albums you own (the rule Deezer's
    same-name pages got on 2 Dec 2026): it must be the only one with any, or lead by MB_CLEAR_WIN. Else the most
    listened to on ListenBrainz. Only reached when no song of yours settled it (_mb_by_song). 5 Dec 2026, on the
    real library: Beck 18 albums against none for an anime band, a Danish rapper and a Mongolian singer; Naomi 3
    for the German duo against none for eleven others; "The Eagles" 6 for Eagles, none for three small groups.
    """
    import library
    heard = _mb_listens([h["id"] for h in named])
    ranked = sorted(named, key=lambda h: -heard.get(h["id"], 0))   # MusicBrainz's own order among equals
    owned = library.album_titles(name) if library._loaded_at else set()   # never loaded for this
    if owned:
        counts = sorted(((len(owned & _mb_albums(h["id"], name)), h) for h in ranked[:MB_NAMESAKES]),
                        key=lambda c: -c[0])
        debug(f"MusicBrainz: {len(named)} artists called {name}; albums you own: "
              + ", ".join(f"{n} ({h.get('disambiguation') or h['id'][:8]})" for n, h in counts))
        lead = counts[0][0] - counts[1][0]
        if counts[0][0] and (lead >= MB_CLEAR_WIN or not counts[1][0]):
            return counts[0][1]["id"]
    return ranked[0]["id"]


def _musicbrainz_lookup(name):
    """
    (MusicBrainz ID or None, whether MusicBrainz answered) for one name. Never a stranger (Ben, 5 Dec 2026: until
    then the first hit was taken unread, so "Beck" was Rufus Beck, an audiobook reader, "Belly" Lead Belly and
    "Whitney" Whitney Houston): only an artist whose own name is the name asked, with or without its The (the
    band is "Eagles", "Small Faces", "Pentangle"); of several, _mb_namesake's. Failing that, the one artist who
    answers to it as an alias or a sort-name ("Haircut 100" is Haircut One Hundred, "Wainwright, Rufus" a
    sort-name); two who do are nobody, since a first name is an alias of many (Whitney, Carmen, Nelson).
    """
    q = re.sub(r'["\\]', " ", name).strip()
    if not q:
        return None, True
    wanted = _mb_fold(name)
    other = q[4:] if q.lower().startswith("the ") else "The " + q
    hits = _musicbrainz_search(f'artist:"{q}" OR artist:"{other}"', name)
    if hits is None:
        return None, False
    named = [h for h in hits if h.get("id") and _mb_fold(h.get("name")) == wanted]
    if named:
        return (named[0]["id"] if len(named) == 1 else _mb_namesake(name, named)), True
    hits = _musicbrainz_search(f'alias:"{q}" OR sortname:"{q}"', name)
    if hits is None:
        return None, False
    known_as = [h for h in hits if h.get("id") and wanted in
                {_mb_fold(h.get("sort-name"))} | {_mb_fold(a.get("name")) for a in h.get("aliases") or []}]
    return (known_as[0]["id"] if len(known_as) == 1 else None), True


def title_folded(title):
    """
    A title with possessives, plurals and 'the' folded away, for a second-chance match:
    'King Tubbys Meets Rockers Uptown' and 'King Tubby Meets Rockers Uptown' fold alike.
    Only ever used after the plain title has missed.
    """
    words = [w for w in clean_name(title).split() if w != "the"]
    return " ".join(re.sub(r"(?<=\w)s$", "", w) for w in words)


def musicbrainz_recording_id(artist, track):
    """
    A recording's MusicBrainz ID from MusicBrainz's own search: the fallback when
    ListenBrainz's lookup finds nothing. Tries the full credit, then the lead artist.
    The title must match (folded variants allowed) and the credit must hold the artist.
    """
    want = clean_name(track)
    names = [artist] + [p for p in [primary_artist(artist)] if p]
    for who in names:
        _musicbrainz_wait_turn()   # MusicBrainz allows one request a second
        query = f'recording:"{track.replace(chr(34), "")}" AND artist:"{who.replace(chr(34), "")}"'
        try:
            r = requests.get("https://musicbrainz.org/ws/2/recording", timeout=20,
                             headers={"User-Agent": USER_AGENT},
                             params={"query": query, "fmt": "json", "limit": 5})
            recordings = (r.json().get("recordings") or []) if r.status_code == 200 else []
        except Exception as e:
            debug(f"MusicBrainz recording search failed for {who} - {track} ({e})")
            return None
        for rec in recordings:
            credit = "".join(c.get("name", "") + c.get("joinphrase", "") for c in rec.get("artist-credit") or [])
            title = rec.get("title") or ""
            title_ok = clean_name(title) == want or title_folded(title) == title_folded(track)
            if title_ok and credit and artist_key(who) in artist_key(credit) and rec.get("id"):
                return rec["id"]
    return None


def musicbrainz_artist_id(artist_name):
    """
    Resolves an artist name to a MusicBrainz ID, or None. Asked as the world spells it ('Isley Brothers, The' is
    'The Isley Brothers': a library's sort-name form finds strangers, 'Who, The' a band called Who The Bitch).
    An artist you own is found by one of your songs (_mb_by_song); anyone else by name, and only an artist of
    that name is taken (_musicbrainz_lookup). A joint credit MusicBrainz doesn't hold as an artist ('Neil Young
    & Crazy Horse', 'Brian Eno & David Byrne') is its first-named act. MusicBrainz asks for one request a
    second; a name costs one, a second when nobody has it as their name, and a song costs none.
    """
    load_known_mbids()   # IDs saved by earlier sessions, read once
    known = mbid_key(artist_name)
    if known in _mbid_cache:
        return _mbid_cache[known]
    name = deinvert_the(artist_name or "")
    mbid, answered = _mb_by_song(name), True
    if not mbid:
        mbid, answered = _musicbrainz_lookup(name)
    first = primary_artist(name) if answered and not mbid else None
    if first:
        mbid = musicbrainz_artist_id(first)
        answered = bool(mbid) or first in _mbid_confirmed_misses
    _mbid_cache[known] = mbid
    if mbid or answered:
        if not mbid:
            _mbid_confirmed_misses.add(artist_name)   # MusicBrainz answered, and has nobody by this name
        _mbid_pending[known] = mbid   # a failed lookup (MusicBrainz busy, no internet) is never saved
    return mbid


def mbid_key(name):
    """The name a MusicBrainz ID is kept under: "The xx" and "The XX" share one, and so do "Who, The" and "The Who"."""
    return artist_key(deinvert_the(name or ""))


def listenbrainz_similar(artist_name, limit=20, algorithm=None):
    algorithm = algorithm or LISTENBRAINZ_ALGORITHMS[LISTENBRAINZ_DEFAULT][1]
    mbid = musicbrainz_artist_id(artist_name)
    if not mbid:
        debug(f"ListenBrainz: no MusicBrainz match for {artist_name}")
        return []
    try:
        r = requests.post("https://labs.api.listenbrainz.org/similar-artists/json",
                          json=[{"artist_mbids": [mbid], "algorithm": algorithm}],
                          headers={"User-Agent": USER_AGENT})
        data = r.json()
        # The Labs endpoint has changed shape over time; handle the known variants
        if isinstance(data, list) and data and isinstance(data[0], dict) and "data" in data[0]:
            data = data[0]["data"]
        if isinstance(data, dict):
            data = data.get("data", [])
        names = []
        for item in data:
            name = item.get("name") or item.get("artist_name")
            if name and name != artist_name:
                names.append(name)
        if not names and data:
            debug(f"ListenBrainz: unrecognised reply, first item: {data[0]}")
        return [canonicalise_conjunction(n) for n in names[:limit]]
    except Exception as e:
        no_answer("ListenBrainz", "  " + t("Problem: ListenBrainz didn't answer for similar artists ({e}).", e=e))
        return []


def listenbrainz_top_tracks_with_counts(artist_name, quiet=False):
    """
    Returns [(track name, listens)] most listened first, from ListenBrainz's top recordings for the artist (every
    listener's listens, total_listen_count). Needs the free user token: without it ListenBrainz answers some
    artists and refuses most (1 Dec 2026: Radiohead yes, Spin Doctors, Einaudi and Nonpoint 401). quiet: a failure
    goes to the debug log only (Select From Hits asks for every artist, beside the playlist's own sources).
    """
    if not LISTENBRAINZ_TOKEN:
        debug("ListenBrainz: no user token, so no top tracks")
        return []
    mbid = musicbrainz_artist_id(artist_name)
    if not mbid:
        return []
    try:
        r = requests.get(f"https://api.listenbrainz.org/1/popularity/top-recordings-for-artist/{mbid}",
                         headers={"User-Agent": USER_AGENT,
                                  "Authorization": f"Token {LISTENBRAINZ_TOKEN}"})
        if r.status_code != 200:
            if not quiet:
                print("  " + t("Problem: ListenBrainz answered {status_code} for top tracks.", status_code=r.status_code))
            debug(f"ListenBrainz reply: {r.text[:200]}")
            return []
        try:
            data = r.json()
        except ValueError:
            debug(f"ListenBrainz top recordings: status {r.status_code}, "
                  f"content-type {r.headers.get('Content-Type')}, body starts: {r.text[:300]!r}")
            return []
        if isinstance(data, dict):
            data = data.get("payload") or data.get("recordings") or []
        rows = [((tval.get("recording_name") or tval.get("name")), int(tval.get("total_listen_count") or 0))
                for tval in data]
        rows = [(normalise_punctuation(n), c) for n, c in rows if n]
        if not rows and data:
            debug(f"ListenBrainz: unrecognised top tracks reply, first item: {data[0]}")
        return rows
    except Exception as e:
        if quiet:
            debug(f"ListenBrainz counts for {artist_name}: no answer ({e})")
            return []
        no_answer("ListenBrainz", "  " + t("Problem: ListenBrainz didn't answer for {artist_name}'s top tracks ({e}).", artist_name=artist_name, e=e))
        return []


def listenbrainz_top_tracks(artist_name, limit=10):
    return [name for name, _ in listenbrainz_top_tracks_with_counts(artist_name)][:limit]


# --- AI (Anthropic API, LLM knowledge of music) ----------------------------

AI_MODEL = AI_MODELS["anthropic"][0]   # every provider's models are in AI_MODELS, near the top
AI_SIMILAR_PROMPT = (
    "List the {limit} musical artists most similar to \"{artist}\", most similar first. "
    "Consider sound, era, scene and audience. Use each artist's most common spelling. "
    "Respond with a JSON array of artist name strings only, no commentary, no code fences."
)
AI_VIBE_PROMPT = (
    "Suggest {count} songs that fit this mood or description: \"{vibe}\".\n"
    "Favour well-known, widely-available recordings across a range of artists. "
    "Respond with a JSON array of objects with keys \"artist\" and \"track\" only, "
    "compact on a single line with no indentation or line breaks, no commentary, no code fences."
)
AI_VIBE_OPENER_PROMPT = (
    "Suggest {count} songs to open a playlist for this mood or description: \"{vibe}\".\n"
    "Pick famous recordings that a large music collection is very likely to hold, each by a different artist. "
    "Respond with a JSON array of objects with keys \"artist\" and \"track\" only, "
    "compact on a single line with no indentation or line breaks, no commentary, no code fences."
)
VIBE_OPENER_COUNT = 8   # more than one, as some won't be in the library
AI_TONE_PROMPT = (
    "Here are some tracks a listener is playing:\n{tracks}\n\n"
    "Describe their shared tone in one short phrase a DJ would understand: genre or era, "
    "tempo feel, energy and mood. Under fifteen words, no artist names. "
    "Respond with the phrase only, no quotes, no commentary."
)
AI_STEER_PROMPT = (
    "A listener is playing these tracks:\n{tracks}\n{tone_line}"
    "Suggest {count} songs that move from there {how} in this direction: {direction}. "
    "Keep what makes the current music work while shifting it as asked; don't repeat the tracks above. "
    "Favour well-known, widely-available recordings across a range of artists. "
    "Respond with a JSON array of objects with keys \"artist\" and \"track\" only, "
    "compact on a single line with no indentation or line breaks, no commentary, no code fences."
)
AI_VIBE_SUGGESTIONS_PROMPT = (
    "Suggest three short, evocative music playlist moods a listener might enjoy, "
    "each under eight words (for example a time of day, activity, feeling or era). "
    "Respond with a JSON array of three strings only, no commentary, no code fences."
)
AI_TOP_TRACKS_PROMPT = (
    "List the {limit} most popular songs by \"{artist}\", most popular first, "
    "judged by overall listenership. Use official song titles without album or version notes. "
    "Respond with a JSON array of song title strings only, no commentary, no code fences."
)


def _salvage_json_array(text):
    """
    Recovers a list from a truncated JSON array like ["A","B","C  (no closing bracket).
    Returns the complete quoted strings found, or [] if none.
    """
    return re.findall(r'"([^"]+)"', text)


_AI_THINKING_OFF_OK = True   # cleared for the session if the model rejects thinking: disabled


def record_ai(feature, model, message):
    """Notes the tokens an AI request used, for Settings > Keys > AI Usage. Never stops a build."""
    try:
        import ai_usage
        ai_usage.record(feature, model, message)
    except Exception as e:
        debug(f"AI usage not recorded ({e})")


def _ai_create(client, feature="AI", announce=True, **kwargs):
    """
    One request to Claude with thinking switched off: these calls recall lists
    of names, which thinking doesn't improve and which it was crowding out of
    max_tokens. A model that rejects the setting (400) gets the plain request
    instead, once, and the setting is skipped for the rest of the session.
    Prints a waiting line, and the time taken at Debug level.
    """
    global _AI_THINKING_OFF_OK
    if announce:
        print("  " + t("Asking the AI..."))
    started = time.time()
    try:
        message = None
        if _AI_THINKING_OFF_OK:
            try:
                message = client.messages.create(thinking={"type": "disabled"}, **kwargs)
            except Exception as e:
                if getattr(e, "status_code", None) == 400 and "thinking" in str(e).lower():
                    _AI_THINKING_OFF_OK = False
                    debug(f"{kwargs.get('model')} won't run with thinking off, asking again with it on")
                else:
                    raise
        if message is None:
            message = client.messages.create(**kwargs)
        record_ai(feature, kwargs.get("model"), message)
        return message
    finally:
        debug(f"AI replied in {time.time() - started:.1f} s")


# --- one request to whichever provider is chosen --------------------------------

class AIError(Exception):
    """A request the provider refused or couldn't answer, with a reason fit for the console."""


def ai_provider_name(provider=None):
    return AI_PROVIDER_NAMES.get(provider or AI_PROVIDER, "Anthropic")


OUT_OF_CREDIT = ("credit balance", "insufficient_quota", "exceeded your current quota", "resource_exhausted",
                 "billing")   # how Anthropic, OpenAI and Google Gemini say an account has run dry


def ai_out_of_credit(error):
    """True when a provider's error says the account has no credit left."""
    text = str(error).lower()
    return any(words in text for words in OUT_OF_CREDIT)


def ai_credit_text():
    """'your OpenAI account is out of credit', for whichever provider is chosen."""
    return t("your {provider} account is out of credit", provider=ai_provider_name())


def ai_model(tier="main"):
    """The model the chosen provider uses for a tier: "main" or "quick". Ollama uses the one picked."""
    if AI_PROVIDER == "ollama":
        return OLLAMA_MODEL
    main, quick = AI_MODELS.get(AI_PROVIDER, AI_MODELS["anthropic"])
    return quick if tier == "quick" else main


def ai_key():
    return {"anthropic": ANTHROPIC_API_KEY, "openai": OPENAI_API_KEY, "gemini": GEMINI_API_KEY}.get(AI_PROVIDER) or ""


def ai_configured():
    """True when the chosen provider has what it needs: its key, or for Ollama a model."""
    return bool(OLLAMA_MODEL) if AI_PROVIDER == "ollama" else bool(ai_key())


def ai_missing_text():
    """What the chosen provider still needs, to finish 'needs ...': 'an Anthropic key', 'an Ollama model'."""
    if AI_PROVIDER == "ollama":
        return t("an Ollama model")
    name = ai_provider_name()
    return t("an {provider} key", provider=name) if name[0] in "AEIOU" else t("a {provider} key", provider=name)


def console_query_ready():
    """Console Query sends the console and 24bit7's manual, far more than a local model can hold."""
    return ai_enabled() and AI_PROVIDER != "ollama"


class AIReply:
    """A provider's answer in the shape the rest of 24bit7 reads: text, why it stopped, tokens used."""
    def __init__(self, text, stop, input_tokens=0, output_tokens=0, cache_read=0):
        self.text, self.stop_reason = text or "", stop or ""
        self.usage = _types.SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens,
                                            cache_creation_input_tokens=0, cache_read_input_tokens=cache_read)


def _api_error(r, provider):
    """A short reason from a refused request, with the usual fixes named."""
    detail = ""
    try:
        data = r.json()
        data = data[0] if isinstance(data, list) and data else data
        err = data.get("error") if isinstance(data, dict) else None
        detail = (err.get("message") if isinstance(err, dict) else err) or ""
    except ValueError:
        detail = (r.text or "")[:200]
    name = ai_provider_name(provider)
    if r.status_code in (401, 403):
        return t("{provider} refused the key ({status}). Check it under Settings > Keys", provider=name,
                 status=r.status_code)
    if r.status_code == 429:
        return t("{provider} says the rate limit or quota is reached ({detail})", provider=name, detail=str(detail)[:120])
    if r.status_code == 404 and provider == "ollama":
        return t("Ollama doesn't have {model}: run  ollama pull {model}", model=OLLAMA_MODEL)
    return t("{provider} answered {status}: {detail}", provider=name, status=r.status_code, detail=str(detail)[:200])


_OLLAMA_CHECKED = set()   # (address, model) pairs confirmed this session


def ollama_models(url=None):
    """The models installed in Ollama, A to Z, or None if Ollama doesn't answer at that address."""
    url = (url or OLLAMA_URL).rstrip("/")
    try:
        r = requests.get(f"{url}/api/tags", timeout=5)
        r.raise_for_status()
        return sorted({m.get("name") or m.get("model") for m in r.json().get("models", [])
                       if m.get("name") or m.get("model")}, key=str.lower)
    except (requests.RequestException, ValueError, AttributeError):
        return None


def ollama_check():
    """None when Ollama answers and has the chosen model; otherwise why not, for the console."""
    if not OLLAMA_MODEL:
        return t("no Ollama model is chosen. Pick one under Settings > Keys")
    if (OLLAMA_URL, OLLAMA_MODEL) in _OLLAMA_CHECKED:
        return None
    names = ollama_models()
    if names is None:
        return t("Ollama isn't answering at {url}. Start Ollama, or check the address under Settings > Keys", url=OLLAMA_URL)
    if OLLAMA_MODEL not in names and f"{OLLAMA_MODEL}:latest" not in names:
        return t("{model} isn't installed in Ollama. Run  ollama pull {model}", model=OLLAMA_MODEL)
    _OLLAMA_CHECKED.add((OLLAMA_URL, OLLAMA_MODEL))
    return None


def _chat_messages(prompt, system):
    return ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]


def _openai_style_request(model, prompt, system, max_tokens, tier, temperature=None):
    """OpenAI, and Gemini through its OpenAI-compatible address: the same request and reply."""
    provider = AI_PROVIDER
    url, key = (OPENAI_CHAT_URL, OPENAI_API_KEY) if provider == "openai" else (GEMINI_CHAT_URL, GEMINI_API_KEY)
    body = {"model": model, "messages": _chat_messages(prompt, system)}
    if temperature is not None:
        body["temperature"] = temperature
    body["max_completion_tokens" if provider == "openai" else "max_tokens"] = max_tokens + AI_REASONING_ROOM
    effort = AI_REASONING.get((provider, tier))
    if effort:
        body["reasoning_effort"] = effort
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=AI_TIMEOUT)
    if r.status_code != 200:
        raise AIError(_api_error(r, provider))
    data = r.json()
    choice = (data.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content")) or ""
    finish = choice.get("finish_reason") or ""
    usage = data.get("usage") or {}
    cached = int(((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0)
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    return AIReply(text, "max_tokens" if finish == "length" else finish, max(0, prompt_tokens - cached),
                   int(usage.get("completion_tokens") or 0), cached)


def _ollama_request(model, prompt, system, max_tokens, temperature=None):
    """Ollama's own chat interface, so the working memory can be set (its default is small)."""
    problem = ollama_check()
    if problem:
        raise AIError(problem)
    body = {"model": model, "messages": _chat_messages(prompt, system), "stream": False,
            "options": {"num_ctx": OLLAMA_CONTEXT, "num_predict": max_tokens + 2048}}
    if temperature is not None:
        body["options"]["temperature"] = temperature
    r = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=AI_TIMEOUT)
    if r.status_code != 200:
        _OLLAMA_CHECKED.discard((OLLAMA_URL, OLLAMA_MODEL))
        raise AIError(_api_error(r, "ollama"))
    data = r.json()
    text = (data.get("message") or {}).get("content") or ""
    return AIReply(text, "max_tokens" if data.get("done_reason") == "length" else (data.get("done_reason") or ""),
                   int(data.get("prompt_eval_count") or 0), int(data.get("eval_count") or 0))


AI_BUSY = 0                # AI requests in flight, so Cancel can say it waits for the reply
_ai_busy_lock = threading.Lock()


def ai_request(prompt, max_tokens, feature="AI", tier="main", system=None, announce=True, temperature=None):
    """One request to the chosen provider (see _ai_request), counted in AI_BUSY while it's out."""
    global AI_BUSY
    with _ai_busy_lock:
        AI_BUSY += 1
    try:
        return _ai_request(prompt, max_tokens, feature=feature, tier=tier, system=system, announce=announce,
                           temperature=temperature)
    finally:
        with _ai_busy_lock:
            AI_BUSY -= 1


_TEMPERATURE_REFUSED = set()   # (provider, model) that refused a fixed temperature this session
TEMPERATURE_NOTES = []         # what to say about a refusal, for the feature that asked (the Moderator)


def _refuses_temperature(e):
    """A provider turning down the temperature setting itself (a 400 that names it)."""
    text = str(e).lower()
    return "temperature" in text and (getattr(e, "status_code", None) == 400 or "400" in text)


def _ai_request(prompt, max_tokens, feature="AI", tier="main", system=None, announce=True, temperature=None):
    """
    One request, with a fixed temperature when asked for (the Moderator asks for 0, so the
    same tracks get the same answer as far as the provider allows). A model that refuses the
    setting gets the request again without it, once, and isn't sent it again this session.
    """
    model = ai_model(tier)
    # Anthropic is never sent one: the anthropic package from 1.0 has no temperature setting at all (passing it
    # is an error before anything is sent; the Moderator failed that way from October to 12 Nov 2026), and
    # Haiku 5.5 refuses anything but the default anyway
    use = (temperature is not None and AI_PROVIDER != "anthropic"
           and (AI_PROVIDER, model) not in _TEMPERATURE_REFUSED)
    try:
        return _ai_request_once(prompt, max_tokens, feature, tier, system, announce, temperature if use else None)
    except Exception as e:
        if not (use and _refuses_temperature(e)):
            raise
        _TEMPERATURE_REFUSED.add((AI_PROVIDER, model))
        TEMPERATURE_NOTES.append(f"{model} won't take a fixed temperature, so its answers can vary between "
                                 f"runs on the same tracks")
        debug(f"{model} refused temperature {temperature} ({str(e)[:120]}), asking again without it")
        return _ai_request_once(prompt, max_tokens, feature, tier, system, announce, None)


def _ai_request_once(prompt, max_tokens, feature="AI", tier="main", system=None, announce=True, temperature=None):
    """
    One request to the chosen provider, its tokens recorded for AI Usage. Returns an
    AIReply (text, stop_reason, usage). Raises ImportError when the anthropic package
    is missing, AIError when a provider refuses, and requests' errors when it can't be reached.
    """
    model = ai_model(tier)
    if AI_PROVIDER == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        kwargs = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system:
            kwargs["system"] = system   # no temperature: see _ai_request
        message = _ai_create(client, feature, announce=announce, **kwargs)
        text = "".join(b.text for b in message.content if getattr(b, "type", "") == "text")
        reply = AIReply(text, getattr(message, "stop_reason", ""))
        reply.usage = getattr(message, "usage", reply.usage)
        return reply
    if announce:
        print("  " + t("Asking the AI..."))
    started = time.time()
    try:
        if AI_PROVIDER == "ollama":
            reply = _ollama_request(model, prompt, system, max_tokens, temperature)
        else:
            reply = _openai_style_request(model, prompt, system, max_tokens, tier, temperature)
        record_ai(feature, model, reply)
        return reply
    except requests.Timeout:
        raise AIError(f"{ai_provider_name()} didn't answer within {AI_TIMEOUT} seconds")
    except requests.ConnectionError:
        raise AIError(f"{ai_provider_name()} couldn't be reached"
                      + (f" at {OLLAMA_URL}. Is Ollama running?" if AI_PROVIDER == "ollama" else ""))
    finally:
        debug(f"AI ({ai_provider_name()}, {model}) replied in {time.time() - started:.1f} s")


def _list_from(data):
    """A list of names from a parsed reply: a bare list, or the one list inside an object
    ({"artists": [...]}, as small models often send). None if there isn't one."""
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        data = lists[0] if len(lists) == 1 else None
    if isinstance(data, list):
        return [str(x).strip() for x in data if not isinstance(x, (dict, list)) and str(x).strip()]
    return None


def ai_ask_list(prompt, feature="AI"):
    """
    Sends a prompt expecting a JSON array of strings; returns the list or [].
    Words around the list are ignored, a list wrapped in an object is accepted, and a
    reply that can't be read (or a request that fails) is asked once more.
    """
    global AI_LAST_ERROR
    AI_LAST_ERROR = "no AI set up" if AI_PROVIDER == "ollama" else "no API key"
    if not ai_configured():
        debug(f"AI: {ai_provider_name()} isn't set up")
        return []
    if not USE_AI:
        AI_LAST_ERROR = "Use AI is Off"
        return []
    for attempt in (1, 2):
        text, stop = "", ""
        try:
            reply = ai_request(prompt, 1500, feature)
            text, stop = reply.text, reply.stop_reason
            body = _json_body(text)
            try:
                names = _list_from(json.loads(body))
            except json.JSONDecodeError:
                names = None
                found = _salvage_json_array(body[body.find("["):] if "[" in body else "")
                if found:
                    why = "cut short" if stop == "max_tokens" else "partly unreadable"
                    AI_LAST_ERROR = f"reply {why}, {len(found)} recovered"
                    print("  " + t("Note: the AI's reply was {why}; {found_count} names were recovered.", why=why, found_count=len(found)))
                    return [x.strip() for x in found if x.strip()]
            if names is not None:
                AI_LAST_ERROR = ""
                return names
            AI_LAST_ERROR = "reply couldn't be read"
            debug(f"AI reply couldn't be read (stop_reason {stop}): {text[:200]!r}")
        except ImportError:
            AI_LAST_ERROR = "anthropic package not installed"
            print("  " + t("Problem: the AI can't run because the anthropic package isn't installed (pip install anthropic)."))
            return []
        except Exception as e:
            AI_LAST_ERROR = f"request failed: {e.__class__.__name__}"
            debug(f"AI request failed: {e}")
        if attempt == 1:
            print("  " + t("Note: the AI request didn't work, so trying once more..."))
        else:
            print("  " + t("Problem: the AI request didn't work ({ai_last_error}).", ai_last_error=AI_LAST_ERROR))
    return []


_AI_PAIR = re.compile(r'\{\s*"artist"\s*:\s*"((?:[^"\\]|\\.)*)"\s*,\s*"track"\s*:\s*"((?:[^"\\]|\\.)*)"\s*\}')


def _salvage_json_pairs(text):
    """Every complete {"artist": ..., "track": ...} entry in a reply that can't be parsed whole."""
    out = []
    for m in _AI_PAIR.finditer(text):
        try:
            out.append({"artist": json.loads(f'"{m.group(1)}"'), "track": json.loads(f'"{m.group(2)}"')})
        except ValueError:
            continue
    return out


def _json_body(text):
    """The JSON array or object inside a reply, ignoring any words around it."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    starts = [i for i in (text.find("["), text.find("{")) if i >= 0]
    if not starts:
        return text
    start = min(starts)
    end = text.rfind("]" if text[start] == "[" else "}")
    return text[start:end + 1] if end > start else text[start:]


def ai_ask_text(prompt, max_tokens=200, feature="AI"):
    """Sends a prompt expecting a short plain answer; returns the text, or '' if it couldn't be had."""
    global AI_LAST_ERROR
    if not ai_configured():
        AI_LAST_ERROR = "no AI set up" if AI_PROVIDER == "ollama" else "no API key"
        return ""
    if not USE_AI:
        AI_LAST_ERROR = "Use AI is Off"
        return ""
    try:
        text = ai_request(prompt, max_tokens, feature).text
        AI_LAST_ERROR = ""
        return text
    except ImportError:
        AI_LAST_ERROR = "anthropic package not installed"
    except Exception as e:
        AI_LAST_ERROR = f"request failed: {e.__class__.__name__}"
        debug(f"AI request failed: {e}")
    return ""


def ai_ask_json(prompt, max_tokens=4000, feature="AI"):
    """Sends a prompt expecting JSON; returns the parsed value, what could be salvaged, or None."""
    global AI_LAST_ERROR
    AI_LAST_ERROR = "no AI set up" if AI_PROVIDER == "ollama" else "no API key"
    if not ai_configured():
        debug(f"AI: {ai_provider_name()} isn't set up")
        return None
    if not USE_AI:
        AI_LAST_ERROR = "Use AI is Off"
        debug("AI: Use AI is Off")
        return None
    if AI_PROVIDER == "anthropic":
        try:
            import anthropic  # noqa: F401  (checked once here, so a missing package isn't retried)
        except ImportError:
            AI_LAST_ERROR = "anthropic package not installed"
            print("  " + t("Problem: the AI can't run because the anthropic package isn't installed (pip install anthropic)."))
            return None
    for attempt in (1, 2):
        text, stop = "", ""
        try:
            reply = ai_request(prompt, max_tokens, feature)
            text, stop = reply.text, reply.stop_reason
            usage = reply.usage
            debug(f"AI reply: {len(text)} chars, stop_reason {stop}, tokens in "
                  f"{getattr(usage, 'input_tokens', '?')} out {getattr(usage, 'output_tokens', '?')}")
            data = json.loads(_json_body(text))
            AI_LAST_ERROR = ""
            return data
        except json.JSONDecodeError as e:
            debug(f"JSON {e.msg} at {e.pos} of {len(text)}: "
                  f"{text[max(0, e.pos - 60):e.pos]!r} >>> {text[e.pos:e.pos + 40]!r}")
            found = _salvage_json_pairs(text)
            if found:
                why = "cut short" if stop == "max_tokens" else "partly unreadable"
                AI_LAST_ERROR = f"reply {why}, {len(found)} recovered"
                print("  " + t("Note: the AI's reply was {why}; {found_count} complete entries were kept.", why=why, found_count=len(found)))
                return found
            AI_LAST_ERROR = "reply couldn't be read"
            print("  " + t("Problem: the AI's reply couldn't be read."))
            debug(f"AI reply ({e.msg} at {e.pos} of {len(text)}): {text[:200]!r}")
        except Exception as e:
            AI_LAST_ERROR = f"request failed: {e.__class__.__name__}"
            debug(f"AI request failed: {e}")
        if attempt == 1:
            print("  " + t("Note: the AI request didn't work, so trying once more..."))
        else:
            print("  " + t("Problem: the AI request didn't work ({ai_last_error}).", ai_last_error=AI_LAST_ERROR))
    return None


def ai_vibe_suggestions():
    """Three random playlist moods for the vibe dialog. Returns a list of strings (may be empty)."""
    data = ai_ask_json(AI_VIBE_SUGGESTIONS_PROMPT + i18n.reply_line(), max_tokens=200, feature="AI Playlist ideas")
    if isinstance(data, list):
        return [str(x).strip() for x in data if str(x).strip()][:3]
    return []


def ai_vibe_opener(vibe):
    """
    A few well-known tracks for a vibe from the quick model, asked while the main model works on the full list
    (Ben, 10 Nov 2026): the first one the library holds starts playing, so an AI Playlist isn't silence until the
    whole list is back. One try, and any failure is nothing: the playlist starts when the main list arrives.
    Returns [(artist, track)].
    """
    try:
        reply = ai_request(AI_VIBE_OPENER_PROMPT.format(vibe=vibe, count=VIBE_OPENER_COUNT), 600, "AI Playlist",
                           tier="quick", announce=False)
        data = json.loads(_json_body(reply.text))
    except Exception as e:
        debug(f"AI Playlist opener: nothing ({e})")
        return []
    if not isinstance(data, list):
        return []
    return [(canonicalise_conjunction(str(x["artist"]).strip()), str(x["track"]).strip())
            for x in data if isinstance(x, dict) and x.get("artist") and x.get("track")]


def vibe_opener_wanted(fast, prompt, check):
    """
    Whether an AI Playlist asks for an opener: only when a fast start could play it (a stopped JRiver zone, not
    Review, nothing started yet), for a plain description (Steer has a prompt of its own, and its BPM check),
    and not on a local model, where two requests at once slow each other down.
    """
    return (fast.zone is not None and not fast.started and prompt is None and check is None
            and USE_AI and AI_PROVIDER != "ollama")


def vibe_with_opener(vibe, ask, fast, played, drift, session_id, report):
    """
    The full list asked for on a thread of its own (ask) while this one asks the quick model for an opener and
    starts the first of its picks that the library holds and the filters allow. Returns (the full list, the
    opener's key or None). Everything that touches the build stays on the build's thread; the other only asks,
    and anything it raises (Cancel included) is raised here.
    """
    box = {}

    def main():
        try:
            box["pairs"] = ask()
        except BaseException as e:
            box["error"] = e
    worker = threading.Thread(target=main, daemon=True, name="ai-playlist")
    worker.start()
    opener = None
    for artist, track in ai_vibe_opener(vibe):
        key = find_jriver_key_by_track(artist, track)
        use = played.pick(key) if key else None
        if use and drift._room(artist, use) > 0:
            fast.play(use)
            if fast.started:
                opener = use
                drift.note(artist, track, use, 1)
                session_log(session_id, artist, track, "AI", found=True)
                report("    " + t("Playing first, while the AI finds the rest: {artist} - {track}",
                                  artist=artist, track=track))
            break
    while worker.is_alive():
        worker.join(0.2)
        check_cancelled()
    if "error" in box:
        raise box["error"]
    return box.get("pairs"), opener


def ai_vibe_tracks(vibe, count, avoid=(), prompt=None):
    """Artist/track pairs for a vibe (or a ready prompt), leaving out any 'Artist - Title' in avoid.
    Returns [(artist, track)]."""
    prompt = prompt or AI_VIBE_PROMPT.format(vibe=vibe, count=count)
    if avoid:
        prompt += ("\n\nDon't include any of these, which have already been used or tried:\n"
                   + "\n".join(list(avoid)[-150:]))
    data = ai_ask_json(prompt, feature="AI Playlist")
    pairs = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and item.get("artist") and item.get("track"):
                pairs.append((canonicalise_conjunction(str(item["artist"]).strip()),
                              str(item["track"]).strip()))
    return pairs


AI_ASK_AGAIN = ("\n\nNone of these are in the listener's library, so suggest different ones and don't "
                "repeat any of them:\n{missed}")


def library_has_artist(name):
    """
    True when the library holds this artist, as tagged or inside a band credit ('Bob Marley'
    and 'Bob Marley & The Wailers'). Used to decide whether the AI's suggestions missed the
    library entirely. If the library can't be read, it answers True, so nothing is asked again.
    """
    try:
        import library   # here rather than at the top: library imports engine
        library.ensure_loaded()
        known = library._artists
    except Exception:
        return True
    for form in [name] + [p for p in [primary_artist(name)] if p]:
        n = library.norm(form)
        if n and (n in known or any(k.startswith(n + " ") or n.startswith(k + " ") for k in known if k)):
            return True
    return False


def ai_similar(artist_name, limit=20, missed=None):
    """The AI's similar artists. missed: its earlier suggestions, none of them in the library,
    to be left out of a second request."""
    prompt = AI_SIMILAR_PROMPT.format(artist=artist_name, limit=limit)
    if missed:
        prompt += AI_ASK_AGAIN.format(missed="\n".join(missed))
    names = ai_ask_list(prompt, feature="Similar Artists (AI source)")
    names = [canonicalise_conjunction(n) for n in names
             if strip_accents(n).lower() != strip_accents(artist_name).lower()]
    return names[:limit]


def ai_top_tracks(artist_name, limit=10):
    return ai_ask_list(AI_TOP_TRACKS_PROMPT.format(artist=artist_name, limit=limit),
                       feature="Top Tracks (AI source)")[:limit]


def deezer_artist_exists(artist_name):
    """
    Exact-name check against Deezer's keyless catalogue, used to verify
    AI-suggested artists before they're logged as discoveries.
    """
    try:
        r = requests.get("https://api.deezer.com/search/artist",
                         params={"q": artist_name, "limit": 10})
        target = strip_accents(artist_name).strip().lower()
        return any(strip_accents(a.get("name", "")).strip().lower() == target
                   for a in r.json().get("data", []))
    except Exception:
        return False


# --- YouTube Music (up next queue, via the unofficial ytmusicapi; no key) ----
# Unlike the other sources this one is seeded by the playing TRACK, not just
# the artist: it asks YouTube Music what it would play next. The queue is
# boiled down to a ranked artist list (a vote in the blend), and YouTube's own
# track pick for each artist is remembered as a hint for that artist's pool.

YOUTUBE_FETCH = 50               # up next tracks to ask for
YOUTUBE_HINTS_PER_ARTIST = 2     # at most this many YouTube picks join an artist's pool
YOUTUBE_SKIP_ARTISTS = {"various artists", "unknown artist", ""}

_youtube_client = None
_youtube_hints = {}              # artist_key -> [track names] from the latest run


def youtube_client():
    """Lazily creates the ytmusicapi client (no sign-in). Returns None if unavailable."""
    global _youtube_client
    if _youtube_client is None:
        try:
            from ytmusicapi import YTMusic
        except ImportError:
            print("  " + t("Problem: YouTube can't be used because the ytmusicapi package isn't installed (py -m pip install ytmusicapi)."))
            return None
        try:
            _youtube_client = YTMusic()
        except Exception as e:
            print("  " + t("Problem: YouTube Music didn't start ({e}).", e=e))
            return None
    return _youtube_client


def _youtube_artist_names(item):
    return [(a.get("name") or "").strip() for a in (item.get("artists") or []) if (a.get("name") or "").strip()]


def _youtube_same_artist(a, b):
    return artist_key(normalise_artist(a)) == artist_key(normalise_artist(b))


def _youtube_fetch_up_next(artist, track):
    """Finds the track on YouTube Music and returns its up next queue as [[artist, title], ...]."""
    yt = youtube_client()
    if yt is None:
        return []
    try:
        results = yt.search(f"{artist} {track}", filter="songs", limit=5)
    except Exception as e:
        debug(f"YouTube search failed for {artist} - {track}: {e}")
        return []

    best, best_score = None, 0
    for r in results or []:
        if not r.get("videoId"):
            continue
        score = 0
        if any(_youtube_same_artist(n, artist) for n in _youtube_artist_names(r)):
            score += 2
        if clean_name(r.get("title") or "") == clean_name(track):
            score += 1
        if score > best_score:
            best, best_score = r, score
    if best is None:
        debug(f"YouTube Music has no {artist} - {track}")
        return []
    debug(f"YouTube seed: {', '.join(_youtube_artist_names(best))} - {best.get('title')} [{best['videoId']}]")

    try:
        watch = yt.get_watch_playlist(videoId=best["videoId"], limit=YOUTUBE_FETCH, radio=True)
    except Exception as e:
        print("  " + t("Problem: YouTube didn't return its up next queue ({e}).", e=e))
        return []

    pairs = []
    for tval in watch.get("tracks", []) or []:
        if tval.get("videoId") == best["videoId"]:
            continue
        names = _youtube_artist_names(tval)
        title = normalise_punctuation((tval.get("title") or "").strip())
        if names and title:
            pairs.append([names[0], title])
    return pairs


def youtube_similar(artist_name, limit=20, track=None):
    """
    Similar artists from YouTube Music's up next queue for the playing track,
    in order of first appearance. Also fills _youtube_hints with YouTube's
    track picks per artist. Keeps its own cache, keyed on artist + track.
    """
    if not track or track == "Unknown":
        print("  " + t("Note: YouTube needs a track to seed from, so it was left out."))
        return []
    pairs = cached_call("YouTube", "up_next", f"{artist_key(artist_name)}|{clean_name(track)}",
                        lambda: _youtube_fetch_up_next(artist_name, track))
    names, seen = [], set()
    for pair in pairs or []:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        raw_artist, title = pair
        if raw_artist.strip().lower() in YOUTUBE_SKIP_ARTISTS:
            continue
        if _youtube_same_artist(raw_artist, artist_name):
            continue
        name = canonicalise_conjunction(raw_artist)
        k = artist_key(name)
        hints = _youtube_hints.setdefault(k, [])
        if clean_name(title) not in {clean_name(h) for h in hints}:
            hints.append(title)
        if k not in seen:
            seen.add(k)
            names.append(name)
    return names[:limit]


def youtube_up_next(artist_name, track):
    """The cached up next queue for a track, as [[artist, title], ...]. Shares its cache with youtube_similar."""
    if not track or track == "Unknown":
        return []
    return cached_call("YouTube", "up_next", f"{artist_key(artist_name)}|{clean_name(track)}",
                       lambda: _youtube_fetch_up_next(artist_name, track)) or []


def youtube_hints_for(artist, exclude_track=None):
    """YouTube's own track picks for an artist from the latest run (may be empty)."""
    hints = list(_youtube_hints.get(artist_key(artist), []))
    if exclude_track:
        skip = clean_name(exclude_track)
        hints = [h for h in hints if clean_name(h) != skip]
    return hints[:YOUTUBE_HINTS_PER_ARTIST]


# --- Tidal (official API: a client ID and secret, no user login) ---------------
# Similar tracks and similar artists. The API is still in beta and has already changed
# shape once (search moved to filter[query] in 2026), so every call fails soft: a
# problem logs one line and the build carries on with the other sources.

TIDAL_API = "https://openapi.tidal.com/v2"
TIDAL_TOKEN_URL = "https://auth.tidal.com/v1/oauth2/token"
TIDAL_TIMEOUT = 20
TIDAL_PAGE_LIMIT = 10        # pages followed at most for one list
_tidal_token = {"value": None, "expires": 0.0, "ident": None}
_tidal_lock = threading.Lock()
_tidal_country = None


def tidal_country():
    """
    The catalogue country Tidal is asked about: TIDAL_COUNTRY in .env if set, otherwise
    Windows' own region, otherwise US. Similarity barely changes by country; availability does.
    """
    global _tidal_country
    if _tidal_country:
        return _tidal_country
    code = (os.getenv("TIDAL_COUNTRY") or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", code):
        code = ""
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(16)
            if ctypes.windll.kernel32.GetUserDefaultGeoName(buf, 16):
                code = buf.value.strip().upper()
        except Exception:
            pass
    _tidal_country = code if re.fullmatch(r"[A-Z]{2}", code) else "US"
    return _tidal_country


def tidal_token():
    """A client-credentials token, kept until a minute before it expires."""
    ident = (TIDAL_CLIENT_ID, TIDAL_CLIENT_SECRET)
    with _tidal_lock:
        tval = _tidal_token
        if tval["value"] and tval["ident"] == ident and time.time() < tval["expires"] - 60:
            return tval["value"]
        r = requests.post(TIDAL_TOKEN_URL, data={"grant_type": "client_credentials"}, auth=ident,
                          timeout=TIDAL_TIMEOUT)
        if r.status_code != 200:
            raise RuntimeError(f"Tidal refused the Client ID and Secret ({r.status_code}), "
                               f"check them under {KEY_HELP_LINE}")
        data = r.json()
        tval.update(value=data.get("access_token"), ident=ident,
                 expires=time.time() + float(data.get("expires_in") or 3600))
        if not tval["value"]:
            raise RuntimeError("Tidal's login gave no token")
        return tval["value"]


def tidal_get(path, params=None):
    """One Tidal API call, as JSON. Waits briefly if Tidal asks it to slow down."""
    url = path if path.startswith("http") else TIDAL_API + (path[3:] if path.startswith("/v2/") else path)
    params = dict(params or {})
    if "countryCode=" not in url:
        params.setdefault("countryCode", tidal_country())
    r = None
    for attempt in range(3):
        headers = {"Authorization": f"Bearer {tidal_token()}", "Accept": "application/vnd.api+json"}
        r = requests.get(url, params=params, headers=headers, timeout=TIDAL_TIMEOUT)
        if r.status_code == 401 and attempt == 0:
            _tidal_token["value"] = None   # expired early: log in again once
            continue
        if r.status_code == 429 and attempt < 2:
            try:
                wait = float(r.headers.get("Retry-After") or 1)
            except (TypeError, ValueError):
                wait = 1
            time.sleep(min(max(wait, 0.5), 5))
            continue
        break
    if r.status_code != 200:
        raise RuntimeError(f"Tidal answered {r.status_code}")
    return r.json()



# --- Tidal sign-in (a user login, for Output to Tidal) ---------------------------
# The client ID and secret above only read Tidal's catalogue. Writing a playlist
# needs the user's own login: Tidal's sign-in page in the browser, which hands a
# code back to a small listener on this PC (the redirect address set in the user's
# Tidal app), swapped for a refresh token that's kept in .env. Tidal doesn't send a
# new refresh token on renewal, so .env is only ever written at sign-in.

TIDAL_LOGIN_URL = "https://login.tidal.com/authorize"
TIDAL_REDIRECT_PORT = 47807
TIDAL_REDIRECT_URI = f"http://localhost:{TIDAL_REDIRECT_PORT}/tidal"
TIDAL_USER_SCOPES = "playlists.read playlists.write"
TIDAL_SIGN_IN_WAIT = 300     # seconds the sign-in page is given
_tidal_user = {"value": None, "expires": 0.0, "refresh": None}


class TidalSignInError(RuntimeError):
    """A sign-in that didn't finish, or a saved one Tidal no longer accepts. The text is for the user."""


def tidal_signed_in():
    return bool(TIDAL_REFRESH_TOKEN)


def _tidal_user_token_request(data):
    """One call to Tidal's token address for the user's login. The reply as a dict, or None if refused."""
    data = dict(data, client_id=TIDAL_CLIENT_ID, scope=TIDAL_USER_SCOPES)
    if TIDAL_CLIENT_SECRET:
        data["client_secret"] = TIDAL_CLIENT_SECRET
    r = requests.post(TIDAL_TOKEN_URL, data=data, timeout=TIDAL_TIMEOUT)
    if r.status_code != 200:
        debug(f"Tidal token reply {r.status_code}: {r.text[:300]}")
        return None
    return r.json()


def tidal_sign_in(open_page=None, wait=TIDAL_SIGN_IN_WAIT, cancelled=None):
    """
    Signs in to Tidal: opens Tidal's sign-in page and waits for the code to come back
    to this PC. Returns {"refresh_token", "user_id"} for the caller to save to .env.
    Raises TidalSignInError with a plain message if it doesn't finish.
    cancelled: an optional threading.Event that stops the wait.
    """
    import base64
    import hashlib
    import secrets
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlencode, urlparse

    if not (TIDAL_CLIENT_ID and TIDAL_CLIENT_SECRET):
        raise TidalSignInError(f"Fill in the Tidal Client ID and Client Secret under {KEY_HELP_LINE} first.")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(16)
    reply = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path != "/tidal" or q.get("state") != state:
                self.send_response(404)
                self.end_headers()
                return
            reply.update(q)
            text = ("Signed in to Tidal. You can close this tab and go back to 24bit7." if q.get("code") else
                    "Tidal didn't sign you in. Go back to 24bit7 for details.")
            body = ("<html><head><meta charset='utf-8'><title>24bit7</title></head>"
                    f"<body style='font-family:Segoe UI,sans-serif;margin:3em'><p>{text}</p></body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, *args):
            pass

    try:
        server = HTTPServer(("127.0.0.1", TIDAL_REDIRECT_PORT), Handler)
    except OSError:
        raise TidalSignInError(f"Couldn't listen for Tidal's reply: port {TIDAL_REDIRECT_PORT} is in use "
                               "by another program. Close it and try again.")
    try:
        server.timeout = 0.5
        url = TIDAL_LOGIN_URL + "?" + urlencode({
            "response_type": "code", "client_id": TIDAL_CLIENT_ID, "redirect_uri": TIDAL_REDIRECT_URI,
            "scope": TIDAL_USER_SCOPES, "code_challenge_method": "S256", "code_challenge": challenge,
            "state": state})
        (open_page or webbrowser.open)(url)
        deadline = time.time() + wait
        while not reply and time.time() < deadline and not (cancelled and cancelled.is_set()):
            server.handle_request()
    finally:
        server.server_close()

    if cancelled and cancelled.is_set():
        raise TidalSignInError("Sign-in cancelled.")
    if not reply:
        raise TidalSignInError("Nothing came back from Tidal. Check that your Tidal app at developer.tidal.com "
                               f"has the redirect address {TIDAL_REDIRECT_URI} (the ? beside Sign In to "
                               "Tidal has the steps), then try again.")
    if not reply.get("code"):
        why = reply.get("error_description") or reply.get("error") or "no reason given"
        raise TidalSignInError(f"Tidal didn't sign you in ({why}).")
    try:
        data = _tidal_user_token_request({"grant_type": "authorization_code", "code": reply["code"],
                                          "code_verifier": verifier, "redirect_uri": TIDAL_REDIRECT_URI})
    except requests.RequestException as e:
        raise TidalSignInError(f"Tidal couldn't be reached ({e}). Try again.")
    if not data or not data.get("refresh_token"):
        raise TidalSignInError("Tidal accepted the sign-in but didn't hand over a login. Check that your Tidal "
                               "app at developer.tidal.com allows playlists, then try again.")
    with _tidal_lock:
        _tidal_user.update(value=data.get("access_token"), refresh=data["refresh_token"],
                           expires=time.time() + float(data.get("expires_in") or 3600))
    return {"refresh_token": data["refresh_token"], "user_id": str(data.get("user_id") or "")}


def tidal_sign_out():
    """Forgets the signed-in login in memory. The caller removes it from .env."""
    with _tidal_lock:
        _tidal_user.update(value=None, expires=0.0, refresh=None)


def tidal_user_token():
    """
    An access token for the signed-in user, renewed from the saved refresh token a
    minute before it runs out. Raises TidalSignInError if not signed in, or if Tidal
    no longer accepts the saved sign-in.
    """
    if not TIDAL_REFRESH_TOKEN:
        raise TidalSignInError(f"Not signed in to Tidal. Sign in under {KEY_HELP_LINE}.")
    with _tidal_lock:
        tval = _tidal_user
        if tval["value"] and tval["refresh"] == TIDAL_REFRESH_TOKEN and time.time() < tval["expires"] - 60:
            return tval["value"]
        data = _tidal_user_token_request({"grant_type": "refresh_token", "refresh_token": TIDAL_REFRESH_TOKEN})
        if not data or not data.get("access_token"):
            tval.update(value=None, expires=0.0)
            raise TidalSignInError(f"Tidal sign-in has run out. Sign in to Tidal again under {KEY_HELP_LINE}.")
        tval.update(value=data["access_token"], refresh=TIDAL_REFRESH_TOKEN,
                 expires=time.time() + float(data.get("expires_in") or 3600))
        return tval["value"]



# --- Output to Tidal: one playlist called 24bit7, refilled by each build ----------
# Found by name each time rather than by a saved ID, so renaming it in Tidal keeps
# it and the next build makes a fresh one. Its tracks are replaced, not added to.

TIDAL_PLAYLIST_NAME = "24bit7"
TIDAL_BATCH = 50            # the most tracks Tidal takes in one add or remove
TIDAL_LOOKUP_WORKERS = 3    # searches at a time: Tidal answers about two a second, so more only means waiting
TIDAL_PLAYLIST_ID = None    # the playlist the last build filled, for the console's Open links
TIDAL_SENT = None           # how many tracks that build put in it (None: nothing went)


def tidal_user_call(method, path, body=None, params=None):
    """One call to Tidal as the signed-in user, as JSON ({} for an empty reply)."""
    url = path if path.startswith("http") else TIDAL_API + (path[3:] if path.startswith("/v2/") else path)
    params = dict(params or {})
    if method == "GET" and "countryCode=" not in url:
        params.setdefault("countryCode", tidal_country())
    r = None
    for attempt in range(3):
        headers = {"Authorization": f"Bearer {tidal_user_token()}", "Accept": "application/vnd.api+json"}
        if body is not None:
            headers["Content-Type"] = "application/vnd.api+json"
        r = requests.request(method, url, params=params, json=body, headers=headers, timeout=TIDAL_TIMEOUT)
        if r.status_code == 401 and attempt == 0:
            _tidal_user["value"] = None   # expired early: renew once
            continue
        if r.status_code == 429 and attempt < 2:
            try:
                wait = float(r.headers.get("Retry-After") or 1)
            except (TypeError, ValueError):
                wait = 1
            time.sleep(min(max(wait, 0.5), 5))
            continue
        break
    if r.status_code >= 300:
        debug(f"Tidal {method} {path}: {r.status_code} {r.text[:300]}")
        raise RuntimeError(f"Tidal answered {r.status_code}")
    return r.json() if (r.text or "").strip() else {}


def _tidal_user_pages(path, params=None):
    """Every item of a paged list, following Tidal's next links."""
    out, pages = [], 0
    data = tidal_user_call("GET", path, params=params)
    while True:
        out.extend(_tidal_items(data))
        pages += 1
        nxt = (data.get("links") or {}).get("next")
        if not nxt or pages >= TIDAL_PAGE_LIMIT:
            return out
        data = tidal_user_call("GET", nxt)


def tidal_find_playlist():
    """The ID of the user's own playlist named exactly 24bit7, or None."""
    for p in _tidal_user_pages("/playlists", {"filter[owners.id]": "me"}):
        if (p.get("attributes") or {}).get("name") == TIDAL_PLAYLIST_NAME:
            return p.get("id")
    return None


def tidal_fill_playlist(track_ids, description=""):
    """
    Puts track_ids, in order, into the 24bit7 playlist: made if it isn't there,
    otherwise emptied first. Returns (playlist ID, tracks Tidal turned down).
    """
    pid = tidal_find_playlist()
    if pid:
        tidal_user_call("PATCH", f"/playlists/{pid}", {"data": {
            "id": pid, "type": "playlists", "attributes": {"description": description}}})
        items = _tidal_user_pages(f"/playlists/{pid}/relationships/items")
        refs = [{"id": i["id"], "type": i.get("type") or "tracks", "meta": {"itemId": (i.get("meta") or {})["itemId"]}}
                for i in items if (i.get("meta") or {}).get("itemId")]
        for n in range(0, len(refs), TIDAL_BATCH):
            tidal_user_call("DELETE", f"/playlists/{pid}/relationships/items", {"data": refs[n:n + TIDAL_BATCH]})
    else:
        made = tidal_user_call("POST", "/playlists", {"data": {"type": "playlists", "attributes": {
            "name": TIDAL_PLAYLIST_NAME, "description": description, "accessType": "UNLISTED"}}})
        pid = (made.get("data") or {}).get("id")
        if not pid:
            raise RuntimeError("Tidal made the playlist but didn't say where")
    refused = 0
    for n in range(0, len(track_ids), TIDAL_BATCH):
        reply = tidal_user_call("POST", f"/playlists/{pid}/relationships/items",
                                {"data": [{"id": tval, "type": "tracks"} for tval in track_ids[n:n + TIDAL_BATCH]]})
        refused += len((reply.get("meta") or {}).get("skipped") or [])
    return pid, refused


def send_to_tidal(keys, seed_info=None, report=print):
    """
    A finished build's Tidal track IDs into the 24bit7 playlist, which then opens where
    Settings > Other > Additional Outputs says. Says how it went in the console; a
    problem stops it with a plain line rather than an error.
    """
    global TIDAL_PLAYLIST_ID, TIDAL_SENT
    ids = list(dict.fromkeys(str(k) for k in keys if k))
    seed = seed_label(seed_info) if seed_info and seed_info.get("Artist") else ""
    when = datetime.now().strftime("%d %b %Y").lstrip("0")
    description = (f"From {seed}, {when}. " if seed else f"{when}. ") + "Made by 24bit7: rename it to keep it."
    try:
        pid, refused = tidal_fill_playlist(ids, description[:500])
    except TidalSignInError as e:
        report(t("Problem: {e}", e=e))
        return 0
    except (RuntimeError, requests.RequestException) as e:
        report(t("Problem: the Tidal playlist couldn't be filled ({e}). Nothing was sent.", e=e))
        return 0
    TIDAL_PLAYLIST_ID, TIDAL_SENT = pid, len(ids) - refused
    globals()["SENT_ANY"] = True
    n = TIDAL_SENT
    if refused:
        line = tn('Tidal playlist "{name}" updated: {count} track ({refused} Tidal wouldn\'t play here). '
                  "Rename it in Tidal to keep it.",
                  'Tidal playlist "{name}" updated: {count} tracks ({refused} Tidal wouldn\'t play here). '
                  "Rename it in Tidal to keep it.", n, name=TIDAL_PLAYLIST_NAME, refused=refused)
    else:
        line = tn('Tidal playlist "{name}" updated: {count} track. Rename it in Tidal to keep it.',
                  'Tidal playlist "{name}" updated: {count} tracks. Rename it in Tidal to keep it.', n,
                  name=TIDAL_PLAYLIST_NAME)
    report("  " + line)
    if n:
        opened = open_tidal_playlist(pid)
        if opened == "web" and TIDAL_OPEN == "app":
            report("  " + t("The Tidal app isn't installed, so the playlist opened on Tidal's website."))
    return n


TIDAL_OPENED = None   # where the last filled playlist opened ("app" or "web"), so the console offers the other


def open_tidal_playlist(pid):
    """
    Opens the playlist in the Tidal app or on Tidal's website, as Open In says; the website
    when the app isn't installed. Returns where it opened, or None if it couldn't.
    """
    import webbrowser
    global TIDAL_OPENED
    app_url, web_url = tidal_open_links(pid)
    where = "app" if TIDAL_OPEN == "app" and tidal_app_installed() else "web"
    try:
        if where == "app":
            os.startfile(app_url)   # the Tidal app, straight to the playlist
        else:
            webbrowser.open(web_url)
    except OSError as e:
        debug(f"Couldn't open the Tidal playlist ({e})")
        where = None
    TIDAL_OPENED = where
    return where


TIDAL_MISSED = set()   # tracks Tidal hadn't got, this build only (misses aren't cached, so new rules get a go)


def _tidal_id_key(artist, track):
    return f"{artist_key(artist)}|{clean_name(track)}"


def tidal_ids_for_pairs(pairs):
    """
    Tidal IDs for [(artist, track)], in the same order (None where Tidal has no match),
    whatever the Output setting. Cached answers first; the rest are looked up several
    at a time. The database is only touched from the calling thread.
    """
    ids, todo = {}, []
    for pair in dict.fromkeys(pairs):
        hit = cache_get("Tidal", "track_id", _tidal_id_key(*pair))
        if hit:
            ids[pair] = hit[0]
        elif _tidal_id_key(*pair) in TIDAL_MISSED:
            ids[pair] = None
        else:
            todo.append(pair)
    found = tidal_track_ids(todo, workers=TIDAL_LOOKUP_WORKERS) if todo else []
    for pair, tid in zip(todo, found):
        ids[pair] = tid
        if tid:
            cache_put("Tidal", "track_id", _tidal_id_key(*pair), [tid])
        else:
            TIDAL_MISSED.add(_tidal_id_key(*pair))
    return [ids.get(pair) for pair in pairs]


def tidal_track_id_cached(artist, track):
    """Tidal's ID for a track (cached when found), or None."""
    return tidal_ids_for_pairs([(artist, track)])[0]


def prefetch_tidal_ids(pairs):
    """Warms the Tidal ID cache for [(artist, track)], several lookups at a time."""
    tidal_ids_for_pairs(list(pairs))


def tidal_open_links(pid):
    """The app and web addresses for a playlist, for the console's Open in Tidal links."""
    return f"tidal://playlist/{pid}", f"https://listen.tidal.com/playlist/{pid}"


def tidal_app_installed():
    """True when Windows has the Tidal app down for tidal:// links."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"tidal\shell\open\command"):
            return True
    except OSError:
        return False


def _tidal_items(data):
    items = data.get("data") or []
    return [items] if isinstance(items, dict) else items


def tidal_ids(path, want, kind=None, params=None):
    """Follows a relationship's pages and returns up to `want` resource ids, in order."""
    out, url, params, pages = [], path, dict(params or {}), 0
    while url and len(out) < want and pages < TIDAL_PAGE_LIMIT:
        data = tidal_get(url, params)
        out += [i["id"] for i in _tidal_items(data)
                if i.get("id") and (kind is None or i.get("type") == kind)]
        url, params, pages = (data.get("links") or {}).get("next"), {}, pages + 1
    return out[:want]


def tidal_search_ids(query, kind, most=10):
    """Search result ids of one kind (tracks or artists), best first."""
    data = tidal_get("/searchResults", {"filter[query]": query, "include": kind})
    items = _tidal_items(data)
    if not items:
        return []
    rel = (items[0].get("relationships") or {}).get(kind) or {}
    ids = [x["id"] for x in rel.get("data") or [] if x.get("id")]
    if not ids:   # given only as a link: follow it
        links = rel.get("links") or {}
        link = links.get("related") or links.get("self")
        if link:
            ids = tidal_ids(link, most, kind=kind)
    return ids[:most]


def tidal_track_details(ids):
    """Track ids -> [(id, [artist names], title, version)], in the order given."""
    found = {}
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        data = tidal_get("/tracks", {"filter[id]": ",".join(chunk), "include": "artists"})
        names = {a["id"]: (a.get("attributes") or {}).get("name", "")
                 for a in data.get("included") or [] if a.get("type") == "artists"}
        for tval in _tidal_items(data):
            at = tval.get("attributes") or {}
            artist_ids = [a["id"] for a in ((tval.get("relationships") or {}).get("artists") or {}).get("data") or []]
            found[tval["id"]] = (tval["id"], [names[a] for a in artist_ids if names.get(a)],
                              at.get("title") or "", (at.get("version") or "").strip())
    return [found[i] for i in ids if i in found and found[i][1] and found[i][2]]


def _tidal_names_by_id(ids):
    """Artist ids -> {id: name}."""
    names = {}
    for i in range(0, len(ids), 20):
        data = tidal_get("/artists", {"filter[id]": ",".join(ids[i:i + 20])})
        for a in _tidal_items(data):
            names[a["id"]] = (a.get("attributes") or {}).get("name", "")
    return names


def tidal_artist_names(ids):
    """Artist ids -> names, in the order given."""
    names = _tidal_names_by_id(ids)
    return [names[i] for i in ids if names.get(i)]


def tidal_track_id(artist, track):
    """
    Tidal's id for the seed track: artist and title must match; the studio version
    (no version note, such as Live or Acoustic) wins over the others.
    """
    return tidal_track_ids([(artist, track)])[0]


def _tidal_title_fits(title, track):
    """A search result worth checking the artists of: the title matches, folded or one letter out."""
    return (clean_name(title) == clean_name(track) or title_folded(title) == title_folded(track)
            or near_title(title, track))


def _tidal_pick(artist, track, details):
    """
    The best of [(id, [artist names], title, version)] for this artist and title, or None:
    exact artist first, then the artist inside a longer credit; then, the artist matching
    exactly, a title one letter or so out ('Al of me' for 'All of Me'). The studio version
    (no version note, such as Live or Acoustic) wins over the others.
    """
    want_a, want_t = artist_key(artist), clean_name(track)
    for loose, near in ((False, False), (True, False), (False, True)):
        best = None
        for tid, names, title, version in details:
            if near:
                if not near_title(title, track):
                    continue
            elif clean_name(title) != want_t and title_folded(title) != title_folded(track):
                continue
            keys = [artist_key(n) for n in names]
            if not (want_a in keys if not loose else any(want_a in k or k in want_a for k in keys)):
                continue
            if not version:
                return tid
            best = best or tid
        if best:
            return best
    return None


def tidal_search_tracks(query):
    """
    Tidal's track search as [(id, title, version)], best first, the titles read from the
    search reply itself (title None when Tidal only sent a link, to be checked in full).
    """
    data = tidal_get("/searchResults", {"filter[query]": query, "include": "tracks"})
    items = _tidal_items(data)
    if not items:
        return []
    rel = (items[0].get("relationships") or {}).get("tracks") or {}
    ids = [x["id"] for x in rel.get("data") or [] if x.get("id")]
    if not ids:   # given only as a link: follow it
        links = rel.get("links") or {}
        link = links.get("related") or links.get("self")
        if link:
            ids = tidal_ids(link, 10, kind="tracks")
    info = {x["id"]: x.get("attributes") or {} for x in data.get("included") or [] if x.get("type") == "tracks"}
    return [(i, info[i].get("title") if i in info else None, ((info.get(i) or {}).get("version") or "").strip())
            for i in ids[:10]]


def tidal_track_ids(pairs, workers=1):
    """
    Tidal's IDs for [(artist, track)], in the same order (None where Tidal has no match by
    that artist). One search per track; only results whose title fits have their artists
    checked, twenty tracks to a request across the whole list, as Tidal answers about two
    requests a second. Tracks missed under a name the rules fold ('Travi$ Scott') are
    searched once more as folded, since Tidal's search doesn't know they're the same.
    """
    results, todo = {}, list(dict.fromkeys(pairs))

    def search(query):
        try:
            return tidal_search_tracks(query)
        except Exception as e:
            debug(f"Tidal search failed for {query}: {e}")
            return []
    for folded in (False, True):
        if folded:
            todo = [p for p in todo if not results.get(p) and fold_name_chars(p[0]) != p[0]]
        if not todo:
            break
        queries = [f"{fold_name_chars(a) if folded else a} {tval}" for a, tval in todo]
        if workers > 1 and len(queries) > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=workers) as pool:
                found = list(pool.map(search, queries))
        else:
            found = [search(q) for q in queries]
        fits = {p: [c[0] for c in cands if c[1] is None or _tidal_title_fits(c[1], p[1])]
                for p, cands in zip(todo, found)}
        wanted = list(dict.fromkeys(i for ids in fits.values() for i in ids))
        try:
            details = {d[0]: d for d in tidal_track_details(wanted)} if wanted else {}
        except Exception as e:
            debug(f"Tidal track details failed: {e}")
            details = {}
        for p in todo:
            results[p] = _tidal_pick(p[0], p[1], [details[i] for i in fits[p] if i in details])
    return [results.get(p) for p in pairs]


NEAR_TITLE = 0.9   # how alike two titles must be for a near miss, by the same artist only


def near_title(a, b):
    """
    Two titles one letter or so apart ('Al of me', 'All of Me'). Only for looking a
    track up by an artist that has already matched: never between sources, where
    'Song 2' and 'Song 3' must stay apart. Numbers always have to agree, so
    'Symphony No. 5' is never a near miss for 'Symphony No. 6'.
    """
    import difflib
    x, y = clean_name(a), clean_name(b)
    if not (x and y) or re.findall(r"\d+", x) != re.findall(r"\d+", y):
        return False
    return difflib.SequenceMatcher(None, x, y).ratio() >= NEAR_TITLE


TIDAL_PAGES_KEY = "tidal_artists_by_library"   # meta: Tidal's kept lists cleared once for the rule below (db())
TIDAL_SEARCH = 20       # artists read from a search: the second Pitch Black is Tidal's fourteenth hit, past the old ten
TIDAL_NAMESAKES = 5     # same-name artists looked into at most, in Tidal's order: each costs two or three calls
TIDAL_ALBUM_PAGES = 3   # pages of an artist's albums read (twenty a page, singles among them)


def _tidal_owned_songs(artist_name, aid):
    """How many of one Tidal artist's top twenty tracks are in the library under this name."""
    import library
    ids = tidal_ids(f"/artists/{aid}/relationships/tracks", 20, kind="tracks", params={"collapseBy": "FINGERPRINT"})
    titles = {clean_name(title): title for _, _, title, _ in tidal_track_details(ids)} if ids else {}
    return sum(1 for title in titles.values() if library.find_track_key(artist_name, title))


def _tidal_owned_albums(artist_name, aid):
    """How many of one Tidal artist's albums are in the library under this name, by title."""
    import library
    owned, found = library.album_titles(artist_name), set()
    url, params, pages = f"/artists/{aid}/relationships/albums", {"include": "albums"}, 0
    while url and owned and pages < TIDAL_ALBUM_PAGES:
        data = tidal_get(url, params)
        found |= {library.norm((x.get("attributes") or {}).get("title") or "")
                  for x in data.get("included") or [] if x.get("type") == "albums"}
        nxt = (data.get("links") or {}).get("next")
        # Tidal's next link drops the include, so it's put back
        url = nxt + ("&" if "?" in nxt else "?") + "include=albums" if nxt and "include=" not in nxt else nxt
        params, pages = {}, pages + 1
    return len(found & owned)


def _tidal_by_library(artist_name, ids):
    """
    Of several Tidal artists of one name, the one whose songs you own (Ben, 6 Dec 2026, Deezer's rule of
    2 Dec): top tracks first, owned albums second, and it has to lead clearly (DEEZER_CLEAR_WIN). None when
    nobody does, or nothing is owned, and Tidal's first hit stands as before. The albums are only asked
    for when the songs don't settle it, as Tidal answers about two requests a second.
    """
    for count in (_tidal_owned_songs, _tidal_owned_albums):
        try:
            counts = sorted(((count(artist_name, aid), -n, aid) for n, aid in enumerate(ids)), reverse=True)
        except Exception as e:
            debug(f"Tidal: couldn't tell the artists called {artist_name} apart ({e})")
            return None
        debug(f"Tidal: {len(ids)} artists called {artist_name}, owned by {count.__name__[13:]}: "
              f"{[(aid, owned) for owned, _, aid in counts]}")
        if counts[0][0] and counts[0][0] - counts[1][0] >= DEEZER_CLEAR_WIN:
            return counts[0][2]
    return None


def tidal_artist_id(name):
    """
    Tidal's id for an artist whose name matches. Of several of the name, the one whose songs you own
    (_tidal_by_library), else Tidal's first hit. Kept once found, so it's looked up once and not at every
    build; a choice among several is only kept when the library was there to make it.
    """
    import library
    want = artist_key(name)
    hit = cache_get("Tidal", "artist_id", want)
    if hit:
        return hit[0]
    ids = tidal_search_ids(name, "artists", most=TIDAL_SEARCH)
    names = _tidal_names_by_id(ids) if ids else {}
    same = [aid for aid in ids if names.get(aid) and artist_key(names[aid]) == want]
    if not same:
        return None
    chosen, sure = same[0], True
    if len(same) > 1:
        sure = bool(library._loaded_at)   # only with the library to hand: never loaded for this
        owned = _tidal_by_library(name, same[:TIDAL_NAMESAKES]) if sure else None
        chosen = owned or same[0]
        debug(f"Tidal: using artist {chosen} for {name}"
              f"{', the one whose songs you own' if owned else ', the first of ' + str(len(same)) + ' of that name'}")
    if sure:
        cache_put("Tidal", "artist_id", want, [chosen])
    return chosen


def tidal_similar_tracks(artist, track, limit=None):
    """Tidal similar tracks: [[artist, title], ...], most similar first. Lead artist only."""
    limit = limit or SIMILAR_TRACK_FETCH
    try:
        tid = tidal_track_id(artist, track)
        if not tid:
            debug(f"Tidal: no track match for {artist} - {track}")
            return []
        ids = tidal_ids(f"/tracks/{tid}/relationships/similarTracks", limit, kind="tracks")
        out = []
        for _, names, title, version in tidal_track_details(ids):
            out.append([names[0], f"{title} ({version})" if version else title])
        return out[:limit]
    except Exception as e:
        no_answer("Tidal", "  " + t("Problem: Tidal didn't answer for similar tracks ({e}).", e=e))
        return []


def tidal_similar(artist_name, limit=20):
    """Tidal similar artists, most similar first. Broader than its similar tracks (see the !! in Settings)."""
    try:
        aid = tidal_artist_id(artist_name)
        if not aid:
            debug(f"Tidal: no artist match for {artist_name}")
            return []
        ids = tidal_ids(f"/artists/{aid}/relationships/similarArtists", limit)
        return [canonicalise_conjunction(n) for n in tidal_artist_names(ids)]
    except Exception as e:
        no_answer("Tidal", "  " + t("Problem: Tidal didn't answer for similar artists ({e}).", e=e))
        return []


def tidal_top_tracks(artist_name, limit=10):
    """
    Tidal's top tracks for an artist: titles, most popular first. Tidal lists an artist's tracks
    in popularity order (collapseBy=FINGERPRINT is required, and the endpoint takes no sort).
    Where a title comes back again as another version ('Everlong', then 'Everlong (Acoustic
    Version)'), only the first is kept, so it doesn't take two of the places.
    """
    try:
        aid = tidal_artist_id(artist_name)
        lead = primary_artist(artist_name)
        if not aid and lead:   # a joint credit Tidal doesn't know: its lead artist
            aid = tidal_artist_id(lead)
        if not aid:
            debug(f"Tidal: no artist match for {artist_name}")
            return []
        ids = tidal_ids(f"/artists/{aid}/relationships/tracks", limit * 2, kind="tracks",
                        params={"collapseBy": "FINGERPRINT"})
        titles, seen = [], set()
        for _, _, title, _ in tidal_track_details(ids):
            k = clean_name(title)
            if k and k not in seen:
                seen.add(k)
                titles.append(title)
        return titles[:limit]
    except Exception as e:
        no_answer("Tidal", "  " + t("Problem: Tidal didn't answer for {artist_name}'s top tracks ({e}).", artist_name=artist_name, e=e))
        return []


# --- Registry and chooser --------------------------------------------------

PROVIDERS = {
    "lastfm":       ("Last.fm",      lastfm_similar,       lastfm_top_tracks),
    "listenbrainz": ("ListenBrainz", listenbrainz_similar, listenbrainz_top_tracks),
    "deezer":       ("Deezer",       deezer_similar,       deezer_top_tracks),
    "ai":           ("AI",           ai_similar,           ai_top_tracks),
    "tidal":        ("Tidal",        tidal_similar,        tidal_top_tracks),
    "youtube":      ("YouTube",      youtube_similar,      None),
}
# Sources that give songs, not artists (Deezer Radio, 1 Dec 2026). Ticked alone, the build takes the songs as
# they come (create_deezer_radio_playlist); anywhere a list of artists is needed, the artists behind the songs.
SONG_SOURCES = {DEEZER_RADIO: (DEEZER_RADIO_NAME, deezer_radio_similar, None)}


# --- Missing keys, said out loud ----------------------------------------------
# These lines go through report(), so they show in the app's log. The packaged
# app has no console, so a print() here would never be seen.

KEY_HELP_LINE = "Settings > Keys"
NOTHING_PLAYING = "Problem: nothing is playing. Start a track in JRiver, or use the Search tab."


def source_has_key(code, purpose="similar"):
    """
    Can this source be asked at all? Deezer and YouTube need no key.
    ListenBrainz needs its token only for top tracks, not for similar artists.
    """
    if code == "lastfm":
        return bool(LASTFM_KEY)
    if code == "tidal":
        return bool(TIDAL_CLIENT_ID and TIDAL_CLIENT_SECRET)
    if code == "ai":
        return ai_enabled()
    if code == "listenbrainz" and purpose == "top":
        return bool(LISTENBRAINZ_TOKEN)
    return True


def missing_key_notes(similar=False, top_tracks=False):
    """One plain line per ticked source that has no key, for the run about to start."""
    ticked_similar = set(SIMILAR_SOURCES) if similar else set()
    ticked_top = set(TOP_TRACK_SOURCES) if top_tracks else set()
    notes = []
    if "lastfm" in (ticked_similar | ticked_top) and not LASTFM_KEY:
        notes.append(t("Last.fm is ticked but has no key, so it was skipped. Settings > Keys"))
    if "ai" in (ticked_similar | ticked_top) and not ai_configured():
        notes.append(t("AI is ticked but has no {what}, so it was skipped. Settings > Keys",
                       what=ai_missing_text().split(" ", 1)[1]))
    elif "ai" in (ticked_similar | ticked_top) and not USE_AI:
        notes.append(t("AI is ticked but Use AI is Off (Settings > Keys), so it was skipped."))
    if "tidal" in (ticked_similar | ticked_top) and not (TIDAL_CLIENT_ID and TIDAL_CLIENT_SECRET):
        notes.append(t("Tidal is ticked but has no Client ID and Secret, so it was skipped. Settings > Keys"))
    if "listenbrainz" in ticked_top and not LISTENBRAINZ_TOKEN:
        notes.append(t("ListenBrainz is ticked for top tracks but has no user token, so it was skipped there. "
                       "Settings > Keys"))
    return notes


def report_missing_keys(report, similar=False, top_tracks=False):
    for note in missing_key_notes(similar=similar, top_tracks=top_tracks):
        report("  " + t("Note: {note}", note=note))


# USE_AI: Settings > Keys > Use AI, Off pauses every feature that spends AI credits. Set only by
# load_settings(): a default here would undo the startup load.
_AI_OFF_NOTED = set()    # which features have had their "Use AI is Off" line this build


def ai_enabled():
    """True when the AI can be used: the chosen provider set up, and Use AI On."""
    return ai_configured() and USE_AI


def note_ai_off(report, feature):
    """One console line per build when a feature stands down because Use AI is Off."""
    if feature not in _AI_OFF_NOTED:
        _AI_OFF_NOTED.add(feature)
        report("  " + t("Note: {feature} skipped: Use AI is Off (Settings > Keys).", feature=t(feature)))


def ai_off_reset():
    _AI_OFF_NOTED.clear()


def vibe_blocker():
    """None if Vibe Playlist can run, otherwise the line to show the user."""
    refresh_settings_if_changed()
    if not ai_configured():
        return f"AI Playlist needs {ai_missing_text()}. Add it under Settings > Keys."
    if not USE_AI:
        return "AI Playlist is paused: Use AI is Off under Settings > Keys."
    return None


def sources_from_settings(names, setting_name):
    """
    Maps a list of source names from .env to provider tuples, dropping unknown
    names with a warning. Falls back to Last.fm if nothing valid is left.
    """
    chosen = []
    for name in names:
        if name in PROVIDERS:
            purpose = "top" if setting_name == "TOP_TRACK_SOURCES" else "similar"
            if not source_has_key(name, purpose):
                continue   # ticked but no key: skipped here, named by report_missing_keys
            chosen.append(PROVIDERS[name])
        elif name in SONG_SOURCES and setting_name != "TOP_TRACK_SOURCES":
            chosen.append(SONG_SOURCES[name])
        else:
            print(t("Note: unknown source '{name}' in the setting {setting_name}, so it's ignored. Valid: {items}", name=name, setting_name=setting_name, items=', '.join(PROVIDERS)))
    if not chosen:
        fallback = PROVIDERS["lastfm" if source_has_key("lastfm") else "deezer"]
        if not [n for n in names if n.strip()]:   # a source still to be chosen on its page (2 Dec 2026)
            print(t("Note: this playlist has a source still to choose (Settings > Playlist Settings), so {source} "
                    "is used.", source=fallback[0]))
        else:
            print(t("Note: no usable sources in the setting {setting_name}, so {source} is used.",
                    setting_name=setting_name, source=fallback[0]))
        chosen.append(fallback)
    return chosen


def blend_lists(results, key_fn):
    """
    Merges ranked lists from several sources into one ranking.
    results: list of (source_name, [items]) in the order the sources were listed.
    Each item earns (n - position) points from each list it appears on, so an
    item high on two lists beats one high on one, and an item deep in three
    lists beats one midway in one. Ties keep first-seen order.
    Returns [(item, [source names that suggested it])], best first.
    """
    scores, sources, first_seen, display = {}, {}, {}, {}
    order = 0
    for source_name, items in results:
        n = len(items)
        for pos, item in enumerate(items):
            k = key_fn(item)
            if k not in scores:
                scores[k] = 0
                sources[k] = []
                first_seen[k] = order
                display[k] = item
                order += 1
            if source_name in sources[k]:
                continue   # a source votes once per item, even if it lists two versions
            scores[k] += n - pos
            sources[k].append(source_name)
    ranked = sorted(scores, key=lambda k: (-scores[k], first_seen[k]))
    return [(display[k], sources[k]) for k in ranked]


def artist_key(name):
    return norm_artist_text(canonicalise_conjunction(name)).lower().strip()


def owner_key(artist, key):
    """
    Who a found track counts against for 'at most N per artist': the artist as tagged
    in the library, so 'The Jimi Hendrix Experience' and 'Jimi Hendrix' share one
    allowance. Falls back to the source's name (YouTube output, or not in the cache).
    """
    try:
        import library   # here rather than at the top: library imports engine
        row = library.track_row(key) if key else None
        tagged = ((row or {}).get("Artist") or "").split(";")[0].strip()
        if tagged:
            return artist_key(tagged)
    except Exception:
        pass
    return artist_key(artist)


BLEND_DEPTH = 2   # ask each source for this many times the wanted count, so overlaps deeper down still merge


AGREEMENT_MIN_ARTISTS = 5   # relax the agreement number (never below 2) until this many artists survive


def blended_similar_artists(seed_artist, limit=20, seed_track=None, report=None):
    """
    Similar artists from every source in SIMILAR_SOURCES, blended.
    seed_artist may be a single name or a list of names (a multi-value
    Artist field split by split_values): each name is looked up on each
    source and the lists are merged, so the result is artists similar to
    ANY of the seeds. The seeds themselves are dropped from the result, since
    an alias like Dope Lemon is often 'similar' to Angus Stone.
    Returns ([(artist, sources)], label).
    """
    seeds = seed_artist if isinstance(seed_artist, list) else [seed_artist]
    seed_keys = {artist_key(s) for s in seeds}
    _youtube_hints.clear()
    providers = sources_from_settings(SIMILAR_SOURCES, "SIMILAR_SOURCES")
    fetch = min(limit * BLEND_DEPTH, 50) if len(providers) > 1 or len(seeds) > 1 else limit
    results, labels = [], []
    for seed in seeds:
        for service_name, similar_fn, _ in providers:
            kwargs, label = {}, service_name
            if similar_fn is listenbrainz_similar:
                algo_label, algo_string = listenbrainz_algorithm_from_settings()
                kwargs["algorithm"] = algo_string
                label = f"{service_name} ({algo_label.split(' - ')[0]})"
            if similar_fn is youtube_similar:
                # Seeded by the playing track; caches on artist + track itself so
                # its per-artist track picks are rebuilt on every run.
                names = youtube_similar(seed, limit=fetch, track=seed_track)
            else:
                names = cached_call(label, "similar", f"{artist_key(seed)}|{fetch}",
                                    lambda: similar_fn(seed, limit=fetch, **kwargs))
                if (similar_fn is ai_similar and names and not output_streaming()
                        and not any(library_has_artist(n) for n in names)):
                    # none of the AI's artists are in the library: ask it once more, for different ones
                    (report or print)(f"  None of the AI's suggestions for {seed} are in your library, "
                                      f"so asking once more.")
                    again = ai_similar(seed, limit=fetch, missed=names)
                    if again:
                        names = again
                        cache_put(label, "similar", f"{artist_key(seed)}|{fetch}", again)
                lead = primary_artist(seed)
                if not names and lead and similar_fn is not ai_similar and artist_key(lead) not in seed_keys:
                    # a joint credit nobody knows ('Harold Budd & Brian Eno'): ask about the lead artist
                    names = cached_call(label, "similar", f"{artist_key(lead)}|{fetch}",
                                        lambda: similar_fn(lead, limit=fetch, **kwargs))
                    seed_keys.add(artist_key(lead))   # never offered back as a similar artist
                    if names:
                        debug(f"{service_name}: similar artists found under the lead artist {lead} for {seed}")
            debug(f"{service_name} similar artists for {seed}: {names}")
            if names:
                results.append((service_name, names))
                if label not in labels:
                    labels.append(label)
            elif similar_fn is youtube_similar and not seed_track:
                pass   # YouTube has already said it needs a track: one line, not two
            elif similar_fn is lastfm_similar and LASTFM_REFUSED:
                pass   # Last.fm turned the key away: said once already, not "returned nothing"
            else:
                why = f" ({AI_LAST_ERROR})" if service_name == "AI" and AI_LAST_ERROR else ""
                print("  " + t("Note: {service_name} returned no similar artists for {seed}{why}.", service_name=service_name, seed=seed, why=why))
    blended = [(a, s) for a, s in blend_lists(results, artist_key) if artist_key(a) not in seed_keys]
    responding = {service_name for service_name, _ in results}
    # The number can't exceed the sources that actually answered this time
    need = min(SIMILAR_MIN_AGREEMENT, len(responding))
    if need > 1:
        say = report or print
        everyone = blended
        want = min(limit, AGREEMENT_MIN_ARTISTS)
        while True:
            blended = [(a, s) for a, s in everyone if len(s) >= need]
            if len(blended) >= want or need <= 2:
                break
            say(f"  Only {len(blended)} artist{'' if len(blended) == 1 else 's'} agreed at {need}, "
                f"relaxed to {need - 1}.")
            need -= 1
        say(f"  Agreement: {len(blended)} of {len(everyone)} artists were suggested by {need} or more sources.")
    return blended[:limit], " + ".join(labels) if labels else "none"


TOP_TRACK_WORKERS = {"Deezer": 2, "Tidal": 2}   # artists fetched at once, per source (Deezer allows 50 requests per 5 s)
TOP_TRACK_WORKERS_DEFAULT = 4


def top_track_plan(limit):
    """
    Which sources supply top tracks, and how deep to ask each one. Used by BOTH
    blended_top_tracks and prefetch_top_tracks, so the prefetch always stores its
    answers under the labels the main run looks them up by.
    """
    # YouTube has no top-tracks list, so it sits out here even if .env names it
    providers = [p for p in sources_from_settings(TOP_TRACK_SOURCES, "TOP_TRACK_SOURCES") if p[2]]
    if not providers:
        providers = [PROVIDERS["lastfm"]]
    fetch = min(limit * BLEND_DEPTH, 50) if len(providers) > 1 else limit
    return providers, fetch


def top_track_cache_key(artist, fetch):
    return f"{artist_key(artist)}|{fetch}"


def _safe_top_tracks(top_tracks_fn, artist, fetch):
    try:
        return top_tracks_fn(artist, limit=fetch) or []
    except Exception as e:
        debug(f"Top tracks failed for {artist}: {e}")
        return []


def prefetch_top_tracks(artists, limit, report=None):
    """
    Warms the top-tracks cache for many artists at once, so the one-artist-at-a-
    time loop that follows is served from the cache. Worker threads only make
    internet calls; every database read and write happens here, on the calling
    thread. Anything already cached is skipped, so a repeat run starts no threads.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    providers, fetch = top_track_plan(limit)
    artists = list(dict.fromkeys(artists))
    work = {}   # service name -> (top_tracks_fn, [(artist, cache key)])
    for service_name, _, top_tracks_fn in providers:
        jobs = [(a, top_track_cache_key(a, fetch)) for a in artists]
        jobs = [(a, k) for a, k in jobs if cache_get(service_name, "top_tracks", k) is None]
        if jobs:
            work[service_name] = (top_tracks_fn, jobs)
    if not work:
        return
    if report:
        count = len({a for _, jobs in work.values() for a, _ in jobs})
        report("  " + t("Fetching top tracks for {count} artists from {items}, several at a time...", count=count, items=', '.join(work)))
    load_known_mbids()   # read the saved MusicBrainz IDs here, so no worker thread touches the database
    started = time.time()
    pools, direct, staged = [], [], []

    for service_name, (top_tracks_fn, jobs) in work.items():
        workers = TOP_TRACK_WORKERS.get(service_name, TOP_TRACK_WORKERS_DEFAULT)
        pool = ThreadPoolExecutor(max_workers=workers)
        pools.append(pool)
        if top_tracks_fn is listenbrainz_top_tracks:
            # Stage 1: MusicBrainz IDs in ONE lane, paced. Stage 2: the ListenBrainz request
            # for each artist is handed to the pool as soon as its ID is known.
            lane = ThreadPoolExecutor(max_workers=1)
            pools.append(lane)

            def resolve_then_fetch(artist, pool=pool, fn=top_tracks_fn):
                musicbrainz_artist_id(artist)
                return pool.submit(_safe_top_tracks, fn, artist, fetch)

            staged = [(service_name, key, lane.submit(resolve_then_fetch, artist)) for artist, key in jobs]
        else:
            direct += [(service_name, key, pool.submit(_safe_top_tracks, top_tracks_fn, artist, fetch))
                       for artist, key in jobs]

    remaining = {name: len(jobs) for name, (_, jobs) in work.items()}

    def store(service_name, key, names):
        if names:
            cache_put(service_name, "top_tracks", key, names)
        remaining[service_name] -= 1
        if report and remaining[service_name] == 0:
            debug(f"{service_name} top tracks done in {time.time() - started:.0f} s")

    by_future = {f: (s, k) for s, k, f in direct}
    for future in as_completed(by_future):
        service_name, key = by_future[future]
        store(service_name, key, future.result())
    for service_name, key, outer in staged:
        try:
            names = outer.result().result()
        except Exception as e:
            no_answer(service_name, "  " + t("Problem: {service_name} didn't answer for top tracks ({e}).", service_name=service_name, e=e))
            names = []
        store(service_name, key, names)
    for pool in pools:
        pool.shutdown()


def blended_top_tracks(artist, limit=10):
    """Top tracks from every source in TOP_TRACK_SOURCES, blended. Returns ([(track, sources)], label)."""
    providers, fetch = top_track_plan(limit)   # shared with prefetch_top_tracks
    results, labels = [], []
    for service_name, _, top_tracks_fn in providers:
        names = cached_call(service_name, "top_tracks", top_track_cache_key(artist, fetch),
                            lambda: top_tracks_fn(artist, limit=fetch))
        debug(f"{service_name} top tracks: {names}")
        if names:
            results.append((service_name, names))
            labels.append(service_name)
        else:
            debug(f"{service_name} returned no top tracks")
    return blend_lists(results, clean_name)[:limit], " + ".join(labels) if labels else "none"


# ---------------------------------------------------------------------------
# JRiver Search Functions
# ---------------------------------------------------------------------------

def get_verified_keys_for_artist(artist_name, pool=None, pick=None):
    """
    Library-order fallback, no longer used by the playlist modes (they use
    pick_top_tracks_for_artist, which ranks via the Top-track sources).
    Searches the JRiver library for tracks by the given artist and returns
    `pick` keys chosen at random from the first `pool` matches. Both default
    to the TRACKS_PER_ARTIST_* settings. Pass pick=None with a pool to get
    the whole pool in library order.
    """
    pool = pool or TRACKS_PER_ARTIST_POOL
    try:
        items, search_term = jriver_search_artist_items(artist_name)
        keys = []
        pattern = re.compile(rf'\b{re.escape(search_term)}\b', re.IGNORECASE)
        for item in items:
            fields = {f.get("Name"): f.text for f in item.findall("Field") if f.text}
            if artist_matches(pattern, fields) and fields.get("Key"):
                keys.append(fields.get("Key"))

        top_n = keys[:pool]
        if pick is None and pool != TRACKS_PER_ARTIST_POOL:
            return top_n
        pick = pick or TRACKS_PER_ARTIST_PICK
        return random.sample(top_n, min(pick, len(top_n)))

    except Exception as e:
        print("  " + t("Problem: the JRiver library search failed for {artist_name} ({e}).", artist_name=artist_name, e=e))
        return []


def find_jriver_key_by_track(artist_name, track_name):
    """
    Looks up a specific track in JRiver by artist and track name.
    Uses fuzzy matching to handle remaster tags, live versions, feat. credits etc.
    """
    if output_is_youtube():   # no library check: the "key" is the YouTube video ID
        return youtube_video_id(artist_name, track_name)
    if output_is_tidal():     # ...or the Tidal track ID
        return tidal_track_id_cached(artist_name, track_name)
    clean_track = clean_name(track_name)

    def search(artist):
        items, search_term = jriver_search_artist_items(artist)
        artist_pattern = re.compile(rf'\b{re.escape(search_term)}\b', re.IGNORECASE)
        for item in items:
            fields = {f.get("Name"): f.text for f in item.findall("Field") if f.text}
            actual_track = fields.get("Name", "") or fields.get("Title", "")
            if artist_matches(artist_pattern, fields) and clean_name(actual_track) == clean_track:
                return fields.get("Key"), items, search_term
        return None, items, search_term

    try:
        key, items, search_term = search(artist_name)
        if key:
            return key
        # 'Paul McCartney & Wings' misses a library tagged 'Paul McCartney': try the first-named act
        primary = primary_artist(artist_name)
        if primary:
            key, _, _ = search(primary)
            if key:
                debug(f"Matched on primary artist: {artist_name} - {track_name} (as {primary})")
                return key
        # 'The Jimi Hendrix Experience' against a library tagged 'Jimi Hendrix', or the other
        # way round: the library cache's matcher finds a name inside the credit, title matching
        try:
            import library   # here rather than at the top: library imports engine
            key = library.find_track_key(artist_name, track_name)
        except Exception:
            key = None
        if key:
            return key
        if DEBUG:
            sample = []
            for item in items[:5]:
                fields = {f.get("Name"): f.text for f in item.findall("Field") if f.text}
                sample.append(f"{fields.get('Artist')!r} / {fields.get('Name')!r}")
            debug(f"no match for {artist_name!r} / {track_name!r} (term {search_term!r}, "
                  f"{len(items)} items; first: {'; '.join(sample) or 'none'})")
    except Exception as e:
        print("  " + t("Problem: the JRiver library search failed for {track_name} ({e}).", track_name=track_name, e=e))
    return None


def hit_titles(artist):
    """
    The artist's widely played songs, biggest first, as clean names: those with at least HIT_SHARE of the
    listens of their biggest. On Last.fm's plays until December 2026 (12 Nov 2026, measured on 157 of Ben's
    artists: 4 Non Blondes, Los Del Rio and Spin Doctors have one; Massive Attack ten; Radiohead thirty); on
    ListenBrainz's listens since (sprint item 6, measured 1 Dec 2026 on 193 artists: a share of 0.3 there gives
    the same median count of hits as Last.fm's 0.2). Versions of a song (a remaster, a live take named in
    brackets) count once, at their best. None when there are no counts for the artist (or no ListenBrainz token):
    then nothing is cut. Kept with the other cached answers, so an artist costs one call a cache period.
    Returns the titles as ListenBrainz names them (the best-played version's name).
    """
    if not LISTENBRAINZ_TOKEN:
        return None
    rows = cached_call("ListenBrainz", "hits", artist_key(artist),
                       lambda: [[name, plays] for name, plays
                                in listenbrainz_top_tracks_with_counts(artist, quiet=True)[:HIT_DEPTH]])
    best = {}
    for name, plays in rows or []:
        k = clean_name(name)
        if k and int(plays) > best.get(k, ("", -1))[1]:
            best[k] = (name, int(plays))
    if not best:
        return None
    ranked = sorted(best.values(), key=lambda x: -x[1])
    top = ranked[0][1]
    if top <= 0:
        return None
    return [name for name, plays in ranked if plays >= top * HIT_SHARE]


def select_from_hits(artist, names, pick, report, exclude_track=None, indent="    ", mode=None, shuffle=True):
    """
    Select From Hits (Ben, 25 Nov 2026; Most Played until then): the pool becomes the artist's hits themselves (as
    hit_titles counts them, up to HIT_DEPTH), so a deep catalogue gives a different handful each build and a
    one-hit wonder gives its hit. mode down: the pick, or fewer for an artist with fewer hits; both: also up to
    half as many again for one with plenty (hits_cap). The track that's playing is left out of the hits. Off, or
    no counts from Last.fm, leaves the sources' names as they are (no counts is said, so the hits weren't used
    without a word). Returns (pool, pick, used): the pool shuffled unless shuffle is False (then biggest first).
    """
    global HITS_NO_TOKEN_SAID
    mode = hits_mode(ADAPTIVE_PICK if mode is None else mode)
    if mode == "off" or not names:
        return names, pick, False
    if not LISTENBRAINZ_TOKEN:   # greyed on the page; a playlist saved with it on says so once a build
        if not HITS_NO_TOKEN_SAID:
            HITS_NO_TOKEN_SAID = True
            report("  " + t("Note: Select From Hits needs a ListenBrainz token (Settings > Keys), "
                            "so each artist's top tracks were used."))
        return names, pick, False
    hits = hit_titles(artist)
    if not hits:
        report(indent + t("No play counts from ListenBrainz for {artist}, so its top tracks are used instead.",
                          artist=artist))
        return names, pick, False
    if exclude_track:
        skip = clean_name(exclude_track)
        hits = [h for h in hits if clean_name(h) != skip]
    if not hits:
        report(indent + t("Select From Hits: {artist}'s one hit is the one playing, so nothing more from them.",
                          artist=artist))
        return [], 0, True
    take = min(hits_cap(pick, mode), len(hits))
    report(indent + tn("Select From Hits: {artist} has {count} hit, so just that one.",
                       "Select From Hits: {artist} has {count} hits, so {take} picked from those.",
                       len(hits), artist=artist, take=take))
    pool = list(hits)
    if shuffle:
        random.shuffle(pool)
    return pool, take, True


def pick_top_tracks_for_artist(artist, session_id, suggested_by, report=print,
                               exclude_track=None, consider=None, pick=None, defer=None, found=None,
                               skip_keys=None, seed=None):
    """
    The per-artist step shared by Similar Artists and the Vibe backfill:
    ask the Top-track sources for the artist's top `consider` tracks, randomly
    pick `pick` of those, then look each one up in the library. Hits are
    returned as file keys; every pick, hit or miss, is logged to the session
    so Discover shows exactly which tracks were chosen and which are missing.
    exclude_track: a track name to leave out (the one that's playing).
    found: a list to append (artist, track, key) to for every hit (Drift seeds from them).
    Returns (keys found, number of misses).
    """
    consider = consider or TRACKS_PER_ARTIST_POOL
    pick = pick or TRACKS_PER_ARTIST_PICK
    fetch = consider + 1 if exclude_track else consider
    top, _ = blended_top_tracks(artist, limit=fetch)
    names = [tval for tval, _ in top]
    if exclude_track:
        skip = clean_name(exclude_track)
        names = [tval for tval in names if clean_name(tval) != skip]
    names = names[:consider]
    # YouTube's own picks for this artist (from up next) join the pool, with the
    # same chance as the rest (no guaranteed slot since 1.5.0: Last.fm's picks are better)
    if "YouTube" in (suggested_by or []):
        have = {clean_name(n) for n in names}
        added = [h for h in youtube_hints_for(artist, exclude_track) if clean_name(h) not in have]
        if added:
            names.extend(added)
            debug(f"YouTube pick in the pool: {', '.join(added)}")
    if not names:
        report("    " + (t("No top tracks for {artist}, as Last.fm turned the key away.", artist=artist)
                         if lastfm_alone(TOP_TRACK_SOURCES) else t("No top tracks returned for {artist}.", artist=artist)))
        return [], 0
    names, pick, _used = select_from_hits(artist, names, pick, report, exclude_track=exclude_track)
    pick -= (STACK_PER or {}).get(artist_key(artist), 0)   # a stack: what the earlier sources gave them counts
    if not names or pick <= 0:
        return [], 0
    genre = current_genre() if defer is None else None
    if genre is not None:   # Same Genre: the pick is from the artist's songs in the seed's genres (3 Dec 2026)
        import library   # here rather than at the top: library imports engine
        owned = {n: library.find_track_key(artist, n) for n in names}
        names = [n for n in names if owned[n] is None or genre.fits(owned[n])]   # not owned: a miss, as ever
        if not names:
            return [], 0
    tempo = current_tempo() if defer is None else None
    if tempo is not None:
        import library   # here rather than at the top: library imports engine
        owned = {n: library.find_track_key(artist, n) for n in names}
        if tempo.mode == "strict":
            names = [n for n in names if owned[n] is None or tempo.fits(owned[n])]   # not owned: a miss, as ever
            if not names:
                return [], 0
        else:
            names = tempo.order(names, owned.get)
    chosen = (names[:pick] if tempo is not None and tempo.mode == "prefer"
              else random.sample(names, min(pick, len(names))))
    if defer is not None:
        # YouTube output: the caller looks every pick up together at the end (much faster)
        defer.extend((artist, tval, suggested_by, session_id) for tval in chosen)
        return [], 0
    prefetch_youtube_ids([(artist, tval) for tval in chosen])
    keys, misses = [], 0
    for track_name in chosen:
        key = find_jriver_key_by_track(artist, track_name)
        if key and skip_keys and str(key) in skip_keys:
            report("    " + t("Already in Playing Now: {track_name}", track_name=track_name))
        elif key:
            report("    " + t("{found_label}: {track_name}", found_label=found_label(True),
                              track_name=owned_name(track_name, key)))
            keys.append(key)
            if found is not None:
                found.append((artist, track_name, key))
        else:
            report("    " + t("{found_label}: {track_name}", found_label=found_label(False), track_name=track_name))
            misses += 1
        session_log(session_id, artist, track_name, suggested_by, found=bool(key), seed=seed)
    return keys, misses


# ---------------------------------------------------------------------------
# Mode 1: Similar Artist Playlist
# ---------------------------------------------------------------------------


# --- Output target: JRiver (default) or YouTube ------------------------------
# With YouTube as the output, the modes run exactly as before, but a track's
# "key" is its YouTube video ID instead of a JRiver file key, and sending the
# playlist opens it in the browser instead of queueing it in JRiver.

YOUTUBE_LOOKUP_WORKERS = 8      # video ID lookups run this many at a time


STREAM_OUTPUTS = {"youtube": "YouTube", "tidal": "Tidal"}


def output_streaming():
    """
    "YouTube" or "Tidal" while a build's tracks go to a streaming service instead of
    JRiver, else None. A voice command's zone beats it, and a Review build matches
    against the library whatever Output says: the service is only where its ticked
    tracks go afterwards (Play on YouTube, Send to Tidal).
    """
    if OUTPUT_OVERRIDE or (REVIEW_MODE and not VOICE_TAKEOVER):
        return None
    return STREAM_OUTPUTS.get(OUTPUT_TARGET)


def output_is_youtube():
    return output_streaming() == "YouTube"


def output_is_tidal():
    return output_streaming() == "Tidal"



def owned_name(title, key):
    """
    A found track as the console names it (Ben, 3 Dec 2026): the title of your copy, not the source's. Where the
    source named another version ("Cooler Heads (Daedelus Remix)" for your album copy), the album too, so the line
    says what will play. As given when nothing was found, or when the playlist goes to YouTube or Tidal.
    """
    if not key or output_streaming():
        return title
    try:
        import library   # here rather than at the top: library imports engine
        row = library.track_row(key) or {}
    except Exception:
        return title
    mine = (row.get("Name") or "").strip()
    if not mine or " ".join(mine.split()).casefold() == " ".join(str(title or "").split()).casefold():
        return title
    album = (row.get("Album") or "").strip()
    return t("{title}, from {album}", title=mine, album=album) if album else mine


def found_label(found):
    """'In library' / 'Not in library' for a checked track, or 'On Tidal' / 'Not on Tidal' (or YouTube)."""
    where = output_streaming()
    if where:
        return t("On {service}", service=where) if found else t("Not on {service}", service=where)
    return t("In library") if found else t("Not in library")


def where_found(your=False):
    """Where a build's tracks are found: 'in library' ('in your library'), or 'on Tidal' / 'on YouTube'."""
    where = output_streaming()
    return t("on {service}", service=where) if where else (t("in your library") if your else t("in library"))

def sending_message(count, detail=""):
    """The log line announcing where a finished playlist is going."""
    detail = t(detail) if detail else ""   # ", most similar first", " (shuffled)", ", in YouTube's order"
    if output_is_youtube():
        return "  " + t("Sending {count} tracks to YouTube{detail}...", count=min(count, YOUTUBE_PLAYLIST_LENGTH),
                        detail=detail)
    if output_is_tidal():
        return "  " + t("Sending {count} tracks to Tidal{detail}...", count=count, detail=detail)
    return "  " + t("Sending {count} tracks{detail}...", count=count, detail=detail)


def _youtube_search_video_id(artist, track):
    """One uncached YouTube Music search. Returns a video ID only when the artist matches."""
    yt = youtube_client()
    if yt is None:
        return None
    try:
        results = yt.search(f"{artist} {track}", filter="songs", limit=5)
    except Exception as e:
        debug(f"YouTube search failed for {artist} - {track}: {e}")
        return None
    best, best_score = None, 0
    for r in results or []:
        if not r.get("videoId"):
            continue
        if not any(_youtube_same_artist(n, artist) for n in _youtube_artist_names(r)):
            continue   # right song, wrong act: a cover is worse than a gap
        score = 2 + (1 if clean_name(r.get("title") or "") == clean_name(track) else 0)
        if score > best_score:
            best, best_score = r, score
    if best and PREFER_OFFICIAL_VIDEOS:
        return _youtube_official_video(yt, best["videoId"], artist, track) or best["videoId"]
    return best["videoId"] if best else None


def _video_title(s):
    """A video title cleaned for matching: clean_name, then any trailing 'Official Video' or 'M/V'."""
    s = clean_name(s)
    return re.sub(r'\s+(official\s+)?(music\s+)?(video|mv|m v)$', '', s).strip()


def _youtube_official_video(yt, song_id, artist, track):
    """
    The official music video for a song, or None. YouTube Music's own song/video
    link first (the counterpart), then a video search for an official video (OMV)
    by the same artist with a matching title. Fan uploads are never used.
    """
    try:
        watch = yt.get_watch_playlist(videoId=song_id, limit=1)
        for tval in (watch or {}).get("tracks", [])[:1]:
            vid = (tval.get("counterpart") or {}).get("videoId")
            if vid:
                return vid
    except Exception as e:
        debug(f"YouTube counterpart lookup failed for {artist} - {track}: {e}")
    try:
        results = yt.search(f"{artist} {track}", filter="videos", limit=5)
    except Exception as e:
        debug(f"YouTube video search failed for {artist} - {track}: {e}")
        return None
    want = _video_title(track)
    for r in results or []:
        if r.get("videoType") != "MUSIC_VIDEO_TYPE_OMV" or not r.get("videoId"):
            continue
        if not any(_youtube_same_artist(n, artist) for n in _youtube_artist_names(r)):
            continue
        if _video_title(r.get("title") or "") == want:
            return r["videoId"]
    return None


def _youtube_id_kind():
    """Cache category: audio and official-video answers are kept apart."""
    return "video_id_omv" if PREFER_OFFICIAL_VIDEOS else "video_id"


def _youtube_id_cache_key(artist, track):
    return f"{artist_key(artist)}|{clean_name(track)}"


def youtube_video_id(artist, track):
    """The YouTube video ID for a track (cached), or None if YouTube has no match by that artist."""
    hit = cached_call("YouTube", _youtube_id_kind(), _youtube_id_cache_key(artist, track),
                      lambda: [vid] if (vid := _youtube_search_video_id(artist, track)) else [])
    return hit[0] if hit else None


def prefetch_youtube_ids(pairs):
    """
    Warms the video ID cache for [(artist, track)] several lookups at a time, so
    the one-by-one lookups that follow are instant. Does nothing unless the
    output is YouTube (or Tidal, which warms its own). The database is only
    touched from the calling thread.
    """
    if output_is_tidal():
        return prefetch_tidal_ids(pairs)
    if not output_is_youtube():
        return
    todo = [(a, tval) for a, tval in dict.fromkeys(pairs)
            if cache_get("YouTube", _youtube_id_kind(), _youtube_id_cache_key(a, tval)) is None]
    if len(todo) < 2 or youtube_client() is None:
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=YOUTUBE_LOOKUP_WORKERS) as pool:
        found = list(pool.map(lambda p: _youtube_search_video_id(*p), todo))
    for (a, tval), vid in zip(todo, found):
        if vid:
            cache_put("YouTube", _youtube_id_kind(), _youtube_id_cache_key(a, tval), [vid])


YOUTUBE_PLAYLIST_MAX = 50   # the most videos one watch_videos link will take


def youtube_ids_for_pairs(pairs):
    """
    Video IDs for [(artist, track)], in the same order (None where YouTube has no
    match by that artist). Cached answers are used first; the rest are looked up
    several at a time, whatever the Output setting. For Discover's playlists.
    """
    ids, todo = {}, []
    for pair in dict.fromkeys(pairs):
        hit = cache_get("YouTube", _youtube_id_kind(), _youtube_id_cache_key(*pair))
        if hit is None:
            todo.append(pair)
        else:
            ids[pair] = hit[0] if hit else None
    if todo and youtube_client() is not None:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=YOUTUBE_LOOKUP_WORKERS) as pool:
            found = list(pool.map(lambda p: _youtube_search_video_id(*p), todo))
        for pair, vid in zip(todo, found):
            cache_put("YouTube", _youtube_id_kind(), _youtube_id_cache_key(*pair), [vid] if vid else [])
            ids[pair] = vid
    return [ids.get(pair) for pair in pairs]


def open_youtube_playlist(video_ids):
    """Opens the IDs as an instant YouTube playlist in the browser. Returns how many went."""
    import webbrowser
    ids = list(dict.fromkeys(v for v in video_ids if v))[:YOUTUBE_PLAYLIST_LENGTH]
    if ids:
        webbrowser.open("https://www.youtube.com/watch_videos?video_ids=" + ",".join(ids))
    return len(ids)


def typed_seed_info(artist, track=""):
    """A seed typed into the Search tab, shaped like get_playing_info() so every mode can use it."""
    return {"Artist": (artist or "").strip(), "Name": (track or "").strip(), "Album": "",
            "PlayingNowPosition": "0", "PlayingNowTracks": "0", "Typed": True}


SIMILAR_NEEDS_TRACK_TEXT = ("YouTube is the only Similar Artists source ticked, and it plays YouTube's "
                            "up next queue for a track, so type a track too. Or tick another source "
                            "on the button's Sources page (Settings > Buttons) to search by artist alone.")


def similar_needs_track():
    """True when Similar Artists can't run from an artist alone: YouTube is its only source."""
    return [s for s in SIMILAR_SOURCES if s in PROVIDERS] == ["youtube"]


def seed_label(seed_info):
    """'Artist - Track', or just 'Artist' for a seed typed without a track."""
    artist, name = seed_info.get("Artist", ""), seed_info.get("Name", "")
    return f"{artist} - {name}" if name else artist


def typed_seed_key(seed_info, seeds, session_id, report=print):
    """
    For a searched (typed) seed: the seed track's library key, so it can open
    the playlist. Logged to the session either way, so a searched track you
    don't own lands in Discover. Returns None for a now-playing seed.
    """
    name = seed_info.get("Name")
    if not seed_info.get("Typed") or not name:
        return None
    last = bool(seed_info.get("LastPlayed"))
    for seed in seeds:
        key = find_jriver_key_by_track(seed, name)
        if key:
            if output_streaming():
                line = (t("Last played track found on {service}, so it opens the playlist.", service=output_streaming())
                        if last else
                        t("Searched track found on {service}, so it opens the playlist.", service=output_streaming()))
            else:
                line = (t("Last played track is in your library, so it opens the playlist.") if last
                        else t("Searched track is in your library, so it opens the playlist."))
            report("  " + line)
            session_log(session_id, seed, name, ["seed"], found=True)
            return key
    if output_streaming():
        line = (t("Last played track wasn't found on {service}, so the playlist starts without it.",
                  service=output_streaming()) if last else
                t("Searched track wasn't found on {service}, so the playlist starts without it.",
                  service=output_streaming()))
    else:
        line = (t("Last played track isn't in your library, so the playlist starts without it.") if last
                else t("Searched track isn't in your library, so the playlist starts without it."))
    report("  " + line)
    session_log(session_id, seeds[0], name, ["seed"], found=False)
    return None


def stop_zone(zone):
    """The Now Playing row's Stop: stops a zone. In multiroom the follower sees the Sonos stop and stops the Speakers."""
    requests.get(f"{JRIVER_BASE}/Playback/Stop", params={"Zone": zone}, auth=AUTH, timeout=10)


def clear_playing_now(zone):
    """The Now Playing row's Clear Playing Now: empties a stopped zone's list, in one call."""
    requests.get(f"{JRIVER_BASE}/Playback/ClearPlaylist", params={"Zone": zone}, auth=AUTH, timeout=10)


def skip_track(zone):
    """
    The Now Playing row's Skip Track: the next track in the zone's list. Counted as a skip in 24bit7's own JRiver
    field, as a voice skip is, so the Skipped Tracks filter sees it (DECISIONS, 9 Nov 2026). Returns the key skipped.
    """
    key = None
    try:
        r = requests.get(f"{JRIVER_BASE}/Playback/Info", params={"Zone": zone}, auth=AUTH, timeout=10)
        key = {i.get("Name"): (i.text or "") for i in _jriver_xml(r).findall("Item")}.get("FileKey")
    except Exception as e:
        debug(f"Skip Track couldn't read the track ({e})")
    requests.get(f"{JRIVER_BASE}/Playback/Next", params={"Zone": zone}, auth=AUTH, timeout=10)
    if key and key != "-1":
        record_voice_skip(key)
    return key


def jriver_is_stopped(zone=ACTIVE_ZONE, paused_too=False):
    """True only when the zone clearly reports it is stopped (or, with paused_too, paused).
    Any doubt counts as 'not stopped'."""
    try:
        r = requests.get(f"{JRIVER_BASE}/Playback/Info", params={"Zone": zone}, auth=AUTH)
        for item in ET.fromstring(xml_safe(r.text)).findall("Item"):
            if item.get("Name") == "State":
                return (item.text or "").strip() in (("0", "1") if paused_too else ("0",))
    except Exception:
        pass
    return False



# --- voice takeover ----------------------------------------------------------
# A voice build treats a paused zone as free (after "Alexa, stop" the Sonos is
# paused, not stopped), and a newer voice command for the same zone stops the
# older build. The Play tab is unaffected: both flags are only set by voice.py.

VOICE_TAKEOVER = False   # True while a voice build runs
VOICE_WAIT = False       # True while it runs with New Playlists set to After this track
MIX_ROWS = None          # the Play tab's added playlists for this build; None for voice, shortcuts, non-stop
MIX_KEEP = set()         # keys from those playlists: the hidden-track check leaves them alone
REVIEW_MODE = False      # True while an app build runs as Review: tracks are collected, JRiver is left alone
REVIEW_KEYS = []         # the tracks a Review build found, in order, for the Review view
REVIEW_ZONE = None       # the zone they'd go to (the Output zone)
TOP_UP = False           # True while an app build runs as a Top-Up (the More Options row, Ben, 5 Nov 2026)
REVIEW_HAVE = None       # a Top-Up in Review: what the zone's Playing Now already holds, read once per build
REVIEW_SINCE = 0         # the last session before this Review build: its own come after (Review's Found By)


def review_reset():
    """Called as a Review build starts: an empty list, and nothing in JRiver touched."""
    globals()["REVIEW_KEYS"] = []
    globals()["REVIEW_ZONE"] = None
    globals()["REVIEW_HAVE"] = None
    try:
        globals()["REVIEW_SINCE"] = db().execute("SELECT COALESCE(MAX(id), 0) FROM sessions").fetchone()[0]
    except Exception:
        globals()["REVIEW_SINCE"] = 0


def top_up_merge(keys, zone, more=False):
    """
    Top-Up (Ben, 5 Nov 2026): a playlist goes into what's left of a zone's Playing Now instead of
    replacing it. The playing track and everything before it stay as they are. The unplayed rest and
    the new tracks (none already anywhere in Playing Now) are shuffled together with the usual artist
    spread and queued after the playing track. more: a later part of the same build (a mix's next
    config, a Drift round). Returns (the console line, the merged queue).
    """
    keys = [str(k) for k in keys if k]
    info = get_playing_info(zone) or {}
    try:
        pos = int(info["PlayingNowPosition"])
        count = int(info["PlayingNowTracks"])
    except (KeyError, ValueError, TypeError):
        queue_tracks(keys, zone)
        return t("Top-Up: couldn't read where {zone} is in its Playing Now, so the tracks went on the end.",
                 zone=zone_label(zone)), keys
    rows = playing_now_rows(zone)
    have = {str(r.get("Key")) for r in rows}
    new = []
    for k in keys:
        if k not in have and k not in new:
            new.append(k)
    already = len(set(keys)) - len(new)
    rest = [str(r.get("Key")) for r in rows[pos + 1:]]
    label = zone_label(zone)
    if not new:
        return t("Top-Up: every track found is already in Playing Now in {zone}, so nothing changed.", zone=label), rest
    merged = rest + new
    random.shuffle(merged)
    current = str(rows[pos].get("Key")) if 0 <= pos < len(rows) else None
    merged = spread_artists(merged, after=current)
    for idx in range(count - 1, pos, -1):   # from the end backwards, so the positions stay right
        remove_from_playing_now(idx, zone)
        time.sleep(0.05)
    queue_tracks(merged, zone)
    tracks = tn("{count} new track", "{count} new tracks", len(new))
    if more:
        return t("Top-Up: another {tracks} shuffled in.", tracks=tracks), merged
    if not rest:
        line = t("Top-Up: {tracks} added after the track playing in {zone}.", tracks=tracks, zone=label)
    else:
        line = t("Top-Up: {tracks} joined the {left} still to play in {zone}, shuffled together.",
                 tracks=tracks, left=len(rest), zone=label)
    if already:
        line += " " + tn("{count} was already there.", "{count} were already there.", already)
    return line + " " + t("The track playing carries on."), merged
    globals()["REVIEW_ROWS"] = []


REVIEW_ROWS = []         # the Review list's rows, made from REVIEW_KEYS when the build finishes


def review_rows(keys):
    """The Review list's rows: artist, title, album, length and BPM for each track, from the library."""
    import library   # here rather than at the top: it imports engine
    try:
        library.ensure_loaded()
    except Exception:
        pass
    rows = []
    for k in keys:
        row = library.track_row(k) or {}
        try:
            seconds = float(row.get("Duration") or 0)
        except ValueError:
            seconds = 0
        bpm = (row.get("BPM") or "").strip()
        try:
            bpm = str(round(float(bpm))) if bpm and float(bpm) > 0 else ""
        except ValueError:
            bpm = ""
        rows.append({"key": str(k), "artist": row.get("Artist", ""), "title": row.get("Name", "") or f"Track {k}",
                     "album": row.get("Album", ""), "seconds": seconds, "bpm": bpm})
    try:
        why = review_why(rows)
    except Exception:
        why = {}
    for r in rows:
        r["why"], r["why_more"] = why.get(r["key"], ("", ""))
    return rows


FEATURE_SOURCES = ("Embellish", "Radio", "Blend")   # what those features log as Sources, in place of a source


def _why(sources, seed, artist, session, mode, track=""):
    """(short, sentence) for one found track: the Found By column and its note. session: (seed artist, track)."""
    s_artist, s_track = session
    seed = seed or (f"{s_artist} - {s_track}" if s_artist and s_track else (s_artist or s_track or ""))
    if sources == "seed" and track and s_track and clean_name(track) == clean_name(s_track):
        return "Seed", t("The track you started from.")
    if sources == "seed":
        return t("Seed artist"), t("One of {artist}'s own top tracks: the seed's artist.", artist=artist)
    if sources == "Deep Cuts":
        return "Deep Cuts", t("Deep Cuts: one you've played least, from the genre most of the playlist shares.")
    if sources == "AI":
        if mode == "vibe" and s_track:
            return t("AI"), t("The AI's pick for {vibe}.", vibe=s_track)
        return t("AI"), t("The AI's pick.")
    if sources in FEATURE_SOURCES:
        return sources, t("Added by {feature}, from artists like the ones in {name}.", feature=sources,
                          name=s_track or seed)
    if mode == "top_tracks" or (mode == "radio" and seed and artist_key(seed) == artist_key(artist)):
        return sources, t("One of {artist}'s top tracks on {sources}.", artist=artist, sources=sources)   # a pillar's own
    if mode in ("similar_tracks",) and seed:
        return sources, t("{sources} named it as like {seed}.", sources=sources, seed=seed)
    if seed:
        return sources, t("{sources} named {artist} as like {seed}.", sources=sources, artist=artist, seed=seed)
    return sources, t("Found by {sources}.", sources=sources)


def review_why(rows, since=None):
    """
    Review's Found By (12 Nov 2026): {key: (short, sentence)}, which sources named each track in this build and
    from what seed, read back from what Discover recorded for the build's own sessions. A track matched by key,
    or by its artist and title when Skip Recent picked another copy you own; the first record wins.
    """
    import library
    since = REVIEW_SINCE if since is None else since
    found = db().execute(
        "SELECT d.artist, d.track, d.sources, d.seed, s.seed_artist, s.seed_track, s.mode FROM discoveries d "
        "JOIN sessions s ON s.id = d.session_id WHERE d.session_id > ? AND d.found = 1 ORDER BY d.id",
        (since,)).fetchall()
    by_key, by_name = {}, {}
    for artist, track, sources, seed, s_artist, s_track, mode in found:
        why = _why(sources or "", seed, artist, (s_artist or "", s_track or ""), mode, track)
        by_name.setdefault((library.norm(artist), library.norm(track)), why)
        key = library.find_track_key(artist, track)
        if key:
            by_key.setdefault(str(key), why)
    out = {}
    for r in rows:
        why = by_key.get(r["key"]) or by_name.get((library.norm(r.get("artist", "")), library.norm(r.get("title", ""))))
        if why:
            out[r["key"]] = why
    return out


REVIEW_ACTIONS = {
    "next": "Add as Up Next",
    "end": "Add to End",
    "finish": "Finish This Song, Load as New",
    "stop": "Stop Song, Play Now",
}


def review_send(keys, how, zone):
    """
    Sends the ticked Review tracks to a zone, in tick order. how:
      next    after the current song, then the rest of Playing Now carries on
      end     after everything already in Playing Now
      finish  the current song finishes, then Playing Now holds only these
      stop    the current song stops and these play now; Playing Now holds only these
      topup   shuffled in with what's left of Playing Now (a Top-Up build); a stopped zone loads them as new
    A stopped zone: the Adds just add; both Load as New choices start these playing.
    Returns the console line.
    """
    keys = [str(k) for k in keys if k]
    if not keys:
        return t("Review: nothing ticked, so nothing sent.")
    label = zone_label(zone)
    n = tn("{count} track", "{count} tracks", len(keys))
    if how == "next":
        requests.get(f"{JRIVER_BASE}/Playback/PlayByKey",
                     params={"Key": ",".join(keys), "Location": "Next", "Zone": zone}, auth=AUTH, timeout=10)
        return t("Review: {tracks} added as Up Next in {zone}.", tracks=n, zone=label)
    if how == "end":
        queue_tracks(keys, zone)
        return t("Review: {tracks} added to the end of Playing Now in {zone}.", tracks=n, zone=label)
    was_playing = not jriver_is_stopped(zone)
    if how == "topup" and was_playing:
        return "Review: " + top_up_merge(keys, zone)[0]
    if how == "topup":
        how = "stop"
    if was_playing and how == "finish":
        clear_around_current(zone)
        queue_tracks(keys, zone)
        return t("Review: {tracks} loaded as new in {zone}, after the song playing now.", tracks=n, zone=label)
    if was_playing:   # Stop Song: stop, empty Playing Now, then load and play as a stopped zone does
        requests.get(f"{JRIVER_BASE}/Playback/Stop", params={"Zone": zone}, auth=AUTH, timeout=10)
        clear_around_current(zone)
        remove_from_playing_now(0, zone)   # the song that was playing
    requests.get(f"{JRIVER_BASE}/Playback/PlayByKey",
                 params={"Key": ",".join(keys), "Zone": zone}, auth=AUTH, timeout=10)
    if was_playing:
        return t("Review: song stopped, {tracks} playing now in {zone}.", tracks=n, zone=label)
    return t("Review: {tracks} loaded as new in {zone}, playing now.", tracks=n, zone=label)


def playlist_exists(name):
    """True when JRiver already has a playlist (not a smartlist) with this name or path."""
    try:
        r = requests.get(f"{JRIVER_BASE}/Playlists/List", auth=AUTH, timeout=10)
        for item in ET.fromstring(xml_safe(r.text)).findall(".//Item"):
            f = {x.get("Name"): (x.text or "") for x in item.findall("Field")}
            if f.get("Type") == "Playlist" and name.lower() in (f.get("Name", "").lower(), f.get("Path", "").lower()):
                return True
    except Exception:
        pass
    return False


class ReviewProblem(Exception):
    """A Review action that went wrong in a way worth explaining. Its text is the whole console line."""


def review_save(keys, name):
    """Saves the ticked Review tracks, in tick order, as a JRiver playlist. Replaces one of that name."""
    keys = [str(k) for k in keys if k]
    r = requests.get(f"{JRIVER_BASE}/Playlists/Add",
                     params={"Type": "Playlist", "Path": name, "CreateMode": "Overwrite"}, auth=AUTH, timeout=10)
    pid = ""
    try:
        pid = next((i.text or "").strip() for i in ET.fromstring(xml_safe(r.text)).findall("Item")
                   if i.get("Name") == "PlaylistID")
    except (ET.ParseError, StopIteration):
        pass
    if not pid:
        raise RuntimeError("JRiver didn't create the playlist")
    r = requests.get(f"{JRIVER_BASE}/Playlist/AddFiles",
                     params={"PlaylistType": "ID", "Playlist": pid, "Keys": ",".join(keys)}, auth=AUTH, timeout=10)
    if not r.ok:   # the playlist is already made, so it's left empty: say so plainly, not with the whole address
        debug(f"Playlist/AddFiles for playlist {pid}: {r.status_code} {r.text[:200]}")
        # Helmut, 20 Oct 2026: JRiver 36.0.47 with no login at all made the playlist but refused the tracks
        hint = (" JRiver wouldn't add them without a login: set a username and password in JRiver "
                "(Tools > Options > Media Network > Authentication), then enter them in Settings > Keys."
                if r.status_code == 401 else "")
        raise ReviewProblem(f"Problem: JRiver made the playlist \"{name}\" but wouldn't add the tracks "
                            f"(error {r.status_code}), so it's empty.{hint}")
    return t('Review: {tracks} saved as the JRiver playlist "{name}".', tracks=tn("{count} track", "{count} tracks",
                                                                                len(keys)), name=name)


def review_preview(key, zone):
    """Plays one Review track in the preview zone. Its Playing Now holds just that track."""
    r = requests.get(f"{JRIVER_BASE}/Playback/PlayByKey", params={"Key": str(key), "Zone": zone},
                     auth=AUTH, timeout=10)
    r.raise_for_status()


def review_preview_stop(zone):
    """Stops the preview zone."""
    if zone is not None:
        requests.get(f"{JRIVER_BASE}/Playback/Stop", params={"Zone": zone}, auth=AUTH, timeout=10)
MIX_FAST_KEY = None      # an Add before playlist's first track, started by fast start
MIX_NOTED = False        # the "left out on YouTube" note has been logged this build
CANCEL_CHECK = None      # set by voice.py: returns True once a newer command has taken over
CANCEL_REQUESTED = threading.Event()   # set by the console's Cancel while a build runs
SENT_ANY = False         # this build has sent tracks to JRiver or YouTube (for the Cancelled line)
SAVE_NAME = None         # Save Playlist's name for this build, where the build knows better (embellish.py)
BUILD_SENT = []          # the tracks this build sent to a JRiver zone, in order (Recent Playlists, 9 Dec 2026)
SAVE_ONLY = False        # the phone remote's Save Playlist to JRiver: the build plays nowhere, its tracks are kept
                         # in BUILD_SENT for recent.save (sprint item 10)


def note_sent(keys):
    """Adds a build's tracks to BUILD_SENT, each once. Non-stop's rounds aren't the build, so they're left out."""
    if NONSTOP_APPEND:
        return
    have = set(BUILD_SENT)
    for k in keys:
        k = str(k)
        if k and k not in have:
            BUILD_SENT.append(k)
            have.add(k)


def save_name():
    """Save Playlist's suggested name: the build's own, or "<seed artist> Mix", or the seed's name."""
    if SAVE_NAME:
        return SAVE_NAME
    row = None
    try:
        if CURRENT_SESSION is not None:
            row = db().execute("SELECT seed_artist, seed_track FROM sessions WHERE id=?",
                               (CURRENT_SESSION,)).fetchone()
    except Exception:
        row = None
    artist = (split_values(row[0]) or [row[0]])[0] if row and row[0] else ""
    if artist:
        return t("{artist} Mix", artist=artist)
    if row and row[1]:
        return row[1]
    return t("24bit7 Mix")


class BuildCancelled(BaseException):
    """A newer voice command took over, or Cancel was pressed. BaseException so no 'except Exception'
    swallows it."""


def check_cancelled():
    if CANCEL_REQUESTED.is_set() or (CANCEL_CHECK is not None and CANCEL_CHECK()):
        raise BuildCancelled()


def cancel_message():
    """The console's last line for a cancelled build: what, if anything, had already gone out."""
    if REVIEW_MODE and not VOICE_TAKEOVER:
        return t("Cancelled: nothing was sent, and this Review list was dropped.")
    if SENT_ANY and LAST_OUTPUT:
        return t("Cancelled: the tracks already sent to {zone} stay there. Nothing more was added.", zone=LAST_OUTPUT)
    if LAST_OUTPUT:
        return t("Cancelled: the first track was already playing in {zone}, so it carries on. Nothing else was sent.",
                 zone=LAST_OUTPUT)
    return t("Cancelled: nothing was sent to JRiver.")


def zone_state(zone=ACTIVE_ZONE):
    """JRiver's playback state for a zone: 0 stopped, 1 paused, 2 playing, 3 waiting; None if unknown."""
    try:
        r = requests.get(f"{JRIVER_BASE}/Playback/Info", params={"Zone": zone}, auth=AUTH, timeout=10)
        for item in ET.fromstring(xml_safe(r.text)).findall("Item"):
            if item.get("Name") == "State":
                return int((item.text or "").strip())
    except Exception:
        pass
    return None


def zone_is_free(zone=ACTIVE_ZONE):
    """Stopped or paused. A paused zone counts as free for the Play tab too (26 Nov 2026: the Sonos
    left paused by a stuck flash briefing queued a Search build behind the paused track, with
    nothing pressing play). A voice build takes the zone over, whatever JRiver reports (after
    "Alexa, stop" the Sonos is paused but JRiver can still say playing), unless New Playlists is
    After this track: then only a stopped or paused zone is free, and a playing one is queued after its track."""
    if not VOICE_TAKEOVER:
        return jriver_is_stopped(zone, paused_too=True)
    if VOICE_WAIT:   # After this track: a playing zone keeps its track, and the playlist follows it
        return jriver_is_stopped(zone, paused_too=True)
    return True


def output_zone(seed_info=None, zone_name=None, report=print):
    """
    The JRiver zone a playlist goes to, as a zone ID. zone_name (for voice
    commands) beats the Output setting. "Same zone" follows the seed: the
    Now Playing zone for a now-playing seed, the active zone for a typed one,
    and the Now Playing tab's zone for a run with no seed (Vibe). Returns None,
    after a log line, when a named zone can't be found.
    """
    name = zone_name or OUTPUT_OVERRIDE or (OUTPUT_TARGET[5:] if OUTPUT_TARGET.startswith("zone:") else
                                            MULTIROOM_LEADER if OUTPUT_TARGET == "multiroom" else None)
    if name:
        zid = zone_id(name)
        if zid is None:
            report(t("Problem: the output zone '{name}' isn't in JRiver, so nothing was sent. Pick another under Output.", name=name))
        return zid
    if seed_info and seed_info.get("Typed"):
        # a last-played seed (Playing Now was empty) goes back to the zone it was read for
        return seed_info.get("ZoneID") or zone_id()
    if seed_info and seed_info.get("ZoneID"):
        return seed_info["ZoneID"]
    zid = seed_zone()
    if zid is None:
        report(t("Problem: the Now Playing zone isn't in JRiver, so nothing was sent. Pick another under Zone."))
        return None
    return zone_id() if zid == ACTIVE_ZONE else zid


def closer_setting(group=None):
    """(mode, minutes) of Hidden Tracks for a Play option: group, else the build in progress, else Artist's Top
    Tracks."""
    return LONG_CLOSERS.get(group or NONSTOP_CONTEXT.get("kind") or "top", (SKIP_LONG_CLOSERS, LONG_CLOSER_MINUTES))


def closers_on(group=None):
    """Hidden Tracks is on (Listen for Them or Over Minutes) for a Play option."""
    return closer_setting(group)[0] != "off"


def listening(group=None):
    """Hidden Tracks is Listen for Them: long closers are scanned and cut where their silence starts (hidden.py)."""
    return closer_setting(group)[0] == "listen"


def closer_out(key, group=None):
    """
    (closer, why) for a track Hidden Tracks leaves out, else (closer or None, None). Listen for Them leaves out
    only a closer whose file can't be checked (DSD, APE, WavPack, or out of reach); Over Minutes leaves out every
    album closer longer than its minutes, as 24bit7 did before 1.37.0.
    """
    mode, minutes = closer_setting(group)
    if mode == "off":
        return None, None
    if mode == "minutes":
        import library   # here rather than at the top: library imports engine
        closer = library.closer_info(key)
        if closer and closer[0] > minutes * 60:
            return closer, t("over {n} minutes long", n=minutes)
        return closer, None
    closer = hidden.is_candidate(key)
    return closer, (hidden.leave_out(key) if closer else None)


def drop_long_closers(keys, keep=(), report=print, group=None):
    """
    The hidden-track check (a playlist's Hidden Tracks). Listen for Them: an album closer
    over five minutes is scanned for a hidden track and plays, cut off where its silence
    starts (hidden.py, 13 Nov 2026); only one whose file can't be checked (DSD, APE,
    WavPack, or out of reach) is left out (System Of A Down's "Aerials" is 6:11 with one,
    3:55 without). Over Minutes: every closer longer than the minutes is left out, as
    before. keep: keys never dropped, i.e. the seed track. Each skip is logged.
    """
    if not closers_on(group) or not keys:
        return keys
    try:
        import library   # here rather than at the top: library imports engine
        library.ensure_loaded()
    except Exception as e:
        report("  " + t("Note: the hidden track check didn't run, as the library couldn't be read ({e}).", e=e))
        return keys
    keep = {str(k) for k in keep if k}
    kept = []
    for key in keys:
        closer, why = closer_out(key, group) if str(key) not in keep else (None, None)
        if why:
            seconds, name, artist = closer
            report("  " + t("Skipped {name} by {artist}: last on its album, and {why}.", name=name, artist=artist, why=why))
            globals()["CLOSERS_DROPPED"] = CLOSERS_DROPPED + 1
            continue
        kept.append(key)
    return kept


_DROPPED_SAID = None   # the build (BUILD_STARTED) that has had its "Output is set to..." note


def _say_output_dropped(zone, zone_name, report):
    """
    Output asks for Multiroom, YouTube or Tidal while that isn't switched on, so the playlist went where Same zone
    sends it. Said once a build, never silently (10 Nov 2026). A voice command's own zone and a Non-stop top-up
    don't go by Output, so they say nothing.
    """
    global _DROPPED_SAID
    if not OUTPUT_DROPPED or zone_name or OUTPUT_OVERRIDE or NONSTOP_APPEND:
        return
    if BUILD_STARTED is not None and BUILD_STARTED == _DROPPED_SAID:
        return
    _DROPPED_SAID = BUILD_STARTED
    if OUTPUT_DROPPED == "multiroom":
        report("  " + t("Note: Output is set to Multiroom, but Multiroom isn't switched on (Settings > Other > "
                        "Multiroom), so this went to {zone}.", zone=zone_label(zone)))
    else:
        report("  " + t("Note: Output is set to {name}, but {name} isn't ticked under Settings > Other > Additional "
                        "Outputs, so this went to {zone}.", name=STREAM_OUTPUTS[OUTPUT_DROPPED], zone=zone_label(zone)))


def send_to_jriver(keys, typed=False, seed_info=None, report=print, zone_name=None, append=False,
                   closer_group=None):
    """
    Sends a finished playlist to the output zone, or opens it on YouTube.
      - A stopped zone gets the playlist as its new Playing Now, and it starts.
      - A busy zone keeps its current track; the playlist is queued after it.
      - A now-playing seed sent to a different zone: the seed track opens the
        playlist there.
      - append=True (after a fast start, or a Drift round): the tracks go on the
        end of Playing Now and nothing already there is touched.
    One function for the Play tab and, later, voice commands (zone_name).
    """
    global LAST_OUTPUT
    check_cancelled()
    if SAVE_ONLY:   # the phone's Save Playlist to JRiver: nothing plays, the tracks are kept for recent.save
        keys = drop_long_closers([str(k) for k in keys], keep=[str((seed_info or {}).get("FileKey") or "")],
                                 report=report, group=closer_group)
        if COMBINE_TRACE is not None:
            seen = {k for _, ks in COMBINE_TRACE for k in ks}
            keys = [k for k in keys if k not in seen]
            COMBINE_TRACE.append((COMBINE_INDEX, keys))
        note_sent(keys)
        return
    if COMBINE_TRACE is not None and output_streaming() and not zone_name and not append:
        # a mix goes to YouTube or Tidal once, woven, when every config has built (combine_finish)
        seen = {k for _, ks in COMBINE_TRACE for k in ks}
        COMBINE_TRACE.append((COMBINE_INDEX, [str(k) for k in keys if str(k) not in seen]))
        return
    if output_streaming() and not zone_name:   # JRiver is left completely alone
        LAST_OUTPUT = output_streaming()
        if keys and not append:
            if LAST_OUTPUT == "Tidal":
                send_to_tidal(keys, seed_info, report)
            else:
                open_youtube_playlist(keys)
                globals()["SENT_ANY"] = True
        return
    if seed_info is not None:
        typed = bool(seed_info.get("Typed"))
    zone = output_zone(seed_info, zone_name, report)
    if zone is None:
        return
    _say_output_dropped(zone, zone_name, report)
    LAST_OUTPUT = zone_label(zone)
    globals()["LAST_OUTPUT_ID"] = zone
    globals()["SENT_ANY"] = True
    keys = [str(k) for k in keys]
    seed_key = str((seed_info or {}).get("FileKey") or "")
    keys = drop_long_closers(keys, keep=[seed_key, *MIX_KEEP], report=report, group=closer_group)
    if listening(closer_group):   # its long closers watched in this zone, their hidden tracks cut off
        hidden.sent(zone, [k for k in keys if k not in MIX_KEEP], append=append or COMBINE_TRACE is not None,
                    report=report)
    if COMBINE_TRACE is not None:   # a mix: each config's tracks noted, none sent twice, later configs add to the first's
        seen = {k for _, ks in COMBINE_TRACE for k in ks}
        keys = [k for k in keys if k not in seen]
        COMBINE_TRACE.append((COMBINE_INDEX, keys))
        if COMBINE_INDEX > 0:
            append = True
    if REVIEW_MODE and not VOICE_TAKEOVER and not NONSTOP_APPEND:   # Review: collect, send nothing
        globals()["REVIEW_ZONE"] = zone
        if TOP_UP:   # a Top-Up lists only what isn't in Playing Now already
            if REVIEW_HAVE is None:
                globals()["REVIEW_HAVE"] = {str(r.get("Key")) for r in playing_now_rows(zone)}
            keys = [k for k in keys if k not in REVIEW_HAVE]
        for k in keys:
            if k not in REVIEW_KEYS:
                REVIEW_KEYS.append(k)
        return
    if NONSTOP_APPEND:   # a non-stop top-up only ever adds, and never repeats what the zone already had
        sent = nonstop_sent(zone)
        fresh_keys = [k for k in keys if k not in sent]
        if keys and not fresh_keys:
            report("  " + t("Note: nothing new to add, as every track found had already been sent to this zone."))
        keys, append = fresh_keys, True
        rows = playing_now_rows(zone) if keys else []
        if rows:   # no two in a row across the join with what the zone already has
            keys = spread_artists(keys, after=rows[-1].get("Key"))
        held = nonstop_held(zone) if keys else None
        if held:
            with _nonstop_lock:
                entry = NONSTOP_ZONES.get(zone)
                if entry:
                    entry["fired"] = None   # pressing play on the last track again lets Non-stop try again
            report("  " + (t("Non-stop: {zone} was paused, so nothing was added.", zone=zone_label(zone)) if held == "paused"
                           else t("Non-stop: {zone} was stopped, so nothing was added.", zone=zone_label(zone))))
            return
    if TOP_UP and not NONSTOP_APPEND and not VOICE_TAKEOVER:
        if not jriver_is_stopped(zone):
            if not keys:
                return
            line, merged = top_up_merge(keys, zone, more=append)
            report("  " + line)
            note_sent(keys)
            # the whole queue counts as sent, so Non-stop follows on from it and repeats none of it
            nonstop_record(zone, [r.get("Key") for r in playing_now_rows(zone)] or merged, append)
            return
        if not append:
            report("  " + t("Top-Up: {zone} was stopped, so the playlist plays as usual.", zone=zone_label(zone)))
    nonstop_record(zone, keys, append)
    note_sent(keys)
    if append:
        if keys:
            queue_tracks(keys, zone)
            debug(f"Added {len(keys)} track{'' if len(keys) == 1 else 's'} to {zone_label(zone)}")
            _multiroom_sent(zone)
        return
    seed_zone_id = (seed_info or {}).get("ZoneID")
    if seed_info and not typed and seed_key and seed_zone_id and seed_zone_id != zone:
        keys = [seed_key] + [k for k in keys if k != seed_key]
        report("  " + t("Seed track opens the playlist, as it's going to a different zone."))
    if not keys:
        return
    if zone_is_free(zone):
        if VOICE_TAKEOVER:
            debug(f"Voice command: the playlist takes over {zone_label(zone)} now")
        else:
            debug(f"{zone_label(zone)} was stopped or paused, so the playlist starts there now")
        requests.get(f"{JRIVER_BASE}/Playback/PlayByKey",
                     params={"Key": ",".join(keys), "Zone": zone}, auth=AUTH)
        _multiroom_sent(zone)
        return
    report("  " + t("Queued in {zone_label} after the current track.", zone_label=zone_label(zone)))
    clear_around_current(zone)
    queue_tracks(keys, zone)
    _multiroom_sent(zone)


SEED_ARTIST_SHARE = 0.25   # the seed artist's share of a YouTube queue playlist
SEED_ARTIST_FLOOR = 3      # but never fewer than this many of their tracks


def cap_seed_artist(keys, seed_artist_keys, first_key=None):
    """
    Keeps the seed artist to about SEED_ARTIST_SHARE of a YouTube queue playlist.
    YouTube weaves the seed artist through roughly every fourth track; a library
    check strips out the other artists' tracks you don't own but keeps all of
    the seed artist's, which tips the balance. The kept tracks are spread evenly
    so they stay woven through. A searched seed track (first_key) counts towards
    the share and is never dropped. Returns (keys, number dropped).
    """
    others = len(keys) - len(seed_artist_keys) - (1 if first_key else 0)
    if others <= 0 or not seed_artist_keys:
        return keys, 0
    allowed = max(SEED_ARTIST_FLOOR, round(others * SEED_ARTIST_SHARE / (1 - SEED_ARTIST_SHARE)))
    allowed = max(1, allowed - (1 if first_key else 0))
    if len(seed_artist_keys) <= allowed:
        return keys, 0
    step = len(seed_artist_keys) / allowed
    kept = {seed_artist_keys[int(i * step)] for i in range(allowed)}
    drop = set(seed_artist_keys) - kept
    return [k for k in keys if k not in drop], len(drop)


def resolve_deferred_picks(deferred, report=print, found=None):
    """
    YouTube or Tidal output: looks up every pick collected during a Similar Artists run
    in one parallel burst, then reports and logs them in the order they were
    picked. deferred is [(artist, track, suggested_by, session_id)].
    Returns the video or track IDs found.
    """
    prefetch_youtube_ids([(artist, track) for artist, track, _, _ in deferred])
    keys = []
    for artist, track, suggested_by, session_id in deferred:
        key = find_jriver_key_by_track(artist, track)   # a cache hit after the prefetch
        where = output_streaming() or "YouTube"
        report("    " + (t("On {service}: {artist} - {track}", service=where, artist=artist, track=track) if key
                             else t("Not on {service}: {artist} - {track}", service=where, artist=artist, track=track)))
        session_log(session_id, artist, track, suggested_by, found=bool(key))
        if key and key not in keys:
            keys.append(key)
            if found is not None:
                found.append((artist, track, key))
    return keys


def create_youtube_queue_playlist(seed_info, seeds, report=print):
    """
    YouTube ticked on its own: plays YouTube Music's up next queue as is.
    Each track is looked up in the library and the hits are queued in
    YouTube's order, with no artist blend, top tracks, shuffle or trimming.
    The seed artist's other songs stay in (YouTube weaves them through on
    purpose); only the playing track is skipped. Hits and misses are logged
    to Discover under their own session type.
    """
    track = seed_info.get("Name")
    report("  " + t("YouTube is the only source ticked: playing its up next queue as is."))
    session_id = session_start("youtube_queue", seed_info, "YouTube")
    first_key = typed_seed_key(seed_info, seeds, session_id, report)

    pairs = []
    for seed in seeds:
        pairs = youtube_up_next(seed, track)
        if pairs:
            break
    if not pairs:
        report("  " + t("Problem: YouTube returned no up next queue for this track."))
        session_finish(session_id, send_mix_only(None, seed_info, report), report=report)
        return

    prefetch_youtube_ids([(canonicalise_conjunction(p[0]), p[1]) for p in pairs
                          if isinstance(p, (list, tuple)) and len(p) == 2])
    playing = clean_name(track or "")
    keys, seen = ([first_key] if first_key else []), set()
    seed_artist_keys = []   # the seed artist's hits, so they can be kept in proportion
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        raw_artist, title = pair
        if raw_artist.strip().lower() in YOUTUBE_SKIP_ARTISTS:
            continue
        artist = canonicalise_conjunction(raw_artist)
        ident = (artist_key(artist), clean_name(title))
        if ident in seen:
            continue
        seen.add(ident)
        if clean_name(title) == playing and any(_youtube_same_artist(raw_artist, s) for s in seeds):
            continue   # another version of the track that's playing
        key = find_jriver_key_by_track(artist, title)
        if key and key not in keys:
            keys.append(key)
            if any(_youtube_same_artist(raw_artist, s) for s in seeds):
                seed_artist_keys.append(key)
        report("    " + t("{found_label}: {artist} - {title}", found_label=found_label(bool(key)), artist=artist,
                          title=owned_name(title, key)))
        session_log(session_id, artist, title, ["YouTube"], found=bool(key))

    keys, dropped = cap_seed_artist(keys, seed_artist_keys, first_key)
    if dropped:
        report("  " + t("Seed artist kept to about a quarter of the playlist ({dropped} of their tracks left out).", dropped=dropped))
    queued = 0
    keys = spread_artists(keys, keep=first_key)
    if mix_active():
        if not keys:
            report(t("Problem: nothing suggested is {where_found}.", where_found=where_found(True)))
        keys = combine_with_mix(keys, report)
    mix_skipped(report)
    if keys:
        report(sending_message(len(keys), N_(", in YouTube's order")))
        send_to_jriver(keys, seed_info=seed_info, report=report)
        queued = len(keys)
        debug("Queue refreshed")
    else:
        report(t("Problem: nothing suggested is {where_found}.", where_found=where_found(True)))
        queued = if_all_else_fails("artists", seed_info, report)
    session_finish(session_id, queued, sources="YouTube (up next queue)", report=report)


# ---------------------------------------------------------------------------
# Moderator (Play tab Off/Relaxed/Balanced/Strict; per device in Settings > Sources)
# ---------------------------------------------------------------------------

MODERATOR_MODEL = AI_MODELS["anthropic"][1]   # the quick model: one call per playlist (and per Drift round)
MODERATOR_CAP = {"relaxed": 0.2, "balanced": 0.4, "strict": 1.0}     # most of the tracks checked that can go
MODERATOR_EXTRA = {"relaxed": 0.2, "balanced": 0.4, "strict": 0.5}   # extra found up front, to replace removals

MODERATOR_RULES = {
    "relaxed": ("The playlist should feel like one continuous listening session. Small shifts\n"
                "in energy are fine and give a playlist shape. A track is a problem only if it\n"
                "would jolt a listener out of the mood the seed set. Only flag a track when you\n"
                "are confident it clashes. If unsure, keep it."),
    "balanced": ("The playlist should feel like one continuous listening session that stays\n"
                 "close to the seed. Flag any track that would noticeably shift the tone, energy\n"
                 "or mood away from the seed, even if it wouldn't jolt a listener outright: a\n"
                 "loud, driving track after a gentle seed, or a slow, reflective one after an\n"
                 "upbeat seed, should go. If unsure, keep it."),
    "strict": ("Keep only tracks that sit close to the seed in tone, energy and mood. Flag any\n"
               "track that differs noticeably on any one of the three, however good it is. A\n"
               "shorter playlist that holds together is better than a longer one that wanders.\n"
               "If a track is borderline on all three, keep it."),
}

MODERATOR_PROMPT = """You are a playlist moderator for a personal music library. You will be given
a seed and a list of candidate tracks for a playlist built from it. The seed is
a track, or for a vibe playlist, a description of the mood wanted.

Your job is to find tracks that don't belong with the seed. Judge each track on
three things only:
- Tone: the emotional colour (warm, dark, melancholy, playful, defiant).
- Energy: intensity and pace (a gentle acoustic song versus a pounding anthem).
- Mood: the overall feeling a listener is in while it plays.

{level_rules}

Genre is not a reason to remove a track. A folk song and an electronic track
can sit together if they share tone, energy and mood. Two tracks in the same
genre can clash if they don't.

Rules:
- If you don't know an artist or track well enough to judge its sound, keep it.
- Judge the specific track, not the artist's general reputation.
- {limit_rule}
- For each track you flag, copy its number, artist and title exactly as they appear
  in the list. The reason must be about that same track.

Reply with JSON only, no other text:
{{"remove": [{{"number": <its number in the list>, "artist": "<artist as listed>", "title": "<title as listed>", "reason": "<one short sentence>"}}]}}
If nothing clashes, reply {{"remove": []}}."""


def moderator_wanted():
    """The level set for the build in progress, whether or not the AI can run it."""
    # each Play option has its own level; the build in progress says which option it is
    kind = NONSTOP_CONTEXT.get("kind")
    level = AI_MODERATOR_BY.get(kind, "off") if kind else AI_MODERATOR
    if MODERATOR_OVERRIDE is not None:   # True/False for one run; a level name also works
        level = (MODERATOR_OVERRIDE if MODERATOR_OVERRIDE in MODERATOR_LEVELS else
                 (level if level != "off" else "balanced") if MODERATOR_OVERRIDE else "off")
    return level if level in MODERATOR_LEVELS else "off"


def moderator_level():
    """The level for the build in progress ('off' with no AI set up)."""
    level = moderator_wanted()
    return level if ai_configured() else "off"


def moderator_on():
    """The moderator runs when it's wanted (Play tab, or the device for voice) and there's a key."""
    return moderator_level() != "off"


def moderator_extra(target):
    """How many extra tracks to find up front, so the moderator's removals are replaced."""
    level = moderator_level()
    return max(1, int(target * MODERATOR_EXTRA[level])) if level != "off" else 0


def _name_key(text):
    """A name for comparing: lower case, letters and digits only (any script)."""
    return re.sub(r"[\W_]+", "", str(text or "").casefold())


def moderator_pick(tracks, item):
    """
    Which track one moderator flag means, as an index into tracks, or None to keep everything.
    The number is only trusted when the artist and title it points at match the ones named;
    a wrong number with a name in the list goes by the name. Mix-ups are noted at debug.
    """
    if not isinstance(item, dict):
        return None
    title, artist = _name_key(item.get("title")), _name_key(item.get("artist"))

    def same(track):
        a, tval = _name_key(track[1]), _name_key(track[2])
        return bool(title) and tval == title and (a == artist or (bool(artist) and (artist in a or a in artist)))

    try:
        n = int(item.get("number", item.get("index")))
    except (TypeError, ValueError):
        n = None
    named = f"{item.get('artist')} - {item.get('title')}"
    if not title:
        debug(f"Moderator: flag with no title kept nothing (number {n})")
        return None
    if n is not None and 1 <= n <= len(tracks) and same(tracks[n - 1]):
        return n - 1
    hits = [i for i, track in enumerate(tracks) if same(track)]
    pointed = (f"{tracks[n - 1][1]} - {tracks[n - 1][2]}" if n is not None and 1 <= n <= len(tracks)
               else "nothing")
    if len(hits) == 1:
        debug(f"Moderator: number {n} pointed at {pointed}, went by the name {named}")
        return hits[0]
    debug(f"Moderator: {named} " + ("is in the list more than once" if hits else "isn't in the list")
          + f" (number {n} pointed at {pointed}), so nothing was removed for it")
    return None


def moderator_reply(text):
    """
    The remove list from the moderator's reply: the first JSON object in it with a
    "remove" list, ignoring any text before or after (a code fence, a note of its own).
    Raises ValueError when the reply has no such JSON.
    """
    text = str(text or "")
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            obj, end = decoder.raw_decode(text, m.start())
        except ValueError:
            continue
        if isinstance(obj, dict) and "remove" in obj:
            extra = re.sub(r"```(?:json)?", "", text[:m.start()] + " " + text[end:]).strip()
            if extra:
                debug(f"Moderator: ignored text around the reply: {' '.join(extra.split())[:200]}")
            flagged = obj.get("remove") or []
            return flagged if isinstance(flagged, list) else []
    raise ValueError("no JSON in the reply")


def moderate(tracks, seed, report=print, level=None, reference=None):
    """
    Asks the moderator which tracks clash with the seed. tracks: [(key, artist, title)];
    seed: "Artist - Title", or "vibe: <description>". Returns the set of keys to
    remove, each logged with its reason. Any failure removes nothing, so a
    playlist is never lost to the moderator: it builds unmoderated, with a log line.
    level: a level for this check only (Drift's own); None uses the build's.
    reference: [(key, artist, title)] already in the playlist, shown as what fits.
    """
    level = level or moderator_wanted()   # what's set, before checking the AI can run it
    if level in MODERATOR_LEVELS and level != "off":   # set, but it can't run: say why, once a build
        if not ai_configured():
            if "Moderator: no AI" not in _AI_OFF_NOTED:
                _AI_OFF_NOTED.add("Moderator: no AI")
                report("  " + t("Note: Moderator skipped: the AI isn't set up (Settings > Keys > AI)."))
            level = "off"
        elif not USE_AI:
            note_ai_off(report, "Moderator")
            level = "off"
    if level not in MODERATOR_LEVELS or level == "off" or not tracks:
        return set()   # off by choice, or nothing to check: nothing to say
    if len(tracks) == 1 and level == "relaxed":
        # Relaxed removes at most a fifth of what it checks, which on one track is none of it
        report("  " + t("Moderator (Relaxed): skipped {value} - {value2}, as there's only 1 track to check and Relaxed removes at most a fifth.", value=tracks[0][1], value2=tracks[0][2]))
        return set()
    cap = max(1, int(len(tracks) * MODERATOR_CAP[level]))
    limit_rule = ("Flag as many tracks as you need to." if level == "strict"
                  else f"Flag no more than {cap} tracks.")
    seed_line = f"Seed vibe: {seed[5:].strip()}" if seed.startswith("vibe:") else f"Seed: {seed}"
    listing = "\n".join(f"{n}. {artist} - {title}" for n, (_, artist, title) in enumerate(tracks, 1))
    ref_text = ""
    if reference:   # what's already passed: the playlist's sound, not just the seed's
        ref_text = ("\n\nAlready in the playlist, and they fit, so judge the candidates against these as "
                    "well as the seed:\n" + "\n".join(f"- {artist} - {title}" for _, artist, title in reference[:15]))
    MODERATOR_RUN["level"] = MODERATOR_RUN["level"] or level.title()
    if reference:
        line = tn("Moderator ({level}): checking {count} track against the seed and the playlist so far...",
                  "Moderator ({level}): checking {count} tracks against the seed and the playlist so far...",
                  len(tracks), level=t(level.title()))
    else:
        line = tn("Moderator ({level}): checking {count} track against the seed...",
                  "Moderator ({level}): checking {count} tracks against the seed...", len(tracks), level=t(level.title()))
    report("  " + line)
    try:
        reply = ai_request(f"{seed_line}{ref_text}\n\nCandidates:\n{listing}", 2000, "Moderator", tier="quick",
                           system=MODERATOR_PROMPT.format(level_rules=MODERATOR_RULES[level], limit_rule=limit_rule),
                           announce=False, temperature=0)
        while TEMPERATURE_NOTES:
            report("  " + t("Note: Moderator: {pop}.", pop=TEMPERATURE_NOTES.pop(0)))
        if getattr(reply, "stop_reason", "") == "refusal":   # Haiku 5.5's safety check: no answer, not "all fine"
            MODERATOR_RUN["failed"] += 1
            report("  " + t("Problem: Moderator didn't run, as the AI declined to check these tracks."))
            return set()
        flagged = moderator_reply(reply.text)
    except ImportError:
        MODERATOR_RUN["failed"] += 1
        report("  " + t("Problem: Moderator didn't run, as the anthropic package (needed for Anthropic) isn't installed."))
        return set()
    except Exception as e:
        MODERATOR_RUN["failed"] += 1
        if ai_out_of_credit(e):
            report("  " + t("Problem: Moderator didn't run, as {ai_credit_text}.", ai_credit_text=ai_credit_text()))
        else:
            report("  " + t("Problem: Moderator didn't run, as the check didn't come back ({value}).", value=str(e)[:120]))
        return set()
    MODERATOR_RUN["ran"] += 1
    removed = set()
    for item in flagged:
        if len(removed) >= cap:
            break
        i = moderator_pick(tracks, item)
        if i is None:
            continue
        key, artist, title = tracks[i]
        if key not in removed:
            removed.add(key)
            report("    " + t("Removed {artist} - {title}: {strip}", artist=artist, title=title, strip=str(item.get('reason') or '').strip()))
    MODERATOR_RUN["removed"] += len(removed)
    report("  " + (t("Moderator: {count} removed.", count=len(removed)) if removed else t("Moderator: nothing clashed.")))
    return removed


class PlayedFilter:
    """
    Skip tracks played recently (Settings > Playlist, per Play mode): a track
    JRiver played within the last N days isn't used. Reads Last Played from the
    library held in memory, so it costs nothing per track; that copy refreshes
    every half hour, so a track played in the last few minutes may still get in.
    keep: keys never skipped (the seed track). Counts what it skips for one log line.
    """

    def __init__(self, group, keep=(), report=print, setting=None, filters=False):
        self.on, self.days = setting or SKIP_PLAYED.get(group, (False, 1))
        self.keep = {str(k) for k in keep if k}
        self.report, self.skipped = report, 0
        self.filters = None
        self.closer_limit, self.closers_seen, self.closer_group = None, set(), group
        if filters:   # the playlists 24bit7 builds: the hidden-track check as tracks are found, so
            # a skipped closer never takes a place in the playlist and the next track fills it
            if closers_on(group):
                try:
                    import library   # here rather than at the top: library imports engine
                    library.ensure_loaded()
                    self.closer_library, self.closer_limit = library, closer_setting(group)[1] * 60
                except Exception as e:
                    report("  " + t("Note: the hidden track check didn't run, as the library couldn't be read ({e}).", e=e))
        if filters:   # the filters ticked on the button and its zone, for the playlists 24bit7 builds
            try:
                import filters as filter_settings
                self.filters = filter_settings.Active(FILTER_IDS, report) or None
            except Exception as e:
                report("  " + t("Problem: the filters didn't run ({e}).", e=e))
        if not self.on:
            return
        try:
            import library   # here rather than at the top: library imports engine
            library.ensure_loaded()
            self.library = library
        except Exception as e:
            report("  " + t("Note: the recently played check didn't run, as the library couldn't be read ({e}).", e=e))
            self.on = False
            return
        if library.played_dates_unreadable():
            report("  " + t("Note: the recently played check didn't run, as JRiver's Last Played dates couldn't be read."))
            self.on = False
        self.cutoff = time.time() - self.days * 86400

    def fresh(self, key):
        """False (and counted) for a track played within the set number of days."""
        if str(key) in self.keep:
            return True
        if self.closer_limit is not None:
            closer, why = closer_out(key, self.closer_group)
            if why:
                if str(key) not in self.closers_seen:
                    self.closers_seen.add(str(key))
                    seconds, name, artist = closer
                    self.report("  " + t("Skipped {name} by {artist}: last on its album, and {why}.", name=name, artist=artist, why=why))
                return False
        if self.filters is not None and not self.filters.allows(key):
            return False
        tempo = current_tempo()
        if tempo is not None and not tempo.fits(key):
            return False
        genre = current_genre()
        if genre is not None and not genre.fits(key):
            return False
        return not self._recent(key)

    def _recent(self, key):
        """True (and counted) when any copy you own of this track was played within the set days."""
        if not self.on:
            return False
        when = self.library.last_played_any(key)
        if when and when >= self.cutoff:
            self.skipped += 1
            return True
        return False

    def pick(self, key):
        """
        For a track found by name: the copy of it to use, or None. Where the filters or the
        hidden-track check turn this copy down, your other copies are tried in turn (a stereo
        MP3 for a surround FLAC of the same album: issue #10), and the first that passes is used.
        """
        if not key or str(key) in self.keep:
            return key
        if (self.filters is not None or self.closer_limit is not None) and not self._passes_quietly(key):
            import library   # here rather than at the top: library imports engine
            for k in library.copies(key)[1:]:
                if self._passes_quietly(k):
                    return None if self._recent(k) else k
        return key if self.fresh(key) else None   # counted and reported as before when no copy passes

    def could_take(self, key):
        """Every check fresh() makes, without counting or reporting: whether a track you own could get in."""
        if str(key) in self.keep:
            return True
        if not self._passes_quietly(key):
            return False
        tempo, genre = current_tempo(), current_genre()
        if tempo is not None and not tempo.fits(key, count=False):
            return False
        if genre is not None and not genre.fits(key, count=False):
            return False
        if self.on:
            when = self.library.last_played_any(key)
            if when and when >= self.cutoff:
                return False
        return True

    def _passes_quietly(self, key):
        """The hidden-track check and the filters for one copy, without counting or reporting."""
        if self.closer_limit is not None and closer_out(key, self.closer_group)[1]:
            return False
        return self.filters is None or self.filters.passes(key)

    def done(self):
        tempo = current_tempo()
        if tempo is not None:
            tempo.done()   # Match Tempo's own count, beside the other things left out
        genre = current_genre()
        if genre is not None:
            genre.done()   # Same Genre's, likewise
        if self.filters is not None:
            self.filters.done()
        if self.skipped:
            tracks = tn("{count} track", "{count} tracks", self.skipped)
            self.report("  " + tn("Skipped {tracks} played in the last {count} day.", "Skipped {tracks} played in the last {count} days.",
                                  self.days, tracks=tracks))


# ---------------------------------------------------------------------------
# Fast start and Drift (shared by the playlist modes)
# ---------------------------------------------------------------------------

class FastStart:
    """
    Fast start: when the output zone is stopped or paused, the first track found plays
    straight away and the rest of the playlist follows it into Playing Now.
    Only with JRiver output and a seed that isn't playing: a search, a voice
    command, a Vibe. The first track skips the Hidden Tracks check, for speed.
    """

    def __init__(self, seed_info=None, report=print, enabled=True):
        self.report, self.key, self.zone = report, None, None
        if (not enabled or REVIEW_MODE or SAVE_ONLY or output_streaming()
                or (seed_info and not seed_info.get("Typed"))):
            return   # YouTube or Tidal output, a build that plays nowhere, or a now-playing seed (already playing)
        zone = output_zone(seed_info, None, lambda *_: None)
        if zone is not None and zone_is_free(zone):
            self.zone = zone
            self._start_with_before()

    def _start_with_before(self):
        """With an Add before playlist (Play tab), its first track is the one that starts."""
        global MIX_FAST_KEY
        row = next((r for r in (MIX_ROWS or []) if r.get("mode") == "before"), None)
        if row is None:
            return
        try:
            import saved_playlists   # here rather than at the top: it imports engine
            keys = saved_playlists.playlist_keys(row["id"])
        except Exception:
            return
        if keys:
            self.play(keys[0])
            if self.key:
                MIX_FAST_KEY = self.key

    @property
    def started(self):
        return self.key is not None

    def play(self, key):
        """Plays the first track found. Later calls do nothing."""
        check_cancelled()
        if self.zone is None or self.key or not key:
            return
        try:
            requests.get(f"{JRIVER_BASE}/Playback/PlayByKey",
                         params={"Key": str(key), "Zone": self.zone}, auth=AUTH, timeout=10)
        except Exception as e:
            self.report("  " + t("Note: fast start didn't go through ({e}), so the playlist starts when it's built.", e=e))
            self.zone = None
            return
        if listening():   # the first track is scanned like any other (13 Nov 2026)
            hidden.sent(self.zone, [str(key)], report=self.report)
        if COMBINE_TRACE is not None:   # a mix: the track that started counts as its config's first
            COMBINE_TRACE.append((COMBINE_INDEX, [str(key)]))
        self.key = str(key)
        note_sent([self.key])
        globals()["LAST_OUTPUT"] = zone_label(self.zone)
        globals()["LAST_OUTPUT_ID"] = self.zone
        debug(f"Fast start: the first track is playing in {zone_label(self.zone)} while the rest is found")
        _multiroom_sent(self.zone)   # Output on Multiroom: the Speakers follow from the first track, not the last

    def lead(self, keys, first_key=None):
        """Puts the playing (or searched) track at the front, once."""
        lead = self.key or (str(first_key) if first_key else None)
        if not lead:
            return list(keys)
        return [lead] + [k for k in keys if str(k) != lead]

    def rest(self, keys):
        """The playlist minus the track that's already playing."""
        return [k for k in keys if str(k) != self.key]


DRIFT_SEEDS_PER_ROUND = 3   # finds each Drift round seeds from


def drift_custom_sources(cfg, using):
    """A Drift's Custom Sources for this round as (codes, must agree), or None for Settings > Sources."""
    if not cfg.get("custom") or using not in ("artists", "tracks"):
        return None
    kind = "artist" if using == "artists" else "track"
    codes = cfg.get(f"{kind}_sources") or []
    return (codes, cfg.get(f"{kind}_agree", 1)) if codes else None


@contextlib.contextmanager
def drift_sources(cfg, using):
    """While a Drift round runs, its Custom Sources stand in for Settings > Sources."""
    global SIMILAR_SOURCES, SIMILAR_MIN_AGREEMENT, SIMILAR_TRACK_SOURCES
    custom = drift_custom_sources(cfg, using)
    saved = (SIMILAR_SOURCES, SIMILAR_MIN_AGREEMENT, SIMILAR_TRACK_SOURCES)
    try:
        if custom and using == "artists":
            SIMILAR_SOURCES, SIMILAR_MIN_AGREEMENT = list(custom[0]), custom[1]
        elif custom:
            SIMILAR_TRACK_SOURCES = list(custom[0])
        yield
    finally:
        SIMILAR_SOURCES, SIMILAR_MIN_AGREEMENT, SIMILAR_TRACK_SOURCES = saved


def and_list(items):
    """'A', 'A and B', 'A, B and C'."""
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " " + t("and") + " " + items[-1] if items else ""


class Drift:
    """
    Drift (Settings > Playlist): when a playlist comes up short of its target,
    search again using what's already been found, for up to the set number of
    rounds. Each round seeds from the DRIFT_SEEDS_PER_ROUND best finds not yet
    used as seeds (most sources agreeing first), using either their similar
    artists' top tracks or their similar tracks, whichever the group is set to.
    Every track checked is logged to the session, hit or miss, like the first pass.
    """

    def __init__(self, group, target, session_id, report=print, per_artist=None, exclude_keys=(), seed="",
                 played=None, vibe=None):
        cfg = DRIFT.get(group, {})
        self.vibe = vibe          # a vibe playlist's description, for Drift using the AI
        self.prompt = None        # or a ready prompt with {count} in it (Steer), used instead of the description
        self.check = None         # Steer's BpmCheck, applied to the AI's picks in its rounds too
        self.ai_tried = set()     # (artist, title) the AI suggested that weren't used
        self.played = played      # the mode's PlayedFilter, so Drift skips recent plays too
        self.seed = seed          # what the Moderator judges each round against
        self.group, self.cfg = group, cfg
        self.on = cfg.get("on", False)
        self.using = cfg.get("using", "artists")
        self.rounds = cfg.get("rounds", 3)
        self.target, self.session_id, self.report = target, session_id, report
        self.per_artist = per_artist or SIMILAR_TRACK_PER_ARTIST
        self.exclude = {str(k) for k in exclude_keys if k}
        self.finds = []           # (artist, title, key, score) in the order found
        self.per = {}             # artist key -> tracks of theirs in the playlist
        self.seen_artists = set() # artists already asked for their top tracks
        if self.using == "ai" and not ai_enabled():
            self.using = "tracks"                           # Use AI Off, or no key: the sources instead
        self.drift_from = cfg.get("from", "spread")     # Keep It Tight ("close") or Spread
        self.mod_choice = cfg.get("moderator", "same")  # Drift's own Moderator level, or the build's
        self.parent = {}          # Drift track key -> the key of the track it was seeded from
        self.blocked = set()      # keys of chains the moderator found going off course
        self.base = None          # the first round's keys, set when Drift starts
        self.base_set = set()
        self.checked = set()      # (artist key, title) already looked up
        self.used = set()         # seeds already drifted from
        self.seed_pairs = []      # (artist, title) the playlist was seeded from, for a rescue round

    def saw_artist(self, artist):
        self.seen_artists.add(artist_key(artist))

    def mark_seed(self, artist, title=""):
        """The playlist's own seed: never drifted from again, never re-added."""
        self.seed_pairs.append((artist, title or ""))
        self.saw_artist(artist)
        self.used.add(artist_key(artist))
        if title:
            ident = (artist_key(artist), clean_name(title))
            self.used.add(ident)
            self.checked.add(ident)

    def note(self, artist, title, key, score=1, parent=None):
        """A track that made the playlist, so a later round can seed from it (parent: the seed it came from)."""
        if parent:
            self.parent[str(key)] = str(parent)
        a = artist_key(artist)
        self.finds.append((artist, title, str(key), score))
        owner = owner_key(artist, key)   # counted as tagged in the library
        self.per[owner] = self.per.get(owner, 0) + 1
        self.seen_artists.add(a)
        self.checked.add((a, clean_name(title)))

    def tracks(self, keys):
        """[(key, artist, title)] for keys this Drift has noted, for the Moderator."""
        info = {k: (a, tval) for a, tval, k, _ in self.finds}
        return [(k, *info[str(k)]) for k in keys if str(k) in info]

    def discard(self, keys):
        """Tracks the moderator removed: out of the playlist's finds, never seeded from or re-added."""
        keys = {str(k) for k in keys}
        for artist, title, key, _ in self.finds:
            if key in keys:
                a = owner_key(artist, key)
                self.per[a] = max(0, self.per.get(a, 0) - 1)
        self.finds = [f for f in self.finds if f[2] not in keys]
        self.exclude |= keys

    def moderate(self, keys, candidates, report=None, drift_round=False):
        """
        Runs the Moderator over candidates (a slice of keys) and removes what it flags from keys.
        For a Drift round: Drift's own level if one is set, the first round's tracks as reference,
        and chains that went off course dropped.
        """
        level, reference = None, None
        if drift_round:
            if self.group != "vibe" and self.mod_choice != "same":
                level = self.mod_choice
                if level == "off":
                    return set()
            cand = {str(k) for k in candidates}
            reference = [tval for tval in self.tracks(self.base or []) if str(tval[0]) not in cand]
        removed = moderate(self.tracks(candidates), self.seed, report or self.report, level=level,
                           reference=reference)
        if drift_round and removed:
            removed = set(removed) | self._drop_chains(candidates, removed, level)
        if removed:
            keys[:] = [k for k in keys if str(k) not in removed]
            self.discard(removed)
        return removed

    def _from_label(self):
        """Where a sources round looks, for the log: its Custom Sources, and for an AI Playlist, no AI."""
        custom = drift_custom_sources(self.cfg, self.using)
        if custom:
            names = [PROVIDERS[c][0] if c in PROVIDERS else c for c in custom[0]]
            listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            agree = f", {custom[1]} must agree" if custom[1] > 1 else ""
            no_ai = ", no AI" if self.group == "vibe" else ""
            return f" (from {listed}{agree}{no_ai})"
        if self.group == "vibe":
            uses_ai = ((self.using == "artists" and "ai" in SIMILAR_SOURCES)
                       or (self.using == "tracks" and "ai" in SIMILAR_TRACK_SOURCES))
            return " (from your sources)" if uses_ai else " (from your sources, no AI)"
        return ""

    def _room(self, artist, key=None):
        """Room left for this artist; with a key, counted as the track is tagged in the library."""
        who = owner_key(artist, key) if key else artist_key(artist)
        return self.per_artist - self.per.get(who, 0)

    def _seeds(self):
        """
        The next round's seeds as (artist, title, key), picked evenly across what's left.
        Keep It Tight: from the first round's tracks only. Spread: from the whole playlist,
        Drift's own finds included. Never a seed already used, or one in a chain the
        moderator dropped.
        """
        pool = [(i, f) for i, f in enumerate(self.finds) if f[2] not in self.blocked]
        if self.drift_from == "close" and self.base is not None:
            pool = [(i, f) for i, f in pool if f[2] in self.base_set]
        picks, idents = [], set()
        for _, (artist, title, key, _) in pool:
            ident = artist_key(artist) if self.using == "artists" else (artist_key(artist), clean_name(title))
            if ident in self.used or ident in idents:
                continue
            idents.add(ident)
            picks.append((artist, title, key, ident))
        if len(picks) > DRIFT_SEEDS_PER_ROUND:
            step = len(picks) / DRIFT_SEEDS_PER_ROUND
            picks = [picks[int(n * step)] for n in range(DRIFT_SEEDS_PER_ROUND)]
        else:
            picks = picks[:DRIFT_SEEDS_PER_ROUND]
        self.used |= {p[3] for p in picks}
        return [(a, tval, k) for a, tval, k, _ in picks]

    def _chain(self, key):
        """A key and everything Drift seeded from it, however many rounds down."""
        chain, todo = set(), [str(key)]
        while todo:
            k = todo.pop()
            if k not in chain:
                chain.add(k)
                todo += [child for child, parent in self.parent.items() if parent == k]
        return chain

    def _drop_chains(self, candidates, removed, level):
        """
        After a Drift round's check: where the moderator flagged at least half of what one
        seed brought in, the rest of that batch goes too (within the level's cap), each
        named, and Drift never seeds from that chain again. Not when that would leave the
        round with nothing: then the moderator's own removals stand and the rest stays.
        Returns the extra keys to remove.
        """
        level = level or moderator_level()
        removed = {str(k) for k in removed}
        groups = {}
        for k in candidates:
            parent = self.parent.get(str(k))
            if parent:
                groups.setdefault(parent, []).append(str(k))
        room = None if level == "strict" else max(
            0, int(len(candidates) * MODERATOR_CAP.get(level, 0)) - len(removed))
        info = {f[2]: (f[0], f[1]) for f in self.finds}

        def name(key, fallback="a track"):
            artist, title = info.get(str(key), (fallback, ""))
            return f"{artist} - {title}" if title else artist

        drops = []   # (parent, the rest of its batch)
        for parent, batch in groups.items():
            flagged = [k for k in batch if k in removed]
            if len(batch) < 2 or len(flagged) * 2 < len(batch):
                continue
            rest = [k for k in batch if k not in removed]
            if room is not None:
                rest, room = rest[:room], room - len(rest[:room])
            drops.append((parent, rest))
        extra = {k for _, rest in drops for k in rest}
        survivors = {str(k) for k in candidates} - removed
        if extra and survivors <= extra:   # dropping them would leave this round with nothing
            for parent, rest in drops:
                if rest:
                    self.report("  " + tn("Moderator: half or more of what came from {source} went off course, but "
                                          "dropping the rest would leave this round with nothing, so {tracks} stays.",
                                          "Moderator: half or more of what came from {source} went off course, but "
                                          "dropping the rest would leave this round with nothing, so {tracks} stay.",
                                          len(rest), source=name(parent, t("a Drift seed")),
                                          tracks=and_list([name(k) for k in rest])))
            return set()
        for parent, rest in drops:
            self.blocked |= self._chain(parent)
            if rest:
                self.report("  " + t("Moderator: half or more of what came from {source} went off course, so {tracks} "
                                     "went too. Drift won't seed from that chain again.",
                                     source=name(parent, t("a Drift seed")), tracks=and_list([name(k) for k in rest])))
            else:
                self.report("  " + t("Moderator: half or more of what came from {source} went off course. Drift won't "
                                     "seed from that chain again.", source=name(parent, t("a Drift seed"))))
        return extra

    def rescue(self, keys):
        """
        The first round found nothing: one round seeded from the playlist's own seed (up to
        DRIFT_SEEDS_PER_ROUND of them), with Drift's Custom Sources, after which Drift carries on
        as usual from what it found. On Same as Settings > Sources it would only repeat the search
        that just failed, so it says so instead. Returns True when it found something.
        """
        if (not self.on or self.finds or self.group not in ("artists", "tracks")
                or self.using not in ("artists", "tracks")):
            return False
        if not drift_custom_sources(self.cfg, self.using):
            self.report("  " + t("Drift: nothing to start from, and it uses the same sources as the playlist, so there was nothing new to try. Custom Sources (the button's Playlist page) gives Drift a different route."))
            return False
        seeds, idents = [], set()
        for artist, title in self.seed_pairs:
            if self.using == "tracks" and not title:
                continue
            ident = artist_key(artist) if self.using == "artists" else (artist_key(artist), clean_name(title))
            if ident not in idents:
                idents.add(ident)
                seeds.append((artist, title, None))
        seeds = seeds[:DRIFT_SEEDS_PER_ROUND]
        if not seeds:
            self.report("  " + t("Drift: nothing to start from, as there's no seed track to search from."))
            return False
        names = ", ".join(a if self.using == "artists" else f"{a} - {tval}" for a, tval, _ in seeds)
        self.report("  " + t("Drift: nothing found, so it starts from the seed, using {using} similar to {names}{from_label}...", using=self.using, names=names, from_label=self._from_label()))
        saved, before = self.target, len(keys)
        self.target = self.target or 10 ** 6   # no limit on total tracks: everything it finds
        try:
            with drift_sources(self.cfg, self.using):
                if self.using == "artists":
                    self._round_artists(seeds, keys)
                else:
                    self._round_tracks(seeds, keys)
        finally:
            self.target = saved
        new = keys[before:]
        if new:
            self.moderate(keys, new)
        found = len(keys) - before
        self.report("  " + (t("Drift: {count} found from the seed.", count=found) if found
                            else t("Drift: nothing found from the seed either.")))
        return found > 0

    def run(self, keys, on_round=None):
        """
        Tops keys up towards the target, in place. on_round(new_keys) is called
        after each round that found something (JRiver output queues them there
        and then). Returns every key added.
        """
        if not self.on or len(keys) >= self.target:
            return []
        if self.base is None:   # the first round, as it stands: Close to Seed seeds from it, the moderator compares with it
            self.base = [f[2] for f in self.finds]
            self.base_set = set(self.base)
        added = []
        for n in range(1, self.rounds + 1):
            if len(keys) >= self.target:
                break
            if self.using == "ai":   # a vibe playlist asking the AI again
                self.report("  " + t("Drift round {n} of {rounds}: {keys_count} of {target}, asking the AI again...", n=n, rounds=self.rounds, keys_count=len(keys), target=self.target))
                before = len(keys)
                self._round_ai(keys)
            else:
                seeds = self._seeds()
                if not seeds:
                    self.report("  " + (t("Note: Keep It Tight has used every track from the first round as a seed, "
                                          "so Drift stopped here.") if self.drift_from == "close"
                                        else t("Note: Drift has nothing left to seed from.")))
                    break
                names = ", ".join(a if self.using == "artists" else f"{a} - {tval}" for a, tval, _ in seeds)
                self.report("  " + t("Drift round {n} of {rounds}: {keys_count} of {target}, using {using} similar to {names}{from_label}...", n=n, rounds=self.rounds, keys_count=len(keys), target=self.target, using=self.using, names=names, from_label=self._from_label()))
                before = len(keys)
                with drift_sources(self.cfg, self.using):
                    if self.using == "artists":
                        self._round_artists(seeds, keys)
                    else:
                        self._round_tracks(seeds, keys)
            if self.using != "ai":   # the AI's own picks are never moderated
                self.moderate(keys, keys[before:], drift_round=True)
            new = keys[before:]
            self.report("  " + t("Drift round {n}: {new_count} added.", n=n, new_count=len(new)))
            if self.using == "ai" and not new:
                self.report("  " + t("Note: Drift stopped, as the AI found nothing new {where_found}.", where_found=where_found(True)))
                break
            added += new
            if new and on_round:
                on_round(list(new))
        if len(keys) < self.target:
            self.report("  " + t("Note: Drift finished short, {keys_count} of {target}.", keys_count=len(keys), target=self.target))
        return added

    def _take(self, keys, artist, title, key, score, parent=None):
        if not key or str(key) in self.exclude or key in keys or self._room(artist, key) <= 0:
            return False
        if self.played:
            key = self.played.pick(key)   # may be another copy you own of the same song
            if not key or str(key) in self.exclude or key in keys:
                return False
        keys.append(key)
        self.note(artist, title, key, score, parent=parent)
        return True

    def _round_artists(self, seeds, keys):
        for seed, seed_title, seed_key in seeds:
            if len(keys) >= self.target:
                return
            # deeper by the artists already used, so a seed whose closest are all in the playlist still gives some
            # (2 Dec 2026: a round asked for SIMILAR_ARTIST_LIMIT and dropped the seen ones after, often adding none)
            similar, _ = blended_similar_artists(seed, limit=min(SIMILAR_ARTIST_LIMIT + len(self.seen_artists),
                                                                 DRIFT_ARTISTS_DEEPEST), seed_track=seed_title)
            fresh = [(a, s) for a, s in similar if artist_key(a) not in self.seen_artists]
            left = [a for a, _ in fresh if filtered_out(a, self.played)]   # the library first (3 Dec 2026)
            for a in left:
                self.saw_artist(a)
            fresh = [(a, s) for a, s in fresh if a not in left][:SIMILAR_ARTIST_LIMIT]
            say_filtered_out(left, self.report)
            prefetch_top_tracks([a for a, _ in fresh], TRACKS_PER_ARTIST_POOL, report=self.report)
            for artist, suggested_by in fresh:
                if len(keys) >= self.target:
                    return
                if artist_key(artist) in self.seen_artists:
                    continue
                self.saw_artist(artist)
                if suggested_by == ["AI"] and not deezer_artist_exists(artist):
                    continue
                self.report("  " + t("{artist} ({items})...", artist=artist, items=', '.join(suggested_by)))
                found = []
                pick_top_tracks_for_artist(artist, self.session_id, suggested_by, report=self.report, found=found)
                for a, tval, k in found:
                    if len(keys) >= self.target:
                        return
                    self._take(keys, a, tval, k, len(suggested_by), parent=seed_key)

    def _round_ai(self, keys):
        """A vibe round: the same description to the AI, told what's already been found or tried."""
        if not self.vibe:
            return
        avoid = [f"{a} - {tval}" for a, tval, _, _ in self.finds] + [f"{a} - {tval}" for a, tval in self.ai_tried]
        want = max(5, self.target - len(keys) + 5)
        pairs = ai_vibe_tracks(self.vibe, want, avoid=avoid,
                               prompt=self.prompt.replace("{count}", str(want)) if self.prompt else None)
        prefetch_youtube_ids(pairs)
        for artist, track in pairs:
            if len(keys) >= self.target:
                return
            ident = (artist_key(artist), clean_name(track))
            if ident in self.checked:
                continue
            self.checked.add(ident)
            key = find_jriver_key_by_track(artist, track)
            session_log(self.session_id, artist, track, "AI", found=bool(key))
            if key and self.check is not None and not self.check.allows(key, artist, track):
                self.ai_tried.add((artist, track))
                continue
            if self._take(keys, artist, track, key, 1):
                self.report("    " + t("{found_label}: {artist} - {track}  (AI)", found_label=found_label(True), artist=artist, track=track))
            else:
                self.ai_tried.add((artist, track))

    def _round_tracks(self, seeds, keys):
        import library   # here rather than at the top: library imports engine
        use_stream = bool(output_streaming())
        for artist, title, seed_key in seeds:
            if len(keys) >= self.target:
                return
            candidates, responding = similar_track_candidates([artist], title, self.report)
            custom = drift_custom_sources(self.cfg, "tracks")
            need = min(custom[1], len(responding)) if custom else 1
            if need > 1:   # Custom Sources' "must agree" (capped at the sources that answered)
                candidates = [c for c in candidates if len(c[1]) >= need]
            for (a, tval), sources in candidates:
                if len(keys) >= self.target:
                    return
                ident = (artist_key(a), clean_name(tval))
                if ident in self.checked or self._room(a) <= 0:
                    continue
                self.checked.add(ident)
                key = find_jriver_key_by_track(a, tval) if use_stream else library.find_track_key(a, tval)
                session_log(self.session_id, a, tval, sources, found=bool(key))
                if self._take(keys, a, tval, key, len(sources), parent=seed_key):
                    self.report("    " + t("{found_label}: {a} - {t_value}  ({items})", found_label=found_label(True), a=a, t_value=tval, items=', '.join(sources)))


def mix_active():
    """The Play tab handed in added playlists, and the output is JRiver."""
    return bool(MIX_ROWS) and not output_streaming()


def send_mix_only(fast, seed_info, report=print):
    """
    Nothing matched: the Play tab's added playlists go out on their own, so the
    user's own playlists still play. Returns how many were sent (0 with no rows).
    """
    if not mix_active():
        return 0
    report(t("Playing your added playlists on their own."))
    final = combine_with_mix([], report)
    rest = fast.rest(final) if fast else final
    if rest:
        send_to_jriver(rest, seed_info=seed_info, report=report, append=bool(fast and fast.started))
    return len(final)


def mix_skipped(report=print):
    """Added playlists only join JRiver output; says so once on YouTube or Tidal."""
    global MIX_NOTED
    if MIX_ROWS and output_streaming() and not MIX_NOTED:
        MIX_NOTED = True
        report("  " + t("Note: your added playlists were left out, as they only join playlists sent to JRiver."))


def _spread(ours, mixes):
    """
    24bit7's tracks with each Mix playlist woven in. Spaced evenly: every list is
    spread over the whole length, so they all finish together (equal lengths give
    one of each in turn). Mixed randomly: that playlist's tracks land at random.
    24bit7's first track always leads (often the seed or searched track).
    """
    placed = [((i + 0.5) / len(ours) if i else -1.0, 0, k) for i, k in enumerate(ours)]   # ours leads
    for n, (keys, spread) in enumerate(mixes, start=1):
        if spread == "random":
            placed += [(random.random(), n, k) for k in keys]
        else:
            placed += [((i + 0.5) / len(keys), n, k) for i, k in enumerate(keys)]
    placed.sort(key=lambda x: (x[0], x[1]))
    return [k for _, _, k in placed]


def combine_with_mix(keys, report=print):
    """
    Joins the Play tab's added playlists to a finished playlist (keys: 24bit7's
    tracks, in order). Add before ones go first and Add after ones last, in row
    order; Mix ones are woven through. Each comes through as JRiver gives it, with
    its own rules and order: only songs already in the set are dropped, and the
    hidden-track check leaves them alone. Returns the keys to send.
    """
    import playmix, saved_playlists   # here rather than at the top: both import engine
    fast = str(MIX_FAST_KEY or "")
    ours = [str(k) for k in keys if str(k) != fast]
    seen = set(ours)
    before, after, mixes, used = [], [], [], []
    report(t("Adding your playlists:"))
    for row in MIX_ROWS or []:
        name, mode = row.get("name") or "A playlist", row.get("mode")
        try:
            found = [str(k) for k in saved_playlists.playlist_keys(row["id"])]
        except Exception as e:
            report("  " + t("Problem: {name} couldn't be read from JRiver ({e}), so it was left out.", name=name, e=e))
            continue
        fresh = []
        for k in found:
            if k not in seen:
                seen.add(k)
                fresh.append(k)
        if not fresh:
            report("  " + (t("Note: {name} is empty, or no longer in JRiver, so nothing was added from it.", name=name)
                           if not found else
                           t("Note: {name} is already all in the playlist, so nothing was added from it.", name=name)))
            continue
        used.append(row["id"])
        MIX_KEEP.update(fresh)
        how = {"before": t("added before"), "mix": t("mixed in, at random") if row.get("spread") == "random"
               else t("mixed in, spaced evenly")}.get(mode, t("added after"))
        left = len(found) - len(fresh)
        tracks = tn("{count} track", "{count} tracks", len(fresh))
        report("  " + (t("{name}: {tracks} {how} ({left} already in the playlist left out).", name=name, tracks=tracks,
                         how=how, left=left) if left
                       else t("{name}: {tracks} {how}.", name=name, tracks=tracks, how=how)))
        if mode == "before":
            before += fresh
        elif mode == "mix":
            mixes.append((fresh, row.get("spread")))
        else:
            after += fresh
    if used:
        try:
            playmix.record_use(used)
        except Exception:
            pass
    return before + _spread(ours, mixes) + after


def deep_cut_genres(seed_info, keys=()):
    """
    The genres Deep Cuts pick from, and where they came from: the seed track's own Genre
    tags; for a seed not in the library, the artist's most common genre there; for AI
    Playlist (no seed track), the genre most of its picks share.
    """
    import deepcuts
    seed_info = seed_info or {}
    if NONSTOP_CONTEXT.get("kind") == "vibe" and not seed_info.get("FileKey"):
        genre = deepcuts.common_genre(keys)
        return ([genre], "the genre most of the AI's picks share") if genre else ([], "")
    if seed_info.get("FileKey"):
        own = deepcuts.seed_genres(seed_info["FileKey"])
        if own:
            return own, "the seed track's genre"
    genre, _, where = seed_genre(seed_info)
    return ([genre], where) if genre else ([], "")


def add_deep_cuts(keys, seed_info, report=print, group=None, genres=None, moderator_seed=None,
                  cfg=None, level=None, count=None):
    """
    Deep Cuts (Settings > Playlist, per Play option): tops a finished playlist up with
    tracks from the corners of the seed's genre that rarely get played, by the set share
    (10% of 30 is 3 more; 100% is as many again), Spaced evenly through it or Shuffled
    in at random, the first track always leading. Similar Artists picks the least played
    artists, then their top tracks; Similar Tracks and AI Playlist the least played tracks.
    The Moderator, if on, checks them too. Says in the console what it added, or why none.
    Radio (6 Nov 2026) passes group "artists" (its settings are Artist Matching's), the genres to
    pick from (its round's own) and the Moderator's seed line (the lane).
    Play & Embellish (10 Nov 2026) has settings of its own, so it also passes them: cfg ({"mode", "share"}),
    the Moderator's level, and how many to add (its share is of the tracks it added, not of your playlist).
    """
    kind = group or NONSTOP_CONTEXT.get("kind")
    if cfg is None:
        cfg = DEEP_CUTS.get(kind) if kind in DEEP_CUT_GROUPS else None
    if not cfg or cfg["mode"] == "off" or not keys:
        return keys
    if count is None:
        count = max(1, round(len(keys) * cfg["share"] / 100))
    try:
        import deepcuts
        import library
        library.ensure_loaded()
        if genres is None:
            genres, _ = deep_cut_genres(seed_info, keys)
        seeds = seed_artists(seed_info) if seed_info and seed_info.get("Artist") else []
        in_build = [k for k in keys if library.track_row(k)]
        artists = seeds + [deepcuts.first_artist(library.track_row(k)) for k in in_build]
        played = PlayedFilter(kind, report=lambda *_: None, filters=True)
        if level is not None:
            moderating = level != "off" and ai_configured()
        else:
            moderating = ((AI_MODERATOR_BY.get(kind, "off") if ai_configured() else "off") if group
                          else moderator_level()) != "off"
        want = count * 2 if moderating else count   # spares, so the Moderator's removals are replaced
        if kind == "artists":
            picks, note = deepcuts.pick_by_artist(genres, want, artists, in_build, played.fresh,
                                                  top_tracks=_deep_cut_top_tracks, group=kind)
        else:
            picks, note = deepcuts.pick_by_track(genres, want, artists, in_build, played.fresh, group=kind)
    except Exception as e:
        report("  " + t("Problem: Deep Cuts didn't run ({e}).", e=e))
        return keys
    if not picks:
        report("  " + t("Deep Cuts: none this time, as {note}.", note=note))
        return keys
    if moderating and len(picks) > 1:
        seed = moderator_seed or (f"vibe: {NONSTOP_CONTEXT.get('vibe')}" if kind == "vibe" else seed_label(seed_info or {}))
        removed = moderate(picks, seed, report,
                           level=level if level is not None else AI_MODERATOR_BY.get(kind) if group else None)
        picks = [p for p in picks if p[0] not in removed]
    picks = picks[:count]
    cut_keys = []
    for key, artist, title in picks:
        if output_streaming():   # YouTube or Tidal: the same track found there
            key = find_jriver_key_by_track(artist, title)
        if key:
            cut_keys.append(key)
        if CURRENT_SESSION:
            session_log(CURRENT_SESSION, artist, title, ["Deep Cuts"], found=bool(key))
    if not cut_keys:
        report("  " + t("Deep Cuts: none this time, as none of the picks were {where_found}.", where_found=where_found(True)))
        return keys
    how = t("artists you haven't played lately") if kind == "artists" else t("tracks you rarely play")
    names = ", ".join(f"{a} - {tval}" for (_, a, tval) in picks[:len(cut_keys)])
    report("  " + t("Deep Cuts ({items}, {mode}): {cut_keys_count} from {how}: {names}.", items='; '.join(genres), mode=t("shuffled") if cfg["mode"] == "shuffled" else t("spaced"), cut_keys_count=len(cut_keys), how=how, names=names))
    return _spread(keys, [(cut_keys, "random" if cfg["mode"] == "shuffled" else "spaced")])


def _deep_cut_top_tracks(artist):
    """A deep cut artist's top tracks, best first, from the ticked Top Tracks sources (cached when known)."""
    return [tval for tval, _ in blended_top_tracks(artist, 10)[0]]


def _who_plays(key):
    """
    The artist a track counts as for no two in a row: the first act tagged, so 'Bob Marley & The
    Wailers' and 'Bob Marley' count as one, and on a various artists album named 'Artist - Title',
    that artist. None for a track the library doesn't hold, which never counts as a repeat.
    """
    import library   # here rather than at the top: library imports engine
    row = library.track_row(key)
    if not row:
        return None
    artist = _row_artist(row)
    name = row.get("Name") or ""
    if " - " in name and artist_key(artist) in ("various artists", "various"):
        artist = name.split(" - ", 1)[0]
    return artist_key(primary_artist(artist) or artist) or None


def weave(lists, combine, pattern=None):
    """
    One config's keys after another's, as a playlist's Mix says: "append" keeps each config's
    run whole, one after the next; "alternate" takes turns, pattern[i] from config i each time
    round, until every list is used up; "shuffle" mixes them all together with no two tracks by
    the same artist in a row where that can be managed.
    """
    lists = [list(keys) for keys in lists]
    if combine == "append":
        return [k for keys in lists for k in keys]
    if combine == "alternate":
        counts = [max(1, int(n or 1)) for n in (pattern or [])]
        counts += [1] * (len(lists) - len(counts))
        out = []
        while any(lists):
            for keys, n in zip(lists, counts):
                out.extend(keys[:n])
                del keys[:n]
        return out
    keys = [k for keys in lists for k in keys]
    random.shuffle(keys)
    return spread_artists(keys)


def combine_finish(by_config, combine, pattern, seed_info, report):
    """
    After every config of a mix has built. To YouTube or Tidal the woven list goes once, here.
    In JRiver each config's tracks are already queued, one config after another, so Append is
    done; Shuffle and Alternate reorder what's queued after the current track, which stays put.
    """
    lists = [by_config.get(i, []) for i in range(max(by_config) + 1)] if by_config else []
    if output_streaming():
        keys = weave(lists, combine, pattern)
        if keys:
            send_to_jriver(keys, seed_info=seed_info, report=report)
        return
    if combine == "append" or sum(1 for keys in lists if keys) < 2 or (REVIEW_MODE and not VOICE_TAKEOVER):
        return
    zone = LAST_OUTPUT_ID
    info = get_playing_info(zone) if zone else None
    try:
        pos = int((info or {}).get("PlayingNowPosition", -1))
    except (TypeError, ValueError):
        pos = -1
    rows = playing_now_rows(zone) if info else []
    tail = [str(r.get("Key")) for r in rows[pos + 1:]]
    if not tail:
        return
    woven = [k for k in weave(lists, combine, pattern) if k in tail]
    woven += [k for k in tail if k not in woven]   # anything else queued after the build stays, at the end
    if woven == tail:
        return
    for idx in range(len(rows) - 1, pos, -1):
        remove_from_playing_now(idx, zone)
    queue_tracks(woven, zone)
    if combine == "alternate":
        counts = [max(1, int(n or 1)) for n in (pattern or [])] + [1] * (len(lists) - len(pattern or []))
        report("  " + t("Mix: alternating, {pattern}.", pattern=", ".join(
            t("{n} from config {i}", n=n, i=i + 1) for i, n in enumerate(counts[:len(lists)]))))
    else:
        report("  " + t("Mix: shuffled together."))


def spread_artists(keys, keep=None, after=None):
    """
    The playlist with no two tracks by the same artist in a row, where it allows that; where it
    doesn't (one artist left at the end), the repeats stay. Moves as little as it can: a repeat
    swaps with the next track by someone else, so an order such as similar first barely changes.
    keep: the track already playing after a fast start, which stays first. after: the track
    before keys in Playing Now (a Drift round), so the join is checked too.
    """
    keys = list(keys)
    out = []
    if keep and keys and str(keys[0]) == str(keep):
        out.append(keys.pop(0))
    who = {str(k): _who_plays(k) for k in keys}
    prev = _who_plays(out[-1]) if out else (_who_plays(after) if after else None)
    while keys:
        pick = next((i for i, k in enumerate(keys) if who[str(k)] is None or who[str(k)] != prev), 0)
        counts = {}
        for k in keys:
            a = who[str(k)]
            if a is not None and a != prev:
                counts[a] = counts.get(a, 0) + 1
        if counts:   # an artist holding over half of what's left must go now, or it can't be spread
            top = max(counts, key=counts.get)
            if counts[top] * 2 > len(keys):
                pick = next(i for i, k in enumerate(keys) if who[str(k)] == top)
        out.append(keys.pop(pick))
        prev = who[str(out[-1])]
    return out


# --- At least (Settings > Filters, Ben 7 Nov 2026) ---------------------------------------
# A filter set to "At least 20% of each playlist matches" doesn't leave anything out: after the build,
# apply_shares makes sure that share of the playlist matches, by swapping tracks that don't for tracks
# by artists you own that do, found deeper in the similar-artist lists already fetched for the
# playlist's artists. Short of that, the usual tracks stay and the console says how far short it fell.


def _shares(played):
    """The At least filters a build runs under (its PlayedFilter's), or []."""
    active = getattr(played, "filters", None) if played is not None else None
    return list(getattr(active, "shares", None) or [])


def share_not_here(played, report, why):
    """One line per At least filter, for a build its share can't apply to (one artist's tracks)."""
    for item in _shares(played):
        report("  " + t("{name}: {why}, so its share doesn't apply here.", name=item["name"], why=why))


def _cached_lists(kind, artist):
    """Every cached list of this kind for an artist, from any source and any depth ([[names]])."""
    a = artist_key(artist)
    if not a:
        return []
    with _cache_lock:
        rows = db().execute("SELECT payload FROM cache WHERE kind=? AND key >= ? AND key < ?",
                            (kind, a + "|", a + "}")).fetchall()   # "|" is followed by "}": just this artist's keys
    out = []
    for (payload,) in rows:
        try:
            names = json.loads(payload) or []
        except ValueError:
            continue
        out.append([n if isinstance(n, str) else (n[0] if isinstance(n, (list, tuple)) and n else str(n))
                    for n in names])
    return out


def _share_tracks(item, active, keys, artists, played, per_artist, want):
    """
    Tracks that count towards this filter's share, for the playlist: [(key, artist)], at most `want`.
    Its artists are the ones you own whose tracks count, found in the similar-artist lists already cached
    for the playlist's artists and seeds, most lists first; per artist, its top tracks you own first.
    """
    import library   # here rather than at the top: library imports engine
    with library._lock:
        rows = list(library._tracks)
    by_artist = {}
    for row in rows:
        if active.counts_for(item, row.get("Key"), row):
            by_artist.setdefault(artist_key(_row_artist(row)), []).append(row)
    if not by_artist:
        return []
    have = {str(k) for k in keys}
    per = {}
    for k in have:
        a = artist_key(_row_artist(library.track_row(k) or {}))
        per[a] = per.get(a, 0) + 1
    rank = {}   # artist key -> (lists it's in, best place in any)
    for name in dict.fromkeys(artists):
        for names in _cached_lists("similar", name):
            for place, other in enumerate(names):
                a = artist_key(other)
                if a in by_artist:
                    lists, best = rank.get(a, (0, place))
                    rank[a] = (lists + 1, min(best, place))
    out = []
    for a in sorted(rank, key=lambda a: (-rank[a][0], rank[a][1])):
        room = per_artist - per.get(a, 0)
        if room <= 0:
            continue
        top = {}
        for names in _cached_lists("top_tracks", _row_artist(by_artist[a][0])):
            for place, title in enumerate(names):
                top.setdefault(library.norm(title), place)
        def order(row):
            place = top.get(library.norm(row.get("Name") or ""))
            try:
                plays = float(row.get("Number Plays") or 0)
            except ValueError:
                plays = 0
            return (place is None, place or 0, -plays)
        for row in sorted(by_artist[a], key=order):
            if room <= 0 or len(out) >= want:
                break
            key = str(row.get("Key"))
            if key in have:
                continue
            use = played.pick(key) if played is not None else key
            if use and str(use) not in have and active.counts_for(item, use):
                have.add(str(use))
                out.append((str(use), _row_artist(library.track_row(use) or row)))
                room -= 1
        if len(out) >= want:
            break
    return out


def apply_shares(keys, played, report, keep=(), per_artist=None, artists=()):
    """
    Each At least filter's share of the playlist, as near as it can: tracks that count are swapped in for
    the last of those that don't (never one in keep, never one another At least filter counts), spread
    through the playlist rather than left at the end. artists: the build's seeds, whose similar-artist
    lists are read too. Returns the keys, in order.
    """
    shares = _shares(played)
    if not shares or not keys:
        return keys
    if output_streaming():
        for item in shares:
            report("  " + t("{name}: the playlist goes to YouTube or Tidal, so its share doesn't apply.", name=item["name"]))
        return keys
    import library   # here rather than at the top: library imports engine
    library.ensure_loaded()
    active = played.filters
    keys = [str(k) for k in keys]
    keep = {str(k) for k in keep if k}
    import filters as filter_settings
    for item in shares:
        total = len(keys)
        need = -(-total * filter_settings.share_of(item) // 100)   # rounded up
        have = sum(1 for k in keys if active.counts_for(item, k))
        if have < need:
            others = [o for o in shares if o is not item]
            out = [k for k in reversed(keys) if k not in keep and not active.counts_for(item, k)
                   and not any(active.counts_for(o, k) for o in others)]
            names = list(artists) + [_row_artist(library.track_row(k) or {}) for k in keys]
            found = _share_tracks(item, active, keys, [n for n in names if n], played,
                                  per_artist or TRACKS_PER_ARTIST_PICK, min(need - have, len(out)))
            if found:
                report("  " + t("Looking deeper in the similar artists for {name}: {artists}.", name=item["name"],
                                artists=", ".join(dict.fromkeys(a for _, a in found))))
                gone = set(out[:len(found)])
                keys = [k for k in keys if k not in gone]
                step = len(keys) / (len(found) + 1)
                for i, (key, _artist) in reversed(list(enumerate(found))):   # spread through, back to front
                    keys.insert(max(1 if keep else 0, int(round((i + 1) * step))), key)
                have += len(found)
        pct = round(100 * have / total) if total else 0
        if have >= need:
            report("  " + t("{name}: {have} of {total} tracks ({pct}%), as asked.", name=item["name"], have=have,
                            total=total, pct=pct))
        else:
            report("  " + t("{name}: {have} of {total} tracks ({pct}%), short of the {share}% asked for: no more of the "
                            "similar artists you own match it. The usual tracks fill the rest.", name=item["name"],
                            have=have, total=total, pct=pct, share=filter_settings.share_of(item)))
    return keys


def finish_playlist(keys, drift, fast, seed_info, report, detail=""):
    """
    Sends a first pass, then lets Drift top it up. JRiver output: the first pass
    is queued now and each Drift round is added to the end as it's found (after
    a fast start, everything is added behind the playing track). With added
    playlists (Play tab), Drift runs first and everything is sent together, so
    they sit around the whole set. YouTube output: Drift runs first, as the link
    is made once. With an At least filter, Drift runs first too, so the share is
    worked out over the whole playlist before it's sent. Returns how many were sent.
    """
    keys = spread_artists(add_deep_cuts(keys, seed_info, report), keep=fast.key)
    shares = bool(_shares(drift.played))
    if shares:
        drift.run(keys)
        keys = apply_shares(keys, drift.played, report, keep=[fast.key], per_artist=drift.per_artist,
                            artists=[a for a, _ in drift.seed_pairs])
        keys = spread_artists(keys, keep=fast.key)
        if not mix_active() and not output_streaming():
            mix_skipped(report)
            rest = fast.rest(keys)
            if rest:
                report(sending_message(len(keys), detail))
                send_to_jriver(rest, seed_info=seed_info, report=report, append=fast.started)
            return len(keys)
    if mix_active():
        if not shares:
            drift.run(keys)
        keys = spread_artists(keys, keep=fast.key)
        final = combine_with_mix(keys, report)
        rest = fast.rest(final)
        if rest:
            report(sending_message(len(final), detail))
            send_to_jriver(rest, seed_info=seed_info, report=report, append=fast.started)
        return len(final)
    mix_skipped(report)
    if output_streaming():
        if not shares:
            drift.run(keys)
        keys = spread_artists(keys)
        if keys:
            report(sending_message(len(keys), detail))
            send_to_jriver(keys, seed_info=seed_info, report=report)
        return len(keys)
    rest = fast.rest(keys)
    if rest:
        report(sending_message(len(keys), detail))
        send_to_jriver(rest, seed_info=seed_info, report=report, append=fast.started)

    def send_round(new):   # each Drift round goes on the end, checked against the track before it
        new = spread_artists(new, after=keys[-len(new) - 1] if len(keys) > len(new) else None)
        keys[-len(new):] = new
        send_to_jriver(new, seed_info=seed_info, report=report, append=True)
    drift.run(keys, on_round=send_round)
    return len(keys)


# --- If All Else Fails (Settings > Playlist, per playlist type and device) ---------------
# When a build finds nothing at all, rather than ending silently: shuffle songs in the
# seed's genre, at a similar tempo where BPM tags allow. A voice command hears why first.
FALLBACK_SETTINGS = {"artists": "IF_ALL_ELSE_FAILS_ARTISTS", "tracks": "IF_ALL_ELSE_FAILS_TRACKS",
                     "top": "IF_ALL_ELSE_FAILS_TOP", "vibe": "IF_ALL_ELSE_FAILS_VIBE"}
FALLBACK_BPM_SPREAD = 0.10   # within 10% of the seed's BPM
FALLBACK_BPM_MIN = 10        # fewer tracks than this (or than the playlist needs) at that tempo: genre only
FALLBACK_SPEECH_WAIT = 4.0   # seconds between the spoken message starting and the music, when its length is unknown
NO_MATCH = "I couldn't find a match. Please try another seed."
APP_NO_MATCH = N_("Couldn't find a match. Please try another seed, see the console for more information.")
LAST_NO_MATCH = False        # this build ended with nothing at all and no fallback (the app shows APP_NO_MATCH)


def fallback_on(kind):
    """If All Else Fails for this playlist type, as set (the button's settings included). Off to start."""
    return os.getenv(FALLBACK_SETTINGS.get(kind, ""), "0").strip().lower() in ("1", "true", "yes")


def fallback_spoken():
    """
    Say why in the room first: If All Else Fails' message spoken in the zone before the music, on voice
    and shortcut builds. One setting for every playlist type. Off to start, as the message is a WAV
    played in JRiver, so it shows up in Playing Now.
    """
    return os.getenv("FALLBACK_SPOKEN", "0").strip().lower() in ("1", "true", "yes")


FALLBACK_MODES = ("shuffle", "file", "playlist")   # Shuffle Genre, Run File, Play Playlist
FALLBACK_RAN_FILE = False    # If All Else Fails ran its file this build, so Run After Building doesn't run it too
FALLBACK_HANDLED = False     # If All Else Fails did something this build (tracks sent, or a file run)


def fallback_mode(kind):
    """What If All Else Fails does for this playlist type: shuffle, file or playlist."""
    mode = os.getenv(f"{FALLBACK_SETTINGS.get(kind, '')}_MODE", "shuffle").strip().lower()
    return mode if mode in FALLBACK_MODES else "shuffle"


def _genres(row):
    return [g.strip() for g in (row.get("Genre") or "").split(";") if g.strip()]


def _bpm(row):
    try:
        return float(str(row.get("BPM") or "0").strip() or 0)
    except ValueError:
        return 0.0


def _row_artist(row):
    return deinvert_the((row.get("Artist") or "").split(";")[0].strip())


def seed_genre(seed_info):
    """
    (genre, bpm, where it came from) for a seed: the seed track's Genre tag when it's in the
    library, otherwise the artist's most common genre there. (None, None, "") with neither.
    """
    import library
    library.ensure_loaded()
    seed_info = seed_info or {}
    row = library.track_row(seed_info.get("FileKey")) if seed_info.get("FileKey") else None
    if row is None and seed_info.get("Name"):
        key = library.find_track_key(seed_info.get("Artist") or "", seed_info["Name"])
        row = library.track_row(key) if key else None
    bpm = (_bpm(row) or None) if row else None
    if row and _genres(row):
        return _genres(row)[0], bpm, N_("the seed track's Genre tag")
    artist = _row_artist(seed_info) or (_row_artist(row) if row else "")
    if not artist:
        return None, None, ""
    from collections import Counter
    counts = Counter(_genres(r)[0] for r in list(library._by_key.values())
                     if _genres(r) and artist_key(_row_artist(r)) == artist_key(artist))
    if counts:
        return counts.most_common(1)[0][0], bpm, t("{artist}'s most common genre in your library", artist=artist)
    return None, None, ""


def genre_shuffle(kind, genre, bpm, seed_info, report=print):
    """
    The fallback playlist: the playlist type's usual number of tracks in genre, shuffled, at most
    the type's tracks per artist, with the seed artist, Skip Recently Played and Settings > Filters
    left out. Within FALLBACK_BPM_SPREAD of bpm when enough tracks have a BPM tag that close.
    Returns (keys, at_tempo).
    """
    import library
    count = {"artists": SIMILAR_ARTIST_TRACK_COUNT, "tracks": SIMILAR_TRACK_COUNT, "top": TOP_TRACKS_COUNT,
             "vibe": VIBE_TRACK_COUNT}.get(kind, 30)
    per_artist = {"artists": TRACKS_PER_ARTIST_PICK, "tracks": SIMILAR_TRACK_PER_ARTIST,
                  "vibe": VIBE_PER_ARTIST}.get(kind, 3)
    seed_artist = artist_key(_row_artist(seed_info or {}))
    seed_key = str((seed_info or {}).get("FileKey") or "")
    played = PlayedFilter(kind, report=report, filters=True)
    wanted = genre.lower()
    pool = [r for r in list(library._by_key.values())
            if wanted in [g.lower() for g in _genres(r)] and str(r.get("Key")) != seed_key
            and artist_key(_row_artist(r)) != seed_artist and played.fresh(r.get("Key"))]
    at_tempo = False
    if bpm:
        near = [r for r in pool if _bpm(r) and abs(_bpm(r) - bpm) <= bpm * FALLBACK_BPM_SPREAD]
        if len(near) >= min(count, FALLBACK_BPM_MIN):
            pool, at_tempo = near, True
    random.shuffle(pool)
    keys, per = [], {}
    for r in pool:
        owner = artist_key(_row_artist(r))
        if per.get(owner, 0) >= per_artist:
            continue
        per[owner] = per.get(owner, 0) + 1
        keys.append(str(r["Key"]))
        if len(keys) >= count:
            break
    played.done()
    return keys, at_tempo


def speak_in_zone(text, zone, report=print):
    """
    Says text in a JRiver zone: Windows' own text-to-speech saved as a WAV, then played there.
    Returns how many seconds it lasts (0 if it couldn't be played), so the music waits for it.
    """
    if os.name != "nt" or zone is None:
        return 0.0
    import subprocess
    import tempfile
    import wave
    path = os.path.join(tempfile.gettempdir(), "24bit7_message.wav")
    said = text.replace("'", "''")
    script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.SetOutputToWaveFile('{path}'); $s.Speak('{said}'); $s.Dispose()")
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=20, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), capture_output=True)
        with wave.open(path) as w:
            seconds = w.getnframes() / float(w.getframerate() or 1)
        r = requests.get(f"{JRIVER_BASE}/Playback/PlayByFilename", params={"Filenames": path, "Zone": zone},
                         auth=AUTH, timeout=10)
        r.raise_for_status()
        return seconds or FALLBACK_SPEECH_WAIT
    except Exception as e:
        report("  " + t("Note: the message couldn't be spoken in the room ({value}).", value=str(e)[:100]))
        return 0.0


def _say_first(spoken, seed_info, report):
    """A voice command: say why in the room first, then carry on once the message has played."""
    if not OUTPUT_OVERRIDE or (REVIEW_MODE and not VOICE_TAKEOVER) or not fallback_spoken():
        return
    seconds = speak_in_zone(spoken, output_zone(seed_info, None, report), report)
    for _ in range(int(min(seconds + 0.5, 12) * 10) if seconds else 0):
        check_cancelled()
        time.sleep(0.1)


def if_all_else_fails(kind, seed_info, report=print, why=N_("nothing suggested is in your library")):
    """
    A build found nothing at all. When If All Else Fails is on for this type, it does what it's set
    to: shuffle songs in the seed's genre (at a similar tempo where BPM tags allow), run a file, or
    play a JRiver playlist. Returns how many tracks went out (0 for a file; FALLBACK_HANDLED says it
    ran). Not when an added playlist already played (the caller only asks when nothing did).
    """
    global LAST_NO_MATCH, FALLBACK_RAN_FILE, FALLBACK_HANDLED
    check_cancelled()
    FALLBACK_RAN_FILE = FALLBACK_HANDLED = False
    asked = {"artists": SIMILAR_SOURCES, "tracks": SIMILAR_TRACK_SOURCES, "top": TOP_TRACK_SOURCES}.get(kind)
    if why == "nothing suggested is in your library" and lastfm_alone(asked):
        why = N_("Last.fm turned the key away")   # the honest reason, not "nothing is in your library"
    if not fallback_on(kind):
        report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and If All Else Fails is off for this playlist type (the button's Playlist page).", why=t(why)))
        LAST_NO_MATCH = True
        return 0
    mode, setting = fallback_mode(kind), FALLBACK_SETTINGS.get(kind, "")
    if mode == "file":
        path = os.getenv(f"{setting}_PATH", "").strip().strip('"')
        if REVIEW_MODE and not VOICE_TAKEOVER:
            report(t("I couldn't find a match. Please try another seed. The build was empty because {why}. If All Else Fails is set to run a file, which doesn't happen in Review Mode.", why=t(why)))
            LAST_NO_MATCH = True
            return 0
        if not path or not os.path.isfile(path):
            report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and If All "
                     "Else Fails' file {path} wasn't found.", why=t(why), path=path) if path else
                   t("I couldn't find a match. Please try another seed. The build was empty because {why}, and If All "
                     "Else Fails' file hasn't been chosen (the button's Playlist page).", why=t(why)))
            LAST_NO_MATCH = True
            return 0
        spoken = f"I couldn't find a match, running {os.path.splitext(os.path.basename(path))[0]}"   # said in the room
        report(t("I couldn't find a match, running {name}.", name=os.path.splitext(os.path.basename(path))[0]))
        report("  " + t("Why: {why}. If All Else Fails: {basename}.", why=why, basename=os.path.basename(path)))
        _say_first(spoken, seed_info, report)
        if run_file(path, report, "If All Else Fails"):
            FALLBACK_RAN_FILE = FALLBACK_HANDLED = True
        else:
            LAST_NO_MATCH = True
        return 0
    if mode == "playlist":
        pid = os.getenv(f"{setting}_PLAYLIST", "").strip()
        name = os.getenv(f"{setting}_PLAYLIST_NAME", "").strip() or "the chosen playlist"
        if not pid:
            report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and no playlist has been chosen for If All Else Fails (the button's Playlist page).", why=t(why)))
            LAST_NO_MATCH = True
            return 0
        try:
            import saved_playlists
            keys = saved_playlists.playlist_keys(pid)
        except Exception:
            keys = None
        if not keys:
            report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and If All "
                     "Else Fails' playlist {name} couldn't be read from JRiver.", why=t(why), name=name) if keys is None
                   else t("I couldn't find a match. Please try another seed. The build was empty because {why}, and If "
                          "All Else Fails' playlist {name} is empty or no longer there.", why=t(why), name=name))
            LAST_NO_MATCH = True
            return 0
        spoken = f"I couldn't find a match, playing {name}"   # said in the room
        report(t("I couldn't find a match, playing {name}.", name=name))
        report("  " + t("Why: {why}. If All Else Fails: {keys_count} tracks from {name}, as JRiver gives them.", why=why, keys_count=len(keys), name=name))
        _say_first(spoken, seed_info, report)
        send_to_jriver(keys, seed_info=seed_info, report=report)
        FALLBACK_HANDLED = True
        return len(keys)
    genre, bpm, source = seed_genre(seed_info)
    if not genre:
        report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and there's no genre for the seed in your library to fall back on.", why=t(why)))
        LAST_NO_MATCH = True
        return 0
    keys, at_tempo = genre_shuffle(kind, genre, bpm, seed_info, report)
    keys = spread_artists(keys)
    if not keys:
        report(t("I couldn't find a match. Please try another seed. The build was empty because {why}, and nothing else in {genre} could be used.", why=t(why), genre=genre))
        LAST_NO_MATCH = True
        return 0
    spoken = f"I couldn't find a match, shuffling songs in {genre}" + (" at a similar tempo" if at_tempo else "")
    report(t("I couldn't find a match, shuffling songs in {genre} at a similar tempo.", genre=genre) if at_tempo
           else t("I couldn't find a match, shuffling songs in {genre}.", genre=genre))
    if at_tempo:
        report("  " + t("Why: {why}. Genre from {source}, {bpm} BPM give or take {spread}%. If All Else Fails: {count} "
                        "tracks.", why=t(why), source=t(source), bpm=f"{bpm:.0f}", spread=int(FALLBACK_BPM_SPREAD * 100),
                        count=len(keys)))
    else:
        report("  " + t("Why: {why}. Genre from {source}. If All Else Fails: {count} tracks.", why=t(why),
                        source=t(source), count=len(keys)))
    _say_first(spoken, seed_info, report)
    send_to_jriver(keys, seed_info=seed_info, report=report)
    FALLBACK_HANDLED = True
    return len(keys)


PLAYING_NOW_ARTIST_FIGURES = {   # Similar Artists' Playing Now column (Settings > Playlist): key -> (default, low, high)
    "PN_SAMPLE_ARTISTS": (5, 1, 20),              # Artists sampled from Playing Now
    "PN_ARTISTS_PER_SAMPLE": (4, 1, 20),          # Number of artists, per sampled artist
    "PN_TRACKS_PER_ARTIST_POOL": (5, 1, 20),      # Number of artist's top tracks
    "PN_TRACKS_PER_ARTIST_PICK": (3, 1, 20),      # Tracks per artist selection
    "PN_SIMILAR_ARTIST_TRACK_COUNT": (30, 5, 100),  # Limit total tracks to
}
PLAYING_NOW_SESSION = "Playing Now (Multiple Tracks)"   # a Playing Now build's seed, in Discover's Session list
DELIVER_DEPTH = 3   # a similar artist that gives no library track is skipped; read at most this many times the share


def _env_now():
    """.env as it is on disk right now (the Seed and Playing Now settings are read fresh each build)."""
    from dotenv import dotenv_values
    try:
        return {k: (v or "") for k, v in dotenv_values(ENV_FILE).items()}
    except Exception:
        return {}


def _figures_env():
    """
    Where a build's Playing Now figures come from (Ben, 3 Dec 2026): the playlist's own, laid over .env, which
    keeps the one set every playlist shared before, for a playlist made before it had its own.
    """
    env = _env_now()
    env.update({k: v for k, v in PROFILE.items() if k.startswith("PN_")})
    return env


def _figure(env, key, default, low, high):
    try:
        return max(low, min(high, int(str(env.get(key, "")).strip())))
    except ValueError:
        return default


def play_seed_is_playing_now():
    """The Play tab's Seed: True for Playing Now. Windows (Main) app builds only; voice, shortcuts and Non-stop
    always seed from the current track."""
    return _env_now().get("PLAY_SEED", "current").strip().lower() == "playing_now"


def playing_now_artist_figures(review=False):
    """
    Similar Artists' Playing Now figures. A Review build uses Review Mode's Playing Now column
    when its Mirror Playing Now is unticked (REVIEW_SAME_ARTISTS_PN=0).
    """
    env = _figures_env()
    use_review = review and env.get("REVIEW_SAME_ARTISTS_PN", "1").strip().lower() in ("0", "false", "no")
    out = {}
    for key, (default, low, high) in PLAYING_NOW_ARTIST_FIGURES.items():
        value = _figure(env, key, default, low, high)
        out[key] = _figure(env, "REVIEW_" + key, value, low, high) if use_review else value
    limit = env.get("PN_SIMILAR_ARTIST_TRACK_LIMIT", "1").strip() or "1"
    if use_review:
        limit = env.get("REVIEW_PN_SIMILAR_ARTIST_TRACK_LIMIT", "").strip() or limit
    out["PN_SIMILAR_ARTIST_TRACK_LIMIT"] = limit.lower() in ("1", "true", "yes")
    return out


def playing_now_artists(rows):
    """The distinct artists in Playing Now rows, first-seen order, as the sources know them."""
    names = {}
    for r in rows:
        name = deinvert_the((r.get("Artist") or "").split(";")[0].strip())
        if name and name != "Unknown":
            names.setdefault(artist_key(name), name)
    return list(names.values())


def _same_act(a, b):
    """
    Two artist keys taken for the same act: one is a whole word or words inside the other and the
    shorter has five letters or more, so Nick Cave and Nick Cave & The Bad Seeds match while Air
    and Air Supply, or Muse and Amused, don't. A narrow rule on names, like the rest of matching.
    """
    short, long = sorted((a, b), key=len)
    return len(short) >= 5 and short != long and re.search(r"(?<!\w)" + re.escape(short) + r"(?!\w)", long) is not None


def inner_circle(circle, fetch, agree, exclude=(), key=lambda x: x, same_act=True, label=str):
    """
    Consensus: `circle` holds the seed's closest neighbours (or what was sampled from Playing
    Now); fetch(member) gives each member's own neighbours, best first. What's on `agree` or more
    of those lists comes back after the circle members themselves, in order of how many lists it's
    on. key(item) is how two items are known to be the same; a neighbour whose name contains a
    circle member's or a seed's (or the other way round) is taken for the same act and skipped when
    same_act is set. Returns ([(item, [what it stands on])], how many were skipped as the same act).
    """
    members = list(circle)
    member_keys = {key(m) for m in members}
    excluded = set(exclude) | member_keys
    counts, first = {}, {}
    for member in members:
        check_cancelled()
        seen = set()
        for n, item in enumerate(fetch(member)):
            k = key(item)
            if k in seen:
                continue
            seen.add(k)
            counts[k] = counts.get(k, 0) + 1
            first.setdefault(k, (len(first), item))
    out = [(m, [t("circle")]) for m in members]
    same = 0
    for k, c in sorted(counts.items(), key=lambda kv: (-kv[1], first[kv[0]][0])):
        if c < agree or k in excluded:
            continue
        item = first[k][1]
        if same_act and any(_same_act(k, other) for other in excluded if isinstance(other, str)):
            same += 1
            continue
        out.append((item, [t("on {count} of {size} lists", count=c, size=len(members))]))
    return out, same


def inner_circle_tracks(circle, agree, report):
    """
    Consensus for Track Matching: each circle track's own similar tracks are fetched, and the
    tracks on `agree` or more of those lists come back behind the circle itself, as the candidate
    list the build then matches against the library. Returns (candidates, agree as used).
    """
    agree = max(2, min(agree, len(circle))) if len(circle) >= 2 else 1
    report("  " + t("Consensus: {names} (circle of {size}, agree on {agree})",
                    names="; ".join(f"{a} - {tl}" for a, tl in circle), size=len(circle), agree=agree))
    candidates, _ = inner_circle(circle, lambda m: [p for p, _ in similar_track_candidates([m[0]], m[1], report)[0]],
                                 agree, key=lambda p: (artist_key(p[0]), clean_name(p[1])), same_act=False)
    agreed = len(candidates) - len(circle)
    report("  " + t("{agreed} tracks on {agree} or more of their lists.", agreed=agreed, agree=agree))
    if not agreed:
        report("  " + t("Note: Consensus found no tracks the circle agrees on. A bigger circle or fewer agreeing "
                        "would find more; Drift fills in if it's on."))
    return candidates, agree


def deezer_radio_only():
    """True when Deezer Radio is the only Similar Artists source ticked: the build takes its songs as they come."""
    return [s for s in SIMILAR_SOURCES if s in PROVIDERS or s in SONG_SOURCES] == [DEEZER_RADIO]


def _radio_ranked(heard):
    """One artist's radio over several askings: the songs named most often first, then as first heard."""
    counts, order = {}, []
    for artist, title in heard:
        ident = (artist_key(artist), clean_name(title))
        if ident not in counts:
            counts[ident] = [0, (artist, title)]
            order.append(ident)
        counts[ident][0] += 1
    return [counts[i][1] for i in sorted(order, key=lambda i: -counts[i][0])]


def create_deezer_radio_playlist(report, seed_info, seeds, sampled, pn_keys, seed_tracks, target, per_artist, label,
                                 session_seed):
    """
    Artist Matching with Deezer Radio as its only source (Ben, 1 Dec 2026: "Yes, build step one"). Called by
    create_similar_playlist once the seed is settled, in place of the artist list and each artist's top tracks:
      1. Each seed artist's radio is asked at least twice (once each when several artists seed), and again, up
         to four times (twice), while the songs you own would not yet give a choice.
      2. The songs named most often come first, the seeds taking turns. Each is looked up in the library and
         logged to the session, hit or miss, until there are twice as many as wanted.
      3. The playlist is picked from those at random, the earlier the more likely, at most per_artist by one
         artist, the seed artist included. Match Tempo, Skip Tracks Played, the filters, the Moderator, Deep
         Cuts, Drift and the fast start all work as for any Artist Matching build.
    target 0: no limit, so everything owned from the first askings, in the same per-artist allowance.
    sampled: the seeds are artists sampled from Playing Now (pn_keys, its tracks, are left out).
    """
    import library   # here rather than at the top: library imports engine
    target = min(target, DEEZER_RADIO_MOST) if target else target   # the page's box stops there too
    report("  " + (t("Deezer Radio is the only source ticked: songs from the artist's radio, at most {per} by one "
                     "artist (target {target} tracks).", per=per_artist, target=target) if target else
                   t("Deezer Radio is the only source ticked: songs from the artist's radio, at most {per} by one "
                     "artist (no limit on total tracks).", per=per_artist)))
    session_id = session_start("similar", session_seed)
    fast = FastStart(seed_info, report)
    first_key = typed_seed_key(seed_info, seeds, session_id, report)
    fast.play(first_key)
    keep = [seed_info.get("FileKey"), first_key]
    played = PlayedFilter("artists", keep=keep, report=report, filters=True)
    tempo = TempoMatch("artists", keep, report)
    GenreMatch("artists", [*keep, *pn_keys], report, playing_now=sampled)
    drift = Drift("artists", target, session_id, report, per_artist=per_artist, exclude_keys=[*keep, *pn_keys],
                  seed=label, played=played)
    for seed in seeds:
        drift.mark_seed(seed, "" if sampled else (seed_info.get("Name") or ""))
    wanted = target + moderator_extra(target) if target else None   # extra, so what the Moderator removes is replaced
    pool_size = wanted * VARIETY_POOL if wanted else None
    use_stream = bool(output_streaming())
    seed_keys = {artist_key(s) for s in seeds}
    playing = "" if sampled else clean_name(seed_info.get("Name") or "")
    heard = {seed: [] for seed in seeds}   # seed artist -> every (artist, title) its radio has given
    owned = {}                             # (artist key, title) -> its library key or None, looked up once

    def lookup(artist, title):
        ident = (artist_key(artist), clean_name(title))
        if ident not in owned:
            owned[ident] = (find_jriver_key_by_track(artist, title) if use_stream
                            else library.find_track_key(artist, title))
        return owned[ident]

    def in_turn():
        """Every seed's songs, most often named first, the seeds taking turns; the playing track left out."""
        lists, out, seen = [_radio_ranked(heard[s]) for s in seeds], [], set()
        for i in range(max((len(songs) for songs in lists), default=0)):
            for seed, songs in zip(seeds, lists):
                if i >= len(songs):
                    continue
                artist, title = songs[i]
                ident = (artist_key(artist), clean_name(title))
                if ident in seen or (playing and ident[1] == playing and ident[0] in seed_keys):
                    continue
                seen.add(ident)
                out.append((artist, title, seed))
        return out

    def enough(songs):
        """True once the songs you own, in each artist's allowance, would give the choice wanted."""
        if pool_size is None or use_stream:   # no limit, or nothing can be checked yet: the first askings do
            return True
        per, fit = {}, 0
        for artist, title, _seed in songs:
            key = lookup(artist, title)
            owner = owner_key(artist, key) if key else None
            if key and per.get(owner, 0) < per_artist * VARIETY_POOL:
                per[owner] = per.get(owner, 0) + 1
                fit += 1
                if fit >= pool_size:
                    return True
        return False

    least, most = DEEZER_RADIO_SHARED if len(seeds) > 1 else DEEZER_RADIO_ASKS
    asked = 0
    while asked < most:
        check_cancelled()
        got = 0
        for seed in seeds:
            songs = [(canonicalise_conjunction(a), normalise_punctuation(name)) for a, name in deezer_radio(seed)
                     if a and name]
            heard[seed] += songs
            got += len(songs)
        asked += 1
        if not got or (asked >= least and enough(in_turn())):   # nothing came back: asking again won't help
            break
    songs = in_turn()
    for seed in seeds:
        if not heard[seed]:
            report("  " + t("Note: Deezer Radio has no songs for {seed}.", seed=seed))
    if songs:
        report("  " + tn("Deezer Radio: {songs} songs by {artists} artists, from asking once.",
                         "Deezer Radio: {songs} songs by {artists} artists, from asking {count} times.", asked,
                         songs=len(songs), artists=len({artist_key(a) for a, _, _ in songs})))
    if use_stream:   # Tidal is slow to ask, so only a little over what's wanted; the rest one by one if needed
        ahead = (wanted or len(songs)) * (1 if output_is_tidal() else 2)
        prefetch_youtube_ids([(a, name) for a, name, _ in songs[:ahead]])

    keys, per, checked = [], stack_per(), set()   # a stack's earlier sources count too (2 Dec 2026)
    if first_key:
        keys.append(first_key)
        per[artist_key(seeds[0])] = per.get(artist_key(seeds[0]), 0) + 1
        drift.per[artist_key(seeds[0])] = 1
    pool, pool_keys, pool_per = [], set(), dict(per)   # pool: (artist, title, key, sources, owner), best first
    for artist, title, seed in songs:
        if pool_size is not None and len(keys) + len(pool) >= pool_size:
            break
        ident = (artist_key(artist), clean_name(title))
        if pool_per.get(ident[0], 0) >= per_artist * VARIETY_POOL:
            continue
        checked.add(ident)
        key = lookup(artist, title)
        session_log(session_id, artist, title, [DEEZER_RADIO_NAME], found=bool(key),
                    seed=seed_tracks.get(artist_key(seed)))
        if not key:
            report("    " + t("{found_label}: {artist} - {title}", found_label=found_label(False), artist=artist,
                              title=title))
            continue
        owner = owner_key(artist, key)   # counted as tagged in the library
        if key in keys or str(key) in pool_keys or str(key) in pn_keys \
                or pool_per.get(owner, 0) >= per_artist * VARIETY_POOL:
            continue
        use = played.pick(key)   # may be another copy you own of the same song
        if use and use not in keys and str(use) not in pool_keys and str(use) not in pn_keys:
            pool.append((artist, title, use, [DEEZER_RADIO_NAME], owner))
            pool_keys.add(str(use))
            pool_per[owner] = pool_per.get(owner, 0) + 1
            fast.play(use)
            report("    " + t("{found_label}: {artist} - {title}", found_label=found_label(True), artist=artist,
                              title=owned_name(title, use)))
    if tempo.mode == "prefer":   # the tempos closest to the seed's first
        pool = tempo.order(pool, lambda item: item[2])
    if wanted:
        picks = pick_varied(pool, wanted - len(keys), per, per_artist, keep=fast.key)
    else:
        picks = pick_in_order(pool, len(pool), per, per_artist, keep=fast.key)
    for artist, title, key, sources, owner in picks:
        keys.append(key)
        per[owner] = per.get(owner, 0) + 1
        drift.note(artist, title, key, 1)
    if songs:
        report("  " + t("Suggested {candidates_count}, checked {checked_count}, {where_found} {value}.",
                        candidates_count=len(songs), checked_count=len(checked), where_found=where_found(),
                        value=len(pool)))
    if len(picks) < len(pool):
        report("  " + t("Picked {picks} of those {pool} at random, for variety.", picks=len(picks), pool=len(pool)))
    drift.checked |= checked
    drift.moderate(keys, [k for k in keys if k != first_key and str(k) != fast.key])

    source_label = DEEZER_RADIO_NAME if songs else "none"
    if not [k for k in keys if k != first_key]:   # nothing beyond the seed: Drift may pick it up
        drift.rescue(keys)
    queued = 0
    if keys and all(k == first_key for k in keys) and fallback_on("artists") and not mix_active():
        # only the seed track itself was found: If All Else Fails rather than a one-track playlist
        played.done()
        queued = if_all_else_fails("artists", seed_info, report,
                                   why=N_("nothing was found beyond the seed track itself"))
        if queued or FALLBACK_HANDLED:
            session_finish(session_id, queued, sources=source_label, report=report)
            return
    if keys:
        body = [k for k in keys if k != first_key]
        random.shuffle(body)
        keys = fast.lead(([first_key] if first_key else []) + body, first_key)[:target or None]
        queued = finish_playlist(keys, drift, fast, seed_info, report)
        played.done()
        debug("Queue refreshed")
    else:
        played.done()
        report(nothing_suggested("artists"))
        queued = send_mix_only(fast, seed_info, report)
        if not queued:   # nothing found and no added playlist: If All Else Fails
            queued = if_all_else_fails('artists', seed_info, report)
    session_finish(session_id, queued, sources=source_label, report=report)


def create_similar_playlist(report=print, seed_info=None, topup=False, playing_now=False):
    """
    Builds a playlist around the playing artist:
      1. The seed artist's own top tracks (from the Top-track sources), minus
         the one that's playing: randomly pick TRACKS_PER_ARTIST_PICK of the
         top TRACKS_PER_ARTIST_POOL, queue the ones in the library.
      2. SIMILAR_ARTIST_LIMIT similar artists from the Similar-artist sources,
         each given the same treatment. An artist only counts once it gives a
         track from the library: one that doesn't is skipped and the next one
         down the list is read, up to DELIVER_DEPTH times the number wanted.
      3. Shuffle the hits, keep SIMILAR_ARTIST_TRACK_COUNT (or all of them with the
         limit unticked, though a Non-stop top-up always keeps to it), send them.
      4. Still short and Drift is on: search again from what was found.
    playing_now=True (the Play tab's Seed on Playing Now): the seeds are
    PN_SAMPLE_ARTISTS artists picked at random from Playing Now. Each in turn
    gets PN_ARTISTS_PER_SAMPLE similar artists, read from the top of its own
    list and skipping any artist already used, with a shortfall passed on to
    the next. Tracks already in Playing Now are left out. Fewer than two tracks
    in Playing Now: the current track seeds instead.
    With nothing playing on the output zone (a search or a voice command), the
    first track found starts playing straight away (fast start).
    Every picked track is logged to the session, hit or miss, so Discover
    shows the gaps to buy.
    A multi-value Artist field ('Angus Stone;Dope Lemon') is treated as
    'either of these': each name is seeded and similar-artist lists are
    merged, with duplicate tracks removed.
    """
    refresh_settings_if_changed()
    if seed_info is None:   # no searched seed handed in, so read what JRiver is playing
        seed_info = get_playing_info()
    if not seed_info or seed_info["PlayingNowPosition"] == "-1":
        report(NOTHING_PLAYING)
        return

    # --- The seed: the current track, or a sample of Playing Now ---
    sample, pn_rows, figs = None, [], None
    if playing_now and not seed_info.get("Typed"):
        figs = playing_now_artist_figures(review=REVIEW_MODE and not VOICE_TAKEOVER)
        pn_rows = playing_now_rows(seed_info.get("ZoneID") or seed_zone())
        artists = playing_now_artists(pn_rows)
        if len(pn_rows) < 2 or not artists:
            report(t("Artist Matching: {seed_label}", seed_label=seed_label(seed_info)))
            report("  " + t("Note: Seed is Playing Now, but it has fewer than 2 tracks, so the current track seeds this build instead."))
            pn_rows = []
        elif similar_needs_track():
            report(t("Artist Matching: {seed_label}", seed_label=seed_label(seed_info)))
            report("  " + t("Note: Seed is Playing Now, but YouTube is the only Similar Artists source and it works from one track, so the current track seeds this build instead."))
            pn_rows = []
        else:
            sample = random.sample(artists, min(figs["PN_SAMPLE_ARTISTS"], len(artists)))
            report(t("Artist Matching: Playing Now ({pn_rows_count} tracks, {artists_count} artists)", pn_rows_count=len(pn_rows), artists_count=len(artists)))
            report("  " + t("Artists sampled from Playing Now: {items}", items=', '.join(sample)))
    if sample is None:
        figs = None
        seeds = seed_artists(seed_info)
        if not (playing_now and not seed_info.get("Typed")):
            report(t("Artist Matching: {seed_label}", seed_label=seed_label(seed_info)))
        # YouTube ticked on its own: play its up next queue as is, no artist blend
        if similar_needs_track():
            create_youtube_queue_playlist(seed_info, seeds, report=report)
            return
        if len(seeds) > 1:
            report("  " + t("Multi-value artist, treating as any of: {items}", items=', '.join(seeds)))
        pool, pick = TRACKS_PER_ARTIST_POOL, TRACKS_PER_ARTIST_PICK
        limited = SIMILAR_ARTIST_TRACK_LIMIT or topup
        count = SIMILAR_ARTIST_TRACK_COUNT
        label = seed_label(seed_info)
        session_seed = seed_info
    else:
        seeds = sample
        pool, pick = figs["PN_TRACKS_PER_ARTIST_POOL"], figs["PN_TRACKS_PER_ARTIST_PICK"]
        limited = figs["PN_SIMILAR_ARTIST_TRACK_LIMIT"] or topup
        count = figs["PN_SIMILAR_ARTIST_TRACK_COUNT"]
        label = "Playing Now: " + ", ".join(sample)
        session_seed = dict(seed_info, Artist=PLAYING_NOW_SESSION, Name="", Album="")
    pn_keys = {str(r.get("Key")) for r in pn_rows if r.get("Key")}
    seed_tracks = {}   # sampled artist -> its track in Playing Now, as Discover's Seed for what it brought
    seed_titles = {}   # sampled artist -> that track's title, for YouTube, which seeds from a track
    for r in pn_rows:
        a = deinvert_the((r.get("Artist") or "").split(";")[0].strip())
        if a and r.get("Name"):
            seed_tracks.setdefault(artist_key(a), f"{a} - {r['Name']}")
            seed_titles.setdefault(artist_key(a), r["Name"])

    if deezer_radio_only():   # Deezer Radio on its own: its songs as they come, no artist list or top tracks
        create_deezer_radio_playlist(report, seed_info, seeds, sample is not None, pn_keys, seed_tracks,
                                     count if limited else 0, pick, label, session_seed)
        return
    report_missing_keys(report, similar=True, top_tracks=True)
    target = count if limited else 0   # 0: no limit, and nothing for Drift to fill
    report("  " + (t("Per artist: top {pool} from sources, {pick} picked at random (target {target} tracks).", pool=pool,
                     pick=pick, target=target) if limited else
                   t("Per artist: top {pool} from sources, {pick} picked at random (no limit on total tracks).",
                     pool=pool, pick=pick)))
    session_id = session_start("similar", session_seed)
    fast = FastStart(seed_info, report)
    first_key = typed_seed_key(seed_info, seeds, session_id, report)
    fast.play(first_key)
    played = PlayedFilter("artists", keep=[seed_info.get("FileKey"), first_key], report=report, filters=True)
    tempo = TempoMatch("artists", [seed_info.get("FileKey"), first_key], report)
    GenreMatch("artists", [seed_info.get("FileKey"), first_key, *pn_keys], report, playing_now=sample is not None)
    drift = Drift("artists", target, session_id, report, per_artist=pick,
                  exclude_keys=[seed_info.get("FileKey"), first_key, *pn_keys], seed=label, played=played)
    for seed in seeds:
        drift.mark_seed(seed, "" if sample else (seed_info.get("Name") or ""))

    collected_keys = []   # ordered, deduped as we go
    deferred = [] if output_streaming() else None   # YouTube or Tidal output: picks wait here, looked up together later

    def add(found, score):
        """Adds the hits that fit; returns how many made it in."""
        added = 0
        for artist, title, key in found:
            if key in collected_keys or key == first_key or str(key) in pn_keys:
                continue
            key = played.pick(key)   # may be another copy you own of the same song
            if key and key not in collected_keys and key != first_key and str(key) not in pn_keys \
                    and drift._room(artist, key) > 0:   # one allowance per artist as tagged
                collected_keys.append(key)
                drift.note(artist, title, key, score)
                fast.play(key)
                added += 1
        return added

    used = {artist_key(s) for s in seeds}   # artists already taken, seeds included

    def take(candidates, want, seed=None):
        """
        Reads candidates from the top and keeps going until `want` artists have each given a track
        from the library, skipping any artist already used, checking at most DELIVER_DEPTH x want.
        With YouTube as the output nothing can be checked yet, so every artist counts.
        Returns (artists that delivered, artists checked).
        """
        got = checked = 0
        queue, left = [], []
        for a, s in candidates:
            if artist_key(a) in used:
                continue
            if deferred is None and filtered_out(a, played):
                used.add(artist_key(a))
                left.append(a)
                continue
            queue.append((a, s))
        say_filtered_out(left, report)
        ceiling = want * DELIVER_DEPTH
        warm = 0   # how far down the queue top tracks have been fetched ahead
        for i, (artist, suggested_by) in enumerate(queue):
            if got >= want or checked >= ceiling:
                break
            check_cancelled()
            key = artist_key(artist)
            if key in used:
                continue
            if i >= warm:   # fetch top tracks for the next few at once, as many as are still wanted
                ahead = [a for a, _ in queue[i:i + max(want - got, 1)]]
                prefetch_top_tracks(ahead, pool, report=report)
                warm = i + len(ahead)
            used.add(key)
            checked += 1
            drift.saw_artist(artist)
            if suggested_by == ["AI"] and not deezer_artist_exists(artist):
                debug(f"{artist} (AI): not a verifiable artist name, left out")
                continue
            report("  " + t("{artist} ({items})...", artist=artist, items=', '.join(suggested_by)))
            found = []
            pick_top_tracks_for_artist(artist, session_id, suggested_by, report=report,
                                       consider=pool, pick=pick, defer=deferred, found=found, skip_keys=pn_keys,
                                       seed=seed)
            if add(found, len(suggested_by)) or deferred is not None:
                got += 1
            else:
                debug(f"{artist}: no track from your library, so the next artist down is read instead")
        return got, checked

    # --- Seed artist(s): own top tracks, excluding the playing track and anything in Playing Now ---
    # Artist + Guests and the like: the first config already played the seed artist's top tracks, so the
    # guests are other artists (with Select From Hits the seed's pick is random, and would add a host song).
    hosts_played = HOSTS_PLAYED and sample is None
    if not hosts_played:
        prefetch_top_tracks(seeds, pool + 1)   # quietly; one more than the pool, as the playing track is left out
    for seed in ([] if hosts_played else seeds):
        report("  " + t("Seed artist: {seed}...", seed=seed))
        found = []
        pick_top_tracks_for_artist(seed, session_id, ["seed"], report=report,
                                   exclude_track=None if sample else seed_info['Name'],
                                   consider=pool, pick=pick, defer=deferred, found=found, skip_keys=pn_keys,
                                   seed=seed_tracks.get(artist_key(seed)))
        add(found, 1)

    # --- Similar artists ---
    labels = []
    if sample is None:
        want = SIMILAR_ARTIST_LIMIT
        fetch = want if deferred is not None else min(50, want * DELIVER_DEPTH)
        similar, source_label = blended_similar_artists(seeds, limit=fetch, seed_track=seed_info['Name'],
                                                        report=report)
        labels.append(source_label)
        ic_on, ic_size, ic_agree, ic_fallback, ic_min = INNER_CIRCLE["artists"]
        plain = list(similar)   # the seed's own list, for the fallback
        if ic_on:
            circle = [a for a, _ in similar][:ic_size]
            report("  " + t("Consensus: {names} (circle of {size}, agree on {agree})", names=", ".join(circle),
                            size=len(circle), agree=ic_agree))
            similar, same = inner_circle(circle, lambda m: [a for a, _ in blended_similar_artists(m, limit=30, report=report)[0]],
                                         ic_agree, exclude={artist_key(s) for s in seeds}, key=artist_key)
            agreed = len(similar) - len(circle)
            report("  " + t("{agreed} artists on {agree} or more of their lists{same}.", agreed=agreed, agree=ic_agree,
                            same=t("; {same} skipped as the same act", same=same) if same else ""))
            if not agreed:
                report("  " + t("Note: Consensus found no artists the circle agrees on. A bigger circle or fewer "
                                "agreeing would find more; Drift fills in if it's on."))
            want = min(want, len(similar))
        else:
            report("  " + t("Similar artists from {replace}: {similar_count} suggested, taking {want} with tracks in your library", replace=source_label.replace(' + ', ', '), similar_count=len(similar), want=want))
        before = len(collected_keys)
        got, checked = take(similar, want)
        report("  " + (t("Similar artists in your library: {got} of {want} ({skipped} skipped with no tracks in your "
                         "library).", got=got, want=want, skipped=checked - got) if checked > got
                       else t("Similar artists in your library: {got} of {want}.", got=got, want=want)))
        if ic_on and ic_fallback and len(collected_keys) - before < ic_min:
            report("  " + t("Consensus found {found} tracks the circle agrees on, fewer than {minimum}: the rest is plain "
                            "Artist Matching.", found=len(collected_keys) - before, minimum=ic_min))
            more, _ = take(plain, SIMILAR_ARTIST_LIMIT - got)
            report("  " + t("Plain Artist Matching: {more} more artists in your library.", more=more))
    elif INNER_CIRCLE["artists"][0]:
        per = figs["PN_ARTISTS_PER_SAMPLE"]
        ic_agree = min(INNER_CIRCLE["artists"][2], len(seeds))
        report("  " + t("Consensus: {names} (circle of {size}, agree on {agree})", names=", ".join(seeds),
                        size=len(seeds), agree=ic_agree))
        circle_labels = []

        def around(member):
            found, source_label = blended_similar_artists(member, limit=30, report=report,
                                                          seed_track=seed_titles.get(artist_key(member)))
            if source_label not in circle_labels and source_label != "none":
                circle_labels.append(source_label)
            return [a for a, _ in found]
        candidates, same = inner_circle(seeds, around, ic_agree, key=artist_key)
        labels.extend(circle_labels)
        agreed = len(candidates) - len(seeds)
        report("  " + t("{agreed} artists on {agree} or more of their lists{same}.", agreed=agreed, agree=ic_agree,
                        same=t("; {same} skipped as the same act", same=same) if same else ""))
        if not agreed:
            report("  " + t("Note: Consensus found no artists the circle agrees on. A bigger circle or fewer "
                            "agreeing would find more; Drift fills in if it's on."))
        before = len(collected_keys)
        total, _ = take([c for c in candidates if artist_key(c[0]) not in used], per * len(seeds))
        report("  " + t("Similar artists in your library: {total} of {value}.", total=total, value=per * len(seeds)))
        if INNER_CIRCLE["artists"][3] and len(collected_keys) - before < INNER_CIRCLE["artists"][4]:
            report("  " + t("Consensus found {found} tracks the circle agrees on, fewer than {minimum}: the rest is plain "
                            "Artist Matching.", found=len(collected_keys) - before, minimum=INNER_CIRCLE["artists"][4]))
            more = 0
            for seed in seeds:
                similar, source_label = blended_similar_artists(seed, limit=min(50, per * DELIVER_DEPTH), report=report,
                                                                seed_track=seed_titles.get(artist_key(seed)))
                if source_label not in labels and source_label != "none":
                    labels.append(source_label)
                more += take(similar, per, seed=seed)[0]
            report("  " + t("Plain Artist Matching: {more} more artists in your library.", more=more))
    else:
        per = figs["PN_ARTISTS_PER_SAMPLE"]
        need, total = 0, 0
        for seed in seeds:
            need += per   # this artist's share, plus any shortfall passed on
            fetch = min(50, len(used) + need * (1 if deferred is not None else DELIVER_DEPTH))
            similar, source_label = blended_similar_artists(seed, limit=fetch, report=report,
                                                            seed_track=seed_titles.get(artist_key(seed)))
            if source_label not in labels and source_label != "none":
                labels.append(source_label)
            report("  " + t("Similar to {seed}, taking {need}:", seed=seed, need=need))
            got, _ = take(similar, need, seed=seed_tracks.get(artist_key(seed)))
            total += got
            if got < need:
                report("    " + t("{value} short for {seed}, passed on to the next artist.", value=need - got, seed=seed))
            need -= got
        report("  " + t("Similar artists in your library: {total} of {value}.", total=total, value=per * len(seeds)))
    source_label = " + ".join(labels) if labels else "none"

    # --- Update JRiver queue ---
    if deferred:
        report("  " + t("Looking up {deferred_count} tracks on {output_streaming}, several at a time...", deferred_count=len(deferred), output_streaming=output_streaming()))
        found = []
        resolve_deferred_picks(deferred, report, found=found)
        add(found, 1)
    if collected_keys:   # before trimming, so anything removed is replaced from the rest
        drift.moderate(collected_keys, [k for k in collected_keys if str(k) != fast.key])
    if not collected_keys:   # nothing found: Drift may pick it up from the seed
        drift.rescue(collected_keys)
    queued = 0
    if not collected_keys and first_key and fallback_on("artists") and not mix_active():
        # only the seed track itself was found: If All Else Fails rather than a one-track playlist
        played.done()
        queued = if_all_else_fails("artists", seed_info, report,
                                   why=N_("nothing was found beyond the seed track itself"))
        if queued or FALLBACK_HANDLED:
            session_finish(session_id, queued, sources=source_label, report=report)
            return
    if collected_keys or first_key:
        body = [k for k in collected_keys if k != first_key]
        random.shuffle(body)
        keys_list = fast.lead(([first_key] if first_key else []) + body, first_key)[:target or None]
        queued = finish_playlist(keys_list, drift, fast, seed_info, report)
        played.done()
        debug("Queue refreshed")
    else:
        played.done()
        report(nothing_suggested("artists"))
        queued = send_mix_only(fast, seed_info, report)
        if not queued:   # nothing found and no added playlist: If All Else Fails
            queued = if_all_else_fails('artists', seed_info, report)
    session_finish(session_id, queued, sources=source_label, report=report)

# ---------------------------------------------------------------------------
# Mode 2b: Similar Tracks (tracks like the seed track, blended across sources)
# ---------------------------------------------------------------------------

SIMILAR_TRACK_FETCH = 50   # tracks asked of each source
# Labs similar-recordings datasets. "recent" (session_based_days_180_...) went on 2 Dec 2026 with the artists' one
# (Ben, 1 Dec: "ListenBrainz recent is garbage"; the page's alltime/recent box went with it); a saved "recent"
# reads as all time.
LISTENBRAINZ_TRACK_ALGORITHMS = {
    "alltime": "session_based_days_9000_session_300_contribution_5_threshold_15_limit_50_skip_30",
}
LABS = "https://labs.api.listenbrainz.org"


def lastfm_similar_tracks(artist, track, limit=SIMILAR_TRACK_FETCH):
    """Last.fm track.getSimilar: [[artist, title], ...], most similar first."""
    try:
        data = lastfm({"method": "track.getsimilar", "artist": artist, "track": track, "autocorrect": 1,
                       "limit": limit})
        return [[tval["artist"]["name"], tval["name"]] for tval in data.get("similartracks", {}).get("track", [])]
    except LastfmRefused:
        return []
    except Exception as e:
        no_answer("Last.fm", "  " + t("Problem: Last.fm didn't answer for similar tracks ({e}).", e=e))
        return []


def _labs_rows(data):
    """The Labs data hoster has returned a few shapes over time; flattened to a list of dicts."""
    if isinstance(data, dict):
        data = data.get("data", data.get("payload", [data]))
    rows = []
    for item in data or []:
        if isinstance(item, dict) and isinstance(item.get("data"), list):
            rows.extend(i for i in item["data"] if isinstance(i, dict))
        elif isinstance(item, dict):
            rows.append(item)
    return rows


def listenbrainz_similar_tracks(artist, track, limit=SIMILAR_TRACK_FETCH):
    """ListenBrainz similar recordings, via the track's MusicBrainz ID. No token needed."""
    headers = {"User-Agent": USER_AGENT}
    try:
        r = requests.get(f"{LABS}/acr-lookup/json", headers=headers, timeout=20,
                         params={"artist_credit_name": artist, "recording_name": track})
        rows = _labs_rows(r.json()) if r.status_code == 200 else []
        mbid = next((row["recording_mbid"] for row in rows if row.get("recording_mbid")), None)
        if not mbid:
            mbid = musicbrainz_recording_id(artist, track)
            if mbid:
                debug(f"ListenBrainz: found {artist} - {track} through MusicBrainz's recording search")
        if not mbid:
            debug(f"ListenBrainz: no MusicBrainz match for {artist} - {track}")
            return []
        r = requests.post(f"{LABS}/similar-recordings/json", headers=headers, timeout=30,
                          json=[{"recording_mbids": [mbid],
                                 "algorithm": LISTENBRAINZ_TRACK_ALGORITHMS.get(
                                     LISTENBRAINZ_TRACK_ALGORITHM_SETTING, LISTENBRAINZ_TRACK_ALGORITHMS["alltime"])}])
        similar = [row for row in (_labs_rows(r.json()) if r.status_code == 200 else [])
                   if row.get("recording_mbid") and row["recording_mbid"] != mbid][:limit]
        if similar and all(row.get("recording_name") for row in similar):
            return [[row.get("artist_credit_name", ""), row["recording_name"]] for row in similar]
        mbids = [row["recording_mbid"] for row in similar]
        if not mbids:
            return []
        r = requests.post(f"{LABS}/recording-mbid-lookup/json", headers=headers, timeout=30,
                          json=[{"[recording_mbid]": m} for m in mbids])
        names = {row.get("recording_mbid"): [row.get("artist_credit_name", ""), row.get("recording_name", "")]
                 for row in (_labs_rows(r.json()) if r.status_code == 200 else [])}
        return [names[m] for m in mbids if m in names and names[m][1]]
    except Exception as e:
        no_answer("ListenBrainz", "  " + t("Problem: ListenBrainz didn't answer for similar tracks ({e}).", e=e))
        return []


def youtube_similar_tracks(artist, track, limit=SIMILAR_TRACK_FETCH):
    """YouTube Music's up next queue for the track (cached with the up next it shares)."""
    return youtube_up_next(artist, track)[:limit]


AI_SIMILAR_TRACKS_PROMPT = (
    "List {limit} songs most similar to \"{track}\" by {artist}, most similar first. "
    "Judge on sound, mood, energy and era rather than the artist's reputation, and favour other "
    "artists, with at most two songs by {artist}. Use each artist's and song's most common spelling. "
    "Respond with a JSON array of objects with keys \"artist\" and \"track\" only, "
    "compact on a single line with no indentation or line breaks, no commentary, no code fences."
)


def ai_similar_tracks(artist, track, limit=SIMILAR_TRACK_FETCH, missed=None):
    """Claude's songs like the seed track: [[artist, title], ...], most similar first. A made-up
    song simply isn't found in the library, so no separate check is needed. missed: earlier
    suggestions, none of them in the library, to be left out of a second request."""
    prompt = AI_SIMILAR_TRACKS_PROMPT.format(artist=artist, track=track, limit=min(limit, 40))
    if missed:
        prompt += AI_ASK_AGAIN.format(missed="\n".join(f"{a} - {tval}" for a, tval in missed))
    data = ai_ask_json(prompt, feature="Similar Tracks (AI source)")
    out = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and item.get("artist") and item.get("track"):
            out.append([str(item["artist"]).strip(), str(item["track"]).strip()])
    return out[:limit]


TRACK_PROVIDERS = {
    "ai":           ("AI",           ai_similar_tracks),
    "lastfm":       ("Last.fm",      lastfm_similar_tracks),
    "listenbrainz": ("ListenBrainz", listenbrainz_similar_tracks),
    "tidal":        ("Tidal",        tidal_similar_tracks),
    "youtube":      ("YouTube",      youtube_similar_tracks),
}


def _any_in_library(pairs):
    """True when at least one (artist, title) is in the library. True too if it can't be checked."""
    try:
        import library   # here rather than at the top: library imports engine
        return any(library.find_track_key(p[0], p[1]) for p in pairs if len(p) == 2)
    except Exception:
        return True


def similar_track_candidates(seeds, track, report=print):
    """
    Tracks similar to the seed track from every ticked Similar Tracks source,
    blended so tracks several sources agree on come first.
    Returns ([((artist, title), [sources])], [sources that answered]).
    """
    results = []
    for code in SIMILAR_TRACK_SOURCES:
        name, fetch = TRACK_PROVIDERS[code]
        if not source_has_key(code):
            report("  " + t("Note: {name} is ticked but has no key, so it was skipped. {key_help_line}", name=name, key_help_line=KEY_HELP_LINE))
            continue
        pairs, from_cache = [], False
        tries = list(seeds)
        if code not in ("ai", "youtube"):   # the AI reads joint credits itself; YouTube searches
            for s in seeds:   # a joint credit nobody knows: its lead artist as a last try
                lead = primary_artist(s)
                if lead and lead not in tries:
                    tries.append(lead)
        for seed in tries:   # a multi-value artist: the first name a source knows the track under
            if code == "youtube":
                pairs = youtube_similar_tracks(seed, track)
            else:
                label = f"{name} (alltime)" if code == "listenbrainz" else name   # the cache's name for all-time answers
                cache_key = f"{artist_key(seed)}|{clean_name(track)}"
                from_cache = cache_get(label, "similar_tracks", cache_key) is not None
                pairs = cached_call(label, "similar_tracks", cache_key, lambda: fetch(seed, track))
            if pairs:
                if seed not in seeds:
                    debug(f"{name}: similar tracks found under the lead artist {seed} for {seeds[0]} - {track}")
                break
        if code == "ai" and pairs and not output_streaming() and not _any_in_library(pairs):
            # none of the AI's tracks are in the library: ask it once more, for different ones
            report("  " + t("None of the AI's suggestions for {seed} - {track} are in your library, so asking once more.", seed=seed, track=track))
            again = ai_similar_tracks(seed, track, missed=[tuple(p) for p in pairs if len(p) == 2])
            if again:
                pairs = again
                cache_put(name, "similar_tracks", f"{artist_key(seed)}|{clean_name(track)}", again)
        pairs = [(canonicalise_conjunction(p[0]), normalise_punctuation(p[1])) for p in pairs or []
                 if isinstance(p, (list, tuple)) and len(p) == 2 and p[0] and p[1]
                 and p[0].strip().lower() not in YOUTUBE_SKIP_ARTISTS]
        note = ""
        if pairs and from_cache:
            note = " (" + t("from cache") + ")"
        elif code == "ai" and AI_LAST_ERROR:
            note = f" ({AI_LAST_ERROR})"
        report("  " + t("{name}: {pairs_count} similar tracks{note}", name=name, pairs_count=len(pairs), note=note))
        if pairs:
            results.append((name, pairs))
    blended = blend_lists(results, lambda p: (artist_key(p[0]), clean_name(p[1])))
    return blended, [name for name, _ in results]


VARIETY_POOL = 2   # Similar Tracks collects up to this many times the matches it needs, then picks at random


def pick_in_order(pool, n, per, per_artist, keep=None):
    """pick_varied with no chance in it: the first n of pool that fit at most per_artist per artist, keep first."""
    per, chosen = dict(per), []
    for item in sorted(pool, key=lambda item: str(item[2]) != str(keep)) if keep else pool:
        if len(chosen) >= n:
            break
        if per.get(item[4], 0) >= per_artist:
            continue
        chosen.append(item)
        per[item[4]] = per.get(item[4], 0) + 1
    return chosen


def pick_varied(pool, n, per, per_artist, keep=None):
    """
    Similar Tracks' variety: n entries from pool (most similar first), drawn at random with
    the closest the most likely (weights fall from 1 for the first to a third for the last),
    at most per_artist per artist, counting per (what's already in). keep, the track already
    playing from fast start, always stays. The picks come back in pool order.
    pool entries: (artist, title, key, sources, owner).
    """
    per, chosen = dict(per), []
    left = list(enumerate(pool))
    if keep:
        for item in left:
            if str(item[1][2]) == str(keep):
                chosen.append(item)
                per[item[1][4]] = per.get(item[1][4], 0) + 1
                left.remove(item)
                break
    size = max(1, len(pool))
    while left and len(chosen) < n:
        weights = [1.0 - (2.0 / 3.0) * i / size for i, _ in left]
        item = random.choices(left, weights=weights)[0]
        left.remove(item)
        if per.get(item[1][4], 0) >= per_artist:
            continue
        per[item[1][4]] = per.get(item[1][4], 0) + 1
        chosen.append(item)
    return [p for _, p in sorted(chosen, key=lambda x: x[0])]


PLAYING_NOW_TRACK_FIGURES = {   # Similar Tracks' Playing Now column (Settings > Playlist): key -> (default, low, high)
    "PN_SAMPLE_TRACKS": (5, 1, 20),               # Tracks sampled from Playing Now
    "PN_TRACKS_PER_SAMPLE": (6, 1, 50),           # Number of tracks, per sampled track
    "PN_SIMILAR_TRACK_PER_ARTIST": (3, 1, 20),    # Most tracks per artist
}


def playing_now_track_figures(review=False):
    """
    Similar Tracks' Playing Now figures. A Review build uses Review Mode's Playing Now column
    when its Mirror Playing Now is unticked (REVIEW_SAME_TRACKS_PN=0).
    """
    env = _figures_env()
    use_review = review and env.get("REVIEW_SAME_TRACKS_PN", "1").strip().lower() in ("0", "false", "no")
    out = {}
    for key, (default, low, high) in PLAYING_NOW_TRACK_FIGURES.items():
        value = _figure(env, key, default, low, high)
        out[key] = _figure(env, "REVIEW_" + key, value, low, high) if use_review else value
    return out


def sample_playing_now_tracks(rows, count):
    """
    count tracks picked at random from Playing Now rows, each from a different artist
    while there are artists left, as [(artist, title)].
    """
    rows = [r for r in rows if (r.get("Name") or "").strip() and r.get("Name") != "Unknown"]
    random.shuffle(rows)
    first, rest, seen = [], [], set()
    for r in rows:
        artist = deinvert_the((r.get("Artist") or "").split(";")[0].strip())
        pair = (artist, r["Name"].strip())
        if artist_key(artist) in seen:
            rest.append(pair)
        else:
            seen.add(artist_key(artist))
            first.append(pair)
    return (first + rest)[:count]


def _similar_tracks_from_playing_now(report, seed_info, rows, figs):
    """
    Similar Tracks seeded from Playing Now: PN_SAMPLE_TRACKS tracks sampled at random (different
    artists where possible), each in turn finding PN_TRACKS_PER_SAMPLE similar tracks in the
    library, read from the top of its own blended list. A sample that comes up short passes the
    rest on to the next. Most tracks per artist counts across the whole list. Tracks already in
    Playing Now are left out. Variety and Order work as for the current track; 'similar first'
    takes each sample's best, then each sample's second best, and so on.
    """
    import library
    samples = sample_playing_now_tracks(rows, figs["PN_SAMPLE_TRACKS"])
    per_sample, per_artist = figs["PN_TRACKS_PER_SAMPLE"], figs["PN_SIMILAR_TRACK_PER_ARTIST"]
    target = per_sample * len(samples)
    report(t("Track Matching: Playing Now ({rows_count} tracks)  (target {target}, at most {per_artist} per artist)", rows_count=len(rows), target=target, per_artist=per_artist))
    report("  Tracks sampled from Playing Now: " + "; ".join(f"{a} - {tval}" for a, tval in samples))
    label = "Playing Now: " + "; ".join(f"{a} - {title}" for a, title in samples)
    session_id = session_start("similar_tracks", dict(seed_info, Artist=PLAYING_NOW_SESSION, Name="", Album=""))
    fast = FastStart(seed_info, report)
    pn_keys = {str(r.get("Key")) for r in rows if r.get("Key")}
    played = PlayedFilter("tracks", keep=[seed_info.get("FileKey")], report=report, filters=True)
    GenreMatch("tracks", [seed_info.get("FileKey"), *pn_keys], report, playing_now=True)
    drift = Drift("tracks", target, session_id, report, per_artist=per_artist,
                  exclude_keys=[seed_info.get("FileKey"), *pn_keys], seed=label, played=played)
    for artist, title in samples:
        drift.mark_seed(artist, title)
    use_stream = bool(output_streaming())
    variety = VARIETY_POOL if SIMILAR_TRACK_VARIETY else 1
    extra = moderator_extra(target)   # with the Moderator on, a few extra, so its removals are replaced
    extra_each = -(-extra // len(samples)) if extra else 0

    keys, per, groups, labels = [], stack_per(), [], []   # a stack's earlier sources count too
    checked = {(artist_key(a), clean_name(tval)) for a, tval in samples}
    owed = 0
    ic_on = INNER_CIRCLE["tracks"][0]
    plan = [(a, tval, None) for a, tval in samples]
    if ic_on:   # the sampled tracks are the circle: one pass over what they agree on
        agreed, ic_agree = inner_circle_tracks(list(samples), min(INNER_CIRCLE["tracks"][2], len(samples)), report)
        if INNER_CIRCLE["tracks"][3] and len(agreed) - len(samples) < INNER_CIRCLE["tracks"][4]:
            report("  " + t("Consensus found {found} tracks the circle agrees on, fewer than {minimum}: the rest is plain "
                            "Track Matching.", found=max(0, len(agreed) - len(samples)), minimum=INNER_CIRCLE["tracks"][4]))
            have = {(artist_key(p[0]), clean_name(p[1])) for p, _ in agreed}
            for a, tval in samples:   # each sampled track's own list, behind what the circle agreed on
                for p, s in similar_track_candidates([a], tval, report)[0]:
                    if (artist_key(p[0]), clean_name(p[1])) not in have:
                        have.add((artist_key(p[0]), clean_name(p[1])))
                        agreed.append((p, s))
        plan = [(PLAYING_NOW_SESSION, "", agreed)]
        per_sample, extra_each = target, extra
    for i, (artist, title, ready) in enumerate(plan):
        check_cancelled()
        owed += per_sample + extra_each   # this sample's share, plus any shortfall passed on
        if ready is None:
            report("  " + t("Similar to {artist} - {title}, taking {owed}:", artist=artist, title=title, owed=owed))
            blended, responding = similar_track_candidates([artist], title, report)
        else:
            report("  " + t("Taking {owed} from what the circle agrees on:", owed=owed))
            blended, responding = ready, []
        for name in responding:
            if name not in labels:
                labels.append(name)
        need = 1 if ic_on else max(1, min(SIMILAR_TRACK_MIN_AGREEMENT, len(responding)))
        pool, pool_keys, pool_per = [], set(), dict(per)
        pool_size = owed * variety
        if use_stream:   # this sample's likely picks looked up together, a little over what's owed
            prefetch_youtube_ids([p for p, s in blended if len(s) >= need][:pool_size + pool_size // 5 + 2])
        while blended:
            for (c_artist, c_title), sources in blended:
                if len(pool) >= pool_size:
                    break
                ident = (artist_key(c_artist), clean_name(c_title))
                if ident in checked or len(sources) < need or pool_per.get(ident[0], 0) >= per_artist * variety:
                    continue
                checked.add(ident)
                key = (find_jriver_key_by_track(c_artist, c_title) if use_stream
                       else library.find_track_key(c_artist, c_title))
                session_log(session_id, c_artist, c_title, sources, found=bool(key), seed=f"{artist} - {title}")
                if key and str(key) in pn_keys:
                    report("    " + t("Already in Playing Now: {c_artist} - {c_title}", c_artist=c_artist, c_title=c_title))
                    continue
                owner = owner_key(c_artist, key) if key else ident[0]   # counted as tagged in the library
                use = (played.pick(key)   # may be another copy you own of the same song
                       if key and key not in keys and str(key) not in pool_keys
                       and pool_per.get(owner, 0) < per_artist * variety else None)
                if use and use not in keys and str(use) not in pool_keys:
                    pool.append((c_artist, c_title, use, sources, owner))
                    pool_keys.add(str(use))
                    pool_per[owner] = pool_per.get(owner, 0) + 1
                    fast.play(use)
                    report("    " + t("{found_label}: {c_artist} - {c_title}  ({items})", found_label=found_label(True), c_artist=c_artist, c_title=owned_name(c_title, use), items=', '.join(sources)))
                elif not key:
                    report("    " + t("{found_label}: {c_artist} - {c_title}", found_label=found_label(False), c_artist=c_artist, c_title=c_title))
            if len(pool) >= owed or need <= 1:
                break
            report("    " + t("{pool_count} tracks with {need} or more sources agreeing, so relaxed to {value}.", pool_count=len(pool), need=need, value=need - 1))
            need -= 1
        picks = pick_varied(pool, owed, per, per_artist, keep=fast.key)
        group = []
        for c_artist, c_title, key, sources, owner in picks:
            keys.append(key)
            group.append(key)
            per[owner] = per.get(owner, 0) + 1
            drift.note(c_artist, c_title, key, len(sources))
        groups.append(group)
        if len(picks) < len(pool):
            report("    " + t("Picked {picks_count} of {pool_count} at random, the closest the most likely, for variety.", picks_count=len(picks), pool_count=len(pool)))
        owed -= len(picks)
        if owed > 0 and i < len(plan) - 1:
            report("    " + t("{owed} short, passed on to the next sampled track.", owed=owed))
    report("  " + t("Similar tracks {where_found}: {min} of {target}.", where_found=where_found(True), min=min(len(keys), target), target=target))
    drift.checked |= checked
    drift.moderate(keys, [k for k in keys if str(k) != fast.key])

    source_label = " + ".join(labels) or "none"
    if len(keys) < target and drift.on:
        source_label += f" (drift: similar {drift.using})"
    if not keys:   # nothing found: Drift may pick it up from the seeds
        drift.rescue(keys)
    queued = 0
    if keys:
        kept = {str(k) for k in keys}
        if SIMILAR_TRACK_ORDER == "shuffled":
            body = list(keys)
            random.shuffle(body)
        else:   # similar first: each sample's best, then each sample's second best, and so on
            groups = [[k for k in g if str(k) in kept] for g in groups]
            body = [g[n] for n in range(max((len(g) for g in groups), default=0)) for g in groups if n < len(g)]
        keys = fast.lead(body)[:target]
        queued = finish_playlist(keys, drift, fast, seed_info, report,
                                 "" if SIMILAR_TRACK_ORDER == "shuffled" else N_(", most similar first"))
        played.done()
        debug("Queue refreshed")
    else:
        played.done()
        report(nothing_suggested("tracks"))
        queued = send_mix_only(fast, seed_info, report)
        if not queued:   # nothing found and no added playlist: If All Else Fails
            queued = if_all_else_fails('tracks', seed_info, report)
    session_finish(session_id, queued, sources=source_label, report=report)


def create_similar_tracks_playlist(report=print, seed_info=None, playing_now=False):
    """
    Builds a playlist of tracks like the seed track, not just by similar artists:
      1. Each ticked Similar Tracks source (Last.fm, ListenBrainz, YouTube Music)
         suggests tracks like the seed; the lists are blended.
      2. Tracks at least SIMILAR_TRACK_MIN_AGREEMENT sources agree on are matched
         against the library first, best agreed first; if that leaves the playlist
         short, the agreement is relaxed a step at a time down to one source.
      3. No artist gets more than SIMILAR_TRACK_PER_ARTIST tracks, the seed artist included.
      4. Still short and Drift is on: search again from what was found.
    With nothing playing on the output zone (a search or a voice command), the
    first track found starts playing straight away (fast start).
    Every track checked is logged to the session, hit or miss, for Discover.
    playing_now=True (the Play tab's Seed on Playing Now): seeds from tracks sampled from
    Playing Now instead (see _similar_tracks_from_playing_now). Fewer than two tracks in
    Playing Now: the current track seeds as usual.
    """
    import library   # here rather than at the top: library imports engine
    refresh_settings_if_changed()
    if seed_info is None:
        seed_info = get_playing_info()
    if not seed_info or seed_info["PlayingNowPosition"] == "-1":
        report(NOTHING_PLAYING)
        return
    fell_back = False
    if playing_now and not seed_info.get("Typed"):
        rows = playing_now_rows(seed_info.get("ZoneID") or seed_zone())
        if len(rows) >= 2:
            figs = playing_now_track_figures(review=REVIEW_MODE and not VOICE_TAKEOVER)
            _similar_tracks_from_playing_now(report, seed_info, rows, figs)
            return
        fell_back = True
    track = seed_info.get("Name") or ""
    if not track or track == "Unknown":
        report(t("Problem: Similar Tracks needs a track to seed from. Type one on the Search tab."))
        return
    seeds = seed_artists(seed_info)
    target, per_artist = SIMILAR_TRACK_COUNT, SIMILAR_TRACK_PER_ARTIST
    report(t("Track Matching: {artist} - {track}  (target {target}, at most {per_artist} per artist)", artist=seed_info['Artist'], track=track, target=target, per_artist=per_artist))
    if fell_back:
        report("  " + t("Note: Seed is Playing Now, but it has fewer than 2 tracks, so the current track seeds this build instead."))
    session_id = session_start("similar_tracks", seed_info)
    fast = FastStart(seed_info, report)
    first_key = typed_seed_key(seed_info, seeds, session_id, report)
    fast.play(first_key)
    played = PlayedFilter("tracks", keep=[seed_info.get("FileKey"), first_key], report=report, filters=True)
    tempo = TempoMatch("tracks", [seed_info.get("FileKey"), first_key], report)
    GenreMatch("tracks", [seed_info.get("FileKey"), first_key], report)
    drift = Drift("tracks", target, session_id, report, per_artist=per_artist,
                  exclude_keys=[seed_info.get("FileKey"), first_key], seed=f"{seed_info['Artist']} - {track}",
                  played=played)
    # With the Moderator on, find a few extra, so anything it removes is replaced
    wanted = target + moderator_extra(target)
    for seed in seeds:
        drift.mark_seed(seed, track)

    blended, responding = similar_track_candidates(seeds, track, report)
    seed_keys, playing = {artist_key(s) for s in seeds}, clean_name(track)
    candidates = [(p, s) for p, s in blended if not (artist_key(p[0]) in seed_keys and clean_name(p[1]) == playing)]
    ic_on, ic_size, ic_agree, ic_fallback, ic_min = INNER_CIRCLE["tracks"]
    if ic_on:
        plain = list(candidates)
        candidates, ic_agree = inner_circle_tracks([p for p, _ in candidates][:ic_size], ic_agree, report)
        agreed = max(0, len(candidates) - min(ic_size, len(plain)))
        if ic_fallback and agreed < ic_min:   # the seed's own list follows what the circle agreed on
            report("  " + t("Consensus found {found} tracks the circle agrees on, fewer than {minimum}: the rest is plain "
                            "Track Matching.", found=agreed, minimum=ic_min))
            have = {(artist_key(p[0]), clean_name(p[1])) for p, _ in candidates}
            candidates = candidates + [(p, s) for p, s in plain if (artist_key(p[0]), clean_name(p[1])) not in have]
    use_stream = bool(output_streaming())
    if use_stream:   # Tidal is slow to ask, so only a little over what's wanted; the rest one by one if needed
        ahead = target + target // 5 + 2 if output_is_tidal() else target * 2
        prefetch_youtube_ids([p for p, _ in candidates[:ahead]])

    keys, per, checked = [], stack_per(), set()   # a stack's earlier sources count too (2 Dec 2026)
    if first_key:
        keys.append(first_key)
        per[artist_key(seeds[0])] = per.get(artist_key(seeds[0]), 0) + 1
        drift.per[artist_key(seeds[0])] = 1
    need = 1 if ic_on else max(1, min(SIMILAR_TRACK_MIN_AGREEMENT, len(responding)))   # the circle has agreed already
    # Variety on: collect up to VARIETY_POOL times what's wanted (and per artist), then pick
    # at random with the closest the most likely, so the same seed doesn't always give the same tracks.
    # Variety off: collect just what's wanted, so the closest matches go in, in order.
    variety = VARIETY_POOL if SIMILAR_TRACK_VARIETY else 1
    pool, pool_keys, pool_per = [], set(), dict(per)   # pool: (artist, title, key, sources, owner), best first
    pool_size = wanted * (VARIETY_POOL if tempo.mode == "prefer" else variety)   # Prefer: a choice of tempos
    while candidates:
        for (artist, title), sources in candidates:
            if len(keys) + len(pool) >= pool_size:
                break
            ident = (artist_key(artist), clean_name(title))
            if ident in checked or len(sources) < need or pool_per.get(ident[0], 0) >= per_artist * variety:
                continue
            checked.add(ident)
            key = find_jriver_key_by_track(artist, title) if use_stream else library.find_track_key(artist, title)
            session_log(session_id, artist, title, sources, found=bool(key))
            owner = owner_key(artist, key) if key else ident[0]   # counted as tagged in the library
            use = (played.pick(key)   # may be another copy you own of the same song
                   if key and key not in keys and str(key) not in pool_keys
                   and pool_per.get(owner, 0) < per_artist * variety else None)
            if use and use not in keys and str(use) not in pool_keys:
                pool.append((artist, title, use, sources, owner))
                pool_keys.add(str(use))
                pool_per[owner] = pool_per.get(owner, 0) + 1
                fast.play(use)
                report("    " + t("{found_label}: {artist} - {title}  ({items})", found_label=found_label(True), artist=artist, title=owned_name(title, use), items=', '.join(sources)))
            elif not key:
                report("    " + t("{found_label}: {artist} - {title}", found_label=found_label(False), artist=artist, title=title))
        if len(keys) + len(pool) >= wanted or need <= 1:
            break
        report("  " + t("{value} tracks with {need} or more sources agreeing, so relaxed to {value2}.", value=len(keys) + len(pool), need=need, value2=need - 1))
        need -= 1
    if tempo.mode == "prefer":   # closest tempos first; with Variety off, the closest are taken in that order
        pool = tempo.order(pool, lambda item: item[2])
    if tempo.mode == "prefer" and not SIMILAR_TRACK_VARIETY:
        picks = pick_in_order(pool, wanted - len(keys), per, per_artist, keep=fast.key)
    else:
        picks = pick_varied(pool, wanted - len(keys), per, per_artist, keep=fast.key)
    for artist, title, key, sources, owner in picks:
        keys.append(key)
        per[owner] = per.get(owner, 0) + 1
        drift.note(artist, title, key, len(sources))
    report("  " + t("Suggested {candidates_count}, checked {checked_count}, {where_found} {value}.", candidates_count=len(candidates), checked_count=len(checked), where_found=where_found(), value=len(keys) + len(pool) - len(picks)))
    if len(picks) < len(pool):
        report("  " + t("Picked {picks_count} of those {pool_count} at random, the closest the most likely, for variety.", picks_count=len(picks), pool_count=len(pool)))
    drift.checked |= checked
    drift.moderate(keys, [k for k in keys if k != first_key and str(k) != fast.key])

    source_label = " + ".join(responding) or "none"
    if len(keys) < target and drift.on:
        source_label += f" (drift: similar {drift.using})"

    if not [k for k in keys if k != first_key]:   # nothing beyond the seed: Drift may pick it up
        drift.rescue(keys)
    queued = 0
    if keys and all(k == first_key for k in keys) and fallback_on("tracks") and not mix_active():
        # only the seed track itself was found: If All Else Fails rather than a one-track playlist
        played.done()
        queued = if_all_else_fails("tracks", seed_info, report,
                                   why=N_("nothing was found beyond the seed track itself"))
        if queued or FALLBACK_HANDLED:
            session_finish(session_id, queued, sources=source_label, report=report)
            return
    if keys:
        body = [k for k in keys if k != first_key]
        if SIMILAR_TRACK_ORDER == "shuffled":
            random.shuffle(body)
        keys = fast.lead(([first_key] if first_key else []) + body, first_key)[:target]
        queued = finish_playlist(keys, drift, fast, seed_info, report,
                                 "" if SIMILAR_TRACK_ORDER == "shuffled" else N_(", most similar first"))
        played.done()
        debug("Queue refreshed")
    else:
        report(nothing_suggested("tracks"))
        queued = send_mix_only(fast, seed_info, report)
        if not queued:   # nothing found and no added playlist: If All Else Fails
            queued = if_all_else_fails('tracks', seed_info, report)
    session_finish(session_id, queued, sources=source_label, report=report)


# ---------------------------------------------------------------------------
# Mode 4: Vibe Playlist (AI-described mood)
# ---------------------------------------------------------------------------

# English, as the AI is told them (steer_description); the AI window shows them through t()
STEER_DIRECTIONS = [("dancier", N_("Dancier")), ("calmer", N_("Calmer")), ("faster", N_("Faster")),
                    ("slower", N_("Slower")), ("darker", N_("Darker")), ("brighter", N_("Brighter")),
                    ("older", N_("Older")), ("newer", N_("Newer")), ("deeper", N_("Deeper Cuts")),
                    ("known", N_("Better Known"))]
STEER_SEED_CAP = 50   # Playing Now (All) sends at most this many tracks, around the current one


def steer_seed_pairs(all_tracks=False, zone=None):
    """
    What Steer starts from: [(artist, title)] for the current track, or for Playing Now (All)
    the tracks around it, up to STEER_SEED_CAP. [] when nothing is playing.
    """
    zone = zone if zone is not None else seed_zone()
    info = get_playing_info(zone) or {}
    pos = info.get("PlayingNowPosition", "-1")
    if not all_tracks:
        name, artist = (info.get("Name") or "").strip(), (info.get("Artist") or "").split(";")[0].strip()
        if pos == "-1" or not name or name == "Unknown":
            return []
        return [(deinvert_the(artist), name)]
    rows = playing_now_rows(zone)
    if not rows:
        return []
    try:
        at = max(0, int(pos))
    except (TypeError, ValueError):
        at = 0
    if len(rows) > STEER_SEED_CAP:
        start = max(0, min(at - STEER_SEED_CAP // 2, len(rows) - STEER_SEED_CAP))
        rows = rows[start:start + STEER_SEED_CAP]
    return [(deinvert_the((r.get("Artist") or "").split(";")[0].strip()), (r.get("Name") or "").strip())
            for r in rows if r.get("Name")]


def _tracks_block(pairs):
    return "\n".join(f"- {a} - {tval}" for a, tval in pairs)


def ai_assess_tone(pairs):
    """One short phrase describing the tone of these tracks, or '' if the AI has nothing."""
    if not pairs:
        return ""
    text = ai_ask_text(AI_TONE_PROMPT.format(tracks=_tracks_block(pairs)), max_tokens=80, feature="Assess Tone")
    return (text or "").strip().strip('"').rstrip(".")


def steer_description(directions, own_words, strength):
    """The direction as words for the AI and the console: 'dancier and faster, more Latin (a lot)'."""
    names = dict(STEER_DIRECTIONS)
    parts = [names[d].lower() for d in directions if d in names]
    if own_words:
        parts.append(own_words.strip())
    if not parts:
        return "the same feel, fresh tracks"
    return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1]


IF_SHORT_NAMES = {"ask": N_("Ask Again"), "drift": "Drift", "leave": N_("Leave Short")}


SKIP_FIELD = "24bit7 Voice Skips"   # how often a track has been skipped by voice (Ben, 5 Nov 2026)
_skip_field_ready = False


def record_voice_skip(key):
    """
    The Alexa skip: one more on the track's count in 24bit7's own JRiver field, made the first time it's
    needed. Written with Dirty=0, so JRiver doesn't rewrite the file's tags for it. The library held in
    memory takes the new count at once, so the Skipped Tracks filter sees it before the next re-read.
    Returns the new count, or None when JRiver couldn't be told.
    """
    global _skip_field_ready
    if not key:
        return None
    import library   # here rather than at the top: it imports engine
    try:
        if not _skip_field_ready:
            requests.get(f"{JRIVER_BASE}/Library/CreateField", params={"Name": SKIP_FIELD, "Type": "integer"},
                         auth=AUTH, timeout=10)
            _skip_field_ready = True
        row = library.track_row(key) or {}
        try:
            count = int(float(str(row.get(SKIP_FIELD) or "0").strip() or 0)) + 1
        except ValueError:
            count = 1
        r = requests.get(f"{JRIVER_BASE}/File/SetInfo", params={"File": str(key), "FileType": "Key",
                         "Field": SKIP_FIELD, "Value": str(count), "Dirty": "0"}, auth=AUTH, timeout=10)
        if r.status_code != 200:
            return None
        if row:
            with library._lock:
                row[SKIP_FIELD] = str(count)
        return count
    except Exception as e:
        debug(f"Voice skip not counted for {key}: {e}")
        return None


def clear_voice_skips(keys):
    """Let back in (Skipped Tracks): each track's voice skip count back to nothing. Returns how many were cleared."""
    import library   # here rather than at the top: it imports engine
    cleared = 0
    for key in keys:
        try:
            r = requests.get(f"{JRIVER_BASE}/File/SetInfo", params={"File": str(key), "FileType": "Key",
                             "Field": SKIP_FIELD, "Value": "", "Dirty": "0"}, auth=AUTH, timeout=10)
        except Exception as e:
            debug(f"Voice skips not cleared for {key}: {e}")
            continue
        if r.status_code == 200:
            cleared += 1
            row = library.track_row(key)
            if row is not None:
                with library._lock:
                    row[SKIP_FIELD] = ""
    return cleared


def library_bpm(key):
    """A library track's BPM as a number, or None when it isn't tagged."""
    import library   # here rather than at the top: it imports engine
    try:
        library.ensure_loaded()
        value = (library.track_row(key) or {}).get("BPM") or ""
        bpm = float(str(value).strip())
        return bpm if 0 < bpm <= BPM_CEILING else None
    except (ValueError, TypeError, AttributeError):
        return None


TEMPO_HOW_TO = N_("JRiver can fill BPM tags in for the whole library: Tools > Library Tools > Analyze Audio.")
_tempo_here = _db_threading.local()   # the build running on this thread's Match Tempo, if any


def tempo_gap(bpm, seed_bpm):
    """How far a tempo is from the seed's, as a share of the seed's. Half and double time count as the same."""
    return min(abs(b - seed_bpm) for b in (bpm, bpm * 2, bpm / 2)) / seed_bpm


def filtered_out(artist, played):
    """
    The library first (Ben, 3 Dec 2026): True when you own songs by the artist and none of them gets past the
    build's checks (Same Genre, Match Tempo's Strict, the filters, the hidden-track check, Skip Tracks Played),
    so no source need be asked about them. A Massive Attack build with Same Genre on had asked Deezer, MusicBrainz
    and ListenBrainz about 29 artists whose songs were all thrown out after, four minutes in all. An artist you own
    nothing by is still asked about, as the misses are what Discover's Missing Artists learns from; so is every
    artist when the playlist goes to YouTube or Tidal (nothing is checked against the library there).
    """
    if played is None or output_streaming():
        return False
    try:
        import library   # here rather than at the top: library imports engine
        keys = library.artist_track_keys(artist)
    except Exception:
        return False
    return bool(keys) and not any(played.could_take(k) for k in keys)


def say_filtered_out(names, report):
    """One line for the artists left out before any source was asked."""
    if names:
        report("  " + t("Left out before asking: {names}, as none of their songs you own get past this playlist's "
                        "filters.", names=and_list(names)))


def current_tempo():
    """The Match Tempo of the build running on this thread, or None."""
    return getattr(_tempo_here, "match", None)


class TempoMatch:
    """
    Match Tempo (Ben, 5 Nov 2026), for one build of Similar Artists or Similar Tracks. Prefer: where
    there's a choice (each artist's top tracks, Similar Tracks' pool), the tempos closest to the seed's go
    first and nothing is left out. Strict: only tracks within TEMPO_BAND of the seed's BPM; the rest, and
    tracks with no BPM, are left out and counted. Off without a seed BPM, after a line saying so.
    """

    def __init__(self, group, seed_keys, report=print):
        self.mode, self.report, self.seed = MATCH_TEMPO.get(group, "off"), report, None
        self.off_tempo, self.untagged = set(), set()
        _tempo_here.match = None
        if self.mode == "off" or output_streaming():
            self.mode = "off"
            return
        bpm = next((b for b in (library_bpm(k) for k in seed_keys if k) if b), None)
        if bpm is None:
            report("  " + t("Note: Match Tempo isn't in effect, as the seed track has no BPM tag.") + " " + t(TEMPO_HOW_TO))
            self.mode = "off"
            return
        self.seed = bpm
        _tempo_here.match = self
        report("  " + (t("Match Tempo, Strict: within {band}% of the seed's {bpm} BPM, half and double time included.",
                         band=int(TEMPO_BAND * 100), bpm=f"{bpm:.0f}") if self.mode == "strict" else
                       t("Match Tempo, Prefer: tempos closest to the seed's {bpm} BPM first.", bpm=f"{bpm:.0f}")))

    @property
    def on(self):
        return self.mode != "off"

    def gap(self, key):
        bpm = library_bpm(key) if key else None
        return None if bpm is None else tempo_gap(bpm, self.seed)

    def fits(self, key, count=True):
        """Strict: True only for a track within the band (counted when not). Prefer and Off: always True."""
        if self.mode != "strict" or not key:
            return True
        gap = self.gap(key)
        if gap is None:
            if count:
                self.untagged.add(str(key))
            return False
        if gap > TEMPO_BAND:
            if count:
                self.off_tempo.add(str(key))
            return False
        return True

    def order(self, items, key_of):
        """Prefer: items closest in tempo first, untagged last, otherwise in the order given."""
        if self.mode != "prefer":
            return list(items)
        gaps = [(self.gap(key_of(item)), n) for n, item in enumerate(items)]
        ranked = sorted(range(len(items)), key=lambda n: (gaps[n][0] is None, gaps[n][0] or 0, n))
        return [items[n] for n in ranked]

    def done(self):
        if self.mode == "strict" and (self.off_tempo or self.untagged):
            self.report("  " + t("Match Tempo left out {off} off tempo and {untagged} with no BPM tag.",
                                 off=tn("{count} track", "{count} tracks", len(self.off_tempo)),
                                 untagged=len(self.untagged)))
        _tempo_here.match = None

_genre_here = _db_threading.local()   # the build running on this thread's Same Genre, if any


def current_genre():
    """The Same Genre of the build running on this thread, or None."""
    return getattr(_genre_here, "match", None)


class GenreMatch:
    """
    Same Genre (Ben, 3 Dec 2026), for one build of Artist Matching or Track Matching: only songs whose own Genre
    tag is one of the seed's genres ("genre"), or of those and the genres in their Genre Families ("family"). A
    song with no Genre tag is left out too, and counted apart. Off without a seed genre, after a line saying so;
    a build that comes up short says how many it left out, and Drift fills under the same rule.
    seed_keys: the seed track (and the first track played), or every track in Playing Now.
    """

    def __init__(self, group, seed_keys, report=print, playing_now=False):
        import genres   # here rather than at the top: genres imports engine
        self.mode, self.report = SAME_GENRE.get(group, "off"), report
        self.other, self.untagged, self.keep = set(), set(), set()
        _genre_here.match = None
        if self.mode == "off" or output_streaming():
            self.mode = "off"
            return
        seed, seen = [], set()
        for k in seed_keys:
            for g in genres.track_genres(k) if k else []:
                if genres.fold(g) not in seen:
                    seen.add(genres.fold(g))
                    seed.append(g)
        if not seed:
            report("  " + (t("Note: Same Genre isn't in effect, as no track in Playing Now has a Genre tag.")
                           if playing_now else t("Note: Same Genre isn't in effect, as the seed track has no Genre tag.")))
            self.mode = "off"
            return
        self.keep, used = genres.allowed(seed, self.mode)
        _genre_here.match = self
        names = and_list(seed)
        if self.mode == "family" and used:
            others, shown = [], {genres.fold(g) for g in seed}
            for f in used:
                for g in f["genres"]:
                    if genres.fold(g) not in shown:
                        shown.add(genres.fold(g))
                        others.append(g)
            report("  " + tn("Same Genre: {genres}, and its family {families} ({others}).",
                             "Same Genre: {genres}, and its families {families} ({others}).", len(used),
                             genres=names, families=and_list([f["name"] for f in used]),
                             others=", ".join(others) or t("nothing more")))
        elif self.mode == "family":
            report("  " + t("Same Genre: {genres} only, as it's in no Genre Family yet. Settings > Global Filters > "
                            "Genre Families", genres=names))
        else:
            report("  " + t("Same Genre: {genres} only.", genres=names))

    @property
    def on(self):
        return self.mode != "off"

    def fits(self, key, count=True):
        """True for a song in a kept genre; False, and counted, for one that isn't or has no Genre tag."""
        if self.mode == "off" or not key:
            return True
        import genres   # here rather than at the top: genres imports engine
        found = genres.track_genres(key)
        if not found:
            if count:
                self.untagged.add(str(key))
            return False
        if any(genres.fold(g) in self.keep for g in found):
            return True
        if count:
            self.other.add(str(key))
        return False

    def done(self):
        if self.mode != "off" and (self.other or self.untagged):
            tracks = tn("{count} track", "{count} tracks", len(self.other))
            self.report("  " + (t("Same Genre left out {tracks} from other genres and {untagged} with no Genre tag.",
                                  tracks=tracks, untagged=len(self.untagged)) if self.untagged else
                                t("Same Genre left out {tracks} from other genres.", tracks=tracks)))
        _genre_here.match = None


class BpmCheck:
    """
    Steer asked for Faster or Slower: where both the seed and a pick carry BPM tags, a pick
    heading the wrong way is left out, and the console sums it up at the end. Untagged
    tracks are trusted to the AI. Inactive when neither (or both) was asked for.
    """

    def __init__(self, seed_keys, directions, report=print):
        self.report = report
        self.faster, self.slower = "faster" in directions, "slower" in directions
        self.active = self.faster != self.slower
        self.seed_bpm = None
        self.dropped, self.untagged, self.kept = 0, 0, 0
        if self.active:
            bpms = [b for b in (library_bpm(k) for k in seed_keys) if b]
            self.seed_bpm = sum(bpms) / len(bpms) if bpms else None

    def allows(self, key, artist="", track=""):
        """True if the pick may go in."""
        if not self.active or self.seed_bpm is None:
            return True
        bpm = library_bpm(key)
        if bpm is None:
            self.untagged += 1
            return True
        if (self.faster and bpm < self.seed_bpm) or (self.slower and bpm > self.seed_bpm):
            self.dropped += 1
            self.report("    " + (t("Left out: {artist} - {track}  ({bpm} BPM, not faster than the seed's {seed_bpm})",
                                       artist=artist, track=track, bpm=f"{bpm:.0f}", seed_bpm=f"{self.seed_bpm:.0f}")
                                     if self.faster else
                                     t("Left out: {artist} - {track}  ({bpm} BPM, not slower than the seed's {seed_bpm})",
                                       artist=artist, track=track, bpm=f"{bpm:.0f}", seed_bpm=f"{self.seed_bpm:.0f}")))
            return False
        self.kept += 1
        return True

    def summary(self):
        if not self.active:
            return
        if self.seed_bpm is None:
            self.report("  " + t("Note: the seed has no BPM tag, so Faster/Slower was left to the AI's judgement."))
            return
        word = "faster" if self.faster else "slower"
        tail = f"; {self.untagged} untagged, trusted to the AI" if self.untagged else ""
        self.report("  " + t("BPM check against the seed's {seed_bpm:.0f} BPM: {kept} {word}, {dropped} left out{tail}.", seed_bpm=self.seed_bpm, kept=self.kept, word=word, dropped=self.dropped, tail=tail))


def steer_playlist(seed_pairs, directions, own_words="", strength="little", tone="", count=12, report=print,
                   if_short=None):
    """
    AI Playlist > Steer: tracks that move on from what's playing in a chosen direction.
    seed_pairs: the tracks to start from; tone: a phrase (from Assess Tone or typed), or ''.
    Runs as an AI Playlist build, so Behaviour (Play / Review) and Output apply as usual.
    """
    if not seed_pairs:
        report(t("Problem: nothing is playing to steer from. Start a track, or use Create."))
        return
    direction = steer_description(directions, own_words, strength)
    how = "a long way" if strength == "lot" else "a little"
    tone_line = f"Their tone: {tone}.\n" if tone else ""
    prompt = AI_STEER_PROMPT.format(tracks=_tracks_block(seed_pairs), tone_line=tone_line, count="{count}",
                                    how=how, direction=direction)
    label = f"Steer: {direction} ({how})" + (f", from {len(seed_pairs)} tracks" if len(seed_pairs) > 1 else "")
    check = None
    if ("faster" in directions) != ("slower" in directions):
        seed_keys = [k for k in (find_jriver_key_by_track(a, tval) for a, tval in seed_pairs) if k]
        check = BpmCheck(seed_keys, directions, report)
    create_vibe_playlist(label, report=report, count=count, prompt=prompt, if_short=if_short, check=check)


def create_vibe_playlist(vibe, report=print, count=None, prompt=None, if_short=None, check=None):
    """
    Builds a playlist from a text description of a mood.
    AI suggests artist/track pairs (always AI, regardless of source settings,
    since no other source takes a description). Hits queue, misses are logged
    as discoveries. Still short and Drift is on: search again from the hits,
    using their similar artists or similar tracks (Settings > Playlist).
    With nothing playing on the output zone, the first hit starts playing
    straight away (fast start). Everything else is shuffled before queueing.
    """
    refresh_settings_if_changed()
    vibe = (vibe or "").strip()
    if not vibe:
        report(t("Problem: no description was given."))
        return
    if not ai_configured():
        report(t("Problem: AI Playlist needs {what}. Settings > Keys", what=ai_missing_text()))
        return
    target = VIBE_TRACK_COUNT if count is None else min(100, max(5, int(count)))
    report(t("AI Playlist: {vibe}  (target {target} tracks, if short: {if_short})", vibe=vibe, target=target,
             if_short=t(IF_SHORT_NAMES[if_short])) if if_short in IF_SHORT_NAMES else
           t("AI Playlist: {vibe}  (target {target} tracks)", vibe=vibe, target=target))

    seed_info = {"Artist": "AI Playlist", "Name": vibe, "Album": ""}
    session_id = session_start("vibe", seed_info, "AI")
    fast = FastStart(None, report)
    played = PlayedFilter("vibe", report=report, filters=True)
    drift = Drift("vibe", target, session_id, report, per_artist=VIBE_PER_ARTIST, seed=f"vibe: {vibe}",
                  played=played, vibe=vibe)
    drift.prompt, drift.check = prompt, check
    if if_short == "ask":        # the AI Playlist window's If Short: asked again, up to two more rounds
        drift.on, drift.using, drift.rounds = True, "ai" if ai_enabled() else "tracks", 2
    elif if_short == "drift":    # topped up from the music sources with the Drift settings
        drift.on = True
        if drift.using == "ai":
            drift.using = "tracks"
    elif if_short == "leave":
        drift.on = False
    wanted = min(100, target * 2)   # about twice as many as needed: some won't be in the library

    report("  " + t("Asking the AI for tracks..."))
    ask = lambda: ai_vibe_tracks(vibe, count=wanted, prompt=prompt.replace("{count}", str(wanted)) if prompt else None)
    opener = None
    if vibe_opener_wanted(fast, prompt, check):   # a quick call for a first track, while the full list is found
        pairs, opener = vibe_with_opener(vibe, ask, fast, played, drift, session_id, report)
    else:
        pairs = ask()
    if not pairs:
        report("  " + t("Problem: the AI returned nothing usable."))
        session_finish(session_id, send_mix_only(fast, None, report), report=report)
        return

    prefetch_youtube_ids(pairs)
    keys, misses, over, left_out = [opener] if opener else [], 0, 0, 0
    for artist, track in pairs:
        key = find_jriver_key_by_track(artist, track)
        if key and check is not None and not check.allows(key, artist, track):
            drift.ai_tried.add((artist, track))
            session_log(session_id, artist, track, "AI", found=True)
            continue
        if key:
            report("    " + t("{found_label}: {artist} - {track}", found_label=found_label(True), artist=artist,
                              track=owned_name(track, key)))
            use = None if key in keys else played.pick(key)   # may be another copy you own of the same song
            if key in keys or use in keys:
                pass
            elif not use:   # Settings > Filters, recently played or a hidden track
                left_out += 1
            elif drift._room(artist, use) <= 0:   # at most VIBE_PER_ARTIST per artist
                over += 1
            else:
                keys.append(use)
                drift.note(artist, track, use, 1)
                fast.play(use)
            session_log(session_id, artist, track, "AI", found=True)
        else:
            report("    " + t("{found_label}: {artist} - {track}", found_label=found_label(False), artist=artist, track=track))
            misses += 1
            drift.ai_tried.add((artist, track))   # so Drift using the AI doesn't ask for it again
            session_log(session_id, artist, track, "AI", found=False)
    report("  " + t("AI picks: {keys_count} {where_found}, {misses} not.", keys_count=len(keys), where_found=where_found(), misses=misses))
    if over:
        report("  " + tn("{count} more left out, as its artist already had {per_artist}.",
                         "{count} more left out, as their artists already had {per_artist}.", over,
                         per_artist=VIBE_PER_ARTIST))
    if check is not None:
        check.summary()
    # the AI's own picks aren't moderated; Drift tracks from the sources can be (Settings > Playlist)

    if not keys:
        played.done()   # says what the filters and the recently played check left out
        if left_out:   # found in the library, but none of them allowed in
            report(tn("Problem: the {count} track the AI picked from your library was left out by your filters "
                      "or the recently played check (the button's filters and Playlist page).",
                      "Problem: the {count} tracks the AI picked from your library were all left out by your filters "
                      "or the recently played check (the button's filters and Playlist page).", left_out))
            why = N_("what the AI picked from your library was left out by your filters")
        else:
            report(t("Problem: nothing the AI picked is {where_found}. Try a different description.", where_found=where_found(True)))
            why = N_("nothing the AI picked is in your library")
        queued = send_mix_only(fast, None, report)
        if not queued:   # If All Else Fails: the playing track's genre, if anything is playing
            queued = if_all_else_fails("vibe", get_playing_info(), report, why=why)
        session_finish(session_id, queued, report=report)
        return

    random.shuffle(keys)
    keys = fast.lead(keys)[:target]
    sent = finish_playlist(keys, drift, fast, None, report, N_(" (shuffled)"))
    played.done()
    debug("Queue refreshed")
    session_finish(session_id, sent, report=report)


AI_ONLY_PROMPT = (
    "Here are the songs by {artist} in a listener's library:\n{titles}\n\n"
    "Pick up to {count} of them that best fit this request: \"{text}\". "
    "If it names no mood or style, pick {artist}'s best-known songs. Use only titles from the list, "
    "written exactly as they appear there. Respond with a JSON array of title strings only, "
    "compact on a single line, no commentary, no code fences."
)
ONLY_TITLE_LIMIT = 400   # most of the artist's titles sent to the AI


def create_only_playlist(text, report=print):
    """
    "Only" (voice and the listener): an AI Playlist from one artist's tracks in the library, for
    "only chill Led Zeppelin". The artist is the one named in the text (library.artist_in_text);
    the AI is shown that artist's titles and picks the ones that fit, so nothing it picks can be
    missing from the library. Skip Recently Played and Filters apply; the per-artist limit,
    Drift and Deep Cuts don't, as every track is the one artist. Shuffled, like the AI Playlist.
    """
    import library   # here rather than at the top: library imports engine
    refresh_settings_if_changed()
    text = (text or "").strip()
    artist, mood = library.artist_in_text(text)
    if not artist:
        report(t("Problem: no artist in your library is named in \"{words}\".", words=text))
        return
    if not ai_configured():
        report(t("Problem: AI Playlist needs {what}. Settings > Keys", what=ai_missing_text()))
        return
    target = VIBE_TRACK_COUNT
    report(t("Only: {words}  ({artist}, target {target} tracks)", words=text, artist=deinvert_the(artist),
             target=target))
    session_id = session_start("vibe", {"Artist": artist, "Name": text, "Album": ""}, "AI")
    played = PlayedFilter("vibe", report=report, filters=True)
    share_not_here(played, report, t("a playlist of one artist's tracks matches all or nothing"))
    by_title = {}
    for key in library.artist_tracks(artist)[1]:
        name = ((library.track_row(key) or {}).get("Name") or "").strip()
        if name and library.norm(name) and played.fresh(key):
            by_title.setdefault(library.norm(name), (name, str(key)))
    if not by_title:
        played.done()
        report("  " + t("Problem: every track by {artist} was played recently or is left out by your Filters.",
                        artist=deinvert_the(artist)))
        session_finish(session_id, 0, report=report)
        return
    titles = [name for name, _ in by_title.values()][:ONLY_TITLE_LIMIT]
    report("  " + tn("Asking the AI to choose from {count} track by {artist}...",
                     "Asking the AI to choose from {count} tracks by {artist}...", len(titles),
                     artist=deinvert_the(artist)))
    data = ai_ask_json(AI_ONLY_PROMPT.format(artist=deinvert_the(artist), titles="\n".join(titles), count=target,
                                             text=text), feature="AI Playlist")
    keys = []
    for pick in (data if isinstance(data, list) else []):
        found = next((by_title[k] for k in library.title_keys(str(pick)) if k in by_title), None)
        if found and found[1] not in keys:
            keys.append(found[1])
            session_log(session_id, artist, found[0], "AI", found=True)
    keys = keys[:target]
    report("  " + tn("AI picks: {count} track.", "AI picks: {count} tracks.", len(keys)))
    if not keys:
        played.done()
        report(t("Problem: the AI picked nothing from the list. Try different words."))
        session_finish(session_id, 0, report=report)
        return
    if len(keys) < target:
        report("  " + t("Note: {count} of {target}, as that's what fits from your {artist} tracks.",
                        count=len(keys), target=target, artist=deinvert_the(artist)))
    random.shuffle(keys)
    fast = FastStart(None, report)
    fast.play(keys[0])
    rest = fast.rest(keys)
    if rest:
        report(sending_message(len(keys), N_(" (shuffled)")))
        send_to_jriver(rest, report=report, append=fast.started)
    played.done()
    session_finish(session_id, len(keys), report=report)


# ---------------------------------------------------------------------------
# Mode 2: Artist Top 10 by Popularity
# ---------------------------------------------------------------------------

def play_top_n(report=print, seed_info=None):
    """
    Plays the top N tracks for the current artist, ranked across the
    configured TOP_TRACK_SOURCES. N and the play order (most popular first,
    least popular first, or random) come from the TOP_TRACKS_* settings.
    A multi-value Artist field ('Angus Stone;Dope Lemon') gets the top N for
    each name, queued one artist after the other, duplicates removed.
    Can be run mid-album: Playing Now is stripped to the current track
    before the new tracks are added, without interrupting playback.
    In popular order with nothing playing on the output zone (a search or a
    voice command), the most popular track found starts straight away.
    """
    refresh_settings_if_changed()
    if seed_info is None:   # no searched seed handed in, so read what JRiver is playing
        seed_info = get_playing_info()
    if not seed_info or seed_info["PlayingNowPosition"] == "-1":
        report(NOTHING_PLAYING)
        return

    seeds = seed_artists(seed_info)
    report_missing_keys(report, top_tracks=True)
    n = TOP_TRACKS_COUNT
    order = TOP_TRACKS_ORDER

    report(t("Artist's Top Tracks: {artist}  (top {n}, {order} order)", artist=seed_info['Artist'], n=n, order=order))
    if len(seeds) > 1:
        report("  " + t("Multi-value artist, fetching top {n} for each of: {items}", n=n, items=', '.join(seeds)))

    session_id = None
    ordered_keys, labels_used = [], []
    fast = FastStart(seed_info, report, enabled=(order == "popular"))
    played = PlayedFilter("top", report=report, filters=True)
    share_not_here(played, report, t("a playlist of one artist's tracks matches all or nothing"))
    # a now-playing seed stays where it is in Playing Now, so a top track that is the seed isn't queued again
    playing_key = "" if seed_info.get("Typed") else str(seed_info.get("FileKey") or "")
    for artist in seeds:
        top_tracks, source_label = blended_top_tracks(artist, limit=n)
        if not top_tracks:
            report("  " + t("Problem: no source returned top tracks for {artist}.", artist=artist))
            continue
        report("  " + t("{artist}: ranked from {replace}", artist=artist, replace=source_label.replace(' + ', ', ')))
        take = n
        if ADAPTIVE_TOP != "off":   # Select From Hits (25 Nov 2026): Top N from the hits, kept in their order
            pool, take, used = select_from_hits(artist, [tv for tv, _ in top_tracks[:n]], n, report,
                                                mode=ADAPTIVE_TOP, shuffle=False)
            if used:
                by = dict(top_tracks)
                chosen = set(random.sample(pool, take)) if take < len(pool) else set(pool)
                top_tracks = [(tv, by.get(tv) or ["Last.fm"]) for tv in pool if tv in chosen]
        if source_label not in labels_used:
            labels_used.append(source_label)
        if session_id is None:
            session_id = session_start("top_tracks", seed_info, source_label)

        prefetch_youtube_ids([(artist, tval) for tval, _ in top_tracks[:take]])
        for track_name, suggested_by in top_tracks[:take]:
            key = find_jriver_key_by_track(artist, track_name)
            is_playing = bool(key) and str(key) == playing_key
            report(f"    {'Playing now' if is_playing else found_label(bool(key))}: {artist} - {owned_name(track_name, key)}  "
                   f"({', '.join(suggested_by)})")
            use = played.pick(key) if key and not is_playing and key not in ordered_keys else None
            if use and use not in ordered_keys and str(use) != playing_key:   # may be another copy you own
                ordered_keys.append(use)
                fast.play(use)
            session_log(session_id, artist, track_name, suggested_by, found=bool(key))

    if session_id is None:
        report(t("Problem: no source returned any top tracks."))
        nonstop_begin("top_tracks", seed_info)   # so Run After Building uses this group's file
        if not send_mix_only(fast, seed_info, report):
            if_all_else_fails("top", seed_info, report, why=N_("no source returned any top tracks"))
        run_after_building(report)
        return
    played.done()
    if not ordered_keys:
        report(t("Problem: none of the top tracks are {where}.", where=where_found(True)) if not played.skipped else
               t("Note: every top track in your library was played recently, so there's nothing to play. "
                 "The button's Playlist page has the setting."))
        queued = send_mix_only(fast, seed_info, report)
        if not queued:
            queued = if_all_else_fails("top", seed_info, report, why=N_("none of the top tracks could be used"))
        session_finish(session_id, queued, report=report)
        return

    NONSTOP_CONTEXT["top_first"] = str(ordered_keys[0])   # the most popular found: non-stop seeds from it later
    if order == "random":
        random.shuffle(ordered_keys)
    elif order == "reverse":
        ordered_keys.reverse()

    labels = {"popular": "most popular first", "reverse": "least popular first", "random": "random order"}
    report("  " + t("Sending {ordered_keys_count} tracks, {value}...", ordered_keys_count=len(ordered_keys), value=labels[order]))
    mix_skipped(report)
    rest = fast.rest(combine_with_mix(ordered_keys, report) if mix_active() else ordered_keys)
    if rest:
        send_to_jriver(rest, seed_info=seed_info, report=report, append=fast.started)
    session_finish(session_id, len(ordered_keys), sources=" + ".join(labels_used), report=report)


def _mb_json(path, params):
    """One MusicBrainz request, paced to their one-a-second rule. Parsed JSON, or None."""
    for _ in range(3):
        _musicbrainz_wait_turn()
        try:
            r = requests.get(f"https://musicbrainz.org/ws/2/{path}", params={**params, "fmt": "json"},
                             headers={"User-Agent": USER_AGENT}, timeout=15)
        except Exception as e:
            debug(f"Label: MusicBrainz request failed: {e}")
            return None
        if r.status_code == 503:   # busy: wait and try again
            time.sleep(1.0)
            continue
        return r.json() if r.status_code == 200 else None
    return None


def _release_rank(release):
    """Sort key: albums first, then singles and EPs, compilations and live last; official, then earliest."""
    group = release.get("release-group") or {}
    primary, secondary = group.get("primary-type") or "", group.get("secondary-types") or []
    if primary == "Album" and not secondary:
        kind = 0
    elif primary in ("Single", "EP") and not secondary:
        kind = 1
    else:
        kind = 2
    return kind, 0 if release.get("status") == "Official" else 1, release.get("date") or "9999"


def musicbrainz_label(artist, track):
    """
    The label of the track's first proper release on MusicBrainz, as
    (name, label MBID); ("", None) when it's self-released; None if MusicBrainz
    doesn't know the track or its label.
    """
    query = 'recording:"{}" AND artist:"{}"'.format(track.replace('"', ''), artist.replace('"', ''))
    data = _mb_json("recording/", {"query": query, "limit": 10}) or {}
    want_title, want_artist = clean_name(track), artist_key(artist)
    releases = []
    for rec in data.get("recordings", []):
        credit = " ".join(c.get("name", "") for c in rec.get("artist-credit", []) if isinstance(c, dict))
        if clean_name(rec.get("title", "")) != want_title or want_artist not in artist_key(credit):
            continue
        releases += rec.get("releases", [])
    for release in sorted(releases, key=_release_rank)[:3]:
        info = _mb_json(f"release/{release['id']}", {"inc": "labels"}) or {}
        for entry in info.get("label-info", []):
            label = entry.get("label") or {}
            name = (label.get("name") or "").strip()
            if not name:
                continue
            if name.lower() in NO_LABEL:
                return "", None
            return name, label.get("id")
    return None


def musicbrainz_label_bandcamp(label_id):
    """The label's Bandcamp page, if MusicBrainz has it linked. None otherwise."""
    data = _mb_json(f"label/{label_id}", {"inc": "url-rels"}) or {}
    for rel in data.get("relations", []):
        url = ((rel.get("url") or {}).get("resource") or "").strip()
        if rel.get("type") == "bandcamp" or "bandcamp.com" in url:
            return url or None
    return None


def discogs_label(artist, track):
    """The label from Discogs (needs a token): name, "" when self-released, or None."""
    if not DISCOGS_TOKEN:
        return None
    data = discogs_get("/database/search", {"artist": artist, "track": track, "type": "release", "per_page": 10})
    results = (data or {}).get("results", [])

    def rank(item):
        formats = [f.lower() for f in item.get("format", [])]
        return ("compilation" in formats, "album" not in formats, item.get("year") or "9999")

    for item in sorted(results, key=rank):
        for name in item.get("label", []):
            name = discogs_clean_name(name or "").strip()
            if name:
                return "" if name.lower() in NO_LABEL else name
    return None


def find_label(artist, track):
    """
    Finds who released a track, for the Label button: MusicBrainz first, then
    Discogs. Returns {"label", "source", "bandcamp"}: label is "" for
    self-released and None when neither source knows; bandcamp is the label's
    own Bandcamp page when MusicBrainz links one. Network only, so it's safe
    on a worker thread (the caller does any caching).
    """
    found = musicbrainz_label(artist, track)
    if found is not None:
        name, label_id = found
        bandcamp = musicbrainz_label_bandcamp(label_id) if label_id else None
        return {"label": name, "source": "MusicBrainz", "bandcamp": bandcamp}
    name = discogs_label(artist, track)
    if name is not None:
        return {"label": name, "source": "Discogs", "bandcamp": None}
    return {"label": None, "source": None, "bandcamp": None}


def label_page(artist, track, result):
    """(url, note) for a find_label result: the label's Bandcamp, a Bandcamp search, or Google."""
    from urllib.parse import quote_plus
    label = result.get("label")
    if label is None:
        return (f"https://www.google.com/search?q={quote_plus(f'{artist} {track} record label')}",
                "No label found, so searching Google")
    if label == "" or artist_key(label) == artist_key(artist):
        return (f"https://bandcamp.com/search?q={quote_plus(artist)}&item_type=b",
                f"Self-released, so opening {artist} on Bandcamp")
    if result.get("bandcamp"):
        return result["bandcamp"], f"Label: {label}, opening its Bandcamp page"
    return (f"https://bandcamp.com/search?q={quote_plus(label)}&item_type=b",
            f"Label: {label}, searching Bandcamp for it")


# ---------------------------------------------------------------------------
# Mode 3: Explore a record's credits (Discogs)
# ---------------------------------------------------------------------------

DISCOGS_BASE = "https://api.discogs.com"

# Credit roles worth following, in the order they're offered. Discogs role
# strings are free text ("Producer, Mixed By", "Drums, Percussion"), so we
# match on the keyword appearing anywhere in the role.
DISCOGS_ROLE_PRIORITY = ["Producer", "Mixed By", "Engineer", "Recorded By",
                         "Featuring", "Guitar", "Bass", "Drums", "Keyboards",
                         "Piano", "Vocals", "Saxophone", "Trumpet", "Written-By"]


def discogs_get(path, params=None):
    if not DISCOGS_TOKEN:
        debug("Discogs: no token")
        return None
    try:
        r = requests.get(f"{DISCOGS_BASE}{path}", params=params or {},
                         headers={"User-Agent": USER_AGENT,
                                  "Authorization": f"Discogs token={DISCOGS_TOKEN}"})
        if r.status_code != 200:
            print("  " + t("Problem: Discogs answered {status_code}.", status_code=r.status_code))
            debug(f"Discogs {path}: {r.text[:200]}")
            return None
        return r.json()
    except Exception as e:
        no_answer("Discogs", "  " + t("Problem: Discogs didn't answer ({e}).", e=e))
        return None


def discogs_clean_name(name):
    """Removes Discogs disambiguation suffixes like 'John Smith (2)'."""
    return re.sub(r'\s*\(\d+\)$', '', name).strip()


_release_master = {}   # release id -> master id, filled by discogs_find_release


def discogs_find_release(artist, album):
    """
    Finds the Discogs release for the playing album. Returns (release id, label) or None.
    Searches for the master release first (the album as a work, not a specific
    pressing), picks the most-owned match, and uses its main release, which is
    the canonical pressing with the fullest credits. Falls back to a plain
    release search ranked by owners if no master exists.
    A multi-value artist ('Angus Stone;Dope Lemon') is tried one name at a
    time, first name first, until something matches.
    """
    names = split_values(artist) or [artist]
    for name in names:
        found = _discogs_find_release_for(name, album)
        if found:
            return found
    return None


def _discogs_find_release_for(artist, album):
    def most_owned(results):
        return max(results, key=lambda r: r.get("community", {}).get("have", 0))

    for params in ({"artist": artist, "release_title": album, "type": "master", "per_page": 10},
                   {"q": f"{artist} {album}", "type": "master", "per_page": 10}):
        data = discogs_get("/database/search", params)
        if data and data.get("results"):
            master = most_owned(data["results"])
            detail = discogs_get(f"/masters/{master['id']}")
            if detail and detail.get("main_release"):
                label = f"{master.get('title')} ({detail.get('year', '?')}, main release of master {master['id']})"
                _release_master[detail["main_release"]] = master["id"]
                return detail["main_release"], label
            break

    for params in ({"artist": artist, "release_title": album, "type": "release", "per_page": 25},
                   {"q": f"{artist} {album}", "type": "release", "per_page": 25}):
        data = discogs_get("/database/search", params)
        if data and data.get("results"):
            best = most_owned(data["results"])
            label = f"{best.get('title')} ({best.get('year', '?')}, {', '.join(best.get('format', [])[:2])})"
            return best["id"], label
    return None


def _discogs_people(credits, seed_artist):
    """
    (name, roles) for a list of Discogs credits, leaving out the seed artist
    (every name in a multi-value field), sorted so the most useful roles come first.
    """
    people = {}
    seed_cleans = {strip_accents(s).lower() for s in (split_values(seed_artist) or [seed_artist])}
    for credit in credits:
        name = discogs_clean_name(credit.get("name", ""))
        if not name or strip_accents(name).lower() in seed_cleans:
            continue
        roles = people.setdefault(name, set())
        for role in credit.get("role", "").split(","):
            role = role.strip()
            if role:
                roles.add(role)

    def rank(item):
        joined = " ".join(item[1]).lower()
        for i, key in enumerate(DISCOGS_ROLE_PRIORITY):
            if key.lower() in joined:
                return i
        return len(DISCOGS_ROLE_PRIORITY)

    return sorted(people.items(), key=rank)


def _discogs_tracks(data):
    """The release's tracks in order, with headings skipped and index tracks opened up."""
    out = []
    for entry in data.get("tracklist", []):
        kind = entry.get("type_", "track")
        if kind == "heading":
            continue
        if kind == "index":
            out.extend(tval for tval in entry.get("sub_tracks", []) if tval.get("type_", "track") == "track")
        else:
            out.append(entry)
    return out


def _discogs_covers(spec, positions):
    """
    Which track positions an album credit's 'tracks' field covers, e.g. '1 to 3, 5'
    or 'A1 to B2'. Ranges follow the tracklist's order; a position that isn't on
    the release is ignored.
    """
    index = {p.strip().lower(): i for i, p in enumerate(positions)}
    covered = set()
    for part in spec.split(","):
        ends = [e.strip().lower() for e in part.split(" to ")]
        if len(ends) == 2 and ends[0] in index and ends[1] in index:
            lo, hi = sorted((index[ends[0]], index[ends[1]]))
            covered.update(positions[lo:hi + 1])
        elif len(ends) == 1 and ends[0] in index:
            covered.add(positions[index[ends[0]]])
    return covered


def discogs_credit_lists(data, seed_artist):
    """
    Splits a release's credits into album-wide and per-track lists. Returns
    (album people, [(position, title, people), ...] for every track). A track's
    people are its own credits plus any album credit tagged for it
    ('Drums [Tracks 2 to 4]'); album people are the credits tagged for no track.
    """
    tracks = _discogs_tracks(data)
    positions = [tval.get("position", "") for tval in tracks]
    album, tagged = [], []
    for credit in data.get("extraartists", []):
        spec = (credit.get("tracks") or "").strip()
        if spec:
            tagged.append((_discogs_covers(spec, positions), credit))
        else:
            album.append(credit)
    per_track = []
    for tval in tracks:
        pos = tval.get("position", "")
        own = list(tval.get("extraartists", [])) + [c for covered, c in tagged if pos in covered]
        per_track.append((pos, tval.get("title", ""), _discogs_people(own, seed_artist)))
    return _discogs_people(album, seed_artist), per_track


def discogs_release_credits(release_id, seed_artist):
    """Every credited person on a release, album-wide and per-track, in one list."""
    data = discogs_get(f"/releases/{release_id}")
    if not data:
        return []
    sources = list(data.get("extraartists", []))
    for track in _discogs_tracks(data):
        sources.extend(track.get("extraartists", []))
    return _discogs_people(sources, seed_artist)


def _report_people(people, report, indent="    "):
    for name, roles in people:
        report(t("{indent}{name} ({items})", indent=indent, name=name, items=', '.join(sorted(roles))))


def explore_credits(report=print):
    """
    Mode 3. Shows the Discogs credits for the playing album: producer,
    engineers, musicians and so on, split into album-wide credits and track
    credits (the playing track's, or every track's), in the order chosen in
    Settings > Other. Information only; the queue is untouched.
    """
    refresh_settings_if_changed()
    seed_info = get_playing_info()
    if not seed_info or seed_info["PlayingNowPosition"] == "-1":
        report(NOTHING_PLAYING)
        return

    if not DISCOGS_TOKEN:
        report(t("Problem: Show Credits needs a Discogs token. Settings > Keys"))
        return
    artist, album, title = seed_info["Artist"], seed_info["Album"], seed_info.get("Name", "")
    report(t("Show Credits: {artist} - {album}", artist=artist, album=album))

    found = discogs_find_release(artist, album)
    if not found:
        report("  " + t("Problem: this release isn't on Discogs."))
        return
    release_id, release_label = found
    report("  " + t("Using release: {release_label}", release_label=release_label))

    data = discogs_get(f"/releases/{release_id}")
    if not data:
        return
    album_people, per_track = discogs_credit_lists(data, artist)

    def album_section():
        if album_people:
            report("  " + t("Credited on the album:"))
            _report_people(album_people, report)
        else:
            report("  " + t("Note: no album-wide credits beyond the artist."))

    def track_section():
        if CREDITS_SCOPE == "all":
            credited = [(pos, name, people) for pos, name, people in per_track if people]
            if not credited:
                report("  " + t("Note: no track has credits of its own on this release."))
                return
            report("  " + t("Credited on each track:"))
            for pos, name, people in credited:
                report(f"    {pos} {name}".rstrip())
                _report_people(people, report, indent="      ")
            return
        want = clean_name(title or "")
        match = next((tval for tval in per_track if want and clean_name(tval[1]) == want), None)
        if not match:
            report("  " + t('Note: "{title}" isn\'t on this Discogs release, so there are no track credits.', title=title))
        elif not match[2]:
            report("  " + t('Note: "{value}" has no credits of its own beyond the artist.', value=match[1]))
        else:
            report("  " + t("Credited on this track ({value}):", value=match[1]))
            _report_people(match[2], report)

    sections = (track_section, album_section) if CREDITS_FIRST == "track" else (album_section, track_section)
    for section in sections:
        section()


import hidden  # noqa: E402  (at the end: hidden imports engine)
