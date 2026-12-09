"""
The phone remote (sprint item 10, agreed as drawn 9 Dec 2026): a page 24bit7 serves on the home network. A code typed
once on each phone; Playing Now with Stop and Skip Track; Search of what you own; a playlist run from the zone's track
or a searched seed; Send To a zone, or Save Playlist to JRiver, which plays nowhere and lands in Recent Playlists'
folder. Talked to here as a phone would, over a real socket on this PC. Nothing here opens a window.
"""
import http.client
import json
import socket

import pytest


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def phone(app, monkeypatch):
    import remote
    import voice
    jobs = []
    monkeypatch.setattr(voice, "_submit", lambda job, heading, origin=None: jobs.append((job, heading, origin)))
    monkeypatch.setattr(voice, "_is_busy", lambda: False)
    port = free_port()
    app.set_env(REMOTE_ON="1", REMOTE_CODE="4815", REMOTE_PORT=str(port))
    remote.restart()

    def ask(path, body=None, code="4815"):
        con = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        headers = {"X-24bit7-Code": code} if code else {}
        if body is None:
            con.request("GET", path, headers=headers)
        else:
            headers["Content-Type"] = "application/json"
            con.request("POST", path, body=json.dumps(body), headers=headers)
        r = con.getresponse()
        data = r.read()
        con.close()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data.decode("utf-8")

    def run_jobs():
        lines = app.Lines()
        for job, _heading, _origin in jobs:
            job(lines)
        jobs.clear()
        return lines

    yield app, remote, ask, run_jobs, jobs
    remote.stop()


def test_home_network_only(app):
    import remote
    assert remote.home("127.0.0.1") and remote.home("192.168.1.97") and remote.home("10.0.0.4")
    assert not remote.home("100.101.102.103"), "Tailscale's addresses aren't the home network"
    assert not remote.home("8.8.8.8")


def test_the_page_is_served_and_the_rest_needs_the_code(phone):
    app, remote, ask, _run, _jobs = phone
    status, page = ask("/", code=None)
    assert status == 200 and "<title>24bit7</title>" in page
    assert ask("/api/state", code=None)[0] == 401
    assert ask("/api/state", code="1234")[0] == 401
    status, state = ask("/api/state")
    assert status == 200 and "Speakers" in state["zones"] and state["buttons"]


def test_saving_picks_a_button_and_a_save_button_does_it(phone):
    """Ben, 9 Dec 2026, on his phone: with Send To on Save Playlist to JRiver a button is picked, not run, and a
    Save button under Send To, naming what it saves, builds and saves it. Checked by hand in a browser; this holds the
    page's part of it."""
    _app, _remote, ask, _run, _jobs = phone
    _status, page = ask("/", code=None)
    assert 'id="saveGo"' in page and '"saveAs": "Save: {what}"' in page
    assert "pick(path,b,what)" in page and "$(\"out\").value===\"save\"){pick(" in page, "save picks, never runs"


def test_off_means_no_listener(app):
    import remote
    app.set_env(REMOTE_ON="0", REMOTE_CODE="4815", REMOTE_PORT=str(free_port()))
    remote.restart()
    assert not remote.running()


def test_search_finds_what_you_own(phone):
    app, remote, ask, _run, _jobs = phone
    app.library.ensure_loaded()
    status, found = ask("/api/search?q=beatles")
    kinds = {r["k"] for r in found["results"]}
    assert status == 200 and "artist" in kinds, found


def test_a_compilation_track_names_its_own_artist(phone, monkeypatch):
    app, remote, _ask, _run, _jobs = phone
    import library
    monkeypatch.setattr(library, "find_items", lambda text, limit=6: {
        "artists": [], "albums": [], "tracks": [("Massive Attack - Angel", "Various Artists", "77")]})
    hit = next(r for r in remote.search("angel") if r["k"] == "track")
    assert (hit["n"], hit["by"]) == ("Angel", "Massive Attack"), "not seeded from Various Artists"


def standard(app, kind):
    import buttons
    return buttons.standard(kind)


def test_a_playlist_from_a_searched_artist_plays_in_the_zone_sent_to(phone):
    app, remote, ask, run, jobs = phone
    b = standard(app, "artists")
    status, answer = ask("/api/run", {"button": b["id"], "seed": {"k": "artist", "n": "The Beatles"},
                                      "zone": "Speakers", "send": "Speakers"})
    assert answer["ok"] and len(jobs) == 1, answer
    assert jobs[0][2] == {"from": "phone"}
    run()
    assert app.jriver.zone("Speakers").playlist, "the playlist went to the Speakers"
    assert "went to Speakers" in remote.STATUS["line"], remote.STATUS["line"]


def test_save_playlist_to_jriver_plays_nowhere_and_lands_in_the_folder(phone):
    app, remote, ask, run, _jobs = phone
    b = standard(app, "artists")
    before = list(app.jriver.zone("Speakers").playlist)
    ask("/api/run", {"button": b["id"], "seed": {"k": "artist", "n": "The Beatles"}, "zone": "Speakers", "send": ""})
    run()
    assert app.jriver.zone("Speakers").playlist == before, "nothing played"
    saved = [p for p in app.jriver.playlists if p["Path"].startswith("24bit7 Recent\\")]
    assert len(saved) == 1 and saved[0]["keys"], app.jriver.playlists
    assert "Open it in JRemote" in remote.STATUS["line"]


def test_playing_now_seeds_from_the_zones_track(phone):
    app, remote, ask, run, _jobs = phone
    j = app.jriver
    j.play("Speakers", [j.key_of("The Beatles", "Here Comes The Sun")])
    b = standard(app, "tracks")
    ask("/api/run", {"button": b["id"], "seed": None, "zone": "Speakers", "send": "Speakers"})
    lines = run()
    assert "Here Comes The Sun" in lines.text(), lines.text()


def test_track_matching_needs_a_track(phone):
    app, remote, ask, _run, jobs = phone
    b = standard(app, "tracks")
    status, answer = ask("/api/run", {"button": b["id"], "seed": {"k": "artist", "n": "The Beatles"},
                                      "zone": "Speakers", "send": "Speakers"})
    assert not answer["ok"] and not jobs


def test_stop_and_skip(phone):
    app, remote, ask, _run, _jobs = phone
    j = app.jriver
    j.play("Speakers", [j.key_of("The Beatles", "Here Comes The Sun"), j.key_of("Queen", "Somebody To Love")])
    status, answer = ask("/api/control", {"zone": "Speakers", "action": "skip"})
    assert answer["ok"] and j.zone("Speakers").pos == 1
    status, answer = ask("/api/control", {"zone": "Speakers", "action": "stop"})
    assert answer["ok"] and j.zone("Speakers").state == 0
