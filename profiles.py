"""
profiles.py - saved sets of settings for different ways of listening (Settings > Other > Profiles).

A profile holds the listening settings: the playlists (each one's settings, filters and
tick), the devices' choices (which playlist each voice phrase runs), the Filters, the JRiver Playlists rows, the Play tab's options and Add Playlist rows, the
Preview zone, the Default zone and the zone the shortcuts apply to, cache length and the
console. It leaves out anything tied to the PC or the person: keys, the JRiver
connection, Alexa devices, which zones show, keyboard shortcuts (a playlist's included),
the tray, the title bar, the theme and Discover's sites. A profile saved before playlists
loads into the standard playlists and leaves your own playlists and the devices alone.

Each profile can have a keyboard shortcut of its own that loads it (Settings > Other >
Keyboard Shortcuts). Those live in .env as HOTKEY_PROFILE_<name>, with the other
shortcuts, so they stay with the PC.

Each profile is a small JSON file in the profiles folder beside 24bit7, so profiles
survive updates and can be copied to another PC. Loading writes the profile as
"pending" and restarts 24bit7; the new copy applies it before anything reads a setting,
so nothing from the old copy can save over it on the way out.
"""
import json
import os
import re

import engine
from i18n import t, tn

PROFILE_DIR = os.path.join(engine.APP_DIR, "profiles")
PENDING = os.path.join(PROFILE_DIR, "_pending.json")
CURRENT_KEY = "PROFILE_CURRENT"   # in .env: the profile last loaded or saved
SWITCH_OFF_KEY = "PROFILE_SWITCH_OFF"   # in .env: profiles unticked under Enable Switch To (new ones start ticked)

# .env settings beyond Settings > Sources and Playlist (engine.PROFILE_KEYS)
EXTRA_ENV_KEYS = ["PLAY_BEHAVIOUR", "OUTPUT_TARGET", "YOUTUBE_PLAYLIST_LENGTH", "PREFER_OFFICIAL_VIDEOS",
                  "REVIEW_PREVIEW_ZONE", "CACHE_KEEP", "CONSOLE_MODE", "CONSOLE_QUERY", "USE_AI",
                  # Settings > Other > Zones' Default and Follow, and the zone the shortcuts apply to
                  # (a surround profile plays to a different zone from a stereo one)
                  "DEFAULT_ZONE", "FOLLOW_ACTIVE_ZONE", "HOTKEY_ZONE",
                  "CREDITS_SCOPE", "CREDITS_FIRST",   # Settings > Other > Show Credits
                  "ACCENT_COLOUR",   # Settings > Other > Accent Colour
                  # the AI Playlist window's choices (a DJ profile can open on Steer with its usual chips)
                  "AI_DIALOG_MODE", "AI_CREATE_THEME", "AI_IF_SHORT", "AI_STEER_SEED", "AI_STEER_TONE",
                  "AI_STEER_DIRS", "AI_STEER_OWN", "AI_STEER_STRENGTH", "AI_STEER_COUNT",
                  # Settings > Playlist's Review column
                  "REVIEW_SAME_ARTISTS", "REVIEW_SAME_TRACKS", "REVIEW_SAME_TOP",
                  "REVIEW_SIMILAR_ARTIST_TRACK_COUNT", "REVIEW_SIMILAR_ARTIST_TRACK_LIMIT",
                  "REVIEW_SIMILAR_ARTIST_LIMIT", "REVIEW_TRACKS_PER_ARTIST_POOL", "REVIEW_TRACKS_PER_ARTIST_PICK",
                  "REVIEW_SIMILAR_TRACK_COUNT", "REVIEW_TOP_TRACKS_COUNT", "REVIEW_SIMILAR_TRACK_PER_ARTIST",
                  # the Seed setting and the Playing Now columns (Settings > Playlist), with Review Mode's twins
                  "PLAY_SEED", "PN_SIMILAR_ARTIST_TRACK_LIMIT",
                  *engine.PLAYING_NOW_ARTIST_FIGURES, *engine.PLAYING_NOW_TRACK_FIGURES,
                  "REVIEW_SAME_ARTISTS_PN", "REVIEW_SAME_TRACKS_PN", "REVIEW_PN_SIMILAR_ARTIST_TRACK_LIMIT",
                  *[f"REVIEW_{k}" for k in (*engine.PLAYING_NOW_ARTIST_FIGURES, *engine.PLAYING_NOW_TRACK_FIGURES)]]
# kept in the database's meta table: Filters, JRiver Playlists, Add Playlist rows, the playlists and the devices
META_KEYS = ["filters", "saved_playlists", "play_mix", "buttons", "devices", "genre_families"]
KEEP_IF_MISSING = ("buttons", "devices")   # an older profile has no say over these: they're left as they are


def env_keys():
    keys = []
    for k in engine.PROFILE_KEYS["sources"] + engine.PROFILE_KEYS["playlist"] + EXTRA_ENV_KEYS:
        if k not in keys:
            keys.append(k)
    return keys


def _read_env():
    from settings_gui import read_env   # the same reader write_env pairs with
    return read_env()


def _write_env(updates):
    from settings_gui import write_env   # here rather than at the top: settings_gui is the GUI
    write_env(updates)


def snapshot():
    """The current settings a profile holds. A setting that isn't set is None (its default)."""
    import buttons
    buttons.load()   # the first load ever makes the buttons and zones, so the profile has them
    env = _read_env()
    data = {"env": {k: env.get(k) for k in env_keys()}, "meta": {}}
    con = engine.db()
    for key in META_KEYS:
        row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        data["meta"][key] = row[0] if row else None
    data["meta"]["buttons"] = _without_shortcuts(data["meta"]["buttons"])
    return data


def _without_shortcuts(raw):
    """The buttons as saved, with their shortcuts blanked: a shortcut stays with the PC, like the others."""
    if raw is None:
        return None
    try:
        items = json.loads(raw)
    except ValueError:
        return raw
    for b in items:
        if isinstance(b, dict):
            b["shortcut"] = ""
    return json.dumps(items)


def _stem(name):
    return re.sub(r"[^\w\- ]+", "", name).strip() or "Profile"


def _path(name):
    return os.path.join(PROFILE_DIR, f"{_stem(name)}.json")


SHORTCUT_PREFIX = "PROFILE_"   # a profile's own shortcut: HOTKEY_PROFILE_<name> in .env


def shortcut_code(name):
    """The shortcut action code for a profile, as hotkeys uses it: PROFILE_Surround_Sound."""
    return SHORTCUT_PREFIX + re.sub(r"[^\w]+", "_", _stem(name))


def shortcut_key(name):
    return f"HOTKEY_{shortcut_code(name)}"


def names():
    """Saved profiles by name, A to Z."""
    out = []
    try:
        files = os.listdir(PROFILE_DIR)
    except OSError:
        return []
    for f in files:
        if f.endswith(".json") and not f.startswith("_"):
            try:
                with open(os.path.join(PROFILE_DIR, f), encoding="utf-8") as fh:
                    out.append(json.load(fh).get("name") or f[:-5])
            except (OSError, ValueError):
                continue
    return sorted(out, key=str.lower)


def read(name):
    try:
        with open(_path(name), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def exists(name):
    return os.path.isfile(_path(name))


def current():
    """The profile last loaded or saved, if its file is still there."""
    name = (_read_env().get(CURRENT_KEY) or "").strip()
    return name if name and exists(name) else ""


def changed(name=None):
    """True when the settings no longer match the profile (the current one by default)."""
    name = name or current()
    saved = read(name) if name else None
    if not saved:
        return True
    now = snapshot()
    saved_env = saved.get("env") or {}
    saved_meta = saved.get("meta") or {}
    # only the settings the file holds: a profile saved before a setting joined profiles
    # (the zones, say) isn't "changed" by that setting, and loading it leaves that setting alone
    return ({k: now["env"].get(k) for k in saved_env} != saved_env
            or {k: now["meta"].get(k) for k in saved_meta} != saved_meta)


def save(name):
    """Saves the current settings as a profile (replacing one of that name) and makes it current."""
    os.makedirs(PROFILE_DIR, exist_ok=True)
    data = snapshot()
    data["name"] = name
    data["version"] = engine.VERSION
    with open(_path(name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    _write_env({CURRENT_KEY: name})


def delete(name):
    try:
        os.remove(_path(name))
    except OSError:
        pass
    updates = {shortcut_key(name): None}   # its own shortcut goes with it
    if (_read_env().get(CURRENT_KEY) or "").strip() == name:
        updates[CURRENT_KEY] = None
    _write_env(updates)
    if name in _switch_off():
        set_in_switch(name, True)   # forget it from the unticked list too


# --- Switch Profiles: the keyboard shortcut steps through the ticked profiles ----------------

def _switch_off():
    return [n for n in (_read_env().get(SWITCH_OFF_KEY) or "").split("|") if n]


def in_switch(name):
    return name not in _switch_off()


def set_in_switch(name, on):
    off = [n for n in _switch_off() if n != name] + ([] if on else [name])
    _write_env({SWITCH_OFF_KEY: "|".join(off) or None})


def switch_names():
    """The profiles ticked under Enable Switch To, A to Z."""
    off = set(_switch_off())
    return [n for n in names() if n not in off]


def switch_target():
    """(the profile Switch Profiles loads next, None) or (None, why there isn't one)."""
    ticked = switch_names()
    if not ticked:
        return None, "no profiles are ticked under Enable Switch To (Settings > Other > Profiles)."
    cur = current()
    others = [n for n in ticked if n != cur]
    if not others:
        return None, (f'"{cur}" is the only profile ticked under Enable Switch To, so there\'s nothing to '
                      "switch to. Tick another in Settings > Other > Profiles.")
    after = [n for n in others if n.lower() > cur.lower()] if cur else []
    return (after or others)[0], None


def queue_load(name):
    """Marks a profile to be applied when 24bit7 next starts (Load then restarts it)."""
    data = read(name)
    if not data:
        raise RuntimeError(f'the profile "{name}" couldn\'t be read')
    data["name"] = name
    os.makedirs(PROFILE_DIR, exist_ok=True)
    with open(PENDING, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def apply(data):
    """Writes a profile's settings into .env, the running settings and the database."""
    env = {k: v for k, v in (data.get("env") or {}).items() if k in env_keys()}
    updates = dict(env)   # None: not set, so the default applies; anything else as saved
    updates[CURRENT_KEY] = data.get("name") or None
    _write_env(updates)
    for k, v in updates.items():   # this copy has already read .env: bring it up to date
        if v is None:
            os.environ.pop(k, None)
            continue
        os.environ[k] = str(v)
    import buttons
    meta = data.get("meta") or {}
    shortcuts = {b["id"]: b.get("shortcut") or "" for b in buttons.load()}   # the PC's, kept through a load
    by_kind = {b["standard"]: b.get("shortcut") or "" for b in buttons.load() if b.get("standard")}
    con = engine.db()
    for key, value in meta.items():
        if key not in META_KEYS:
            continue
        if value is None:
            if key not in KEEP_IF_MISSING:
                con.execute("DELETE FROM meta WHERE key=?", (key,))
        else:
            con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
    con.commit()
    engine.load_settings()
    items = buttons.load()
    if meta.get("buttons") is None:
        # saved before buttons: its settings are what the standard buttons were, so they take them
        saved_env = buttons._env_values()
        for b in items:
            if b.get("standard"):
                b["settings"] = buttons.settings_from(saved_env.get, b["kind"])
    for b in items:
        b["shortcut"] = shortcuts.get(b["id"], by_kind.get(b.get("standard") or None, "")) or ""
    buttons.save(items)


def apply_pending():
    """At start-up: applies a profile chosen with Load, then forgets it. Returns its name, or ''."""
    if not os.path.isfile(PENDING):
        return ""
    try:
        with open(PENDING, encoding="utf-8") as fh:
            data = json.load(fh)
        apply(data)
        return data.get("name") or ""
    except Exception as e:
        print(t("Problem: the profile couldn't be loaded ({e}).", e=e))
        return ""
    finally:
        try:
            os.remove(PENDING)
        except OSError:
            pass
