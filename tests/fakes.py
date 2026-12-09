"""
24bit7 test suite - the fake world.

Everything 24bit7 talks to, faked in memory so the tests never touch a real
JRiver, a real library, the internet or an API key:

  FakeJRiver   the Media Center web service (MCWS): a small library, zones with
               their own Playing Now, playlists and smartlists. Records every
               call, so a test can check exactly what would have played.
  FakeWeb      Last.fm, Deezer, MusicBrainz, ListenBrainz (and Labs), with
               answers built from the fake library plus a few artists it lacks.
  FakeAI       stands in for anthropic.Anthropic: similar artists, top tracks,
               similar tracks, AI Playlist, vibe suggestions and the Moderator.
  FakeYTMusic  stands in for ytmusicapi.YTMusic (search and up next).

install() routes every requests call through them; anything else raises, so
a test can never leak onto the network.
"""

import json
import re
import time
import unicodedata
import urllib.parse
from types import SimpleNamespace
from xml.sax.saxutils import escape

import requests

JRIVER_HOST = "fake-jriver:52199"
DAY = 86400


# --- the library -----------------------------------------------------------------

def _albums():
    """(album artist, album, year, genre, [(title, seconds, artist or None)])"""
    return [
        ("The Beatles", "Abbey Road", 1969, "Rock", [
            ("Come Together", 259), ("Something", 182), ("Here Comes The Sun", 185),
            ("Because", 165), ("Golden Slumbers", 91), ("The End", 139), ("Her Majesty", 23)]),
        ("The Beatles", "Help!", 1965, "Rock", [
            ("Help!", 138), ("Yesterday", 125), ("Ticket To Ride", 190), ("I've Just Seen A Face", 125)]),
        ("The Beatles", "Revolver", 1966, "Rock", [
            ("Taxman", 159), ("Eleanor Rigby", 128), ("Here, There And Everywhere", 145),
            ("Tomorrow Never Knows", 180)]),
        ("Kinks, The", "Something Else", 1967, "Rock", [
            ("Waterloo Sunset", 195), ("Death Of A Clown", 184), ("David Watts", 152)]),
        ("The Hollies", "Greatest Hits", 1973, "Pop", [
            ("Bus Stop", 172), ("Carrie Anne", 175), ("He Ain't Heavy, He's My Brother", 260),
            ("Long Cool Woman (In A Black Dress)", 199)]),
        ("Queen", "Greatest Hits", 1981, "Rock", [
            ("Bohemian Rhapsody", 355), ("Somebody To Love", 296), ("Don't Stop Me Now", 209)]),
        ("The Byrds", "Mr. Tambourine Man", 1965, "Folk Rock", [
            ("Mr. Tambourine Man", 149), ("Turn! Turn! Turn!", 229), ("Eight Miles High", 215)]),
        ("Badfinger", "Straight Up", 1971, "Rock", [
            ("Baby Blue", 216), ("Day After Day", 191), ("Take It All", 268)]),
        ("George Harrison", "All Things Must Pass", 1970, "Rock", [
            ("My Sweet Lord", 278), ("What Is Life", 264), ("Isn't It A Pity", 425)]),
        ("Jimi Hendrix", "Electric Ladyland", 1968, "Rock", [
            ("All Along The Watchtower", 241), ("Crosstown Traffic", 145), ("Voodoo Child (Slight Return)", 312)]),
        ("Simon & Garfunkel", "Bridge Over Troubled Water", 1970, "Folk", [
            ("Bridge Over Troubled Water", 292), ("The Boxer", 308), ("Cecilia", 175)]),
        ("The Rolling Stones", "Out Of Our Heads", 1965, "Rock", [
            ("(I Can't Get No) Satisfaction", 223), ("The Last Time", 221), ("Play With Fire", 134)]),
        ("Pink Floyd", "Meddle", 1971, "Rock", [
            ("One Of These Days", 357), ("A Pillow Of Winds", 310), ("Fearless", 368), ("Echoes", 1411)]),
        ("Sigur Rós", "Takk...", 2005, "Post-Rock", [
            ("Glósóli", 375), ("Hoppípolla", 268), ("Sæglópur", 492)]),
        ("David Guetta", "Sexy Chick", 2009, "Dance", [("Sexy Chick", 196)]),
        ("Various Artists", "Now 1965", 1965, "Pop", [
            ("Petula Clark - Downtown", 185, "Various Artists"), ("The Zombies - She's Not There", 145, "Various Artists")]),
        ("Angus & Julia Stone", "Down The Way", 2010, "Folk", [
            ("Big Jet Plane", 238, "Angus & Julia Stone"), ("Yellow Brick Road", 431, "Angus Stone;Julia Stone")]),
    ]


def build_library(now=None):
    now = now or time.time()
    rows, key = [], 1000
    for album_artist, album, year, genre, tracks in _albums():
        for n, t in enumerate(tracks, 1):
            title, seconds = t[0], t[1]
            artist = t[2] if len(t) > 2 else album_artist
            key += 1
            rows.append({
                "Key": str(key), "Name": title, "Artist": artist, "Album": album,
                "Album Artist (auto)": album_artist, "Disc #": "1", "Track #": str(n),
                "Duration": str(float(seconds)), "Last Played": "",
                "Rating": "", "Date (year)": str(year), "Number Plays": "0",
                "Date Imported": str(int(now - 400 * DAY)), "Genre": genre, "File Type": "flac",
                "Bit Depth": "24" if year > 2000 else "16", "Sample Rate": "44100",
                "Filename": f"F:\\Music\\{album_artist}\\{album}\\{n:02d} {title}.flac",
                "Description": "Singles:" if album_artist == "David Guetta" else "",
                "Media Type": "Audio"})
    return rows


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))


def _fold(s):
    return strip_accents(s).lower()


def _mpl(rows, fields=None):
    out = ["<?xml version=\"1.0\" encoding=\"UTF-8\"?><MPL Version=\"2.0\" Title=\"MCWS\">"]
    for row in rows:
        out.append("<Item>")
        for k, v in row.items():
            if fields and k not in fields:
                continue
            out.append(f"<Field Name=\"{escape(k)}\">{escape(str(v))}</Field>")
        out.append("</Item>")
    out.append("</MPL>")
    return "".join(out)


def _response(items, status="OK"):
    body = "".join(f"<Item Name=\"{escape(k)}\">{escape(str(v))}</Item>" for k, v in items.items())
    return f"<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response Status=\"{status}\">{body}</Response>"


class Resp:
    """Enough of requests.Response for 24bit7."""
    def __init__(self, status=200, text="", data=None, headers=None):
        self.status_code = status
        self.text = text if data is None else json.dumps(data)
        self.headers = headers or {"Content-Type": "application/json" if data is not None else "text/xml"}
        self.content = self.text.encode("utf-8")
        self.ok = status < 400

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


# --- JRiver ----------------------------------------------------------------------

class Zone:
    def __init__(self, zid, name):
        self.id, self.name = zid, name
        self.playlist = []      # Playing Now keys
        self.pos = -1
        self.state = 0          # 0 stopped, 1 paused, 2 playing
        self.position_ms = 0    # how far into the current track
        self.dlna = False       # JRiver's ZoneDLNA flag
        self.volume = 1.0
        self.device = ("Speakers (Realtek(R) Audio)", "WASAPI")   # Configuration/Audio/GetDevice: name, plugin


class FakeJRiver:
    def __init__(self, zones=(("10001", "Speakers"), ("10002", "Kitchen"), ("10003", "Sonos"))):
        self.tracks = build_library()
        self.by_key = {r["Key"]: r for r in self.tracks}
        self.zones = {zid: Zone(zid, name) for zid, name in zones}
        self.zone_order = [zid for zid, _ in zones]
        self.current = self.zone_order[0]
        self.calls = []          # (path, params)
        self.up = True
        self.refused = set()   # calls answered 401 Access denied, as Helmut's JRiver did AddFiles
        self.fields_made = []  # Library/CreateField calls: (name, type)
        self.stop_reads = 0    # Playback/Info reads that still say playing after a Stop (JRiver fading out, 13 Nov 2026)
        self.playlists = []
        keys = [r["Key"] for r in self.tracks]
        beatles = [r["Key"] for r in self.tracks if r["Artist"] == "The Beatles"]
        self.add_playlist("201", "Sunday Morning", "Sunday Morning", "Playlist", keys[10:16])
        self.add_playlist("202", "Road Trip", "Mixes\\Road Trip", "Playlist", keys[20:30])
        self.add_playlist("203", "60s Smartlist", "Smartlists\\60s Smartlist", "Smartlist", beatles)
        self.add_playlist("204", "Random Album", "Random Album\\Random Album", "Smartlist", keys[30:36])
        self.add_playlist("205", "Road Trip", "Smartlists\\Road Trip", "Smartlist", keys[0:5])   # shares a name

    # helpers for tests
    def add_playlist(self, pid, name, path, kind, keys):
        self.playlists.append({"ID": pid, "Name": name, "Path": path, "Type": kind, "keys": list(keys)})

    def key_of(self, artist, title):
        for r in self.tracks:
            if r["Name"] == title and (artist is None or r["Artist"] == artist):
                return r["Key"]
        raise KeyError((artist, title))

    def zone(self, name_or_id):
        for z in self.zones.values():
            if name_or_id in (z.id, z.name):
                return z
        raise KeyError(name_or_id)

    def play(self, zone_name, keys, pos=0, state=2):
        z = self.zone(zone_name)
        z.playlist, z.pos, z.state = [str(k) for k in keys], pos, state

    def mark_played(self, key, when):
        self.by_key[str(key)]["Last Played"] = str(int(when))

    def titles(self, zone_name):
        z = self.zone(zone_name)
        return [f"{self.by_key[k]['Artist']} - {self.by_key[k]['Name']}" for k in z.playlist]

    def calls_to(self, path):
        return [p for c, p in self.calls if c == path]

    # the web service
    def _zone_for(self, params):
        zid = str(params.get("Zone", "-1"))
        if zid == "-1":
            zid = self.current
        return self.zones.get(zid)

    def handle(self, method, path, params):
        self.calls.append((path, dict(params)))
        if not self.up:
            raise requests.ConnectionError("JRiver isn't running (fake)")
        if path in self.refused:
            return Resp(401, "Access denied.")
        if path == "Alive":
            return Resp(text=_response({"RuntimeGUID": "x", "LibraryVersion": "24", "ProgramName": "JRiver Media Center",
                                        "ProgramVersion": "34.0.20", "FriendlyName": "FAKE"}))
        if path == "Playback/Zones":
            items = {"NumberZones": len(self.zone_order), "CurrentZoneID": self.current,
                     "CurrentZoneIndex": self.zone_order.index(self.current)}
            for n, zid in enumerate(self.zone_order):
                items[f"ZoneID{n}"], items[f"ZoneName{n}"] = zid, self.zones[zid].name
                items[f"ZoneDLNA{n}"] = "1" if self.zones[zid].dlna else "0"
            return Resp(text=_response(items))
        if path == "Playback/Info":
            z = self._zone_for(params)
            if z is None:
                return Resp(text=_response({}, "Failure"))
            if getattr(z, "fading", 0):
                z.fading -= 1
                if not z.fading:
                    z.state = 0
            items = {"ZoneID": z.id, "ZoneName": z.name, "State": z.state, "PositionMS": z.position_ms,
                     "PlayingNowPosition": z.pos, "PlayingNowTracks": len(z.playlist)}
            if 0 <= z.pos < len(z.playlist):
                row = self.by_key[z.playlist[z.pos]]
                items.update(FileKey=row["Key"], Name=row["Name"], Artist=row["Artist"], Album=row["Album"],
                             DurationMS=int(float(row.get("Duration") or 0) * 1000),
                             NextFileKey=z.playlist[z.pos + 1] if z.pos + 1 < len(z.playlist) else -1)
            return Resp(text=_response(items))
        if path == "Configuration/Audio/GetDevice":   # the zone's output device (Multiroom, 9 Nov 2026)
            z = self._zone_for(params)
            if z is None:
                return Resp(text=_response({}, "Failure"))
            return Resp(text=_response({"DeviceIndex": 0, "DeviceName": z.device[0], "DevicePlugin": z.device[1]}))
        if path == "Playback/Playlist":
            z = self._zone_for(params)
            fields = (params.get("Fields") or "").split(",") or None
            return Resp(text=_mpl([self.by_key[k] for k in z.playlist], fields))
        if path == "Playback/PlayByKey":
            z = self._zone_for(params)
            keys = [k for k in str(params.get("Key", "")).split(",") if k]
            loc = params.get("Location")
            if loc == "End":
                z.playlist += keys
            elif loc == "Next":
                z.playlist[z.pos + 1:z.pos + 1] = keys
            else:
                z.playlist, z.pos, z.state, z.position_ms = keys, 0, 2, 0
            return Resp(text=_response({}))
        if path == "Playback/Stop":
            z = self._zone_for(params)
            if self.stop_reads and z.state:
                z.fading = self.stop_reads + 1   # the next stop_reads reads still say playing
            else:
                z.state = 0
            return Resp(text=_response({}))
        if path == "Playback/ClearPlaylist":   # the Now Playing row's Clear Playing Now (9 Nov 2026)
            z = self._zone_for(params)
            z.playlist, z.pos, z.state, z.position_ms = [], -1, 0, 0
            return Resp(text=_response({}))
        if path == "Playback/Pause":
            z = self._zone_for(params)
            if z.playlist:
                want = str(params.get("State", "-1"))
                z.state = 1 if want == "1" or (want == "-1" and z.state == 2) else 2
            return Resp(text=_response({}))
        if path == "Playback/Volume":
            z = self._zone_for(params)
            if "Level" in params:
                z.volume = float(params["Level"])
            return Resp(text=_response({"Level": z.volume}))
        if path == "Playback/PlayByIndex":
            z = self._zone_for(params)
            z.pos, z.state, z.position_ms = int(params.get("Index", 0)), 2, 0
            return Resp(text=_response({}))
        if path == "Playback/Position":
            z = self._zone_for(params)
            if "Position" in params:
                z.position_ms = int(params["Position"])
            return Resp(text=_response({"Position": z.position_ms}))
        if path == "Playback/EditPlaylist":
            z = self._zone_for(params)
            if params.get("Action") == "Remove":
                i = int(params.get("Source"))
                if 0 <= i < len(z.playlist):
                    del z.playlist[i]
                    if i < z.pos:
                        z.pos -= 1
            return Resp(text=_response({}))
        if path == "Playback/Next":
            z = self._zone_for(params)
            if z.pos + 1 < len(z.playlist):
                z.pos += 1
            return Resp(text=_response({}))
        if path == "Playback/PlayPlaylist":
            z = self._zone_for(params)
            pl = next(p for p in self.playlists if p["ID"] == str(params.get("Playlist")))
            z.playlist, z.pos, z.state = list(pl["keys"]), 0, 2
            return Resp(text=_response({}))
        if path == "Playlists/Add":
            name = str(params.get("Path", ""))
            old = next((p for p in self.playlists if p["Path"] == name and p["Type"] == "Playlist"), None)
            if old is not None and params.get("CreateMode") == "Overwrite":
                old["keys"], pid = [], old["ID"]
            else:
                # never an id in use, now playlists can be deleted (9 Dec 2026)
                pid = str(max([300 + len(self.playlists)] + [int(p["ID"]) + 1 for p in self.playlists
                                                              if str(p["ID"]).isdigit() and int(p["ID"]) >= 300]))
                self.add_playlist(pid, name.split("\\")[-1], name, "Playlist", [])
            return Resp(text=_response({"PlaylistID": pid}))
        if path == "Playlist/Delete":   # as on a real JRiver (9 Dec 2026): by ID, a playlist or a folder
            pid = str(params.get("Playlist"))
            before = len(self.playlists)
            self.playlists = [p for p in self.playlists if p["ID"] != pid]
            return Resp(text=_response({}, "OK" if len(self.playlists) < before else "Failure"),
                        status=200 if len(self.playlists) < before else 500)
        if path == "Playlist/AddFile":
            return Resp(status=500, text="")   # as on a real JRiver: AddFiles is the one that works
        if path == "Playlist/AddFiles":
            pl = next(p for p in self.playlists if p["ID"] == str(params.get("Playlist")))
            pl["keys"] += [k for k in str(params.get("Keys", "")).split(",") if k]
            return Resp(text=_response({}))
        if path == "Playlists/List":
            body = "".join("<Item>" + "".join(f"<Field Name=\"{k}\">{escape(v)}</Field>"
                                              for k, v in p.items() if k != "keys") + "</Item>"
                           for p in self.playlists)
            return Resp(text=f"<Response Status=\"OK\">{body}</Response>")
        if path == "Playlist/Files":
            pl = next((p for p in self.playlists if p["ID"] == str(params.get("Playlist"))), None)
            if pl is None:
                return Resp(text=_response({}, "Failure"))
            return Resp(text=_mpl([self.by_key[k] for k in pl["keys"]], ["Key"]))
        if path == "Files/Search":
            return self._search(params)
        if path == "Library/Fields":   # every field the library has: the rows' own, and any created
            names = list(dict.fromkeys([k for r in self.tracks for k in r] + [n for n, _ in self.fields_made]))
            body = "".join(f"<Field Name=\"{escape(n)}\" DataType=\"String\"/>" for n in names)
            return Resp(text=f"<Response Status=\"OK\"><Fields>{body}</Fields></Response>")
        if path == "Library/CreateField":   # creates or updates a library field
            self.fields_made.append((params.get("Name"), params.get("Type")))
            return Resp(text=_response({"Field": params.get("Name", "")}))
        if path == "File/SetInfo":
            row = self.by_key.get(str(params.get("File")))
            if row is None:
                return Resp(text=_response({}, "Failure"))
            row[str(params.get("Field"))] = str(params.get("Value", ""))
            return Resp(text=_response({}))
        return Resp(404, "unknown MCWS call")

    def _search(self, params):
        query = str(params.get("Query", "")).strip()
        rows = list(self.tracks)
        n = None
        if "~sort=[Last Played]-d" in query:
            rows = sorted((r for r in rows if r["Last Played"]), key=lambda r: -float(r["Last Played"]))
        m = re.search(r"~n=(\d+)", query)
        if m:
            n = int(m.group(1))
        words = re.sub(r"\[Media Type\]=\[Audio\]|~\S+", "", query).split()
        if words:
            want = [_fold(w) for w in words]
            rows = [r for r in rows
                    if all(w in _fold(" ".join((r["Artist"], r["Album Artist (auto)"], r["Album"], r["Name"])))
                           for w in want)]
        if n is not None:
            rows = rows[:n]
        fields = (params.get("Fields") or "").split(",") if params.get("Fields") else None
        if params.get("Action") == "JSON":
            return Resp(data=[{k: r[k] for k in (fields or r) if k in r} for r in rows])
        return Resp(text=_mpl(rows, fields))


# --- the music services ----------------------------------------------------------

# Artists the sources know that aren't in the library, and the names sources use
# that differ from the library's tags (credit matching both ways).
NOT_IN_LIBRARY = ["The Zombies", "Harry Nilsson", "The Move"]
# Last.fm's genres for the fake world (Radio): two families, sixties rock and the rest
TAGS = {"the beatles": [("rock", 100), ("classic rock", 90), ("60s", 60), ("pop", 40)],
        "the hollies": [("rock", 80), ("classic rock", 70), ("pop", 60)],
        "the kinks": [("classic rock", 100), ("rock", 90), ("british", 40)],
        "the byrds": [("folk rock", 100), ("classic rock", 80), ("rock", 70)],
        "badfinger": [("rock", 100), ("power pop", 80), ("classic rock", 70)],
        "george harrison": [("rock", 100), ("classic rock", 90), ("singer-songwriter", 50)],
        "the rolling stones": [("rock", 100), ("classic rock", 100), ("blues rock", 50)],
        "simon & garfunkel": [("folk", 100), ("folk rock", 80), ("classic rock", 50)],
        "the jimi hendrix experience": [("classic rock", 100), ("blues rock", 90), ("psychedelic", 60)],
        "queen": [("classic rock", 100), ("rock", 90), ("hard rock", 60)],
        "pink floyd": [("progressive rock", 100), ("psychedelic", 80), ("classic rock", 70)],
        "sigur rós": [("post-rock", 100), ("ambient", 80), ("icelandic", 60)],
        "david guetta": [("dance", 100), ("electronic", 90), ("house", 70)],
        "angus & julia stone": [("folk", 100), ("indie folk", 80), ("acoustic", 50)]}
# MusicBrainz's genres are the same (since 2 Dec 2026), bar these, which it keeps as plain tags, not genres
NOT_A_GENRE = {"60s", "british", "icelandic", "acoustic"}
SOURCE_NAME = {"Jimi Hendrix": "The Jimi Hendrix Experience", "Kinks, The": "The Kinks",
               "Simon & Garfunkel": "Simon and Garfunkel"}


class FakeWeb:
    def __init__(self, jriver):
        self.j = jriver
        self.calls = []                 # (service, detail)
        self.down = set()               # services answering with an error
        self.empty = set()              # services answering with nothing
        self.latest_release = None      # GitHub's latest release, e.g. {"tag_name": "v9.9.9", "html_url": ...}
        self.releases = None            # GitHub's whole list of releases; None: just latest_release, if any
        self.unknown = set()            # artist names every service treats as unknown (joint credits)
        self.unknown_to_musicbrainz = set()   # names of the fake's own artists MusicBrainz's search doesn't find
        self.plays = {}                 # artist -> Last.fm plays and ListenBrainz listens for its top tracks, in order (else even)
        self.acr_miss = set()           # (artist, title) ListenBrainz's own lookup can't find
        self.discography = {}           # artist -> [(album, release date, record type, [track titles])] on Deezer
        self.lastfm_refuses = None      # Last.fm's error code for every call: 33 (Pro Required), 10 (Invalid API key)
        self.namesakes = {}             # artist -> more Deezer pages of the same name: [{"id", "fans", "top": titles,
                                        # "albums": titles, "related": names}], found beside the fake's own page
        self.mb = {}                    # name in lower case -> MusicBrainz's other artists for a search of it, in
                                        # order and ahead of the fake's own: [{"id", "name", "aliases": names,
                                        # "sort-name", "albums": titles, "listens": on ListenBrainz}]
        self.song_ids = {}              # artist in lower case -> the MusicBrainz ID ListenBrainz gives for a song of theirs
        self.radio = {}                 # artist -> its Deezer radio, a list of (artist, title) per asking (the last
                                        # one repeats); an artist not here gets a radio made from the fake's own lists
        self.tidal_namesakes = {}       # artist -> more Tidal artists of the same name: [{"top": titles, "albums":
                                        # titles, "similar": names, "first": True to be found ahead of the fake's own}]
        self.tidal_login = {"challenge": None, "code": "good-code", "refresh": "fake-refresh",
                            "refresh_ok": True}   # the fake Tidal account sign-in
        lib_artists = []
        for r in jriver.tracks:
            a = r["Album Artist (auto)"]
            if a not in lib_artists and a != "Various Artists":
                lib_artists.append(a)
        self.lib_artists = lib_artists
        self.artists = [SOURCE_NAME.get(a, a) for a in lib_artists] + NOT_IN_LIBRARY

    @staticmethod
    def _mb_hit(entry):
        return {"id": entry["id"], "name": entry["name"], "sort-name": entry.get("sort-name", entry["name"]),
                "aliases": [{"name": x} for x in entry.get("aliases", [])], "score": 100,
                "disambiguation": entry.get("note", "")}

    def similar_artists(self, artist):
        others = [a for a in self.artists if a.lower() != artist.lower()]
        return others

    def top_tracks(self, artist):
        lib = {SOURCE_NAME.get(a, a).lower(): a for a in self.lib_artists}
        tagged = lib.get(artist.lower()) or next((a for a in self.lib_artists if a.lower() == artist.lower()), None)
        titles = [r["Name"] for r in self.j.tracks if tagged and r["Album Artist (auto)"] == tagged]
        if artist in NOT_IN_LIBRARY:
            titles = [f"{artist} Hit {n}" for n in range(1, 6)]
        return titles + (["A Song Not In The Library"] if titles else [])

    def similar_tracks(self, artist, track):
        out = []
        for a in self.artists:
            if a.lower() == artist.lower():
                continue
            for t in self.top_tracks(a)[:2]:
                out.append([a, t])
        return out

    def handle(self, method, url, params, body):
        u = urllib.parse.urlparse(url)
        host, path = u.netloc, u.path
        service = {"ws.audioscrobbler.com": "lastfm", "api.deezer.com": "deezer", "musicbrainz.org": "musicbrainz",
                   "labs.api.listenbrainz.org": "listenbrainz", "api.listenbrainz.org": "listenbrainz",
                   "api.discogs.com": "discogs", "127.0.0.1:11434": "ollama",
                   "openapi.tidal.com": "tidal", "auth.tidal.com": "tidal", "api.github.com": "github"}.get(host)
        if service is None:
            raise AssertionError(f"Unexpected network call: {method} {url}")
        self.calls.append((service, path, dict(params or {})))
        if service in self.down:
            raise requests.ConnectionError(f"{service} is down (fake)")
        empty = service in self.empty
        if service == "github":   # the start-up check for a newer 24bit7
            if path.endswith("/releases"):   # the whole list (17 Nov 2026), newest first as GitHub gives it
                listed = self.releases if self.releases is not None else (
                    [self.latest_release] if self.latest_release else None)
                if listed is None or empty:
                    return Resp(404, data={"message": "Not Found"})
                return Resp(data=listed)
            if self.latest_release is None or empty:
                return Resp(404, data={"message": "Not Found"})
            return Resp(data=self.latest_release)
        if service == "lastfm":
            if self.lastfm_refuses:
                return Resp(403, data={"error": self.lastfm_refuses, "message": "refused (fake)"})
            m, artist = params.get("method"), params.get("artist", "")
            empty = empty or artist in self.unknown
            if m == "artist.getsimilar":
                names = [] if empty else self.similar_artists(artist)[:int(params.get("limit", 20))]
                return Resp(data={"similarartists": {"artist": [{"name": n} for n in names]}})
            if m == "artist.gettoptracks":
                names = [] if empty else self.top_tracks(artist)
                plays = self.plays.get(artist) or [1000 - i for i in range(len(names))]
                return Resp(data={"toptracks": {"track": [{"name": n, "playcount": plays[i] if i < len(plays) else 1}
                                                          for i, n in enumerate(names)]}})
            if m == "artist.gettoptags":
                tags = [] if empty else TAGS.get(artist.lower(), [])
                return Resp(data={"toptags": {"tag": [{"name": g, "count": w} for g, w in tags]}})
            if m == "tag.gettopartists":
                tag = params.get("tag", "").lower()
                names = [] if empty else sorted((a for a, tags in TAGS.items() if any(g == tag for g, _ in tags)),
                                                key=lambda a: -dict(TAGS[a])[tag])
                return Resp(data={"topartists": {"artist": [{"name": n} for n in names]}})
            if m == "track.getsimilar":
                pairs = [] if empty else self.similar_tracks(artist, params.get("track", ""))
                return Resp(data={"similartracks": {"track": [{"name": t, "artist": {"name": a}} for a, t in pairs]}})
        if service == "deezer":
            if path == "/search/artist":
                q = params.get("q", "")
                pages = [{"id": abs(hash(q.lower())) % 10**8, "name": q, "nb_fan": 9}] + \
                        [{"id": p["id"], "name": q, "nb_fan": p["fans"]} for p in self.namesakes.get(q, [])]
                return Resp(data={"data": [] if empty else pages})
            m = re.match(r"/artist/(\d+)/(top|albums|related)", path)
            page = next((p for ps in self.namesakes.values() for p in ps if m and p["id"] == int(m.group(1))), None)
            if page is not None:   # a namesake's page
                field = {"top": "top", "albums": "albums", "related": "related"}[m.group(2)]
                key = "name" if field == "related" else "title"
                return Resp(data={"data": [] if empty else [{key: x} for x in page.get(field, [])]})
            m = re.match(r"/artist/(\d+)/albums", path)
            if m:   # the discography: albums numbered by their place in the fake's own list
                name = self._deezer_name(int(m.group(1)))
                albums = [] if empty else list(enumerate(self.discography.get(name) or []))
                return Resp(data={"data": [{"id": self._album_id(name, i), "title": a, "release_date": d,
                                            "record_type": kind} for i, (a, d, kind, _t) in albums]})
            m = re.match(r"/album/(\d+)/tracks", path)
            if m:
                for name, albums in self.discography.items():
                    for i, (_a, _d, _k, titles) in enumerate(albums):
                        if self._album_id(name, i) == int(m.group(1)):
                            return Resp(data={"data": [] if empty else [{"title": x} for x in titles]})
                return Resp(data={"error": {"message": "no such album (fake)"}})
            m = re.match(r"/artist/(\d+)/(related|top|radio)", path)
            if m:
                name = self._deezer_name(int(m.group(1)))
                if m.group(2) == "radio":   # songs, not artists: two of the artist's own, three by each similar artist
                    asks = self.radio.get(name)
                    if asks is not None:
                        n = sum(1 for c in self.calls if c[0] == "deezer" and c[1] == path)   # this asking included
                        pairs = asks[min(n, len(asks)) - 1] if asks else []
                    else:
                        pairs = [(name, x) for x in self.top_tracks(name)[:2]] + \
                                [(a, x) for a in self.similar_artists(name) for x in self.top_tracks(a)[:3]]
                    return Resp(data={"data": [] if empty else [{"artist": {"name": a}, "title": x} for a, x in pairs]})
                if m.group(2) == "related":
                    names = [] if empty else self.similar_artists(name)[::-1][:int(params.get("limit", 20))]
                    return Resp(data={"data": [{"name": n} for n in names]})
                titles = [] if empty else self.top_tracks(name)
                return Resp(data={"data": [{"title": t} for t in titles]})
        if service == "tidal":
            return self._tidal(method, path, params, empty, body)
        if service == "ollama":   # a local Ollama with one model, for Settings > Keys > AI's Refresh
            if path == "/api/tags":
                return Resp(data={"models": [] if empty else [{"name": "gemma3:4b"}]})
            return Resp(status=404, data={"error": "not faked"})
        if service == "musicbrainz":
            if path.startswith("/ws/2/recording"):   # the recording search behind ListenBrainz
                m = re.match(r'recording:"(.*)" AND artist:"(.*)"$', params.get("query", ""))
                t, a = m.groups() if m else ("", "")
                known = not empty and a not in self.unknown and any(
                    a.lower() == x.lower() for x in self.artists + self.lib_artists)
                return Resp(data={"recordings": [{"id": f"rec:{a}|{t}", "title": t,
                                                  "artist-credit": [{"name": a, "joinphrase": ""}]}]
                                  if known else []})
            if path.startswith("/ws/2/artist"):   # the first hit is not always the artist asked for (5 Dec 2026)
                query = params.get("query", "")
                asked = re.findall(r'(artist|alias|sortname):"([^"]*)"', query)
                names = [n for field, n in asked if field == "artist"]
                hits = []
                for n in names[:1]:
                    hits += [self._mb_hit(e) for e in self.mb.get(n.lower(), [])]
                for n in names:   # the fake's own artists: one each, under the name as the sources spell it
                    own = next((a for a in self.artists + self.lib_artists if a.lower() == n.lower()), None)
                    if own and n not in self.unknown_to_musicbrainz:
                        hits.append({"id": "mbid:" + own.lower(), "name": own, "sort-name": own, "score": 100})
                for field, n in asked:
                    if field in ("alias", "sortname"):
                        hits += [self._mb_hit(e) for es in self.mb.values() for e in es
                                 if n.lower() in [x.lower() for x in e.get("aliases", []) + [e.get("sort-name", "")]]]
                seen = set()
                hits = [h for h in hits if not (h["id"] in seen or seen.add(h["id"]))]
                return Resp(data={"artists": [] if empty else hits[:int(params.get("limit", 25))]})
            if path.startswith("/ws/2/release-group"):
                entry = next((e for es in self.mb.values() for e in es if e["id"] == params.get("artist")), {})
                return Resp(data={"release-groups": [] if empty else [{"title": x} for x in entry.get("albums", [])]})
            return Resp(data={})
        if service == "listenbrainz":
            if path == "/similar-artists/json":
                mbid = body[0]["artist_mbids"][0]
                names = [] if empty else self.similar_artists(mbid[5:])
                return Resp(data=[{"data": [{"name": n} for n in names]}])
            if path.startswith("/1/popularity/top-recordings-for-artist/"):
                name = path.rsplit("/", 1)[1][5:]   # the mbid is the name in lower case
                name = next((a for a in self.artists + self.lib_artists if a.lower() == name), name)
                names = [] if empty else self.top_tracks(name)
                plays = self.plays.get(name) or [1000 - i for i in range(len(names))]
                return Resp(data=[{"recording_name": t, "total_listen_count": plays[i] if i < len(plays) else 1}
                                  for i, t in enumerate(names)])
            if path == "/1/metadata/artist/":   # MusicBrainz's genres, keyless and in batches (2 Dec 2026)
                rows = []
                for mbid in params.get("artist_mbids", "").split(","):
                    tags = [] if empty else TAGS.get(mbid[5:], [])
                    rows.append({"artist_mbid": mbid, "name": mbid[5:], "tag": {"artist": [
                        dict({"artist_mbid": mbid, "count": w, "tag": g},
                             **({} if g in NOT_A_GENRE else {"genre_mbid": "genre:" + g})) for g, w in tags]}})
                return Resp(data=rows)
            if path == "/1/popularity/artist":   # every listener's listens, for telling namesakes apart
                heard = {e["id"]: e.get("listens", 0) for es in self.mb.values() for e in es}
                return Resp(data=[] if empty else [{"artist_mbid": i, "total_listen_count": heard.get(i, 0)}
                                                   for i in (body or {}).get("artist_mbids", [])])
            if path == "/acr-lookup/json":
                a, t = params.get("artist_credit_name", ""), params.get("recording_name", "")
                miss = empty or (a, t) in self.acr_miss or a in self.unknown
                who = self.song_ids.get(a.lower(), "mbid:" + a.lower())
                return Resp(data=[] if miss else [{"recording_mbid": f"rec:{a}|{t}", "artist_credit_name": a,
                                                   "artist_mbids": [who]}])
            if path == "/similar-recordings/json":
                a, t = body[0]["recording_mbids"][0][4:].split("|", 1)
                pairs = [] if empty else self.similar_tracks(a, t)[::-1]
                return Resp(data=[{"recording_mbid": f"rec:{x}|{y}", "recording_name": y, "artist_credit_name": x}
                                  for x, y in pairs])
        return Resp(404, "not faked")

    # --- a fake Tidal: numeric ids handed out on first sight, pages of 20 -------------

    def _tidal_id(self, kind, value):
        reg = self.__dict__.setdefault("_tidal_reg", {"tracks": [], "artists": []})
        if value not in reg[kind]:
            reg[kind].append(value)
        return str(reg[kind].index(value) + (1000 if kind == "tracks" else 1))

    def _tidal_get(self, kind, ident):
        return self.__dict__.setdefault("_tidal_reg", {"tracks": [], "artists": []})[kind][
            int(ident) - (1000 if kind == "tracks" else 1)]

    def _tidal_token(self, form):
        """The token address: the catalogue login, a sign-in code swapped, or a renewal."""
        login, grant = self.tidal_login, form.get("grant_type")
        if grant == "authorization_code":
            import base64
            import hashlib
            sent = base64.urlsafe_b64encode(hashlib.sha256(form.get("code_verifier", "").encode()).digest())
            if (form.get("code") != login["code"] or sent.decode().rstrip("=") != login["challenge"]
                    or form.get("redirect_uri") != login.get("redirect_uri")
                    or "playlists.write" not in form.get("scope", "")):
                return Resp(status=400, data={"error": "invalid_grant"})
            return Resp(data={"access_token": "fake-user-token", "refresh_token": login["refresh"],
                              "expires_in": 86400, "user_id": 12345, "token_type": "Bearer"})
        if grant == "refresh_token":
            if not login["refresh_ok"] or form.get("refresh_token") != login["refresh"]:
                return Resp(status=400, data={"error": "invalid_grant"})
            return Resp(data={"access_token": "fake-user-token-renewed", "expires_in": 86400})
        return Resp(data={"access_token": "fake-tidal-token", "expires_in": 86400})

    def _tidal_page(self, kind, ids, path, params):
        start = int(params.get("page[cursor]", 0) or 0)
        page = ids[start:start + 20]
        links = {}
        if start + 20 < len(ids):
            links["next"] = f"{path[3:]}?countryCode=GB&page[cursor]={start + 20}"
        return Resp(data={"data": [{"id": i, "type": kind} for i in page], "links": links})

    def _tidal(self, method, path, params, empty, body=None):
        if path == "/v1/oauth2/token":
            return self._tidal_token(body or {})
        if path == "/v2/searchResults":
            q, kind = params.get("filter[query]", ""), params.get("include", "tracks")
            ids = []
            if not empty and kind == "tracks":
                for a in self.artists:
                    for t in self.top_tracks(a):
                        if f"{a} {t}".lower() == q.lower():   # a live take first, then the studio one
                            ids = [self._tidal_id("tracks", (a, t, "Live")), self._tidal_id("tracks", (a, t, ""))]
            elif not empty and kind == "artists":
                ids = [self._tidal_id("artists", a) for a in self.artists if a.lower() == q.lower()]
                for name, others in self.tidal_namesakes.items():
                    if name.lower() == q.lower():
                        for n, other in enumerate(others):
                            i = self._tidal_id("artists", ("namesake", name, n))
                            ids = [i] + ids if other.get("first") else ids + [i]
            included = [{"id": i, "type": "tracks", "attributes": {"title": self._tidal_get("tracks", i)[1],
                                                                   "version": self._tidal_get("tracks", i)[2] or None}}
                        for i in ids] if kind == "tracks" else []   # titles come with the reply; artists don't
            return Resp(data={"data": [{"id": "s1", "type": "searchResults",
                                        "relationships": {kind: {"data": [{"id": i, "type": kind} for i in ids]}}}],
                              "included": included})
        if path == "/v2/tracks":
            data, included = [], []
            for i in params.get("filter[id]", "").split(","):
                a, t, version = self._tidal_get("tracks", i)
                aid = self._tidal_id("artists", a)
                data.append({"id": i, "type": "tracks", "attributes": {"title": t, "version": version or None},
                             "relationships": {"artists": {"data": [{"id": aid, "type": "artists"}]}}})
                included.append({"id": aid, "type": "artists", "attributes": {"name": a}})
            return Resp(data={"data": data, "included": included})
        if path == "/v2/artists":
            return Resp(data={"data": [{"id": i, "type": "artists",
                                        "attributes": {"name": self._tidal_name(i)}}
                                       for i in params.get("filter[id]", "").split(",")]})
        m = re.match(r"/v2/tracks/(\d+)/relationships/similarTracks", path)
        if m:
            a, t, _ = self._tidal_get("tracks", m.group(1))
            pairs = [] if empty else self.similar_tracks(a, t)
            return self._tidal_page("tracks", [self._tidal_id("tracks", (x, y, "")) for x, y in pairs], path, params)
        m = re.match(r"/v2/artists/(\d+)/relationships/tracks", path)
        if m:   # an artist's tracks, most popular first; refused without collapseBy, as the real one is
            if not params.get("collapseBy") and "collapseBy=" not in path:
                return Resp(400, data={"errors": [{"code": "MISSING_REQUIRED_PARAMETER"}]})
            a, other = self._tidal_name(m.group(1)), self._tidal_namesake(m.group(1))
            titles = [] if empty else self.top_tracks(a) if other is None else list(other.get("top", []))
            ids = []
            for i, t in enumerate(titles):
                ids.append(self._tidal_id("tracks", (a, t, "")))
                if i == 0:   # the top track again, as another version
                    ids.append(self._tidal_id("tracks", (a, t, "Acoustic Version")))
            return self._tidal_page("tracks", ids, path, params)
        m = re.match(r"/v2/artists/(\d+)/relationships/similarArtists", path)
        if m:
            other = self._tidal_namesake(m.group(1))
            names = [] if empty else (self.similar_artists(self._tidal_name(m.group(1))) if other is None
                                      else list(other.get("similar", [])))
            return self._tidal_page("artists", [self._tidal_id("artists", n) for n in names], path, params)
        m = re.match(r"/v2/artists/(\d+)/relationships/albums", path)
        if m:   # an artist's albums, their titles sent along when asked for with include=albums
            a, other = self._tidal_name(m.group(1)), self._tidal_namesake(m.group(1))
            tagged = next((x for x in self.lib_artists if SOURCE_NAME.get(x, x).lower() == a.lower()), None)
            titles = list(other.get("albums", [])) if other is not None else list(dict.fromkeys(
                r["Album"] for r in self.j.tracks if tagged and r["Album Artist (auto)"] == tagged and r.get("Album")))
            titles = [] if empty else titles
            return Resp(data={"data": [{"id": f"al{n}", "type": "albums"} for n in range(len(titles))], "links": {},
                              "included": [{"id": f"al{n}", "type": "albums", "attributes": {"title": x}}
                                           for n, x in enumerate(titles)] if "albums" in params.get("include", "") else []})
        if path.startswith("/v2/playlists"):
            return self._tidal_playlists(method, path[3:], params, body or {})
        return Resp(404, "not faked")

    def _tidal_namesake(self, ident):
        """The namesake behind a fake Tidal artist id, or None for one of the fake's own artists."""
        value = self._tidal_get("artists", ident)
        return self.tidal_namesakes[value[1]][value[2]] if isinstance(value, tuple) else None

    def _tidal_name(self, ident):
        value = self._tidal_get("artists", ident)
        return value[1] if isinstance(value, tuple) else value

    # --- the signed-in user's own Tidal playlists ------------------------------------

    def _tidal_playlist_store(self):
        return self.__dict__.setdefault("tidal_playlists", {})   # id -> {"name", "description", "items"}

    def _tidal_playlists(self, method, path, params, body):
        store = self._tidal_playlist_store()
        if path == "/playlists" and method == "GET":
            assert params.get("filter[owners.id]") == "me"
            return Resp(data={"data": [{"id": pid, "type": "playlists", "attributes": {"name": p["name"]}}
                                       for pid, p in store.items()], "links": {}})
        if path == "/playlists" and method == "POST":
            attrs = body["data"]["attributes"]
            pid = f"pl-{len(store) + 1}"
            store[pid] = {"name": attrs["name"], "description": attrs.get("description", ""), "items": [],
                          "access": attrs.get("accessType")}
            return Resp(201, data={"data": {"id": pid, "type": "playlists"}})
        m = re.match(r"/playlists/([^/]+)(/relationships/items)?$", path)
        if not m or m.group(1) not in store:
            return Resp(404, data={"errors": [{"code": "NOT_FOUND"}]})
        p = store[m.group(1)]
        if not m.group(2):   # PATCH the playlist itself
            assert method == "PATCH" and body["data"]["id"] == m.group(1)
            p.update({k: v for k, v in body["data"]["attributes"].items() if k == "description"})
            return Resp(data={})
        if method == "GET":   # pages of twenty, each entry with its own itemId
            start = int(params.get("page[cursor]", 0) or 0)
            page = p["items"][start:start + 20]
            links = {"next": f"{path}?countryCode=GB&page[cursor]={start + 20}"} if start + 20 < len(p["items"]) else {}
            return Resp(data={"data": [{"id": t, "type": "tracks", "meta": {"itemId": i}} for i, t in page],
                              "links": links})
        refs = body["data"]
        if len(refs) > 50:
            return Resp(400, data={"errors": [{"code": "TOO_MANY_ITEMS"}]})
        if method == "DELETE":
            gone = {r["meta"]["itemId"] for r in refs}
            p["items"] = [(i, t) for i, t in p["items"] if i not in gone]
            return Resp(204, text="")
        if method == "POST":
            known = set(str(n + 1000) for n in range(len(self.__dict__.get("_tidal_reg", {}).get("tracks", []))))
            skipped = []
            for r in refs:
                if r["id"] in known:
                    n = self.__dict__["_tidal_item_no"] = self.__dict__.get("_tidal_item_no", 0) + 1
                    p["items"].append((f"item-{n}", r["id"]))
                else:
                    skipped.append({"id": r["id"], "type": "tracks", "reason": "NOT_FOUND"})
            return Resp(201, data={"meta": {"skipped": skipped}})
        return Resp(405, text="")

    def _deezer_name(self, artist_id):
        for name in self.artists + self.lib_artists + list(self.discography):
            if abs(hash(name.lower())) % 10**8 == artist_id:
                return name
        return ""

    @staticmethod
    def _album_id(artist, i):
        return (abs(hash(artist.lower())) % 10**6) * 100 + i


# --- the AI ----------------------------------------------------------------------

def _sdk_settings():
    """What the installed anthropic package's messages.create() takes, or None if it can't be read."""
    try:
        import inspect
        from anthropic.resources.messages import Messages
        return set(inspect.signature(Messages.create).parameters) - {"self"}
    except Exception:
        return None


SDK_SETTINGS = _sdk_settings()


class FakeAI:
    """
    Replaces anthropic.Anthropic. Replies to each 24bit7 prompt by what it asks for. Like the real package,
    refuses a setting its messages.create() doesn't take (anthropic 1.x dropped temperature, and the Moderator
    failed on it in every real build for a month while the fake took anything).
    """
    def __init__(self, web):
        self.web = web
        self.calls = []                 # (model, prompt/system first line)
        self.script = []                # queued replies (text, stop_reason) used before the defaults
        self.remove = []                # moderator: indexes to remove
        self.opener = []                # AI Playlist's quick first call: [(artist, track)]; none unless a test sets it
        self.fail = None                # an exception to raise
        outer = self

        class Client:
            def __init__(self, api_key=None, **kw):
                self.messages = SimpleNamespace(create=outer.create)
        self.Client = Client

    def create(self, model=None, max_tokens=None, messages=None, system=None, **kw):
        unknown = sorted(set(kw) - SDK_SETTINGS) if SDK_SETTINGS is not None else []
        if unknown:
            raise TypeError(f"Messages.create() got an unexpected keyword argument '{unknown[0]}'")
        prompt = messages[0]["content"] if messages else ""
        self.calls.append((model, (system if isinstance(system, str) else "")[:80] or prompt[:80], kw))
        self.sent = getattr(self, "sent", []) + [str(prompt)]
        if self.fail:
            raise self.fail
        if self.script and "to open a playlist" not in prompt:   # a test's queued replies are for the calls it
            text, stop = self.script.pop(0)                        # knows about, not AI Playlist's quick opener
        else:
            text, stop = self._answer(prompt, system), "end_turn"
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop,
                               usage=SimpleNamespace(input_tokens=100, output_tokens=len(text) // 3))

    def _answer(self, prompt, system):
        if system and "playlist moderator" in system:
            listed = dict(re.findall(r"^(\d+)\. (.+)$", prompt.split("Candidates:", 1)[-1], re.M))
            out = []
            for i in self.remove:
                artist, _, title = listed.get(str(i), " - ").partition(" - ")
                out.append({"number": i, "artist": artist, "title": title, "reason": "too loud for the seed"})
            return json.dumps({"remove": out})
        m = re.search(r'most similar to "(.+?)", most similar first', prompt)
        if m:
            return json.dumps(self.web.similar_artists(m.group(1)))
        m = re.search(r'most popular songs by "(.+?)"', prompt)
        if m:
            return json.dumps(self.web.top_tracks(m.group(1)))
        m = re.search(r'songs most similar to "(.+?)" by (.+?), most similar first', prompt)
        if m:
            return json.dumps([{"artist": a, "track": t} for a, t in self.web.similar_tracks(m.group(2), m.group(1))],
                              separators=(",", ":"))
        if "shared tone" in prompt:
            return "Warm late-70s disco and funk, mid-tempo, upbeat"
        if "move from there" in prompt:
            pairs = [(r["Artist"], r["Name"]) for r in self.web.j.tracks if r["Artist"] != "Various Artists"][1::2]
            return json.dumps([{"artist": a, "track": t} for a, t in pairs])
        if "playlist moods" in prompt:
            return json.dumps(["Sunday morning coffee", "Late night drive", "Summer garden party"])
        if "to open a playlist" in prompt:
            return json.dumps([{"artist": a, "track": t} for a, t in self.opener])
        if "fit this mood" in prompt:
            pairs = [(r["Artist"], r["Name"]) for r in self.web.j.tracks if r["Artist"] != "Various Artists"][::2]
            return json.dumps([{"artist": a, "track": t} for a, t in pairs] + [{"artist": "Nobody", "track": "Nothing"}])
        if "Console" in prompt or "console" in prompt:
            return "That track was dropped because it wasn't in your library."
        return "[]"


# --- YouTube Music ---------------------------------------------------------------

class FakeYTMusic:
    def __init__(self, web):
        self.web = web
        self.calls = []

    def search(self, query, filter=None, limit=5, **kw):
        self.calls.append(("search", query))
        for a in self.web.artists:
            if query.lower().startswith(a.lower() + " "):
                title = query[len(a) + 1:]
                return [{"videoId": f"vid-{a}-{title}"[:40], "title": title, "artists": [{"name": a}]}]
        return []

    def get_watch_playlist(self, videoId=None, limit=50, radio=False, **kw):
        self.calls.append(("watch", videoId))
        a, t = videoId[4:].split("-", 1) if "-" in videoId[4:] else ("", "")
        pairs = self.web.similar_tracks(a, t)
        return {"tracks": [{"videoId": f"vid{n}", "title": t2, "artists": [{"name": a2}]}
                           for n, (a2, t2) in enumerate(pairs)]}

    def get_song(self, videoId):
        return {"videoDetails": {"title": videoId}}


# --- wiring ----------------------------------------------------------------------

def install(monkeypatch, jriver, web):
    """Routes every requests call: MCWS to the fake JRiver, the music services to FakeWeb."""
    def request(self, method, url, params=None, data=None, headers=None, json=None, **kw):
        u = urllib.parse.urlparse(url)
        if u.netloc == JRIVER_HOST:
            path = u.path.split("/MCWS/v1/", 1)[1]
            p = dict(urllib.parse.parse_qsl(u.query))
            p.update(params or {})
            return jriver.handle(method, path, p)
        return web.handle(method, url, params or dict(urllib.parse.parse_qsl(u.query)),
                          json if json is not None else data)
    monkeypatch.setattr(requests.Session, "request", request)
