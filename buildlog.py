"""
24bit7 - build records, for the console's tabs and its Log (1.11.0).

Every finished build is kept in 24bit7.db with its full console text and the
figures the Log shows: when, who asked (the Main Window, a shortcut, an Alexa
device, or Non-stop), the zone, the Play option, the sources used, tracks queued
and not in library, what the Moderator did, and how many Problem and Note
lines it had. A voice command that comes to nothing is kept too.

Each source keeps its last KEEP builds: the Main Window (shortcuts included) and
each Alexa device. A Non-stop top-up files under whoever started the playlist and
joins its chain: the build that started it becomes 001, each top-up the next number.
"""

import re
import threading
from datetime import datetime

import engine
import i18n
from i18n import N_, t

KEEP = 50
MAIN = "main"   # the Main Window's tab key; a device's is its device ID
_lock = threading.Lock()

KINDS = {"similar": N_("Artist Matching"), "youtube_queue": N_("Artist Matching"), "similar_tracks": N_("Track Matching"),
         "top_tracks": N_("Artist's Top Tracks"), "headliner": N_("Artist + Guests"), "vibe": N_("AI Playlist"),
         "embellish": N_("Embellish"), "jriver_playlist": N_("Play"), "radio": N_("Radio")}
HEADINGS = (N_("Artist Matching"), N_("Track Matching"), N_("Similar Artists"), N_("Similar Tracks"), N_("Artist's Top Tracks"), N_("Artist + Guests"), N_("AI Playlist"), N_("Show Credits"),
            N_("Blend"), N_("Embellish"), N_("Play"), N_("Radio"))
INSTANT = {"songs_by": N_("Artist's Top Tracks"), "music_like": N_("Artist Matching"), "tracks_like": N_("Track Matching"),
           "genre": N_("AI Playlist"), "only": N_("Only"), "album": N_("Album"), "song": N_("Song"), "playlist": N_("Playlist"),
           "shuffle": N_("Shuffle Songs by Artist"), "skip": N_("Skip"), "who_is_this": N_("Who Is This"),
           "more_like": N_("More Like This"),
           "more_artists": N_("More Artists Like This"), "switch_zones": N_("Switch"), "stop": N_("Stop"), "pause": N_("Pause"),
           "resume": N_("Resume"), "keep_going": N_("Keep It Going")}
# The console headed these builds "Similar Artists:" and "Similar Tracks:" until 1.34.1; they're Artist Matching
# and Track Matching, as on the playlist pages (Ben, 11 Nov 2026). Older Log entries read the new names too.
RENAMED = {"Similar Artists": "Artist Matching", "Similar Tracks": "Track Matching"}
_TIME = re.compile(r"^\d\d:\d\d  ")


def _table(con):
    con.execute("""CREATE TABLE IF NOT EXISTS builds (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, tab TEXT, from_label TEXT, zone TEXT, zone_id TEXT,
        kind TEXT, sources TEXT, queued INTEGER, misses INTEGER, moderator TEXT,
        problems INTEGER, notes INTEGER, chain_id INTEGER, chain_pos INTEGER, text TEXT)""")


def _bodies(text):
    return [_TIME.sub("", line.strip()) for line in text.splitlines()]


def _kind_from_text(text):
    for body in _bodies(text):
        for heading in HEADINGS:
            if body.startswith(tuple(h + ":" for h in i18n.either(heading))):
                return RENAMED.get(heading, heading)
    return ""


def _moderator(text):
    """
    'Balanced, 3 removed' from the Moderator's lines, Drift rounds included; 'Balanced, didn't run' when
    every check it started failed; '' if it wasn't on.
    """
    level = re.search(r"(?:AI )?Moderator \((\w+)\): checking", text)   # "AI Moderator" before 1.20.0
    if not level:
        return ""
    removed = sum(int(n) for n in re.findall(r"(?:AI )?Moderator: (\d+) removed", text))
    checks = len(re.findall(r"(?:AI )?Moderator \(\w+\): checking", text))
    failed = len(re.findall(r"Problem: (?:AI )?Moderator didn't run", text))
    if not removed and failed >= checks:
        return f"{level.group(1)}, didn't run"
    return f"{level.group(1)}, {removed} removed"


def _count(text, word):
    """Lines starting with word, in English (older builds) or the chosen language."""
    words = i18n.either(word)
    return sum(1 for body in _bodies(text) if body.startswith(words))


def device_name(device_id):
    if device_id == "24bit7-settings-test":
        return N_("Voice Test")
    try:
        row = engine.db().execute("SELECT name FROM voice_devices WHERE device_id=?", (device_id,)).fetchone()
        return row[0] if row and row[0] else N_("Unknown Device")
    except Exception:
        return N_("Unknown Device")


def _insert(con, row):
    con.execute("INSERT INTO builds (at, tab, from_label, zone, zone_id, kind, sources, queued, misses, moderator, "
                "problems, notes, chain_id, chain_pos, text) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (row["at"], row["tab"], row["from_label"], row["zone"], row["zone_id"], row["kind"],
                 row["sources"], row["queued"], row["misses"], row["moderator"], row["problems"],
                 row["notes"], row["chain_id"], row["chain_pos"], row["text"]))
    rid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.execute("DELETE FROM builds WHERE tab=? AND id NOT IN "
                "(SELECT id FROM builds WHERE tab=? ORDER BY id DESC LIMIT ?)", (row["tab"], row["tab"], KEEP))
    con.commit()
    return rid


def record_job(origin, text):
    """
    Keeps a finished build. origin says who asked: None for the Main Window, or
    {"from": "voice", "device": id}, {"from": "shortcut"}, {"from": "nonstop", "zone": id}.
    Reads what engine noted about the build (LAST_BUILD, LAST_OUTPUT, LAST_OUTPUT_ID).
    """
    if not text.strip():
        return None
    origin = origin or {}
    built = engine.LAST_BUILD or {}
    zone_id = str(engine.LAST_OUTPUT_ID or origin.get("zone") or "")
    row = {"at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tab": MAIN, "from_label": "Main Window",
           "zone": engine.LAST_OUTPUT or "", "zone_id": zone_id,
           "kind": (KINDS.get(built.get("mode")) or _kind_from_text(text))
                   + (" (Cancelled)" if _count(text, N_("Cancelled:")) else ""),
           "sources": (built.get("sources") or "").replace(" + ", ", "),
           "queued": built.get("queued"), "misses": built.get("misses"),
           "moderator": built.get("moderator") or _moderator(text), "problems": _count(text, N_("Problem:")),
           "notes": _count(text, N_("Note:")),
           "chain_id": None, "chain_pos": None, "text": text}
    if row["zone"] in ("YouTube", "Tidal"):
        row["misses"] = None   # nothing is checked against the library
    kind = origin.get("from")
    with _lock:
        con = engine.db()
        _table(con)
        if kind == "voice":
            row["tab"] = origin.get("device") or "unknown device"
            row["from_label"] = device_name(row["tab"])
        elif kind == "phone":   # the phone remote (9 Dec 2026)
            row["from_label"] = N_("Phone Remote")
        elif kind == "shortcut":
            row["from_label"] = N_("Shortcut")
        elif kind == "nonstop":
            row["from_label"] = "Non-stop"
            prev = con.execute("SELECT id, tab, chain_id, chain_pos FROM builds WHERE zone_id=? "
                               "ORDER BY id DESC LIMIT 1", (zone_id,)).fetchone() if zone_id else None
            if prev:
                pid, tab, chain_id, chain_pos = prev
                if chain_pos is None:   # the playlist's first build only gets its number now
                    con.execute("UPDATE builds SET chain_id=?, chain_pos=1 WHERE id=?", (pid, pid))
                    chain_id, chain_pos = pid, 1
                row.update(tab=tab, chain_id=chain_id, chain_pos=chain_pos + 1)
        rid = _insert(con, row)
    try:   # Discover's artist tabs: where the build's sessions played and who asked
        engine.sessions_kept(row["zone"], row["from_label"])
    except Exception as e:
        engine.debug(f"Log: couldn't note the zone on the build's sessions ({e})")
    return rid


def record_instant(device_id, intent, text, zone=""):
    """A voice command that came to nothing: kept under its device, as one problem."""
    with _lock:
        con = engine.db()
        _table(con)
        return _insert(con, {"at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tab": device_id or "unknown device",
                             "from_label": device_name(device_id), "zone": zone, "zone_id": "",
                             "kind": INSTANT.get(intent, "Voice Command"), "sources": "", "queued": None,
                             "misses": None, "moderator": "", "problems": max(1, _count(text, "Problem:")),
                             "notes": _count(text, "Note:"), "chain_id": None, "chain_pos": None, "text": text})


def recent(tab=None, limit=None):
    """Builds newest first, as dicts: all of them, or one tab's."""
    with _lock:
        con = engine.db()
        _table(con)
        sql = ("SELECT id, at, tab, from_label, zone, zone_id, kind, sources, queued, misses, moderator, "
               "problems, notes, chain_id, chain_pos, text FROM builds")
        args = []
        if tab is not None:
            sql += " WHERE tab=?"
            args.append(tab)
        sql += " ORDER BY id DESC"
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        cols = ["id", "at", "tab", "from_label", "zone", "zone_id", "kind", "sources", "queued", "misses",
                "moderator", "problems", "notes", "chain_id", "chain_pos", "text"]
        rows = [dict(zip(cols, r)) for r in con.execute(sql, args).fetchall()]
    for row in rows:   # kept before 12 Nov 2026 as "0 removed" when the check never came back
        if str(row["moderator"] or "").endswith(", 0 removed"):
            again = _moderator(row["text"] or "")
            if again.endswith("didn't run"):
                row["moderator"] = again
    return rows


def tabs():
    """[(tab, label)] for the devices with builds kept, by name. The Main Window isn't included."""
    with _lock:
        con = engine.db()
        _table(con)
        keys = [r[0] for r in con.execute("SELECT DISTINCT tab FROM builds WHERE tab != ?", (MAIN,)).fetchall()]
    return sorted(((k, device_name(k)) for k in keys), key=lambda x: x[1].lower())


def tab_for_zone(zone_id):
    """The tab a Non-stop top-up on this zone files under: whoever started the playlist."""
    if not zone_id:
        return MAIN
    with _lock:
        con = engine.db()
        _table(con)
        row = con.execute("SELECT tab FROM builds WHERE zone_id=? ORDER BY id DESC LIMIT 1",
                          (str(zone_id),)).fetchone()
    return row[0] if row else MAIN


def playlist_type(row):
    """'Track Matching', or 'Track Matching · Non-stop 003' for a build in a chain. Kept in English; shown translated."""
    kind = row.get("kind") or ""
    cancelled = kind.endswith(" (Cancelled)")
    kind = kind[:-len(" (Cancelled)")] if cancelled else kind
    kind = t(RENAMED.get(kind, kind)) + (" (" + t("Cancelled") + ")" if cancelled else "")
    if row.get("chain_pos"):
        return f"{kind} · Non-stop {row['chain_pos']:03d}"
    return kind


def moderator_shown(text):
    """The Log's Moderator column: 'Balanced, 3 removed' is kept in English and shown translated."""
    m = re.fullmatch(r"(\w+), (\d+) removed", text or "")
    if m:
        return t("{level}, {count} removed", level=t(m.group(1)), count=m.group(2))
    m = re.fullmatch(r"(\w+), didn't run", text or "")
    return t("{level}, didn't run", level=t(m.group(1))) if m else (text or "")
