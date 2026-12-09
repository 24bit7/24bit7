"""
Recent Playlists (sprint item 9, agreed as drawn 9 Dec 2026, mockups/phone_remote.html). A build can be saved as a
JRiver playlist in a folder of its own, "24bit7 Recent", which keeps the last so many, so JRemote or Panel on a phone
can play it: their "This device" and "Here" are players inside the app, not zones 24bit7 can play to (datdude, 9 Dec
2026). Settings > Other > Recent Playlists:

  Keep the Last       1 to 12, or "inf" (never deletes); 12 to start. How many the folder holds, whoever saved them.
  Save Every Build    off to start: a build to a JRiver zone is saved here too, as it finishes. The phone remote's
                      Save Playlist to JRiver always lands here, whatever this is.
  Name Starts With    "24bit7" to start, can be changed or emptied; then Date, Time and Seed, a tick each.

24bit7 deletes only what it saved in the folder itself, and only while it's still there: move one out and it's yours.
Two builds that come out with one name share a playlist, the newer replacing the older (Playlists/Add's Overwrite).
"""
import json
import time
import xml.etree.ElementTree as ET

import requests

import engine
from i18n import t, tn

FOLDER = "24bit7 Recent"
META_KEY = "recent_playlists"   # [{"id", "name", "at"}], oldest first: what 24bit7 saved in the folder itself
KEEP_CHOICES = tuple(str(n) for n in range(1, 13)) + ("inf",)
DEFAULTS = {"RECENT_KEEP": "12", "RECENT_EVERY": "0", "RECENT_PREFIX": "24bit7",
            "RECENT_DATE": "1", "RECENT_TIME": "1", "RECENT_SEED": "1"}


def _env(key):
    import os
    value = os.getenv(key)
    return DEFAULTS[key] if value is None else value


def _on(key):
    return str(_env(key)).strip().lower() in ("1", "true", "yes", "on")


def keep():
    """How many the folder keeps: a number from 1 to 12, or None for all of them."""
    value = str(_env("RECENT_KEEP")).strip().lower()
    if value in ("inf", "infinity", "all", "∞"):
        return None
    try:
        return min(12, max(1, int(value)))
    except ValueError:
        return 12


def every_build():
    """Save Every Build: a build to a JRiver zone is saved in the folder as it finishes."""
    return _on("RECENT_EVERY")


def name_for(seed="", when=None, prefix=None, date=None, clock=None, with_seed=None):
    """
    The playlist's name, as drawn: the Name Starts With box, then Date, Time and Seed as ticked ("24bit7: 2026-12-09
    10:05 Air"). Year first, so A to Z is oldest to newest. An empty box and nothing ticked gives plain "24bit7".
    A backslash would make a folder in JRiver, so it becomes a dash.
    """
    when = time.localtime() if when is None else when
    prefix = (_env("RECENT_PREFIX") if prefix is None else prefix).strip()
    rest = []
    if _on("RECENT_DATE") if date is None else date:
        rest.append(time.strftime("%Y-%m-%d", when))
    if _on("RECENT_TIME") if clock is None else clock:
        rest.append(time.strftime("%H:%M", when))
    if (_on("RECENT_SEED") if with_seed is None else with_seed) and (seed or "").strip():
        rest.append(seed.strip())
    tail = " ".join(rest)
    name = f"{prefix}: {tail}" if prefix and tail else (prefix or tail or "24bit7")
    return name.replace("\\", "-")


def seed_name(before=None):
    """
    The build's seed, for the name: a playlist or album's own name, else the seed track, else the seed artist.
    before: the session that was current before the build, so a build that started none doesn't take the last one's.
    """
    if engine.SAVE_NAME:
        return engine.SAVE_NAME
    try:
        if engine.CURRENT_SESSION is not None and engine.CURRENT_SESSION != before:
            row = engine.db().execute("SELECT seed_artist, seed_track FROM sessions WHERE id=?",
                                      (engine.CURRENT_SESSION,)).fetchone()
            if row and row[1]:
                return row[1]
            if row and row[0]:
                return (engine.split_values(row[0]) or [row[0]])[0]
    except Exception:
        pass
    return ""


def _records():
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
        records = json.loads(row[0]) if row and row[0] else []
        return [r for r in records if isinstance(r, dict) and r.get("id")]
    except Exception:
        return []


def _keep_records(records):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (META_KEY, json.dumps(records)))
    con.commit()


def _get(path, **params):
    return requests.get(f"{engine.JRIVER_BASE}/{path}", params=params, auth=engine.AUTH, timeout=15)


def _in_folder():
    """{id: name} of the playlists in the folder now, from JRiver."""
    found = {}
    for item in ET.fromstring(engine.xml_safe(_get("Playlists/List").text)).findall("Item"):
        f = {x.get("Name"): (x.text or "") for x in item.findall("Field")}
        if f.get("Type") == "Playlist" and f.get("Path", "").startswith(FOLDER + "\\"):
            found[str(f.get("ID"))] = f.get("Name") or ""
    return found


def _add(name, keys):
    """Makes (or empties) FOLDER\\name in JRiver and fills it. Returns its id. JRiver makes the folder itself."""
    r = _get("Playlists/Add", Type="Playlist", Path=f"{FOLDER}\\{name}", CreateMode="Overwrite")
    pid = ""
    try:
        pid = next((i.text or "").strip() for i in ET.fromstring(engine.xml_safe(r.text)).findall("Item")
                   if i.get("Name") == "PlaylistID")
    except (ET.ParseError, StopIteration):
        pass
    if not pid:
        raise RuntimeError(t("JRiver didn't make the playlist"))
    r = _get("Playlist/AddFiles", PlaylistType="ID", Playlist=pid, Keys=",".join(keys))
    if not r.ok:
        raise RuntimeError(t("JRiver made the playlist but wouldn't add the tracks (error {code})", code=r.status_code))
    return pid


def save(keys, seed=None, report=print):
    """
    Saves keys in the folder, then keeps the last so many of 24bit7's own there. Returns the name, or None if nothing
    was saved (said in the console).
    """
    keys = list(dict.fromkeys(str(k) for k in keys if k))
    if not keys:
        return None
    name = name_for(seed_name() if seed is None else seed)
    try:
        pid = _add(name, keys)
    except Exception as e:
        report("  " + t("Problem: the playlist wasn't saved in {folder} ({e}).", folder=FOLDER, e=e))
        return None
    records = [r for r in _records() if str(r["id"]) != str(pid)]
    records.append({"id": str(pid), "name": name, "at": time.time()})
    report("  " + t('Saved {tracks} in JRiver as "{name}", under Playlists > {folder}.',
                    tracks=tn("{count} track", "{count} tracks", len(keys)), name=name, folder=FOLDER))
    _keep_records(tidy(records, report))
    return name


def tidy(records=None, report=print):
    """
    Keeps the last so many of 24bit7's own in the folder, deleting the oldest. A record whose playlist has gone, or
    been moved out of the folder, is forgotten and never deleted. Returns the records kept.
    """
    records = _records() if records is None else records
    try:
        there = _in_folder()
    except Exception:
        return records   # JRiver can't be read: nothing is deleted, and the records wait for next time
    records = sorted((r for r in records if str(r["id"]) in there), key=lambda r: r.get("at") or 0)
    most = keep()
    gone = []
    while most is not None and len(records) > most:
        old = records.pop(0)
        try:
            ok = _get("Playlist/Delete", PlaylistType="ID", Playlist=old["id"]).ok
        except Exception:
            ok = False
        if ok:
            gone.append(there.get(str(old["id"])) or old.get("name") or "")
        else:
            records.insert(0, old)
            break
    if gone:
        report("  " + tn("Took the oldest out of {folder}: {names}.", "Took the oldest {count} out of {folder}: {names}.",
                         len(gone), folder=FOLDER, names=", ".join(gone)))
    return records


def kept():
    """[(name, id)] of 24bit7's own in the folder, as last saved, oldest first (Settings shows them)."""
    return [(r.get("name") or "", r["id"]) for r in sorted(_records(), key=lambda r: r.get("at") or 0)]
