"""
24bit7 - devices.
Per Alexa device (Settings > Devices): what each voice phrase runs there. The phrases are the slots:
Music like, Songs by, Tracks like this and Genre. Each slot "uses" one of three things (Ben, 2 Dec 2026):
its Own Settings (a playlist marked with the device's id, never on the Play tab, starting from how 24bit7
ships the phrase's kind, with Reset to Default to go back), one of your playlists as it is, or another
device's Own Settings for the same phrase ("Sonos settings"; no chains). A device also plays to a JRiver
zone (voice's table). Kept as JSON in the database's meta table, keyed by device id: "buttons" holds each
phrase's own playlist id, "use" what the phrase runs.
"""

import json

from i18n import N_, t

import engine

META_KEY = "devices"
USE_KEY = "devices_use"   # meta mark: the move from Copy Settings From to Use has run (2 Dec 2026)
OWN = "own"               # a phrase's use: its Own Settings; else a playlist id, or "@<device id>"

# Voice phrases, the kind of build each one stands for, and the Alexa intents that mean it
PHRASES = [("music_like", N_("Music like")), ("songs_by", N_("Songs by")),
           ("tracks_like", N_("Tracks like this")), ("play_something", N_("Genre"))]   # as spoken (2 Nov 2026)
PHRASE_KINDS = {"music_like": "artists", "songs_by": "top", "tracks_like": "tracks", "play_something": "vibe"}
INTENT_PHRASES = {"music_like": "music_like", "more_artists": "music_like", "songs_by": "songs_by",
                  "tracks_like": "tracks_like", "more_like": "tracks_like",
                  "genre": "play_something", "only": "play_something"}


def blank():
    return {"buttons": {phrase: None for phrase, _ in PHRASES}, "use": {phrase: OWN for phrase, _ in PHRASES}}


def tidy(item):
    out = blank()
    out["buttons"] = {phrase: (str(v) if v else None) for phrase, v in (item.get("buttons") or {}).items()
                      if phrase in PHRASE_KINDS}
    for phrase in PHRASE_KINDS:
        out["buttons"].setdefault(phrase, None)
    if isinstance(item.get("use"), dict):
        out["use"] = {phrase: str(item["use"].get(phrase) or OWN) for phrase in PHRASE_KINDS}
    else:
        out["use"] = None   # saved before Use (2 Dec 2026): _adopt_use works it out from "buttons"
    return out


def load_raw():
    """{device id: record} as saved, without running the playlists upgrade."""
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
        data = json.loads(row[0]) if row and row[0] else {}
    except Exception:
        data = {}
    return {str(k): tidy(v) for k, v in data.items() if isinstance(v, dict)}


def load():
    """{device id: record}. The first call ever runs the playlists upgrade, which fills in the devices' choices."""
    import buttons
    buttons.load()
    _adopt_use()
    data = load_raw()
    for record in data.values():
        if record["use"] is None:
            record["use"] = blank()["use"]
    return data


def save(data):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (META_KEY, json.dumps({str(k): tidy(v) for k, v in data.items()})))
    con.commit()


def _meta(key):
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None
    except Exception:
        return None


def _set_meta(key, value):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
    con.commit()


def _heard():
    """[(device id, name)] of every device voice knows."""
    try:
        import voice
        return [(str(r[0]), r[1]) for r in voice.devices()]
    except Exception:
        return []


def _adopt_use():
    """
    Once (2 Dec 2026), so nothing changes what plays: a phrase that ran the device's own playlist uses its Own
    Settings (renamed "Sonos: Music like"); one that copied a playlist's settings, or ran the standard playlist
    of its kind, uses that playlist. Devices voice has heard but never set up are covered the first time; a
    record saved before Use (an older profile loaded) whenever one turns up.
    """
    data = load_raw()
    first = not _meta(USE_KEY)
    waiting = [d for d, record in data.items() if record["use"] is None]   # a profile from before Use, put back too
    if not first and not waiting:
        return
    import buttons
    heard = dict(_heard())
    items = buttons.load()
    by_id = {b["id"]: b for b in items}
    standards = {}   # from the list saved below, so a phrase never points at a playlist another read made
    for b in items:
        if b.get("kind") in PHRASE_KINDS.values() and not b.get("device"):
            if b.get("standard") == b["kind"] or b["kind"] not in standards:
                standards[b["kind"]] = b
    renamed = False
    for device_id in (set(data) | set(heard)) if first else waiting:
        record = data.get(device_id) or tidy({})
        if record["use"] is not None:
            continue
        use = {}
        for phrase, label in PHRASES:
            chosen = by_id.get(record["buttons"].get(phrase) or "")
            if chosen is not None and chosen.get("device") == device_id:
                use[phrase] = OWN
                chosen["name"] = own_name(heard.get(device_id) or t("Device"), phrase)
                renamed = True
            else:
                record["buttons"][phrase] = None
                target = chosen if chosen is not None and not chosen.get("device") else standards.get(PHRASE_KINDS[phrase])
                use[phrase] = target["id"] if target is not None else OWN
        record["use"] = use
        data[device_id] = record
    if renamed:
        buttons.save(items)
    save(data)
    _set_meta(USE_KEY, "1")


def for_device(device_id):
    return load().get(str(device_id)) or blank()


def update(device_id, **fields):
    data = load()
    record = data.get(str(device_id)) or blank()
    record.update(fields)
    data[str(device_id)] = record
    save(data)
    return record


def forget(device_id):
    """A device removed takes its choices and its own settings with it; phrases that followed it use their own."""
    import buttons
    for b in buttons.of_device(device_id):
        buttons.remove(b["id"])
    data = load()
    data.pop(str(device_id), None)
    for record in data.values():
        for phrase, value in record["use"].items():
            if value == "@" + str(device_id):
                record["use"][phrase] = OWN
    save(data)


def name_of(device_id):
    """The device's name as voice's table has it, or 'Device'."""
    return dict(_heard()).get(str(device_id)) or t("Device")


def own_name(device_name, phrase):
    """What a device's own settings for a phrase are called in the console: "Sonos: Music like"."""
    return t("{device}: {phrase}", device=device_name, phrase=t(dict(PHRASES).get(phrase, phrase)))


def rename_own(device_id):
    """After a device is renamed: its own settings take the new name."""
    import buttons
    record = for_device(device_id)
    items = buttons.load()
    for b in items:
        if b.get("device") == str(device_id):
            phrase = next((ph for ph, bid in record["buttons"].items() if bid == b["id"]), None)
            if phrase:
                b["name"] = own_name(name_of(device_id), phrase)
    buttons.save(items)


def use_of(device_id, phrase):
    """What a phrase uses on a device: OWN, a playlist's id, or "@<device id>"; one that's gone reads as OWN."""
    import buttons
    value = for_device(device_id)["use"].get(phrase) or OWN
    if value == OWN:
        return OWN
    if value.startswith("@"):
        other = value[1:]
        known = other in load() or other in dict(_heard())
        return value if known and other != str(device_id) else OWN
    b = buttons.get(value)
    return value if b is not None and not b.get("device") else OWN


def own_for(device_id, phrase):
    """A device's Own Settings for a phrase, made from how 24bit7 ships the phrase's kind the first time it's needed."""
    import buttons
    data = load()
    record = data.get(str(device_id)) or blank()
    b = buttons.get(record["buttons"].get(phrase) or "")
    if b is not None and b.get("device") == str(device_id):
        return b
    made = buttons.blank(own_name(name_of(device_id), phrase), PHRASE_KINDS[phrase])
    made["device"] = str(device_id)
    made["settings"] = buttons.shipped_settings(PHRASE_KINDS[phrase])
    items = buttons.load()
    items.append(made)
    buttons.save(items)
    record["buttons"][phrase] = made["id"]
    data[str(device_id)] = record
    save(data)
    return buttons.get(made["id"])


def reset_own(device_id, phrase):
    """Reset to Default: a device's Own Settings for a phrase back to how 24bit7 ships them. Returns the playlist."""
    import buttons
    own = own_for(device_id, phrase)
    kind = PHRASE_KINDS[phrase]
    fresh = buttons.blank(own["name"], kind)
    items = buttons.load()
    for b in items:
        if b["id"] == own["id"]:
            for key in ("kind", "filters", "main_filter", "stack", "configs", "mix", "subtitle"):
                b[key] = fresh[key]
            b["settings"] = buttons.shipped_settings(kind)
    buttons.save(items)
    return buttons.get(own["id"])


def followers(device_id, phrase):
    """[device ids] whose phrase uses this device's settings."""
    return [d for d, record in load().items() if record["use"].get(phrase) == "@" + str(device_id)]


def can_follow(device_id, phrase, other):
    """
    Whether a phrase may use another device's settings (no chains, Ben, 2 Dec 2026): the other device's phrase
    is on its Own Settings, and nothing follows this device's.
    """
    other, device_id = str(other), str(device_id)
    if other == device_id or followers(device_id, phrase):
        return False
    return use_of(other, phrase) == OWN


def set_use(device_id, phrase, value):
    """What a phrase uses: OWN, a playlist's id (not a device's, not Radio), or "@<device id>". False if refused."""
    import buttons
    if phrase not in PHRASE_KINDS:
        return False
    if value != OWN:
        if value.startswith("@"):
            if not can_follow(device_id, phrase, value[1:]):
                return False
        else:
            b = buttons.get(value)
            if b is None or b.get("device") or buttons.is_radio(b):
                return False
    data = load()
    record = data.get(str(device_id)) or blank()
    record["use"][phrase] = value
    data[str(device_id)] = record
    save(data)
    return True


def rows(device_id):
    """The Devices box's rows: [(phrase, label, use, what it shows)]: "Own Settings", a playlist's name, "Sonos settings"."""
    import buttons
    out = []
    for phrase, label in PHRASES:
        use = use_of(device_id, phrase)
        if use == OWN:
            shown = t("Own Settings")
        elif use.startswith("@"):
            shown = t("{device} settings", device=name_of(use[1:]))
        else:
            shown = buttons.get(use)["name"]
        out.append((phrase, label, use, shown))
    return out


def playlist_for(device_id, phrase):
    """
    The playlist a voice phrase runs on a device: its Own Settings, the playlist it uses, or the other device's
    Own Settings. With no device, or one voice has never heard, the standard playlist of the phrase's kind.
    """
    import buttons
    phrase = INTENT_PHRASES.get(phrase, phrase)
    kind = PHRASE_KINDS.get(phrase)
    if kind is None:
        return None
    if not device_id or (str(device_id) not in load() and str(device_id) not in dict(_heard())):
        return buttons.standard(kind)   # nothing to say which device: never make settings for a stranger
    use = use_of(device_id, phrase)
    if use == OWN:
        return own_for(device_id, phrase)
    if use.startswith("@"):
        return own_for(use[1:], phrase)
    return buttons.get(use)


def used_by(button_id):
    """[device ids] with a phrase using this playlist."""
    return [device_id for device_id, record in load().items() if button_id in record["use"].values()]


def uses_of(button_id):
    """[(device id, phrase)] of every phrase that uses this playlist."""
    return [(device_id, phrase) for device_id, record in load().items()
            for phrase, value in record["use"].items() if value == button_id]


def used_line(button_id):
    """For a playlist's page: "Used by Sonos for "Music like"." or ""."""
    uses = uses_of(button_id)
    if not uses:
        return ""
    labels = dict(PHRASES)
    return t("Used by {uses}.", uses=", ".join(t("{device} for \"{phrase}\"", device=name_of(d), phrase=t(labels[ph]))
                                               for d, ph in uses))


def going_line(button_id):
    """For the Delete question: ' Echo Dot's "Music like" goes back to its Own Settings.' or ""."""
    uses = uses_of(button_id)
    if not uses:
        return ""
    labels = dict(PHRASES)
    named = ", ".join(t("{device}'s \"{phrase}\"", device=name_of(d), phrase=t(labels[ph])) for d, ph in uses)
    if len(uses) == 1:
        return " " + t("{uses} goes back to its Own Settings.", uses=named)
    return " " + t("{uses} go back to their Own Settings.", uses=named)
