"""
reset.py - Reset to Factory Settings and Restore From a Reset (Settings > Other > Reset; Ben, 3 Dec 2026).

Reset puts 24bit7 back as a fresh download, keeping the parts ticked: Keys and Connections, Devices, Zones,
Multiroom and Start-up, Keyboard Shortcuts, Language and Theme, and the Cache with Radio's genres. First it saves
the settings as a profile (2026-12-03-backup, unticked for Switch Profiles) and keeps the whole .env and
24bit7.db in backups\\before-reset-<date>. Restore From a Reset brings back any part from one of those copies,
including what a profile doesn't hold (Radio's names and pillar edits, hidden tracks, Discover and the Log), after
keeping a copy of now in backups\\before-restore-<date>.

Both work like loading a profile: the window writes what to do into _reset.json and restarts 24bit7, and the
new copy does it once the old one has closed, before anything reads a setting. A reset moves the .env and the
database into the backup folder and lets engine make fresh ones, as on a first install (so the welcome shows);
then the parts kept are copied back from the folder. A restore copies the parts ticked from the folder chosen.
"""
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime

import engine
from i18n import N_, t

PENDING = os.path.join(engine.APP_DIR, "_reset.json")
BACKUPS = os.path.join(engine.APP_DIR, "backups")
MANIFEST = "reset.json"   # in each backup folder: when, the profile saved, whether 24bit7 started with Windows
RESET_PREFIX, RESTORE_PREFIX = "before-reset-", "before-restore-"
DB_NAME, ENV_NAME = "24bit7.db", ".env"

# The parts, in the windows' order: the first six are this PC's (Reset keeps them or not), the rest come
# back only through Restore (a reset always starts them afresh).
PC_PARTS = ["keys", "devices", "zones", "shortcuts", "look", "cache"]
RESTORE_ONLY = ["playlists", "radio", "hidden", "history"]
PARTS = PC_PARTS + RESTORE_ONLY
NAMES = {"keys": N_("Keys and Connections"), "devices": N_("Devices"),
         "zones": N_("Zones, Multiroom and Start-up"), "shortcuts": N_("Keyboard Shortcuts"),
         "look": N_("Language and Theme"), "cache": N_("Cache and Radio's Genres"),
         "playlists": N_("Playlists and Settings"), "radio": N_("Radio's Stations and Edits"),
         "hidden": N_("Hidden Tracks"), "history": N_("Discover and the Log")}

# .env: the settings each part holds, by name or by the start of the name. "playlists" holds the rest.
ENV = {
    "keys": {"JRIVER_HOST", "JRIVER_ACCESS_KEY", "TIDAL_REFRESH_TOKEN", "TIDAL_USER_ID", "TIDAL_COUNTRY",
             "AI_PROVIDER", "VOICE_ENABLED", "VOICE_KEY", "VOICE_PORT"},   # with settings_gui.KEY_FIELDS
    "devices": {"DEVICES_TAB"},
    "zones": {"HIDDEN_ZONES", "DEFAULT_ZONE", "FOLLOW_ACTIVE_ZONE", "START_IN_TRAY", "CLOSE_TO_TRAY"},
    "shortcuts": {"PROFILE_SWITCH_OFF"},
    "look": {"UI_LANGUAGE", "THEME", "ACCENT_COLOUR", "WINDOWS_TITLE_BAR", "TABLE_FONT_SIZE", "REVIEW_FONT_SIZE"},
}
ENV_PREFIXES = {"zones": ("MULTIROOM_",), "shortcuts": ("HOTKEY_",)}
# The database's meta table, the same way. "playlists" holds the rest (the playlists, filters, the Play tab's
# choices, and the marks that say which upgrades they've had).
META = {
    "keys": {"voice_public_address", "lastfm_refused"},
    "devices": {"devices", "devices_use", "copy_devices", "copy_last", "copy_links", "devices_note_seen"},
    "cache": {"radio_tags", "radio_canon", "radio_tags_empties_cleared", "deezer_pages_by_library"},
    "radio": {"radio_analysis", "radio_row", "radio_names", "radio_pillars"},
    "history": {"ai_usage_since", "csv_imported"},
}
TABLES = {"cache": ["cache"], "devices": ["voice_devices"], "hidden": ["hidden_tracks"],
          "history": ["sessions", "discoveries", "builds", "ai_usage"]}
# A device's own settings from before 1.30 lived in these columns; they're never carried, or the playlists'
# first start (buttons.upgrade) would make them into playlists again
DEVICE_COLUMNS = ["device_id", "name", "zone", "last_heard"]


def env_part(key):
    """The part a .env setting belongs to."""
    import settings_gui
    if key in settings_gui.KEY_FIELDS:
        return "keys"
    for part, names in ENV.items():
        if key in names:
            return part
    for part, starts in ENV_PREFIXES.items():
        if key.startswith(starts):
            return part
    return "playlists"


def meta_part(key):
    for part, names in META.items():
        if key in names:
            return part
    return "playlists"


# --- the backups -------------------------------------------------------------------------------------------

def _folder(prefix, when=None):
    """A new backup folder's path: before-reset-2026-12-03, then -2, -3 the same day."""
    day = (when or datetime.now()).strftime("%Y-%m-%d")
    path, n = os.path.join(BACKUPS, prefix + day), 2
    while os.path.exists(path):
        path, n = os.path.join(BACKUPS, f"{prefix}{day}-{n}"), n + 1
    return path


def resets():
    """[(folder, manifest)] of the copies Reset has kept, newest first: what Restore can bring back."""
    out = []
    try:
        names = os.listdir(BACKUPS)
    except OSError:
        return []
    for name in names:
        folder = os.path.join(BACKUPS, name)
        if not name.startswith(RESET_PREFIX) or not os.path.isfile(os.path.join(folder, DB_NAME)):
            continue
        try:
            with open(os.path.join(folder, MANIFEST), encoding="utf-8") as fh:
                manifest = json.load(fh)
        except (OSError, ValueError):
            manifest = {"at": datetime.fromtimestamp(os.path.getmtime(os.path.join(folder, DB_NAME)))
                        .strftime("%Y-%m-%d %H:%M")}
        out.append((folder, manifest))
    return sorted(out, key=lambda x: x[1].get("at") or "", reverse=True)


def label(manifest):
    """A reset as the Restore window lists it: 3 Dec 2026, 07:30."""
    try:
        when = datetime.strptime(manifest.get("at") or "", "%Y-%m-%d %H:%M")
    except ValueError:
        return manifest.get("at") or "?"
    return f"{when.day} {t(when.strftime('%b'))} {when.year}, {when:%H:%M}"


def backup_profile_name(when=None):
    """The profile a reset saves first: 2026-12-03-backup, then -backup-2 the same day."""
    import profiles
    base = (when or datetime.now()).strftime("%Y-%m-%d") + "-backup"
    name, n = base, 2
    while profiles.exists(name):
        name, n = f"{base}-{n}", n + 1
    return name


def cache_size():
    """(answers kept, bytes) in the cache, for the Reset window."""
    try:
        row = engine.db().execute("SELECT COUNT(*), COALESCE(SUM(LENGTH(payload)), 0) FROM cache").fetchone()
        return int(row[0]), int(row[1])
    except Exception:
        return 0, 0


# --- asked for: saved, then 24bit7 restarts -----------------------------------------------------------------

def _startup_on():
    try:
        import tray
        return tray.startup_command() is not None
    except Exception:
        return False


def _set_startup(on):
    try:
        import tray
        tray.set_startup(on)
    except Exception:
        pass


def queue_reset(keep):
    """Reset, from the window: the backup profile now, the rest at the next start. Returns the profile's name."""
    import profiles
    keep = [p for p in keep if p in PC_PARTS]
    name = backup_profile_name()
    profiles.save(name)
    profiles.set_in_switch(name, False)   # so Switch Profiles never lands on it
    _write_pending({"action": "reset", "parts": keep, "profile": name, "startup": _startup_on(),
                    "at": datetime.now().strftime("%Y-%m-%d %H:%M"), "version": engine.VERSION})
    return name


def queue_restore(folder, parts):
    _write_pending({"action": "restore", "parts": [p for p in parts if p in PARTS], "from": folder})


def _write_pending(data):
    with open(PENDING, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


# --- at the next start ---------------------------------------------------------------------------------------

def _move(src, dst, tries=40):
    """Moves a file, waiting up to ten seconds for the copy that's closing to let it go."""
    for n in range(tries):
        try:
            shutil.move(src, dst)
            return
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.25)


def _close_db():
    con = getattr(engine, "_db", None)
    if con is not None:
        try:
            con.close()
        except Exception:
            pass
        engine._db = None


def apply_pending():
    """
    At start-up, once the old copy has closed: a reset or restore chosen in Settings > Other, then forgotten.
    Returns the console line that says what happened, or ''.
    """
    if not os.path.isfile(PENDING):
        return ""
    try:
        with open(PENDING, encoding="utf-8") as fh:
            data = json.load(fh)
        os.remove(PENDING)   # first, so a failure can't repeat at every start
    except (OSError, ValueError):
        try:
            os.remove(PENDING)
        except OSError:
            pass
        return ""
    try:
        if data.get("action") == "reset":
            return reset(data)
        if data.get("action") == "restore":
            return restore(data.get("from") or "", data.get("parts") or [])
    except Exception as e:
        return t("Problem: the reset couldn't be finished ({e}). Your settings are in {folder}.", e=e,
                 folder=os.path.basename(data.get("from") or BACKUPS))
    return ""


def reset(data):
    """The .env and database move to a backup folder, engine makes fresh ones, and the parts kept come back."""
    folder = _folder(RESET_PREFIX)
    os.makedirs(folder)
    with open(os.path.join(folder, MANIFEST), "w", encoding="utf-8") as fh:
        json.dump({k: data.get(k) for k in ("at", "profile", "startup", "version", "parts")}, fh, indent=2)
    _close_db()
    for name in os.listdir(engine.APP_DIR):
        if name == ENV_NAME or name == DB_NAME or name.startswith(DB_NAME + "-"):   # -journal, -wal
            _move(os.path.join(engine.APP_DIR, name), os.path.join(folder, name))
    engine.ensure_env_exists()   # the starter .env, as on a first install: FIRST_RUN, so the welcome shows
    keep = [p for p in data.get("parts") or [] if p in PC_PARTS]
    _forget_env(folder)
    copy_parts(folder, keep, fresh=True)
    if "zones" not in keep:
        _set_startup(False)
    profile = data.get("profile") or ""
    if profile:
        import profiles
        profiles.set_in_switch(profile, False)
    return t("Reset to factory settings. Your old settings are in the profile {profile} and in {folder}; "
             "Settings > Other > Restore From a Reset brings any part back.", profile=profile,
             folder="backups\\" + os.path.basename(folder))


def _forget_env(folder):
    """The settings this copy read from the old .env, taken out of its environment, so the starter's apply."""
    old = _read(os.path.join(folder, ENV_NAME))
    for key in old:
        os.environ.pop(key, None)
    engine.load_settings()


def restore(folder, parts):
    """A copy of now first, then the parts ticked, as they were in folder."""
    parts = [p for p in parts if p in PARTS]
    if not parts or not os.path.isfile(os.path.join(folder, DB_NAME)):
        return ""
    now = _folder(RESTORE_PREFIX)
    os.makedirs(now)
    _close_db()
    for name in (ENV_NAME, DB_NAME):
        src = os.path.join(engine.APP_DIR, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(now, name))
    copy_parts(folder, parts, fresh=False)
    try:
        with open(os.path.join(folder, MANIFEST), encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        manifest = {}
    if "zones" in parts and "startup" in manifest:
        _set_startup(bool(manifest["startup"]))
    return t("Restored {parts} from the reset of {when}. What was there before is in {folder}.",
             parts=t("everything") if set(parts) == set(PARTS) else engine.and_list([t(NAMES[p]) for p in parts]),
             when=label(manifest),
             folder="backups\\" + os.path.basename(now))


def _read(path):
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip()
    except OSError:
        pass
    return values


def copy_parts(folder, parts, fresh):
    """
    Each part named, as it was in folder's .env and database, over what's here now. fresh: just reset, so the
    playlists are the shipped ones and anything that pointed at the old ones is put right.
    """
    from settings_gui import read_env, write_env
    parts = set(parts)
    old, here = _read(os.path.join(folder, ENV_NAME)), read_env()
    updates = {k: old.get(k) for k in set(old) | set(here) if env_part(k) in parts and old.get(k) != here.get(k)}
    if updates:
        write_env(updates)
        for k, v in updates.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = str(v)
    engine.load_settings()

    con = engine.db()
    _tables(con)
    old_buttons = None
    con.execute("ATTACH DATABASE ? AS old", (os.path.join(folder, DB_NAME),))
    try:
        have = {r[0] for r in con.execute("SELECT name FROM old.sqlite_master WHERE type='table'")}
        for part in parts:
            for table in TABLES.get(part, []):
                if table not in have:
                    continue
                cols = [r[1] for r in con.execute(f"PRAGMA main.table_info({table})")]
                cols = [c for c in cols if c in {r[1] for r in con.execute(f"PRAGMA old.table_info({table})")}]
                if table == "voice_devices":
                    cols = [c for c in cols if c in DEVICE_COLUMNS]
                listed = ", ".join(cols)
                con.execute(f"DELETE FROM main.{table}")
                con.execute(f"INSERT INTO main.{table} ({listed}) SELECT {listed} FROM old.{table}")
        if "meta" in have:
            old_meta = dict(con.execute("SELECT key, value FROM old.meta").fetchall())
            here_meta = {r[0] for r in con.execute("SELECT key FROM main.meta")}
            for key in set(old_meta) | here_meta:
                if meta_part(key) not in parts:
                    continue
                if key in old_meta:
                    con.execute("INSERT OR REPLACE INTO main.meta (key, value) VALUES (?, ?)", (key, old_meta[key]))
                else:
                    con.execute("DELETE FROM main.meta WHERE key=?", (key,))
            old_buttons = old_meta.get("buttons")
        con.commit()
    finally:
        con.execute("DETACH DATABASE old")

    if "playlists" in parts:
        return
    import buttons
    if "devices" in parts:   # the devices stay, their Own Settings and Use go with the playlists
        import devices
        data = devices.load_raw()
        for record in data.values():
            record["buttons"] = {phrase: None for phrase in devices.PHRASE_KINDS}
            record["use"] = {phrase: devices.OWN for phrase in devices.PHRASE_KINDS}
        devices.save(data)
    items = buttons.load()   # a reset's first load makes the shipped playlists
    if "shortcuts" in parts and old_buttons:
        try:
            before = {_shipped(b): b.get("shortcut") or "" for b in json.loads(old_buttons)
                      if isinstance(b, dict) and _shipped(b)}
        except ValueError:
            before = {}
        for b in items:
            if before.get(_shipped(b)):
                b["shortcut"] = before[_shipped(b)]   # a remote's button for Similar Artists still works
        buttons.save(items)


def _shipped(b):
    """What a shipped playlist is, to find it again after a reset: its kind, or Radio."""
    import buttons
    if b.get("device"):
        return None
    return b.get("standard") or ("radio" if buttons.is_radio(b) else None)


def _tables(con):
    """Every table a part can carry, made if this database hasn't got it yet."""
    import ai_usage
    import buildlog
    import hidden
    import voice
    voice._devices_table()
    buildlog._table(con)
    ai_usage._table()
    hidden._table()
