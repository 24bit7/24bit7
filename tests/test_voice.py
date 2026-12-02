"""
Voice commands end to end: a real-shaped Alexa request goes through the needle
drop skill (alexa/lambda_function.py, run with the real ask-sdk), over HTTP to
24bit7's listener, and the build runs against the fake JRiver.
"""

import importlib
import json
import sys
import uuid

import pytest

KITCHEN = "amzn1.ask.device.KITCHEN"


def on_the_standard(phrase="tracks_like"):
    """Kitchen's phrase uses the standard playlist, whose blank settings follow .env (2 Dec 2026: a device
    otherwise runs its Own Settings, made as 24bit7 ships them)."""
    buttons, devices = importlib.import_module("buttons"), importlib.import_module("devices")
    assert devices.set_use(KITCHEN, phrase, buttons.standard(devices.PHRASE_KINDS[phrase])["id"])
LOUNGE = "amzn1.ask.device.LOUNGE"
STRANGER = "amzn1.ask.device.NEW"


class Alexa:
    """Plays the part of Amazon: builds request envelopes and calls the skill."""
    def __init__(self, app, monkeypatch):
        sys.path.insert(0, str(app.folder / "alexa"))
        for m in ("lambda_function", "skill_settings"):
            sys.modules.pop(m, None)
        self.skill = importlib.import_module("lambda_function")
        monkeypatch.setattr(self.skill, "BIT7_URL", f"http://127.0.0.1:{app.engine.VOICE_PORT}")
        monkeypatch.setattr(self.skill, "BIT7_KEY", app.engine.VOICE_KEY)
        self.session = {}

    def _envelope(self, request, device, new=True):
        return {
            "version": "1.0",
            "session": {"new": new, "sessionId": "amzn1.echo-api.session.x", "application": {"applicationId": "app"},
                        "attributes": dict(self.session), "user": {"userId": "user"}},
            "context": {"System": {"application": {"applicationId": "app"}, "user": {"userId": "user"},
                                   "device": {"deviceId": device, "supportedInterfaces": {}},
                                   "apiEndpoint": "https://api.amazonalexa.com"}},
            "request": dict(request, requestId=f"req-{uuid.uuid4()}", timestamp="2026-10-05T12:00:00Z",
                            locale="en-GB"),
        }

    def say(self, intent, query=None, device=KITCHEN, new=True):
        # the slot is named as the interaction model names it: "station" for Radio and Station, "query" elsewhere
        slot = {"RadioIntent": "station", "StationIntent": "station", "ArtistIntent": "artist"}.get(intent, "query")
        slots = {slot: {"name": slot, "value": query}} if query is not None else {}
        out = self.skill.lambda_handler(self._envelope(
            {"type": "IntentRequest", "intent": {"name": intent, "confirmationStatus": "NONE", "slots": slots}},
            device, new), None)
        self.session = out.get("sessionAttributes") or {}
        return Reply(out)

    def launch(self, device=KITCHEN):
        return Reply(self.skill.lambda_handler(self._envelope({"type": "LaunchRequest"}, device), None))


class Reply:
    def __init__(self, raw):
        self.raw = raw
        resp = raw["response"]
        self.ssml = (resp.get("outputSpeech") or {}).get("ssml", "")
        self.ends = resp.get("shouldEndSession")
        self.reprompt = ((resp.get("reprompt") or {}).get("outputSpeech") or {}).get("ssml", "")

    @property
    def started(self):
        return "<audio" in self.ssml and self.ends is True

    def __repr__(self):
        return f"Reply({self.ssml!r}, ends={self.ends})"


@pytest.fixture
def alexa(app, monkeypatch):
    v = app.voice
    jobs = []
    busy = [False]

    def submit(job, heading, meta=None):
        jobs.append((job, heading, meta))
    v.attach(submit, lambda: busy[0])
    status = v.restart()
    assert status.startswith("Listening"), status
    for device, name, zone in ((KITCHEN, "Kitchen Echo", "Kitchen"), (LOUNGE, "Lounge Dot", "Speakers")):
        v._hear_device(device)
        v.update_device(device, name=name, zone=zone)
    a = Alexa(app, monkeypatch)
    a.jobs, a.busy = jobs, busy

    def run_jobs():
        logs = []
        while jobs:
            job, heading, meta = jobs.pop(0)
            lines = app.Lines()
            lines(heading)
            job(lines)
            logs.append(lines)
        return logs
    a.run_jobs = run_jobs
    return a


# --- the listener itself -----------------------------------------------------------

def test_ping_and_key(app, alexa):
    import urllib.request
    import urllib.error
    url = f"http://127.0.0.1:{app.engine.VOICE_PORT}/ping"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"X-24bit7-Key": app.engine.VOICE_KEY})) as r:
        assert json.loads(r.read())["version"] == app.engine.VERSION
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(url, headers={"X-24bit7-Key": "wrong"}))
    assert e.value.code == 401


def test_wrong_key_in_skill_is_explained(app, alexa, monkeypatch):
    monkeypatch.setattr(alexa.skill, "BIT7_KEY", "wrong")
    r = alexa.say("SongsByIntent", "the beatles")
    assert "didn't accept the key" in r.ssml


def test_a_refused_request_still_gets_its_answer(app, alexa):
    """Seen in the 1.43.0 build (24 Nov 2026): refused with its body unread, the connection closed under the
    request, Windows reset it, and the skill heard "connection aborted", so it said 24bit7 wasn't answering rather
    than that the key was wrong. A body big enough to be left unread makes it happen every time."""
    import http.client
    body = json.dumps({"intent": "SongsByIntent", "query": "x" * 300_000}).encode()
    for _ in range(5):
        con = http.client.HTTPConnection("127.0.0.1", app.engine.VOICE_PORT, timeout=10)
        try:
            con.request("POST", "/command", body=body, headers={"X-24bit7-Key": "wrong",
                                                                 "Content-Type": "application/json"})
            r = con.getresponse()
            assert r.status == 401 and json.loads(r.read())["error"] == "wrong key"
        finally:
            con.close()


def test_listener_down_is_explained(app, alexa):
    app.voice.stop()
    r = alexa.say("SongsByIntent", "the beatles")
    assert "isn't answering" in r.ssml


def test_launch_and_help(app, alexa):
    r = alexa.launch()
    assert "Ready" in r.ssml and r.ends is not True
    assert "list commands" in r.reprompt.lower() and "songs by" not in r.reprompt.lower(), r.reprompt
    r = alexa.say("AMAZON.HelpIntent")
    assert "songs by" in r.ssml.lower()
    r = alexa.say("AMAZON.StopIntent")
    assert r.ends is True


def test_not_caught_says_short_line_once(app, alexa):
    r = alexa.say("AMAZON.FallbackIntent")
    assert "didn't catch that" in r.ssml and "list commands" in r.ssml.lower(), r
    assert "songs by" not in r.ssml.lower(), "the list is never read unless asked for"
    assert not r.reprompt, "no second reading"
    assert r.ends is False, "listens once more"


def test_list_commands_reads_once_then_listens(app, alexa):
    r = alexa.say("ListCommandsIntent")
    for words in ("songs by", "album", "skip", "keep it going", "pause", "switch"):
        assert words in r.ssml.lower(), words
    assert not r.reprompt and r.ends is False, r


# --- keep it going ----------------------------------------------------------------------

def test_keep_going_tops_up_music_started_in_jriver(app, alexa):
    import nonstop
    j, e = app.jriver, app.engine
    album = [r["Key"] for r in j.tracks if r["Album"] == "Help!"]
    j.play("Kitchen", album)                              # started in JRiver, not by 24bit7
    r = alexa.say("KeepGoingIntent")
    assert r.started, r
    assert e.NONSTOP_ZONES["10002"]["saved_cfg"]["using"] == "tracks", "the Similar Tracks Non-stop settings"
    r = alexa.say("KeepGoingIntent")
    assert "already on" in r.ssml, r
    z = j.zone("Kitchen")
    z.pos = len(album) - 1                                 # the last track starts
    jobs = []
    nonstop.attach(lambda job, heading, origin=None: jobs.append(job))
    nonstop._check_zones()
    assert jobs, "the last track should trigger a top-up"
    lines = app.Lines()
    jobs[0](lines)
    assert len(z.playlist) > len(album) and z.playlist[:len(album)] == album, lines.text()


def test_keep_going_uses_settings_even_when_nonstop_is_off(app, alexa):
    app.set_env(NONSTOP_TRACKS="0", NONSTOP_TRACKS_USING="artists", NONSTOP_TRACKS_RESEED="second")
    on_the_standard()
    j = app.jriver
    j.play("Kitchen", j.playlists[0]["keys"])
    alexa.say("KeepGoingIntent")
    assert app.engine.NONSTOP_ZONES["10002"]["saved_cfg"] == {"using": "artists", "reseed": "second"}


def test_keep_going_nothing_playing(app, alexa):
    r = alexa.say("KeepGoingIntent")
    assert "Nothing's playing on Kitchen" in r.ssml, r


def test_keep_going_ends_when_music_is_replaced(app, alexa):
    j = app.jriver
    j.play("Kitchen", j.playlists[0]["keys"])
    alexa.say("KeepGoingIntent")
    alexa.say("AlbumIntent", "abbey road")
    assert "10002" not in app.engine.NONSTOP_ZONES


def test_keep_going_shortcut(app, alexa):
    import hotkeys
    j = app.jriver
    j.play("Speakers", j.playlists[0]["keys"])
    app.set_env(HOTKEY_ZONE="Speakers")
    lines = app.Lines()
    hotkeys._job("KEEP_GOING")(lines)
    assert lines.has("Non-stop is on for Speakers"), lines.text()
    assert "10001" in app.engine.NONSTOP_ZONES


# --- stop, pause, resume ---------------------------------------------------------------

def test_stop_pause_resume_act_on_the_device_zone(app, alexa):
    j = app.jriver
    j.play("Speakers", j.playlists[0]["keys"])          # the Lounge Dot's zone
    j.play("Kitchen", j.playlists[1]["keys"])
    r = alexa.say("PauseMusicIntent", device=LOUNGE)
    assert r.started and j.zone("Speakers").state == 1 and j.zone("Kitchen").state == 2, r
    r = alexa.say("PauseMusicIntent", device=LOUNGE)
    assert "already paused" in r.ssml, r
    r = alexa.say("ResumeMusicIntent", device=LOUNGE)
    assert r.started and j.zone("Speakers").state == 2, r
    r = alexa.say("StopMusicIntent", device=LOUNGE)
    assert r.started and j.zone("Speakers").state == 0 and j.zone("Kitchen").state == 2, r
    r = alexa.say("StopMusicIntent", device=LOUNGE)
    assert "Nothing's playing" in r.ssml, r


def test_pause_keeps_the_place(app, alexa):
    j = app.jriver
    j.play("Kitchen", j.playlists[0]["keys"], pos=2)
    j.zone("Kitchen").position_ms = 61000
    alexa.say("PauseMusicIntent")
    alexa.say("ResumeMusicIntent")
    z = j.zone("Kitchen")
    assert (z.pos, z.position_ms, z.state) == (2, 61000, 2)


# --- switch -----------------------------------------------------------------------------

def test_switch_with_two_zones_goes_straight_there(app, alexa):
    j = app.jriver
    keys = j.playlists[1]["keys"]
    j.play("Kitchen", keys, pos=3)
    j.zone("Kitchen").position_ms = 95000
    r = alexa.say("SwitchZonesIntent")                     # from the Kitchen Echo
    assert r.started, r
    k, s = j.zone("Kitchen"), j.zone("Speakers")
    assert s.playlist == keys and s.pos == 3 and s.position_ms == 95000 and s.state == 2
    assert k.state == 0, "the zone it left stops"


def test_switch_from_a_room_with_nothing_playing(app, alexa):
    j = app.jriver
    j.play("Kitchen", j.playlists[1]["keys"])
    r = alexa.say("SwitchZonesIntent", device=LOUNGE)       # the only zone playing is Kitchen
    assert r.started and j.zone("Speakers").state == 2 and j.zone("Kitchen").state == 0, r


def test_switch_keeps_pause_and_moves_nonstop(app, alexa):
    j, e = app.jriver, app.engine
    j.play("Kitchen", j.playlists[1]["keys"], state=1)
    e.nonstop_record("10002", j.playlists[1]["keys"], kind="tracks")
    alexa.say("SwitchZonesIntent")
    assert j.zone("Speakers").state == 1, "a paused zone arrives paused"
    assert "10001" in e.NONSTOP_ZONES and "10002" not in e.NONSTOP_ZONES


def sonos_device(app):
    v = app.voice
    v._hear_device("amzn1.ask.device.SONOS")
    v.update_device("amzn1.ask.device.SONOS", name="Sonos One", zone="Sonos")


def test_switch_with_three_zones_asks_then_answer(app, alexa):
    j = app.jriver
    sonos_device(app)
    j.play("Kitchen", j.playlists[1]["keys"])
    r = alexa.say("SwitchZonesIntent")
    assert "Which zone?" in r.ssml and "Speakers" in r.ssml and "Sonos" in r.ssml and r.ends is not True, r
    assert "to, then the zone" in r.reprompt, r.reprompt
    r = alexa.say("SwitchToIntent", "the sonos", new=False)
    assert r.started and j.zone("Sonos").state == 2 and j.zone("Kitchen").state == 0, r


def test_switch_to_named_zone(app, alexa):
    j = app.jriver
    sonos_device(app)
    j.play("Kitchen", j.playlists[1]["keys"])
    r = alexa.say("SwitchToIntent", "speakers")
    assert r.started and j.zone("Speakers").state == 2, r


def test_switch_respects_enable_switch_to(app, alexa):
    j = app.jriver
    sonos_device(app)
    app.voice.set_switch_enabled("Sonos", False)
    j.play("Kitchen", j.playlists[1]["keys"])
    r = alexa.say("SwitchToIntent", "sonos")
    assert "isn't ticked" in r.ssml, r
    r = alexa.say("SwitchZonesIntent")                     # only Speakers left, so straight there
    assert r.started and j.zone("Speakers").state == 2, r


def test_switch_ignores_zones_without_a_device(app, alexa):
    assert "Sonos" not in app.voice.switch_targets()


def test_switch_nothing_playing(app, alexa):
    r = alexa.say("SwitchZonesIntent")
    assert "Nothing's playing" in r.ssml, r


def test_switch_shortcut_steps_through_zones(app, alexa):
    j = app.jriver
    sonos_device(app)
    j.play("Kitchen", j.playlists[1]["keys"])
    order = []
    for _ in range(3):
        playing = [z for z in ("Speakers", "Kitchen", "Sonos") if j.zone(z).state == 2]
        line = app.voice.switch_step(playing[0])
        order.append(line)
    assert order[0].endswith("from Kitchen to Sonos.") and order[1].endswith("from Sonos to Speakers.") \
        and order[2].endswith("from Speakers to Kitchen."), order


def test_model_has_every_intent_the_skill_handles(app, alexa):
    import json
    model = json.load(open(app.folder / "alexa" / "interaction_model.json", encoding="utf-8"))
    names = {i["name"] for i in model["interactionModel"]["languageModel"]["intents"]}
    handled = set(alexa.skill.INTENTS) | set(alexa.skill.ZONE_INTENTS) | {
        "ByArtistIntent", "ArtistIntent", "StationIntent", "SwitchToIntent", "ListCommandsIntent", "AMAZON.HelpIntent", "AMAZON.FallbackIntent",
        "AMAZON.StopIntent", "AMAZON.CancelIntent"}
    assert handled <= names, handled - names
    for intent in model["interactionModel"]["languageModel"]["intents"]:
        for sample in intent.get("samples", []):
            assert "-" not in sample and not sample.lower().startswith("play "), sample


def test_a_slot_name_has_one_type_across_the_model(app):
    # 10 Nov 2026: the Alexa console warned "Slot query in intent SongsByIntent cannot reference more than one slot
    # type" because Radio and Station gave "query" the STATION type while every other intent had AMAZON.SearchQuery
    import json
    model = json.load(open(app.folder / "alexa" / "interaction_model.json", encoding="utf-8"))
    types = {}
    for intent in model["interactionModel"]["languageModel"]["intents"]:
        for slot in intent.get("slots", []):
            types.setdefault(slot["name"], set()).add(slot["type"])
            for sample in intent.get("samples", []):
                assert "{query}" not in sample or slot["name"] == "query", (intent["name"], sample)
    assert all(len(v) == 1 for v in types.values()), types
    assert types["station"] == {"STATION"}


# --- devices ------------------------------------------------------------------------

def test_new_device_is_told_to_set_up(app, alexa):
    r = alexa.say("SongsByIntent", "the beatles", device=STRANGER)
    assert "isn't set up yet" in r.ssml
    names = [d[1] for d in app.voice.devices()]
    assert any(n.startswith("New device") for n in names)
    assert not alexa.jobs


def test_device_zone_missing_in_jriver(app, alexa):
    app.voice.update_device(KITCHEN, zone="Garage")
    r = alexa.say("SongsByIntent", "the beatles")
    assert "can't find the Garage zone" in r.ssml


def test_failed_command_goes_to_console_and_log(app, alexa):
    import buildlog
    r = alexa.say("AlbumIntent", "an album that does not exist")
    assert "couldn't find an album" in r.ssml
    assert app.printed.has('Problem: Alexa said "I couldn\'t find an album')
    rows = buildlog.recent()
    assert rows, "the failed command should be kept in the Log"


# --- instant commands ------------------------------------------------------------------

def test_album(app, alexa):
    r = alexa.say("AlbumIntent", "abbey road")
    assert r.started
    assert app.jriver.titles("Kitchen")[0] == "The Beatles - Come Together"
    assert len(app.jriver.zone("Kitchen").playlist) == 7


def test_album_spoken_numbers_and_the(app, alexa):
    r = alexa.say("AlbumIntent", "something else")
    assert r.started
    assert app.jriver.titles("Kitchen")[0].startswith("Kinks, The - ")


def test_album_shared_title_asks_then_by_artist(app, alexa):
    r = alexa.say("AlbumIntent", "greatest hits")
    assert r.ends is not True and "Which one" in r.ssml, r
    assert alexa.session.get("ask") == "album"
    r = alexa.say("ByArtistIntent", "queen", new=False)
    assert r.started, r
    assert app.jriver.titles("Kitchen")[0] == "Queen - Bohemian Rhapsody"


def _four_voodoos(app):
    """Four songs called Voodoo, by four artists (Ben's library on 18 Nov 2026 had four)."""
    for i, artist in enumerate(("Godsmack", "Ozzy Osbourne", "Biffy Clyro", "The Kooks")):
        row = dict(app.jriver.tracks[0], Key=str(9100 + i), Name="Voodoo", Artist=artist, Album=f"{artist} Album",
                   **{"Album Artist (auto)": artist})
        app.jriver.tracks.append(row)
        app.jriver.by_key[row["Key"]] = row


def test_which_artist_is_answered_by_a_bare_name(app, alexa):
    """18 Nov 2026: Jo asked for Voodoo, answered "Which artist?" with "Godsmack", and Alexa heard keep it going.
    The question names the four, the skill tells Alexa to listen for them, and the bare name plays the song."""
    _four_voodoos(app)
    r = alexa.say("SongIntent", "voodoo")
    assert r.ends is not True, r
    assert "You have 4 songs called Voodoo, by Godsmack, Ozzy Osbourne, Biffy Clyro or The Kooks. Which one?" in r.ssml, r
    directives = r.raw["response"].get("directives") or []
    entities = [d for d in directives if d.get("type") == "Dialog.UpdateDynamicEntities"]
    assert entities and entities[0]["updateBehavior"] == "REPLACE", directives
    listened = {v["name"]["value"]: v["name"].get("synonyms") for v in entities[0]["types"][0]["values"]}
    assert entities[0]["types"][0]["name"] == "ARTIST"
    assert set(listened) == {"Godsmack", "Ozzy Osbourne", "Biffy Clyro", "The Kooks"}
    assert listened["The Kooks"] == ["Kooks"], "the Kooks can be answered Kooks"
    assert "artist's name" in r.reprompt, r.reprompt
    r = alexa.say("ArtistIntent", "godsmack", new=False)
    assert r.started, r
    assert app.jriver.titles("Kitchen") == ["Godsmack - Voodoo"]


def test_which_artist_by_station_words_or_by(app, alexa):
    """Alexa may hear a bare name as a station's, or keep the old "by": while the question is open, both answer it."""
    _four_voodoos(app)
    alexa.say("SongIntent", "voodoo")
    assert alexa.say("StationIntent", "biffy clyro", new=False).started
    assert app.jriver.titles("Kitchen") == ["Biffy Clyro - Voodoo"]
    alexa.say("SongIntent", "voodoo")
    assert alexa.say("ByArtistIntent", "ozzy osbourne", new=False).started
    assert app.jriver.titles("Kitchen") == ["Ozzy Osbourne - Voodoo"]


def test_misheard_answer_asks_again_instead_of_acting(app, alexa):
    """A command with no name in it, heard while "Which artist?" is open, is the name misheard: Alexa asks again
    once, and the second time says she didn't catch it. Keep It Going never runs."""
    _four_voodoos(app)
    alexa.say("SongIntent", "voodoo")
    r = alexa.say("KeepGoingIntent", new=False)
    assert "Sorry, which one?" in r.ssml and r.ends is not True, r
    assert "keep going" not in r.ssml.lower() and alexa.session.get("ask") == "song", r
    r = alexa.say("ArtistIntent", "godsmack", new=False)
    assert r.started and app.jriver.titles("Kitchen") == ["Godsmack - Voodoo"], r
    alexa.say("SongIntent", "voodoo")
    alexa.say("AMAZON.FallbackIntent", new=False)
    r = alexa.say("KeepGoingIntent", new=False)
    assert "didn't catch that" in r.ssml and r.ends is True, r
    assert not app.engine.NONSTOP_ZONES, "Keep It Going never ran"


def test_stop_the_music_still_works_mid_question(app, alexa):
    app.jriver.play("Kitchen", app.jriver.playlists[0]["keys"][:2])
    _four_voodoos(app)
    alexa.say("SongIntent", "voodoo")
    r = alexa.say("StopMusicIntent", new=False)
    assert "Sorry, which one?" not in r.ssml, r


def test_keep_it_going_with_nothing_playing_says_so_plainly(app, alexa):
    r = alexa.say("KeepGoingIntent")
    assert "Nothing's playing on Kitchen, so there's nothing to keep going." in r.ssml, r


def test_song(app, alexa):
    r = alexa.say("SongIntent", "waterloo sunset")
    assert r.started
    assert app.jriver.titles("Kitchen") == ["Kinks, The - Waterloo Sunset"]


def test_song_bracketed_title(app, alexa):
    r = alexa.say("SongIntent", "i can't get no satisfaction")
    assert r.started, r
    assert app.jriver.titles("Kitchen") == ["The Rolling Stones - (I Can't Get No) Satisfaction"]


def test_song_heard_as_songs_by(app, alexa):
    r = alexa.say("SongIntent", "by the beatles")   # "song by" heard for "songs by"
    assert r.started
    assert alexa.jobs and "songs by" in alexa.jobs[0][1]


def test_shuffle(app, alexa):
    r = alexa.say("ShuffleIntent", "the beatles")
    assert r.started
    titles = app.jriver.titles("Kitchen")
    assert titles and all(t.startswith("The Beatles - ") for t in titles)
    assert len(titles) == 15


def test_shuffle_misheard_artist(app, alexa):
    r = alexa.say("ShuffleIntent", "the beetles")
    assert r.started, r


def test_shuffle_keeps_a_long_closer_and_watches_it_for_a_hidden_track(app, alexa):
    """Hidden Tracks, scanned rather than guessed (13 Nov 2026): a shuffle is 24bit7's own pick, so Echoes plays
    and is watched, its hidden track (if the scan finds one) cut off; one whose file can't be checked is left out."""
    import hidden
    alexa.say("ShuffleIntent", "pink floyd")
    echoes = app.jriver.key_of("Pink Floyd", "Echoes")
    assert "Pink Floyd - Echoes" in app.jriver.titles("Kitchen")
    assert str(echoes) in hidden.watched(app.engine.zone_id("Kitchen"))
    hidden._keep(echoes, float(app.jriver.by_key[echoes]["Duration"]), "unreadable", why="its file couldn't be reached")
    alexa.say("ShuffleIntent", "pink floyd")
    assert "Pink Floyd - Echoes" not in app.jriver.titles("Kitchen")


def test_playlist_plays_as_saved(app, alexa):
    r = alexa.say("PlaylistIntent", "sunday morning")
    assert r.started
    assert app.jriver.zone("Kitchen").playlist == app.jriver.playlists[0]["keys"]
    assert app.jriver.calls_to("Playback/PlayPlaylist")


def test_playlist_shared_name_asks_by_folder(app, alexa):
    r = alexa.say("PlaylistIntent", "road trip")
    assert r.ends is not True, r
    assert "by" in r.ssml.lower()
    r = alexa.say("ByArtistIntent", "smartlist", new=False)
    assert r.started, r
    assert app.jriver.zone("Kitchen").playlist == app.jriver.playlists[4]["keys"]


def test_playlist_reprompt_matches_question(app, alexa):
    """After "Say by, then the folder", the reprompt should not ask for an artist."""
    r = alexa.say("PlaylistIntent", "road trip")
    assert "artist" not in r.reprompt.lower(), r.reprompt


def test_playlist_global_shuffle_applies(app, alexa):
    sp = app.saved_playlists
    data = sp.main_settings()
    data["all"] = "1"
    data["all_row"]["shuffle"] = "1"
    sp.set_main_settings(data)
    alexa.say("PlaylistIntent", "road trip")
    alexa.say("ByArtistIntent", "playlist", new=False)
    z = app.jriver.zone("Kitchen")
    assert sorted(z.playlist) == sorted(app.jriver.playlists[1]["keys"])
    assert not app.jriver.calls_to("Playback/PlayPlaylist"), "shuffled lists are sent by key, not played as saved"


def test_playlists_play_the_same_from_every_device(app, alexa):
    sp = app.saved_playlists
    data = sp.main_settings()
    data["all"] = "1"
    data["all_row"]["nonstop"] = "tracks"
    sp.set_main_settings(data)
    alexa.say("PlaylistIntent", "sunday morning")
    alexa.say("PlaylistIntent", "sunday morning", device=LOUNGE)
    for zone in ("10002", "10001"):
        entry = app.engine.NONSTOP_ZONES.get(zone)
        assert entry and entry.get("saved_cfg", {}).get("using") == "tracks", zone


# --- builds -------------------------------------------------------------------------------

def test_songs_by(app, alexa):
    r = alexa.say("SongsByIntent", "the beatles")
    assert r.started
    logs = alexa.run_jobs()
    assert logs and logs[0].has("Done:"), logs[0].text() if logs else ""
    titles = app.jriver.titles("Kitchen")
    assert titles and all(t.startswith("The Beatles") for t in titles)


def test_music_like(app, alexa):
    r = alexa.say("MusicLikeIntent", "the beatles")
    assert r.started
    log = alexa.run_jobs()[0]
    assert log.has("Done:"), log.text()
    assert len(app.jriver.zone("Kitchen").playlist) >= 20


def test_tracks_like_known_song(app, alexa):
    r = alexa.say("TracksLikeIntent", "here comes the sun")
    assert r.started
    log = alexa.run_jobs()[0]
    assert log.has("Done:"), log.text()
    assert app.jriver.zone("Kitchen").playlist


def test_tracks_like_shared_title_asks(app, alexa):
    app.jriver.tracks.append(dict(app.jriver.tracks[0], Key="9001", Name="Yesterday", Artist="Ray Charles",
                                  Album="Ray Sings", **{"Album Artist (auto)": "Ray Charles"}))
    app.jriver.by_key["9001"] = app.jriver.tracks[-1]
    r = alexa.say("TracksLikeIntent", "yesterday")
    assert "Which one" in r.ssml, r
    r = alexa.say("ByArtistIntent", "ray charles", new=False)
    assert r.started, r


def test_tracks_like_this_means_more_like_this(app, alexa):
    app.jriver.play("Kitchen", [app.jriver.key_of("The Beatles", "Something")])
    r = alexa.say("TracksLikeIntent", "this")
    assert r.started, r
    assert alexa.jobs and "more like" in alexa.jobs[0][1]


def test_music_like_this_means_more_artists_like_this(app, alexa):
    app.jriver.play("Kitchen", [app.jriver.key_of("The Beatles", "Something")])
    r = alexa.say("MusicLikeIntent", "this")
    assert r.started, r
    assert alexa.jobs and "more artists like The Beatles" in alexa.jobs[0][1], alexa.jobs


def test_genre(app, alexa):
    r = alexa.say("GenreIntent", "sunday morning coffee")
    assert r.started
    log = alexa.run_jobs()[0]
    assert log.has("Done:"), log.text()


def test_genre_needs_key(app, alexa):
    app.set_env(ANTHROPIC_API_KEY="")
    r = alexa.say("GenreIntent", "jazz")
    assert "the AI set up" in r.ssml


def test_busy_says_pending(app, alexa):
    alexa.busy[0] = True
    app.voice._running[0] = "Speakers"   # another zone's build is running
    r = alexa.say("MusicLikeIntent", "queen")
    assert "pending" in r.ssml.lower(), r


def test_newer_command_takes_over(app, alexa):
    alexa.say("MusicLikeIntent", "queen")
    alexa.say("MusicLikeIntent", "the hollies")
    logs = alexa.run_jobs()
    assert logs[0].has("newer voice command"), logs[0].text()
    assert logs[1].has("Done:")


# --- zone commands --------------------------------------------------------------------------

def test_who_is_this(app, alexa):
    app.jriver.play("Kitchen", [app.jriver.key_of("Kinks, The", "Waterloo Sunset")])
    r = alexa.say("WhoIsThisIntent")
    assert "Waterloo Sunset by The Kinks, from Something Else" in r.ssml, r


def test_who_is_this_compilation(app, alexa):
    app.jriver.play("Kitchen", [app.jriver.key_of("Various Artists", "Petula Clark - Downtown")])
    r = alexa.say("WhoIsThisIntent")
    assert "Downtown by Petula Clark" in r.ssml, r


def test_skip(app, alexa):
    keys = app.jriver.zone("Kitchen")
    app.jriver.play("Kitchen", app.jriver.playlists[0]["keys"])
    r = alexa.say("SkipIntent")
    assert r.started
    assert app.jriver.zone("Kitchen").pos == 1


def test_skip_at_end(app, alexa):
    app.jriver.play("Kitchen", app.jriver.playlists[0]["keys"][:1])
    r = alexa.say("SkipIntent")
    assert "Nothing to skip to" in r.ssml


def test_nothing_playing(app, alexa):
    r = alexa.say("WhoIsThisIntent")
    assert "Nothing's playing on Kitchen" in r.ssml


def test_more_like_this_keeps_current_track(app, alexa):
    first = app.jriver.key_of("The Beatles", "Something")
    app.jriver.play("Kitchen", [first, app.jriver.key_of("Queen", "Somebody To Love")])
    r = alexa.say("MoreLikeThisIntent")
    assert r.started
    log = alexa.run_jobs()[0]
    z = app.jriver.zone("Kitchen")
    assert z.playlist[0] == first and z.pos == 0, log.text()
    assert len(z.playlist) > 2


def test_more_artists_like_this_keeps_current_track(app, alexa):
    """27 Oct 2026: Similar Artists from what's playing, after it, whatever New Playlists says."""
    app.set_env(VOICE_NEW_PLAYLISTS="now")
    first = app.jriver.key_of("The Beatles", "Something")
    app.jriver.play("Kitchen", [first, app.jriver.key_of("Queen", "Somebody To Love")])
    r = alexa.say("MoreArtistsLikeThisIntent")
    assert r.started and "more artists like The Beatles" in alexa.jobs[0][1], r
    log = alexa.run_jobs()[0]
    z = app.jriver.zone("Kitchen")
    assert log.has("Artist Matching:"), log.text()
    assert z.playlist[0] == first and z.pos == 0, log.text()
    assert len(z.playlist) > 2


# --- New Playlists (Settings > Voice Commands, 27 Oct 2026): wait for the playing track, or take over ---

def _playing_in_kitchen(app):
    first = app.jriver.key_of("The Beatles", "Something")
    queued = app.jriver.key_of("Queen", "Somebody To Love")
    app.jriver.play("Kitchen", [first, queued])
    return first, queued


def test_after_this_track_is_the_default(app):
    assert app.engine.VOICE_NEW_PLAYLISTS == "after"


def test_after_this_track_waits_for_the_playing_song(app, alexa):
    app.set_env(VOICE_NEW_PLAYLISTS="after")
    first, queued = _playing_in_kitchen(app)
    assert alexa.say("MusicLikeIntent", "the hollies").started
    log = alexa.run_jobs()[0]
    z = app.jriver.zone("Kitchen")
    assert z.playlist[0] == first and z.pos == 0 and z.state == 2, log.text()
    assert log.has("after the current track") and len(z.playlist) > 2, log.text()


def test_after_this_track_starts_a_paused_zone(app, alexa):
    app.set_env(VOICE_NEW_PLAYLISTS="after")
    first, _ = _playing_in_kitchen(app)
    app.jriver.zone("Kitchen").state = 1
    alexa.say("MusicLikeIntent", "the hollies")
    log = alexa.run_jobs()[0]
    z = app.jriver.zone("Kitchen")
    assert z.playlist[0] != first and z.state == 2, log.text()


def test_play_now_takes_over(app, alexa):
    app.set_env(VOICE_NEW_PLAYLISTS="now")
    first, _ = _playing_in_kitchen(app)
    alexa.say("MusicLikeIntent", "the hollies")
    log = alexa.run_jobs()[0]
    z = app.jriver.zone("Kitchen")
    assert first not in z.playlist[:1] and z.state == 2, log.text()


def test_jriver_down(app, alexa):
    app.jriver.up = False
    app.engine._ZONE_CACHE = None if hasattr(app.engine, "_ZONE_CACHE") else None
    r = alexa.say("WhoIsThisIntent")
    # "I can't find the Kitchen zone in JRiver" passed the old check, which is how 16 Nov 2026's slipped by
    assert "couldn't reach JRiver" in r.ssml, r


# --- switch onto a DLNA zone: the handover ----------------------------------------------

def _dlna_speakers(app, monkeypatch, started=0.5):
    v = app.voice
    monkeypatch.setattr(v, "HANDOVER_BACKGROUND", False)
    monkeypatch.setattr(v, "SWITCH_BUFFER_S", 0)
    monkeypatch.setattr(v, "SWITCH_RETRY_S", 0)
    monkeypatch.setattr(v, "SWITCH_POLL", 0)
    monkeypatch.setattr(v, "SWITCH_SEEK_CHECK", 0.01)
    monkeypatch.setattr(v, "_wait_started", lambda tid: started)
    s = app.jriver.zone("Speakers")
    s.dlna, s.volume = True, 0.69
    return s


def test_switch_to_dlna_zone_hands_over(app, alexa, monkeypatch):
    j = app.jriver
    s = _dlna_speakers(app, monkeypatch)
    keys = j.playlists[1]["keys"]
    j.play("Kitchen", keys, pos=3)
    j.zone("Kitchen").position_ms = 95000
    r = alexa.say("SwitchZonesIntent")
    assert r.started, r
    assert s.playlist == keys and s.pos == 3 and s.state == 2
    assert s.position_ms == 96000, "the default adjustment jumps one second further in"
    assert s.volume == 0.69, "the volume comes back"
    assert any(str(p.get("Level")) == "0" for p in j.calls_to("Playback/Volume")), "muted while it starts"
    assert j.zone("Kitchen").state == 0, "the zone it left stops"


def test_switch_timing_adjustment_is_used(app, alexa, monkeypatch):
    j = app.jriver
    s = _dlna_speakers(app, monkeypatch)
    monkeypatch.setenv("SWITCH_TIMING", "0.5")
    j.play("Kitchen", j.playlists[1]["keys"], pos=2)
    j.zone("Kitchen").position_ms = 95000
    alexa.say("SwitchZonesIntent")
    assert s.position_ms == 94500


def test_switch_to_dlna_zone_that_never_starts_falls_back(app, alexa, monkeypatch):
    j = app.jriver
    s = _dlna_speakers(app, monkeypatch, started=None)
    j.play("Kitchen", j.playlists[1]["keys"], pos=2)
    j.zone("Kitchen").position_ms = 95000
    r = alexa.say("SwitchZonesIntent")
    assert r.started, r
    assert s.state == 2 and s.pos == 2 and s.position_ms == 0, "the track starts from the top"
    assert s.volume == 0.69 and j.zone("Kitchen").state == 0


# --- Set as Default -----------------------------------------------------------------------

def test_new_playlists_start_with_their_types_row(app):
    sp = app.saved_playlists
    data = sp.blank()
    data["all_row"].update(skip="7", shuffle="1")
    data["all_row_smart"].update(nonstop="tracks")
    data = sp.merge_scan(data, [{"ID": "1", "Name": "A", "Folder": "Root", "Type": "Playlist"},
                                {"ID": "2", "Name": "B", "Folder": "Root", "Type": "Smartlist"}])
    assert data["rows"]["1"]["skip"] == "7" and data["rows"]["1"]["shuffle"] == "1"
    assert data["rows"]["2"]["nonstop"] == "tracks" and data["rows"]["2"]["skip"] == "0"


def test_copy_defaults_only_touches_its_type(app):
    sp = app.saved_playlists
    data = sp.merge_scan(sp.blank(), [{"ID": "1", "Name": "A", "Folder": "Root", "Type": "Playlist"},
                                      {"ID": "2", "Name": "B", "Folder": "Root", "Type": "Smartlist"}])
    data["all_row_smart"].update(skip="14", blend="artists")
    assert sp.copy_defaults(data, ["1", "2"], "Smartlist") == 1
    assert data["rows"]["2"]["skip"] == "14" and data["rows"]["2"]["blend"] == "artists"
    assert data["rows"]["1"]["skip"] == "0", "a playlist keeps its own row"
    assert data["rows"]["2"]["name"] == "B", "names, folders and types are kept"


def test_keep_going_keep_it_tight_when_chosen(app, alexa):
    app.set_env(NONSTOP_TRACKS="1", NONSTOP_TRACKS_MODE="tight")
    on_the_standard()
    j = app.jriver
    j.play("Kitchen", j.playlists[0]["keys"])
    alexa.say("KeepGoingIntent")
    assert app.engine.NONSTOP_ZONES["10002"]["saved_cfg"]["reseed"] == "whole"


def test_keep_going_off_means_lets_see_where_this_goes(app, alexa):
    app.set_env(NONSTOP_TRACKS="0", NONSTOP_TRACKS_MODE="tight", NONSTOP_TRACKS_RESEED="last")
    j = app.jriver
    j.play("Kitchen", j.playlists[0]["keys"])
    alexa.say("KeepGoingIntent")
    assert app.engine.NONSTOP_ZONES["10002"]["saved_cfg"]["reseed"] == "last"


def test_the_console_heading_is_german_in_german(app, alexa):
    """20 Oct 2026: a voice request's console heading stayed English (what Alexa says stays English)."""
    import i18n
    i18n.set_language("de")
    try:
        alexa.say("TracksLikeIntent", "here comes the sun")
    finally:
        i18n.set_language("en")
    heading = alexa.jobs[-1][1]
    assert heading.startswith("Sprache, Kitchen Echo: Titel wie Here Comes The Sun von The Beatles") \
        and heading.endswith("in Kitchen, mit Kitchen Echo: Titel wie dieser"), heading
