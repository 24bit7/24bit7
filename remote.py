"""
The phone remote (sprint item 10, agreed as drawn 9 Dec 2026, mockups/phone_remote.html): one web page 24bit7
serves on the home network, strictly a remote. Playing Now in a zone with Stop and Skip Track; Seed as Playing Now
(the zone's track) or Search (an artist, track, album or playlist you own); up to six of your playlists, picked on
each phone with its cog; Send To a zone, or Save Playlist to JRiver (Recent Playlists' folder, recent.py).

Home network only: a request from anywhere else is turned away, and the listener is never behind the Funnel (that
forwards the voice port alone). A code, typed once on each phone, stops anyone else on the WiFi starting music. It's a
bookmark on the phone's home screen: nothing to install, and the page is always 24bit7's own.

Settings > Other > Phone Remote: On or Off (Off to start), the address with a QR code of it, and the code.
"""
import hmac
import ipaddress
import json
import os
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import requests

import engine
from i18n import t, tn

PORT = 52181
CODE_HEADER = "X-24bit7-Code"
MOST_BODY = 20000
RESULTS = 6          # search results of each kind
VARIOUS = ("various artists", "various", "va")
STATUS = {"line": ""}   # the last thing a phone's build said, for the page's status line
_server = None
_lock = threading.Lock()


# --- settings ---------------------------------------------------------------------------------------------------

def enabled():
    return (os.getenv("REMOTE_ON") or "0").strip().lower() in ("1", "true", "yes", "on")


def port():
    try:
        return int(os.getenv("REMOTE_PORT") or PORT)
    except ValueError:
        return PORT


def code():
    return (os.getenv("REMOTE_CODE") or "").strip()


def new_code():
    """Four digits, made the first time the remote is switched on and kept."""
    return f"{secrets.randbelow(10000):04d}"


def lan_address():
    """
    This PC's number on the home network: a phone doesn't always find a PC by name. A 192.168 address first, then the
    other private ranges; never Tailscale's 100.64 ones or a VPN's own, which a phone at home can't reach.
    """
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    try:   # the address the default route uses, in case the name lookup missed it
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.255.255", 1))
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass

    def rank(a):
        if a.startswith("192.168."):
            return 0
        if a.startswith("172.") and 16 <= int(a.split(".")[1]) <= 31:
            return 1
        if a.startswith("10."):
            return 2
        return 9
    found = sorted({a for a in found if rank(a) < 9}, key=rank)
    return found[0] if found else "127.0.0.1"


def address():
    return f"http://{lan_address()}:{port()}"


def home(client):
    """A request from the home network (or this PC). Tailscale's own addresses, 100.64.0.0/10, aren't home."""
    try:
        ip = ipaddress.ip_address(client)
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback or (ip.is_private and ip not in ipaddress.ip_network("100.64.0.0/10"))


# --- what the page shows ----------------------------------------------------------------------------------------

def zones():
    try:
        names = engine.listed_zone_names()
    except Exception:
        names = []
    if engine.MULTIROOM_ENABLED and engine.MULTIROOM_NAME not in names:
        names = names + [engine.MULTIROOM_NAME]
    return names


def _zone_id(name):
    if engine.MULTIROOM_ENABLED and name == engine.MULTIROOM_NAME:
        name = engine.MULTIROOM_LEADER
    return engine.zone_id(name) if name else None


def now_playing(zone):
    """{"title", "artist", "album", "playing"} for a zone, or None when nothing's there."""
    zid = _zone_id(zone)
    if zid is None:
        return None
    info = engine.get_playing_info(zid)
    if not info:
        return None
    try:
        count = int(info.get("PlayingNowTracks") or 0)
    except ValueError:
        count = 0
    if not count or not info.get("Name"):
        return None
    return {"title": info.get("Name") or "", "artist": info.get("Artist") or "", "album": info.get("Album") or "",
            "playing": engine.zone_state(zid) == 2}


def playlists():
    """Every playlist set up in 24bit7 that the phone can run, in the Play tab's order, the row's first."""
    import buttons
    shown = [b["id"] for b in buttons.shown()]
    out = []
    for b in sorted(buttons.buttons_only(), key=lambda b: (b["id"] not in shown,
                                                           shown.index(b["id"]) if b["id"] in shown else 0)):
        if b.get("kind") is None:
            continue
        radio, ai = buttons.is_radio(b), b.get("kind") == "vibe"
        needs = "none" if radio or ai else "track" if b["kind"] == "tracks" else "seed"
        label = "Radio" if radio else buttons.KIND_LABELS.get(b["kind"], "")
        out.append({"id": b["id"], "name": b.get("name") or "", "kind": t(label) if label else "",
                    "needs": needs, "radio": radio, "ai": ai, "row": b["id"] in shown})
    return out


def state(zone):
    names = zones()
    zone = zone if zone in names else (names[0] if names else "")
    return {"zones": names, "zone": zone, "now": now_playing(zone), "buttons": playlists(),
            "status": STATUS["line"]}


def search(text):
    """Artists, tracks, albums and playlists you own with the text in their name."""
    import library
    library.ensure_loaded()
    found = library.find_items(text, limit=RESULTS)
    out = [{"k": "artist", "n": a} for a in found["artists"]]
    for n, by, key in found["tracks"]:
        if by.strip().lower() in VARIOUS and " - " in n:   # a compilation's "Massive Attack - Angel"
            by, n = (part.strip() for part in n.split(" - ", 1))
        out.append({"k": "track", "n": n, "by": by, "id": key})
    out += [{"k": "album", "n": a, "by": by} for a, by in found["albums"]]
    low = (text or "").strip().lower()
    if len(low) >= 2:
        with library._lock:
            lists = list(library._playlists)
        out += [{"k": "playlist", "n": p.get("Name") or "", "id": str(p.get("ID"))}
                for p in sorted(lists, key=lambda p: (p.get("Name") or "").lower())
                if low in (p.get("Name") or "").lower()][:RESULTS]
    return out


def stations():
    import radio
    try:
        return [{"id": lane["id"], "n": lane.get("name") or ""} for lane in radio.lanes()]
    except Exception:
        return []


# --- running things ----------------------------------------------------------------------------------------------

def _say(line):
    STATUS["line"] = line


def _seed_info(seed, zone, report):
    """The build's seed: the zone's track for Playing Now, else the artist or track picked in Search."""
    if not seed:
        zid = _zone_id(zone)
        return engine.seed_or_last_played(zid, report) if zid is not None else None
    if seed.get("k") == "artist":
        return engine.typed_seed_info(seed.get("n") or "")
    if seed.get("k") == "track":
        return engine.typed_seed_info(seed.get("by") or "", seed.get("n") or "")
    return None


def _item(seed):
    """An album or playlist picked in Search, as Play and Play & Embellish take it."""
    import library
    if seed.get("k") == "album":
        return {"kind": "album", "Name": seed.get("n") or "", "Artist": seed.get("by") or "",
                "keys": library.album_keys(seed.get("n") or "", seed.get("by") or "")}
    return {"ID": str(seed.get("id") or ""), "Name": seed.get("n") or "", "Type": "Playlist"}


def _job(what, send, run):
    """
    A phone's build, run on the Play tab's worker like a voice command's. send: a zone's name, or "" for Save
    Playlist to JRiver, which plays nowhere and lands in Recent Playlists' folder. A busy zone keeps its track and
    the playlist follows it, as from the Play tab.
    """
    def job(report):
        import recent
        save = not send
        try:
            engine.refresh_settings_if_changed()
            multi = engine.MULTIROOM_ENABLED and send == engine.MULTIROOM_NAME
            engine.OUTPUT_OVERRIDE = None if save else (engine.MULTIROOM_LEADER if multi else send)
            engine.PHONE_ROOMS = "multiroom" if multi else "single"
            engine.SAVE_ONLY = save
            engine.BUILD_SENT = []
            before = engine.CURRENT_SESSION
            run(report)
            if save:
                keys = list(engine.BUILD_SENT)
                name = recent.save(keys, recent.seed_name(before), report=report) if keys else None
                _say(t('Saved {tracks} in JRiver as "{name}". Open it in JRemote.',
                       tracks=tn("{count} track", "{count} tracks", len(keys)), name=name) if name
                     else t("Nothing was saved: {what} found no tracks.", what=what))
            else:
                count = (engine.LAST_BUILD or {}).get("queued") or len(engine.BUILD_SENT)
                _say(tn("{what}: {count} track went to {zone}.", "{what}: {count} tracks went to {zone}.", count,
                        what=what, zone=send) if count else t("{what} found nothing to play.", what=what))
        except engine.BuildCancelled:
            _say(t("{what} was cancelled.", what=what))
            raise
        finally:
            engine.OUTPUT_OVERRIDE = None
            engine.PHONE_ROOMS = None
            engine.SAVE_ONLY = False
    return job


def _submit(what, send, run):
    import voice
    if voice._submit is None:
        return False, t("24bit7 isn't ready yet. Try again in a moment.")
    where = send or t("Save Playlist to JRiver")
    heading = t("Phone remote: {what}, to {where}", what=what, where=where)
    busy = voice._is_busy() if voice._is_busy else False
    voice._submit(_job(what, send, run), heading, {"from": "phone"})
    line = (t("Waiting for the build under way, then {what}.", what=what) if busy else
            t("{what}: saving to JRiver...", what=what) if not send else
            t("{what}: on its way to {zone}...", what=what, zone=send))
    _say(line)
    return True, line


def run_button(body):
    """A playlist from the phone, with its seed (None: the track playing in the zone shown)."""
    import buttons
    b = buttons.get(str(body.get("button") or ""))
    if b is None:
        return False, t("That playlist isn't in 24bit7 any more.")
    seed, zone, send = body.get("seed"), body.get("zone") or "", body.get("send") or ""
    what = b.get("name") or ""
    if buttons.is_radio(b):
        lane = body.get("station")
        return _submit(what, send, lambda report: buttons.run_radio(b, report=report, lane_id=lane))
    if b.get("kind") == "vibe":
        problem = engine.vibe_blocker()
        if problem:
            return False, problem
        theme = (body.get("prompt") or "").strip()
        if not theme:
            return False, t("Describe the playlist first.")
        return _submit(what, send, lambda report: buttons.run(b, theme=theme, report=report))
    if seed and seed.get("k") in ("album", "playlist"):
        return False, t("An album or playlist plays with Play or Play & Embellish.")
    if b.get("kind") == "tracks" and seed and seed.get("k") != "track":
        return False, t("{name} needs a track.", name=what)

    def run(report):
        info = _seed_info(seed, zone, report)
        if info:
            options = {"playing_now": False} if buttons.follows_seed(b) else {}
            buttons.run(b, report=report, seed_info=info, **options)
    shown = seed.get("n") if seed else t("what's playing in {zone}", zone=zone)
    return _submit(t("{button} from {seed}", button=what, seed=shown), send, run)


def play(body):
    """Play or Play & Embellish for an album or playlist picked in Search."""
    import embellish
    seed, send = body.get("seed") or {}, body.get("send") or ""
    if seed.get("k") not in ("album", "playlist"):
        return False, t("Pick an album or playlist first.")
    item = _item(seed)
    if body.get("embellish"):
        amount = embellish.choices()["album_amount" if seed["k"] == "album" else "amount"]
        return _submit(t("Play & Embellish {name}", name=seed.get("n")), send,
                       lambda report: embellish.embellish(item, None, amount, report))
    order = embellish.choices()["album_order" if seed["k"] == "album" else "order"]
    return _submit(t("Play {name}", name=seed.get("n")), send, lambda report: embellish.play(item, order, report))


def control(body):
    """Stop or Skip Track in a zone."""
    zone, action = body.get("zone") or "", body.get("action")
    zid = _zone_id(zone)
    if zid is None:
        return False, t("{zone} isn't in JRiver.", zone=zone)
    if action == "stop":
        r = requests.get(f"{engine.JRIVER_BASE}/Playback/Stop", params={"Zone": zid}, auth=engine.AUTH, timeout=10)
        return r.ok, t("Stopped {zone}.", zone=zone) if r.ok else t("JRiver didn't stop.")
    if action == "skip":
        info = engine.get_playing_info(zid) or {}
        r = requests.get(f"{engine.JRIVER_BASE}/Playback/Next", params={"Zone": zid}, auth=engine.AUTH, timeout=10)
        if r.ok:
            engine.record_voice_skip(info.get("FileKey"))   # the Skipped Tracks filter counts it, as Alexa's skip
        return r.ok, t("Skipped.") if r.ok else t("JRiver didn't skip.")
    return False, ""


# --- the listener -------------------------------------------------------------------------------------------------

class _Handler(BaseHTTPRequestHandler):
    server_version = "24bit7"

    def log_message(self, *_):
        pass

    def _send(self, status, body, kind="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        if not home(self.client_address[0]):
            self._send(403, {"error": "home network only"})
            return False
        return True

    def _coded(self):
        given = (self.headers.get(CODE_HEADER) or "").strip()
        if not code() or not hmac.compare_digest(given.encode(), code().encode()):
            self._send(401, {"error": t("That code isn't right. It's under Settings > Other > Phone Remote.")})
            return False
        return True

    def do_GET(self):
        if not self._allowed():
            return
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ("/", "/index.html"):
            import remote_page
            return self._send(200, remote_page.page().encode("utf-8"), "text/html; charset=utf-8")
        if url.path == "/manifest.json":
            import remote_page
            return self._send(200, remote_page.manifest(), "application/manifest+json")
        if not self._coded():
            return
        try:
            if url.path == "/api/hello":
                return self._send(200, {"ok": True})
            if url.path == "/api/state":
                return self._send(200, state(query.get("zone") or ""))
            if url.path == "/api/search":
                return self._send(200, {"results": search(query.get("q") or "")})
            if url.path == "/api/stations":
                return self._send(200, {"stations": stations()})
        except Exception as e:
            return self._send(500, {"error": str(e)})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._allowed() or not self._coded():
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MOST_BODY:
            return self._send(413, {"error": "too long"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self._send(400, {"error": "bad request"})
        path = urlparse(self.path).path
        handlers = {"/api/run": run_button, "/api/play": play, "/api/control": control}
        if path not in handlers:
            return self._send(404, {"error": "not found"})
        try:
            ok, line = handlers[path](body)
        except Exception as e:
            ok, line = False, t("Problem: {e}", e=e)
        self._send(200, {"ok": bool(ok), "line": line})


def stop():
    global _server
    with _lock:
        server, _server = _server, None
    if server is not None:
        server.shutdown()
        server.server_close()


def restart(report=print):
    """Starts or stops the listener to match the settings. Returns a line for the console, or None."""
    stop()
    if not enabled():
        return None
    if not code():
        return None
    global _server
    try:
        server = ThreadingHTTPServer(("0.0.0.0", port()), _Handler)
    except OSError as e:
        line = t("Problem: the phone remote couldn't start on port {port} ({e}).", port=port(), e=e)
        report(line)
        return line
    server.daemon_threads = True
    with _lock:
        _server = server
    threading.Thread(target=server.serve_forever, daemon=True, name="phone-remote").start()
    return None


def running():
    return _server is not None
