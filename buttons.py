"""
24bit7 - playlists (buttons, in the code).

A playlist on the Play tab is a whole recipe: a kind of build (Artist Matching, Track
Matching, Artist's Top Tracks or AI Playlist), that kind's settings as .env strings (its
sources and its playlist settings, Drift, Deep Cuts, Non-stop and the rest), the filters
ticked for it, an optional keyboard shortcut, and whether it's shown on the Play tab. The
engine runs one by laying its settings over .env (engine.use_profile) under its filters.
Voice commands run the playlist a device names for the phrase (devices.py), Non-stop tops
a playlist up with the Non-stop settings of the playlist that built it, and a playlist's
shortcut runs it from the keyboard.

Playlists are kept as JSON in the database's meta table, in the order shown. The first load
with none makes the standard four from .env, so day one changes nothing, then Artist + Guests. An
Alexa device with settings of its own gets a playlist for each kind whose values differ from
the main ones ("Kitchen Echo Similar Tracks"), kept off the Play tab, which that device's
phrases run. Filters that applied to all devices or to Windows (Main) are ticked on the
standard playlists; a filter that applied to one device only is ticked nowhere, and the
console says so once.
"""

import json
import os
import uuid

from i18n import N_, t, tn

import engine

META_KEY = "buttons"
MAIN_FILTER = "main"   # filters.MAIN: in a config's list of filters, it uses the Main Filter

KINDS = [("artists", N_("Similar Artists")), ("tracks", N_("Similar Tracks")),
         ("top", N_("Artist's Top Tracks")), ("vibe", N_("AI Playlist"))]
KIND_NAMES = dict(KINDS)   # the standard playlists' names, as they always were
# What each kind of build is called on a playlist's page and in the New Playlist window
KIND_LABELS = {"artists": N_("Artist Matching"), "tracks": N_("Track Matching"),
               "top": N_("Artist's Top Tracks"), "vibe": N_("AI Playlist")}
TEMPLATE = "template"   # New Playlist's "from": the kind's shipped defaults rather than one of your playlists
# What a plain playlist's mix looks like. Combine is always a shuffle since 1 Dec 2026 (see tidy_mix); the mix
# still says which config Drift runs from and which Non-stop carries on as.


def mix_default():
    return {"combine": "shuffle", "pattern": [], "drift_from": 0, "continue_as": 0}


# The ready-made playlists, offered as templates and made at the upgrade: each starts from the standard
# playlist of its kind(s) with these settings laid on top. Artist + Guests: the artist's top tracks, two at a
# time, with one track from a close similar artist between them (Ben, 30 Oct 2026, listening to Zero 7).
READY_MADE = [
    {"key": "headliner", "name": N_("Artist + Guests"), "kind": "top", "settings": {"TOP_TRACKS_COUNT": "12"},
     "configs": [("artists", {"SIMILAR_ARTIST_LIMIT": "5", "SIMILAR_ARTIST_TRACK_COUNT": "6", "TRACKS_PER_ARTIST_PICK": "1"})],
     "mix": {"combine": "alternate", "pattern": [2, 1], "drift_from": 1, "continue_as": 0}},
    {"key": "inner_circle", "name": N_("Consensus"), "kind": "artists",
     "settings": {"INNER_CIRCLE_ARTISTS": "1", "INNER_CIRCLE_ARTISTS_SIZE": "3", "INNER_CIRCLE_ARTISTS_AGREE": "2"},
     "configs": [], "mix": None},
    # The two other ways to take an artist's top tracks, shipped under Artist's Top Tracks (Ben, 2 Nov 2026)
    {"key": "top10_first", "name": N_("Top 10, Best First"), "kind": "top",
     "settings": {"TOP_TRACKS_COUNT": "10", "TOP_TRACKS_ORDER": "popular"}, "configs": [], "mix": None},
    {"key": "top10_last", "name": N_("Top 10, Best Last"), "kind": "top",
     "settings": {"TOP_TRACKS_COUNT": "10", "TOP_TRACKS_ORDER": "reverse"}, "configs": [], "mix": None},
    # Radio (Ben, 6 Nov 2026): a playlist of its own kind, so it drags, deletes, comes from a template and back
    # with Restore like the others. Its settings start from the standard Similar Artists playlist's.
    {"key": "radio", "name": N_("Radio"), "kind": "radio", "settings": {}, "configs": [], "mix": None},
]

# Ready-mades 24bit7 no longer ships (1 Dec 2026): not made on a fresh install, not restored, not offered as a
# template. Artist + Guests wove two hosts to one guest; with a playlist a stack of sources shuffled together it
# was judged not required (Ben), and from 2 Dec 2026 it's taken out of set-ups that have it (_drop_retired). The
# recipe stays, as a playlist saved in the dev build of 30 Oct 2026 is still read through it (tidy), and the
# tests' fake world still makes it as its playlist of two sources (conftest empties RETIRED).
RETIRED = {"headliner"}

# Radio: no configs, no Mix, no children, and no voice phrase (each needs a seed). It builds rounds by Consensus
# over a lane's pillars (radio.py), reading these Artist Matching settings, laid over .env as any playlist's are.
RADIO = "radio"
RADIO_LABEL = N_("Radio")
RADIO_KEYS = ["SIMILAR_SOURCES", "SIMILAR_MIN_AGREEMENT", "LISTENBRAINZ_ALGORITHM", "TRACKS_PER_ARTIST_POOL",
              "TRACKS_PER_ARTIST_PICK", "SKIP_PLAYED_ARTISTS", "SKIP_PLAYED_ARTISTS_DAYS", "AI_MODERATOR_ARTISTS",
              "DEEP_CUTS_ARTISTS", "DEEP_CUTS_ARTISTS_SHARE", "ADAPTIVE_ARTISTS",
              "MATCH_TEMPO_ARTISTS"]   # Match Tempo on Radio (1 Dec 2026): Off unless set on Radio's own page
RADIO_GROUP = "artists"   # whose keys those are, for Simple's layer and the More Options switches
RADIO_ADOPTED_KEY = "radio_playlist"   # meta: Radio has been made a playlist once (the 1.31.0 upgrade, or a fresh install)


def is_radio(button):
    return bool(button) and button.get("kind") == RADIO


def keys_of(kind):
    """The settings a playlist of this kind keeps: its kind's keys, or Radio's."""
    return RADIO_KEYS if kind == RADIO else KIND_KEYS.get(kind, [])


def label_of(kind):
    """What a kind is called on a page and in the console: Artist Matching, Radio..."""
    return RADIO_LABEL if kind == RADIO else KIND_LABELS.get(kind, "")

# How the playlists are arranged as 24bit7 ships them (Ben, 2 Nov 2026): three buttons, two with menus.
# Similar Artists, titled Artist Matching in its menu, over the standard Similar Tracks (named Track
# Matching), Consensus and Artist + Guests; Artist's Top Tracks, set to fifteen tracks in random order
# whatever the user had (only those two settings; the rest stays theirs), titled Top 15, Random, over
# Top 10, Best First and Top 10, Best Last; AI Playlist alone. The upgrade lays this on (arrange_shipped),
# and Restore Default Playlists puts back whatever of it has gone (restore_standard).
SHIPPED_TITLES = {"artists": N_("Artist Matching"), "top": N_("Top 15, Random")}
SHIPPED_TOP = {"TOP_TRACKS_COUNT": "15", "TOP_TRACKS_ORDER": "random"}
SHIPPED_TRACKS_NAME = N_("Track Matching")
SHIPPED_UNDER = {"artists": ["standard:tracks", "inner_circle"], "top": ["top10_first", "top10_last"]}

# The settings each kind carries. Every key under Settings > Sources and Playlist
# belongs to one kind, or stays in .env for every build (GLOBAL_KEYS); tests check that.
_EACH = ["IF_ALL_ELSE_FAILS_{G}", "IF_ALL_ELSE_FAILS_{G}_MODE", "IF_ALL_ELSE_FAILS_{G}_PATH",
         "IF_ALL_ELSE_FAILS_{G}_PLAYLIST", "IF_ALL_ELSE_FAILS_{G}_PLAYLIST_NAME",
         "SKIP_PLAYED_{G}", "SKIP_PLAYED_{G}_DAYS", "SKIP_LONG_CLOSERS_{G}", "LONG_CLOSER_MINUTES_{G}",
         "NONSTOP_{G}", "NONSTOP_{G}_RESEED", "NONSTOP_{G}_MODE", "RUN_AFTER_{G}", "RUN_AFTER_{G}_PATH"]
_DRIFT = ["DRIFT_{G}", "DRIFT_{G}_USING", "DRIFT_{G}_ROUNDS", "DRIFT_{G}_FROM", "DRIFT_{G}_MODERATOR",
          "DRIFT_{G}_SOURCES_MODE", "DRIFT_{G}_ARTIST_SOURCES", "DRIFT_{G}_ARTIST_AGREE",
          "DRIFT_{G}_TRACK_SOURCES", "DRIFT_{G}_TRACK_AGREE", "DEEP_CUTS_{G}", "DEEP_CUTS_{G}_SHARE"]
_OWN = {
    "artists": ["SIMILAR_SOURCES", "SIMILAR_MIN_AGREEMENT", "LISTENBRAINZ_ALGORITHM", "AI_MODERATOR_ARTISTS",
                "SIMILAR_ARTIST_TRACK_COUNT", "SIMILAR_ARTIST_TRACK_LIMIT", "SIMILAR_ARTIST_LIMIT",
                "TRACKS_PER_ARTIST_POOL", "TRACKS_PER_ARTIST_PICK", "NONSTOP_ARTISTS_USING", "MATCH_TEMPO_ARTISTS",
                "ADAPTIVE_ARTISTS", "SAME_GENRE_ARTISTS", *engine.PLAYING_NOW_ARTIST_FIGURES,
                "PN_SIMILAR_ARTIST_TRACK_LIMIT",
                "INNER_CIRCLE_ARTISTS", "INNER_CIRCLE_ARTISTS_SIZE", "INNER_CIRCLE_ARTISTS_AGREE",
                "INNER_CIRCLE_ARTISTS_FALLBACK", "INNER_CIRCLE_ARTISTS_FALLBACK_MIN"],
    "tracks": ["SIMILAR_TRACK_SOURCES", "SIMILAR_TRACK_MIN_AGREEMENT", "LISTENBRAINZ_TRACK_ALGORITHM",
               "AI_MODERATOR_TRACKS", "SIMILAR_TRACK_COUNT", "SIMILAR_TRACK_PER_ARTIST", "SIMILAR_TRACK_ORDER",
               "SIMILAR_TRACK_VARIETY", "NONSTOP_TRACKS_USING", "MATCH_TEMPO_TRACKS", "SAME_GENRE_TRACKS",
               *engine.PLAYING_NOW_TRACK_FIGURES,
               "INNER_CIRCLE_TRACKS", "INNER_CIRCLE_TRACKS_SIZE", "INNER_CIRCLE_TRACKS_AGREE",
               "INNER_CIRCLE_TRACKS_FALLBACK", "INNER_CIRCLE_TRACKS_FALLBACK_MIN"],
    "top": ["TOP_TRACK_SOURCES", "TOP_TRACKS_COUNT", "TOP_TRACKS_ORDER", "ADAPTIVE_TOP", "NONSTOP_TOP_USING",
            "NONSTOP_TOP_REST", "NONSTOP_TOP_REST_COUNT"],
    "vibe": ["VIBE_TRACK_COUNT", "VIBE_PER_ARTIST", "AI_MODERATOR_VIBE", "NONSTOP_VIBE_WITH"],
}
KIND_KEYS = {kind: _OWN[kind] + [k.format(G=kind.upper()) for k in _EACH + (_DRIFT if kind != "top" else [])]
             for kind, _ in KINDS}
# Older single settings that every kind started from, and one that covers every kind: not a button's
GLOBAL_KEYS = ["AI_MODERATOR", "NONSTOP", "NONSTOP_USING", "NONSTOP_RESEED", "NONSTOP_VIBE",
               "SKIP_LONG_CLOSERS", "LONG_CLOSER_MINUTES", "FALLBACK_SPOKEN"]

# What a blank slate says when something tries to build it (the Play tab, a shortcut, a voice command)
NO_CONFIG_YET = N_("{name} has no config yet. Add one on its page under Settings > Playlists.")

# Which engine build each kind runs
BUILDERS = {"artists": "create_similar_playlist", "tracks": "create_similar_tracks_playlist",
            "top": "play_top_n", "vibe": "create_vibe_playlist"}


def blank(name, kind):
    """
    A playlist: its first config is its own kind and settings; "configs" holds any further ones
    ({"kind", "settings"}), and "mix" says how they come together (see mix_default). kind None
    is a blank slate (New under the Play tab's +): no config yet, so nothing to build until one
    is added on its page; the first config added becomes its own.
    """
    return {"id": uuid.uuid4().hex[:8], "name": name, "kind": kind, "settings": {},
            "filters": [MAIN_FILTER],      # it uses the Main Filter until it's given ticks of its own (20 Nov 2026)
            "main_filter": "1",            # its lists of filters are in that form: one saved before has no mark
            "stack": "1",                  # a source stack (1 Dec 2026): one set of filters, shuffled; one before has no mark
            "shortcut": "", "standard": "", "shown": True, "configs": [], "mix": mix_default(),
            "parent": "", "default": "",   # nested under another playlist; a parent's default child (see nest)
            "subtitle": "",                # Title in Menu: how its row reads in a menu (a parent's own row, or a child's)
            "made": "",                    # the ready-made recipe it was made as (READY_MADE key), if any
            "device": "",                  # the Alexa device whose phrase it is: off the Play tab, in the Devices box
            "copied_from": "",             # from Copy Settings From (3 Nov to 2 Dec 2026): kept in old data, unused
            "lane": ""}                    # Radio: the lane it plays; blank, the last lane played


def tidy(item):
    if "kind" in item and item.get("kind") is None:
        kind = None   # a blank slate, saved as it was made
    elif item.get("kind") == RADIO:
        kind = RADIO
    else:
        kind = item.get("kind") if item.get("kind") in KIND_NAMES else "artists"
    out = blank(str(item.get("name") or t("Button")), kind)
    out["filters"] = []   # a saved playlist says its own; only a new one starts on the Main Filter
    out.update({k: v for k, v in item.items() if k in out})
    out["main_filter"] = "1" if item.get("main_filter") else ""
    out["stack"] = "1" if item.get("stack") else ""
    settings = {str(k): str(v) for k, v in (item.get("settings") or {}).items()}
    first_filters = [str(f) for f in (out.get("filters") or [])]
    out["configs"] = [{"kind": c["kind"], "settings": {str(k): str(v) for k, v in (c.get("settings") or {}).items()
                                                        if k in KIND_KEYS[c["kind"]]},
                       # 2 Nov 2026: filters belong to each config; a config saved before that takes the playlist's
                       "filters": [str(f) for f in c["filters"]] if isinstance(c.get("filters"), list) else list(first_filters)}
                      for c in (out.get("configs") or []) if isinstance(c, dict) and c.get("kind") in KIND_NAMES]
    if kind is None and out["configs"]:   # a blank slate carries no configs: the first is its own
        first = out["configs"].pop(0)
        kind, settings = first["kind"], first["settings"]
        out["kind"], out["filters"] = kind, list(first["filters"])
    if kind == "top" and settings.get("TOP_GUESTS") == "third" and not out["configs"]:
        # Artist + Guests as the dev build of 30 Oct 2026 kept it (a Guests setting): now top tracks + artist matching
        recipe = next(r for r in READY_MADE if r["key"] == "headliner")
        env = _env_values()
        out["configs"] = [{"kind": k, "settings": dict(settings_from(env.get, k), **extra), "filters": list(first_filters)}
                          for k, extra in recipe["configs"]]
        out["mix"] = dict(recipe["mix"])
    out["settings"] = {k: v for k, v in settings.items() if k in keys_of(kind)}
    out["filters"] = [str(f) for f in (out.get("filters") or [])]
    out["lane"] = str(out.get("lane") or "") if kind == RADIO else ""
    if kind == RADIO:   # no further configs, no Mix
        out["configs"] = []
    out["shown"] = bool(out.get("shown", True))
    out["parent"] = str(out.get("parent") or "")
    out["default"] = str(out.get("default") or "")
    out["subtitle"] = str(out.get("subtitle") or "").strip()
    out["made"] = str(out.get("made") or "")
    out["device"] = str(out.get("device") or "")
    out["copied_from"] = str(out.get("copied_from") or "")   # a device's own: the playlist it was copied from (3 Nov 2026)
    out["mix"] = tidy_mix(out.get("mix"), len(out["configs"]) + (0 if kind is None else 1))
    return out


def tidy_mix(mix, count):
    """A playlist's mix as stored, made whole for `count` configs: a pattern entry per config, indexes in range."""
    mix = dict(mix_default(), **(mix if isinstance(mix, dict) else {}))
    # 1 Dec 2026: a playlist is a stack of sources, shuffled together with nothing twice. Combine and Pattern went
    # with Artist + Guests, the one playlist that wove its configs; whatever was saved reads as a shuffle.
    out = {"combine": "shuffle", "pattern": [1] * max(0, count)}
    for key in ("drift_from", "continue_as"):
        try:
            n = int(mix.get(key, 0))
        except (TypeError, ValueError):
            n = 0
        out[key] = n if 0 <= n < count else 0
    return out


def configs(button):
    """
    A playlist's configs in order, each {"kind", "settings", "filters"}: its own kind, settings and
    filters first, then any added under it. A blank slate has none. Filters are each config's own
    (2 Nov 2026): the hosts in Artist + Guests can come from the whole library while the guests are stereo only.
    """
    if button.get("kind") is None or button.get("kind") == RADIO:   # Radio has settings, not configs
        return []
    first = {"kind": button["kind"], "settings": button.get("settings") or {}, "filters": list(button.get("filters") or [])}
    return [first] + [dict(c, filters=list(c.get("filters") or [])) for c in (button.get("configs") or [])]


def uses_main(cfg):
    """Whether a config (or a Radio playlist) uses the Main Filter, as against ticks of its own."""
    return MAIN_FILTER in (cfg.get("filters") or [])


def own_filters(cfg):
    """A config's own ticks: what it runs under on its own, and what waits while it uses the Main Filter."""
    return [i for i in (cfg.get("filters") or []) if i != MAIN_FILTER]


def filter_ids(cfg, extra=()):
    """
    The ids of the filters a config (or a Radio playlist) builds under: the Main Filter's, or its own ticks.
    extra: more ids a track must pass too (a Non-stop top-up's: the playlist that built the music).
    """
    import filters as filter_store
    ids = filter_store.resolve(cfg.get("filters") or [])
    return ids + [str(i) for i in extra if str(i) not in ids]


def set_use_main(button_id, yes, index=0):
    """
    Use Main Filter, Yes or No, for one of a playlist's configs. No starts as a copy of the Main Filter, so
    nothing changes until something is unticked; Yes keeps the ticks in the list, in case of a change of mind.
    """
    import filters as filter_store
    target = get(button_id)
    if target is None:
        return
    cfgs = [{"filters": target.get("filters") or []}] if is_radio(target) else configs(target)
    if not 0 <= index < len(cfgs):
        return
    ticks = own_filters(cfgs[index])
    if yes:
        set_filters(button_id, [MAIN_FILTER] + ticks, index)
    elif uses_main(cfgs[index]):
        set_filters(button_id, ticks or filter_store.main_ids(), index)


# --- One set of filters for the whole stack (Ben, 1 Dec 2026: "This isn't a config stack, it's a source stack",
# then "Yes, whole stack") ---------------------------------------------------------------------------
# A playlist's sources each keep their own Kind, Source and Playlist Selection. Everything else is the playlist's:
# each family below is a switch and the values that go with it, kept under every config's own kind's keys
# (MATCH_TEMPO_ARTISTS, MATCH_TEMPO_TRACKS) so a config still builds from its own settings alone. set_whole
# writes a family to every config that has it; sync_stack makes a playlist from before agree with itself.
# "first": the first config's was the rule at build time until then (Deep Cuts off when it had none), so a
# playlist from before keeps building the same. From here on a family is its owner's (stack_owner).
# "on": each config ran its own until now, so the first config with it switched on gives it to the rest.
STACK_FAMILIES = [
    ("SKIP_PLAYED_{G}", ["SKIP_PLAYED_{G}_DAYS"], "first"),
    ("SKIP_LONG_CLOSERS_{G}", ["LONG_CLOSER_MINUTES_{G}"], "first"),
    ("IF_ALL_ELSE_FAILS_{G}", ["IF_ALL_ELSE_FAILS_{G}_MODE", "IF_ALL_ELSE_FAILS_{G}_PATH", "IF_ALL_ELSE_FAILS_{G}_PLAYLIST",
                               "IF_ALL_ELSE_FAILS_{G}_PLAYLIST_NAME"], "first"),
    ("RUN_AFTER_{G}", ["RUN_AFTER_{G}_PATH"], "first"),
    ("DEEP_CUTS_{G}", ["DEEP_CUTS_{G}_SHARE"], "first"),
    ("MATCH_TEMPO_{G}", [], "on"),
    ("SAME_GENRE_{G}", [], "on"),   # Same Genre (3 Dec 2026): off, genre or family
    ("ADAPTIVE_{G}", [], "on"),
    ("INNER_CIRCLE_{G}", ["INNER_CIRCLE_{G}_SIZE", "INNER_CIRCLE_{G}_AGREE", "INNER_CIRCLE_{G}_FALLBACK",
                          "INNER_CIRCLE_{G}_FALLBACK_MIN"], "on"),
    ("AI_MODERATOR_{G}", [], "on"),
    ("SIMILAR_TRACK_VARIETY", [], "on"),   # Track Matching only; a filter you add since 2 Dec 2026
]
STACK_OFF = ("", "0", "off", "no", "false")


def _is_on(value):
    return str(value if value is not None else "").strip().lower() not in STACK_OFF


def _donor(cfgs, switch, rule):
    """The config a family's values come from, or None when no config of the playlist has it."""
    having = [c for c in cfgs if switch.format(G=c["kind"].upper()) in KIND_KEYS[c["kind"]]]
    if not having:
        return None
    if rule == "first":
        return having[0] if having[0] is cfgs[0] else None   # the first config has none: off for the rest, as it was
    return next((c for c in having if _is_on(c["settings"].get(switch.format(G=c["kind"].upper())))), having[0])


def whole_values(button):
    """
    The playlist's one set, as {key with {G} in it: value}: each family from the config that gives it. A switch
    no config has is left out; Deep Cuts and the like read off when the first config has none.
    """
    cfgs = configs(button)
    out = {}
    for switch, others, rule in STACK_FAMILIES:
        donor = _donor(cfgs, switch, rule)
        if donor is None:
            if rule == "first" and any(switch.format(G=c["kind"].upper()) in KIND_KEYS[c["kind"]] for c in cfgs):
                out[switch] = "off" if switch.startswith("DEEP_CUTS") else "0"
            continue
        g = donor["kind"].upper()
        for tmpl in [switch] + others:
            if tmpl.format(G=g) in donor["settings"]:
                out[tmpl] = donor["settings"][tmpl.format(G=g)]
    return out


def _lay_whole(b, values):
    """Writes {key with {G}: value} into every config of a playlist that has the key. Returns whether anything changed."""
    changed = False
    holders = [(b["kind"], b["settings"])] + [(c["kind"], c["settings"]) for c in (b.get("configs") or [])]
    for kind, settings in holders:
        for tmpl, value in values.items():
            k = tmpl.format(G=kind.upper())
            if k in KIND_KEYS.get(kind, ()) and settings.get(k) != value:
                settings[k] = value
                changed = True
    return changed


def sync_stack(b):
    """
    Makes a playlist's sources agree: the one set of filters under every config's own keys, and the first
    config's library filters for all. In place; returns whether anything changed. Radio and a blank slate
    have no stack.
    """
    if b.get("kind") is None or is_radio(b) or not b.get("configs"):
        return False
    changed = _lay_whole(b, whole_values(b))
    for c in b["configs"]:
        if list(c.get("filters") or []) != list(b.get("filters") or []):
            c["filters"] = list(b.get("filters") or [])
            changed = True
    return changed


def stack_owner(cfgs, switch):
    """
    Which of a playlist's configs a family belongs to on its page: the first whose kind has it. The page draws the
    family once, from that config, and its save is spread to the rest (spread). None when no config has it.
    """
    return next((i for i, c in enumerate(cfgs) if switch.format(G=c["kind"].upper()) in KIND_KEYS[c["kind"]]), None)


def owned_values(cfgs):
    """The playlist's one set as its page has it, {key with {G} in it: value}: each family from its owner."""
    out = {}
    for switch, others, _rule in STACK_FAMILIES:
        i = stack_owner(cfgs, switch)
        if i is None:
            continue
        g = cfgs[i]["kind"].upper()
        for tmpl in [switch] + others:
            if tmpl.format(G=g) in cfgs[i]["settings"]:
                out[tmpl] = cfgs[i]["settings"][tmpl.format(G=g)]
    return out


def not_owned(button, index):
    """
    The keys of config `index` that belong to a family another config owns. Its page builds them out of sight, so
    its save must leave them alone or it would put back what the owner's page changed.
    """
    cfgs = configs(button)
    if not 0 <= index < len(cfgs):
        return set()
    g, out = cfgs[index]["kind"].upper(), set()
    for switch, others, _rule in STACK_FAMILIES:
        owner = stack_owner(cfgs, switch)
        if owner is not None and owner != index:
            out |= {tmpl.format(G=g) for tmpl in [switch] + others}
    return out


def stack_settings(cfgs, kind):
    """The playlist's one set as `kind`'s own keys, for a config of a stack at build time."""
    return {tmpl.format(G=kind.upper()): value for tmpl, value in owned_values(cfgs).items()
            if tmpl.format(G=kind.upper()) in KIND_KEYS[kind]}


def spread(button_id):
    """A page of the playlist saved: each family goes from its owner to every other source that has it. Returns the playlist."""
    items = load()
    for b in items:
        if b["id"] == button_id and b.get("kind") is not None and not is_radio(b) and b.get("configs"):
            _lay_whole(b, owned_values(configs(b)))
    save(items)
    return get(button_id)


def set_whole(button_id, values):
    """
    The playlist's filters as its page saves them: {key with {G} in it: value}, written to every source that has
    the key ("MATCH_TEMPO_{G}": "strict" goes to its Artist Matching and Track Matching sources and passes its
    Top Tracks by). Returns the playlist.
    """
    items = load()
    for b in items:
        if b["id"] == button_id and b.get("kind") is not None and not is_radio(b):
            _lay_whole(b, {str(k): str(v) for k, v in values.items()})
    save(items)
    return get(button_id)


def set_stack_filters(button_id, ids):
    """The library filters the whole playlist builds under: the Main Filter's mark, or its own ticks, for every source."""
    items = load()
    for b in items:
        if b["id"] == button_id:
            b["filters"] = [str(i) for i in ids]
            for c in b.get("configs") or []:
                c["filters"] = [str(i) for i in ids]
    save(items)
    return get(button_id)


def follows_seed(button):
    """
    Whether the Play tab's Seed (Current Track or Playing Now) applies to a playlist: when its first
    config is Artist Matching or Track Matching. One rule for the button's teal, the menu rows' and the
    build itself (2 Nov 2026: Artist + Guests has a matching config second, so it lit but never followed).
    """
    cfgs = configs(button)
    return bool(cfgs) and cfgs[0]["kind"] in ("artists", "tracks")


def has_drift(kind):
    """Whether a kind has Drift at all (Artist's Top Tracks hasn't)."""
    return kind != "top"


def continue_as(button):
    """
    The config Non-stop carries on as, playlist-shaped: the playlist with that config's kind and
    settings as its own and no further configs. A plain playlist comes back as itself.
    """
    cfgs = configs(button)
    if len(cfgs) <= 1:   # a plain playlist, or a blank slate
        return button
    i = (button.get("mix") or {}).get("continue_as", 0)
    cfg = cfgs[i] if 0 <= i < len(cfgs) else cfgs[0]
    return dict(button, kind=cfg["kind"], settings=dict(cfg["settings"]), filters=list(cfg.get("filters") or []),
                configs=[], mix=mix_default())


# Where each kind keeps its source or sources. Blank ("") is a source still to be chosen (Ben, 2 Dec 2026: Kind
# and Source start blank, and the Source list follows the Kind); a build of one says so and uses the fallback.
SOURCE_KEYS = {"artists": "SIMILAR_SOURCES", "tracks": "SIMILAR_TRACK_SOURCES", "top": "TOP_TRACK_SOURCES"}


def source_chosen(cfg):
    """False while a config's source is still blank: the page then asks for one before Playlist Selection."""
    key = SOURCE_KEYS.get(cfg.get("kind"))
    return key is None or str(cfg.get("settings", {}).get(key, "x")).strip() != ""


def add_config(button_id, kind, blank_source=False):
    """
    Another config under a playlist, starting from the standard playlist of its kind. Returns the playlist.
    blank_source: its source starts blank, to be chosen (a new source from the page, 2 Dec 2026).
    """
    items = load()
    b = next(x for x in items if x["id"] == button_id)
    if is_radio(b) or kind not in KIND_NAMES:   # Radio has no configs
        return b
    base = standard(kind)
    settings = dict(base["settings"]) if base else template_settings(kind)
    if blank_source and kind in SOURCE_KEYS:
        settings[SOURCE_KEYS[kind]] = ""
    if b.get("kind") is None:   # a blank slate: its first config is its own
        b["kind"], b["settings"], b["configs"], b["mix"] = kind, settings, [], mix_default()
        save(items)
        return get(button_id)
    b["configs"].append({"kind": kind, "settings": settings, "filters": list(b.get("filters") or [])})
    sync_stack(b)   # the new source takes the playlist's one set of filters
    cfgs = configs(b)
    if not has_drift(cfgs[b["mix"]["drift_from"]]["kind"]) and has_drift(kind):
        b["mix"]["drift_from"] = len(cfgs) - 1   # the first config with Drift gets it
    save(items)
    return get(button_id)


def remove_config(button_id, index):
    """
    Takes config `index` off a playlist. Index 0 is the playlist's own: the next config moves up
    into its place, or with none left the playlist is a blank slate again. A standard playlist's
    own can go too, and it's then an ordinary playlist (2 Dec 2026).
    """
    items = load()
    b = next(x for x in items if x["id"] == button_id)
    if not 0 <= index < len(configs(b)):
        return get(button_id)
    if index == 0:
        b["standard"] = ""   # its own source gone: an ordinary playlist now (2 Dec 2026: nothing is locked)
        if b["configs"]:
            first = b["configs"].pop(0)
            b["kind"], b["settings"], b["filters"] = first["kind"], first["settings"], list(first.get("filters") or [])
        else:
            b["kind"], b["settings"] = None, {}
    else:
        del b["configs"][index - 1]
    mix = b["mix"]
    for key in ("drift_from", "continue_as"):
        if mix[key] == index:
            mix[key] = 0
        elif mix[key] > index:
            mix[key] -= 1
    if index < len(mix["pattern"]):
        del mix["pattern"][index]
    save(items)
    return get(button_id)


def set_config_settings(button_id, index, settings):
    """One config's settings (index 0 is the playlist's own), kept to its kind's keys."""
    if index == 0:
        return set_settings(button_id, settings)
    items = load()
    for b in items:
        if b["id"] == button_id and 1 <= index <= len(b["configs"]):
            cfg = b["configs"][index - 1]
            cfg["settings"] = {k: str(v) for k, v in settings.items() if k in KIND_KEYS[cfg["kind"]]}
    save(items)


def set_config_kind(button_id, index, kind, source=None):
    """
    Changes a config's kind (index 0 is the playlist's own): its settings start again from the
    standard playlist of the new kind, or the kind's shipped defaults. A standard playlist's own
    kind changes too, and it's then an ordinary playlist. source: what its source becomes ("" for
    blank, to be chosen; 2 Dec 2026),
    else the standard's. The playlist's one set of filters stays (sync_stack). Returns the playlist.
    """
    items = load()
    b = next(x for x in items if x["id"] == button_id)
    if kind not in KIND_NAMES or is_radio(b):
        return b
    if index == 0:
        b["standard"] = ""   # a standard playlist whose Kind changes is an ordinary one (Ben, 2 Dec 2026): voice
                             # runs devices' Own Settings now, and .env no longer mirrors it
    base = standard(kind)
    settings = dict(base["settings"]) if base and base["id"] != button_id else template_settings(kind)
    if source is not None and kind in SOURCE_KEYS:
        settings[SOURCE_KEYS[kind]] = source
    whole = whole_values(b) if b.get("configs") else None   # the playlist's filters before the change
    if index == 0:
        b["kind"], b["settings"] = kind, settings
    elif 1 <= index <= len(b["configs"]):
        b["configs"][index - 1] = {"kind": kind, "settings": settings,
                                   "filters": list(b["configs"][index - 1].get("filters") or b.get("filters") or [])}
    else:
        return b
    if whole is not None:   # the playlist's filters as they were, not the new kind's standard's
        _lay_whole(b, whole)
        sync_stack(b)
    cfgs = configs(b)
    if not has_drift(cfgs[b["mix"]["drift_from"]]["kind"]):   # Drift can't come from Artist's Top Tracks
        b["mix"]["drift_from"] = next((i for i, c in enumerate(cfgs) if has_drift(c["kind"])), 0)
    save(items)
    return get(button_id)


def add_from_choice(choice):
    """
    The Add a Playlist window's answer: ("existing", id) ticks a playlist back onto the Play tab;
    ("copy", id) copies one that's on it; ("template", key) adds the template (a kind's shipped defaults, or Artist + Guests or Consensus)
    under its own name, ticked; ("new", None) adds a blank slate called New Playlist, ticked, with
    no config until its page adds one. Returns (the playlist, whether it's new and wants its page).
    """
    how, what = choice
    if how in ("existing", "copy"):   # a copy, Name 2, right after it (every playlist is on the Play tab, 2 Nov 2026)
        return duplicate(what), False
    if how == "template":
        recipe = next((r for r in READY_MADE if r["key"] == what), None)
        if recipe is not None:
            return add(unique_name(t(recipe["name"])), recipe["kind"], f"{TEMPLATE}:{what}"), False
        kind = what if what in KIND_NAMES else "artists"
        return add(unique_name(t(KIND_LABELS[kind])), kind, TEMPLATE), False
    return add(unique_name(t("New Playlist")), None), True


def set_mix(button_id, **fields):
    """How a playlist's configs come together: combine, pattern, drift_from, continue_as."""
    items = load()
    for b in items:
        if b["id"] == button_id:
            b["mix"] = tidy_mix(dict(b["mix"], **fields), len(b["configs"]) + 1)
    save(items)


def _stored():
    """The saved list, or None when buttons have never been saved (the upgrade hasn't run)."""
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
    except Exception:
        return None
    if not row or row[0] is None:
        return None
    try:
        items = json.loads(row[0])
    except ValueError:
        return []
    for x in items:   # a playlist from before the source stack that wove its configs: named once, at its upgrade
        if isinstance(x, dict) and not x.get("stack") and x.get("configs") and isinstance(x.get("mix"), dict) \
                and x["mix"].get("combine") in ("alternate", "append") and x.get("id") not in _WOVEN:
            _WOVEN.append(x.get("id"))
    return [tidy(x) for x in items if isinstance(x, dict)]


_WOVEN = []   # ids of playlists read with a Combine other than Shuffle, until _adopt_stack has said so


def _adopt_stack(items):
    """
    1 Dec 2026: a playlist is a stack of sources. One saved before has no mark: its sources are made to agree
    (sync_stack) and its Combine reads as a shuffle (tidy_mix). Where that changes what it builds, the console
    says so once, by name. Marked a playlist at a time, so the playlists an older profile puts back are upgraded too.
    """
    old = [b for b in items if not b.get("stack")]
    if not old:
        return items
    changed = []
    for b in old:
        woven = b["id"] in _WOVEN
        if sync_stack(b) or woven:
            changed.append(b["name"])
        if woven:
            _WOVEN.remove(b["id"])
        b["stack"] = "1"
    if changed:
        engine.print(t("Note: {names}: a playlist's sources are shuffled together now, with one set of filters for "
                       "all of them (Settings > Playlist Settings).", names=", ".join(changed)))
    save(items)
    return items


# The shipped names before 1.30.0 (Ben, 2 Nov 2026: Inner Circle undersold a quality check, Headliner was a bit
# flat). A playlist still carrying the old shipped name takes the new one; one the user renamed is left alone.
RENAMED_SHIPPED = {"inner_circle": ("Inner Circle", N_("Consensus")), "headliner": ("Headliner", N_("Artist + Guests"))}


def _rename_shipped(items):
    changed = False
    for b in items:
        old, new = RENAMED_SHIPPED.get(b.get("made") or "", ("", ""))
        if old and b.get("name") == old:
            b["name"] = t(new)
            changed = True
    if changed:
        save(items)
    return items


def _adopt_130(items):
    """
    2 Nov 2026: a playlist is either a button (on the Play tab, on the row or in a menu) or a device's
    (the Device Playlists box). An off-the-row playlist from 1.29 that a device's phrase names becomes
    that device's; any other comes back onto the row, said once in the console.
    """
    off = [b for b in items if not b.get("shown", True) and not b.get("device")]
    if not off:
        return items
    import devices
    owners = {}
    for device_id, record in devices.load_raw().items():
        for pid in record["buttons"].values():
            if pid:
                owners.setdefault(pid, device_id)
    back = []
    for b in off:
        b["shown"] = True
        if b["id"] in owners:
            b["device"] = owners[b["id"]]
        else:
            back.append(b["name"])
    if back:
        engine.print(t("Note: {names} back on the Play tab: a playlist is either a button or a device's now "
                       "(Settings > Playlist Settings).", names=", ".join(back)))
    save(items)
    return items


def _get_meta(key):
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    except Exception:
        return None
    return row[0] if row else None


def _set_meta(key, value):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
    con.commit()


def _adopt_131(items):
    """
    6 Nov 2026: Radio is a playlist. Once, on a list from before: Radio joins the end of the row, with the
    settings and filters of the standard Similar Artists playlist (what it read until now), and each lane
    added as a button becomes a Radio playlist playing that lane, named after it. Said once in the console.
    A fresh install has Radio from the shipped arrangement instead (upgrade).
    """
    if _get_meta(RADIO_ADOPTED_KEY):
        return items
    _set_meta(RADIO_ADOPTED_KEY, "1")
    if any(is_radio(b) for b in items):
        return items
    base = next((b for b in items if b.get("standard") == "artists"), None)
    made = [ready_made_button("radio", {"artists": base})]
    try:
        import radio
        pinned = list(radio.row().get("buttons") or [])
        for lane_id in pinned:
            lane_ = radio.lane(lane_id)
            if lane_ is None:
                continue
            b = blank(unique_name_in(lane_["name"], items + made), RADIO)
            b["settings"], b["filters"], b["lane"] = dict(made[0]["settings"]), list(made[0]["filters"]), lane_["name"]
            made.append(b)
        if pinned:
            radio.set_row(buttons=[])
    except Exception as e:
        engine.debug(f"Radio: lane buttons not carried over ({e})")
    items = items + made
    save(items)
    engine.print(t("Note: Radio is a playlist now, at the end of the row: drag it, delete it, or set it up under "
                   "Settings > Playlist Settings like the others."))
    return items


RADIO_SHARED_KEY = "radio_shared"   # meta: Radio playlists have been given one set of settings


def _share_radio_once(items):
    """
    7 Nov 2026: Radio's settings and filters are one set for every Radio playlist. Once: if they differ,
    every Radio takes the first one's (the leftmost on the row), said in the console.
    """
    if _get_meta(RADIO_SHARED_KEY):
        return items
    _set_meta(RADIO_SHARED_KEY, "1")
    radios = [b for b in items if is_radio(b)]
    if len(radios) < 2:
        return items
    first = radios[0]
    if all((b.get("settings") or {}) == (first.get("settings") or {}) and
           list(b.get("filters") or []) == list(first.get("filters") or []) for b in radios[1:]):
        return items
    _share_radio(items, first)
    save(items)
    engine.print(t("Note: Radio's settings are shared by every Radio button now. They all have {name}'s.",
                   name=first["name"]))
    return items


def _adopt_main_filter(items):
    """
    20 Nov 2026: the Main Filter. A playlist saved before it has no mark; until then its configs ran under their
    own ticks and every filter with Every playlist ticked. Day one must build the same playlists, so:
      - the Main Filter is those Every playlist filters, plus, the first time, any filter ticked on every config
        of every playlist (the same across all builds, which is what the Main Filter is for);
      - a config whose filters came to exactly the Main Filter uses it;
      - any other keeps its ticks, with the Every playlist filters ticked beside them, as they applied to it.
    Marked a playlist at a time, not once for the lot, so the playlists an older profile puts back are upgraded too.
    """
    old = [b for b in items if not b.get("main_filter")]
    if not old:
        return items
    import filters as filter_store
    held = filter_store.load()
    every = [x["id"] for x in held if x.get("every")]
    known = {x["id"] for x in held}

    def lists_of(b):   # each list of filters a playlist holds, as (holder, key)
        return [(b, "filters")] + [(c, "filters") for c in (b.get("configs") or [])]

    slots = [s for b in old for s in lists_of(b) if not (b.get("kind") is None and s[0] is b)]
    common = set()
    if len(old) == len(items) and slots:   # the first time: every playlist is from before
        common = set.intersection(*[set(h.get(k) or []) for h, k in slots]) & known - set(every)
    main = set(every) | common
    for holder, key in [s for b in old for s in lists_of(b)]:
        ticks = [str(i) for i in (holder.get(key) or [])]
        if MAIN_FILTER in ticks:
            continue
        if set(ticks) | set(every) == main:
            holder[key] = [MAIN_FILTER]
        else:
            holder[key] = ticks + [i for i in every if i not in ticks]
    for b in old:
        b["main_filter"] = "1"
    if common:
        for x in held:
            if x["id"] in common:
                x["every"] = True
        filter_store.save(held)
        engine.print(t("Note: now in the Global Filters: {names} (ticked on every playlist). A playlist uses the "
                       "Global Filters unless it's given filters of its own.",
                       names=", ".join(x["name"] for x in held if x["id"] in common)))
    save(items)
    return items


def _retire_simple(items, fresh=False):
    """
    1 Dec 2026: Simple and Advanced are gone (mode.py). Once. A listener who was on Simple had the advanced
    sections off in every build, their settings kept for a return to Advanced; so their playlists build as they
    did, those sections are written into each playlist as off, a Strict Match Tempo becomes Prefer (as it built),
    and shortcuts, which Simple didn't listen for, are cleared. A playlist of two or more sources, or with
    Consensus on, didn't build at all in Simple: it's left as it is, and builds now. Said once in the console.
    """
    import playmix
    data = playmix.load()
    was = data.get("mode")
    if was == "retired":
        return items
    data["mode"] = "retired"
    playmix._save(data)
    if fresh or was != "simple":
        return items
    import mode
    for b in items:
        b["shortcut"] = ""
        if b.get("kind") is None or b.get("configs"):
            continue
        keys = keys_of(b["kind"])
        group = RADIO_GROUP if is_radio(b) else b["kind"]
        if not is_radio(b) and str(b["settings"].get(f"INNER_CIRCLE_{group.upper()}", "0")).strip().lower() in engine.YES:
            continue   # Consensus on: it needed Advanced, so it didn't build
        for key, off in mode.simple_off(group, keys).items():
            if off is None:
                if str(b["settings"].get(key, "")).strip().lower() == "strict":
                    b["settings"][key] = "prefer"
            else:
                b["settings"][key] = off
    save(items)
    engine.print(t("Note: Simple and Advanced have gone: a playlist's page now shows just what it uses. Your playlists "
                   "build as they did in Simple, as what Simple kept off is now switched off in each of them "
                   "(Settings > Playlist Settings)."))
    return items


def _drop_retired(items):
    """
    2 Dec 2026 (Ben, on the dev page: "Artist + Guests needs to go"). A shipped playlist 24bit7 has retired is
    taken out of set-ups that still have it, whatever its name now, said once in the console. One the listener
    made themselves from scratch is never touched: only the shipped one carries the "made" mark.
    """
    gone = [b for b in items if (b.get("made") or "") in RETIRED]
    if not gone:
        return items
    ids = {b["id"] for b in gone}
    items = [b for b in items if b["id"] not in ids]
    for b in items:
        if b.get("default") in ids:
            b["default"] = ""
    save(items)
    engine.print(t("Note: {names} has gone, as 24bit7 no longer ships it. A playlist can stack two sources "
                   "instead (Settings > Playlist Settings, + Add Source).", names=", ".join(b["name"] for b in gone)))
    return items


RADIO_ALONE_KEY = "radio_alone"   # meta: 1.46.1's look for 1.46.0's two shipped tabs has been made


def _is_146_stack(b):
    """Artist Matching as 1.46.0 laid it down: Deezer Radio, then a ListenBrainz tab the same but for source and count."""
    cfgs = configs(b)
    if len(cfgs) != 2 or any(c["kind"] != "artists" for c in cfgs):
        return False
    first, second = (dict(c["settings"]) for c in cfgs)
    if first.get("SIMILAR_SOURCES") != "deezer_radio" or second.get("SIMILAR_SOURCES") != "listenbrainz":
        return False
    for s in (first, second):
        s.pop("SIMILAR_SOURCES", None)
        s.pop("SIMILAR_ARTIST_TRACK_COUNT", None)
    return first == second


def _radio_alone(items, fresh=False):
    """
    2 Dec 2026, 1.46.1 (Ben: "I wanted to ship Deezer on its own for Similar Artists"). 1.46.0 shipped Artist
    Matching as Deezer Radio stacked with ListenBrainz, and gave the same two tabs to any playlist that had asked
    Last.fm alone. Once: a playlist still holding exactly those two tabs keeps Deezer Radio alone, said in one
    line. Any change of the listener's own (another source, a different figure on one tab) leaves it as it is.
    """
    con = engine.db()
    if con.execute("SELECT 1 FROM meta WHERE key=?", (RADIO_ALONE_KEY,)).fetchone():
        return items
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')", (RADIO_ALONE_KEY,))
    con.commit()
    if fresh:
        return items
    changed = [b for b in items if b.get("kind") == "artists" and _is_146_stack(b)]
    for b in changed:
        b["configs"] = []
        b["mix"] = tidy_mix(b.get("mix"), 1)
    if changed:
        save(items)
        engine.print(t("Note: Similar Artists now ships as Deezer Radio alone, so the ListenBrainz tab 24bit7 added "
                       "has gone from {names}.", names=engine.and_list([b["name"] for b in changed])))
    return items


PN_OWN_KEY = "playing_now_own"   # meta: each playlist given its own copy of the shared Playing Now figures


def pn_keys(kind):
    """A kind's Playing Now figures, kept in each playlist since 3 Dec 2026 ([] for a kind with none)."""
    if kind == "artists":
        return [*engine.PLAYING_NOW_ARTIST_FIGURES, "PN_SIMILAR_ARTIST_TRACK_LIMIT"]
    return list(engine.PLAYING_NOW_TRACK_FIGURES) if kind == "tracks" else []


def _own_playing_now(items, fresh=False):
    """
    3 Dec 2026, 1.47.1 (Ben: "I didn't realise it was universal, I don't think it should be"). The Playing Now
    figures were one set in .env that every playlist used, shown only on the standard playlist's page, so a copy
    or a playlist from a template had no Playing Now line. Once: every Artist Matching and Track Matching source
    of every playlist gets its own copy of the set it was using, so no build changes. A device's playlists are
    left out (voice always seeds from the current track). A figure .env never had stays out, and its default
    still applies.
    """
    con = engine.db()
    if con.execute("SELECT 1 FROM meta WHERE key=?", (PN_OWN_KEY,)).fetchone():
        return items
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')", (PN_OWN_KEY,))
    con.commit()
    if fresh:
        return items
    env = engine._env_now()
    changed = False
    for b in items:
        if b.get("device") or b.get("kind") in (None, RADIO):
            continue
        for settings, kind in [(b.setdefault("settings", {}), b["kind"])] + [
                (c.setdefault("settings", {}), c.get("kind")) for c in b.get("configs") or []]:
            for key in pn_keys(kind):
                value = (env.get(key) or "").strip()
                if value and key not in settings:
                    settings[key] = value
                    changed = True
    if changed:
        save(items)
    return items


def load():
    """Every button, in the order shown. The first call ever makes them from today's settings."""
    items = _stored()
    fresh = items is None
    if fresh:
        upgrade()
        items = _stored() or []
    items = _own_playing_now(_radio_alone(_drop_retired(_retire_simple(items, fresh=fresh)), fresh=fresh), fresh=fresh)
    return settle(_adopt_stack(_adopt_main_filter(_share_radio_once(_adopt_131(_adopt_env_shortcuts(_adopt_130(
        _rename_shipped(items))))))))


# --- nesting: a playlist under another, one level deep ---------------------------------------------
#
# A playlist with a parent sits in that parent's menu on the Play tab rather than on the row. The
# parent's button runs its default: itself, or the child its "default" names. The stored list is in
# tree order (each parent followed by its children), which is the order everything shows.

def settle(items):
    """
    Makes the tree whole and puts the list in tree order: a parent must exist and be top-level, a
    child has no children of its own (they come out to the row), and a default must be a child.
    """
    ids = {b["id"] for b in items}
    by_id = {b["id"]: b for b in items}
    for b in items:
        p = b.get("parent") or ""
        if p and (p not in ids or p == b["id"] or by_id[p].get("parent")):
            b["parent"] = ""
    for b in items:
        if b.get("default") and not any(c["id"] == b["default"] and c.get("parent") == b["id"] for c in items):
            b["default"] = ""
        if b.get("parent"):
            b["default"] = ""
    ordered = []
    for b in items:
        if not b.get("parent"):
            ordered.append(b)
            ordered += [c for c in items if c.get("parent") == b["id"]]
    return ordered


def children(parent_id, ticked_only=True):   # ticked_only: kept for older callers; every child is on the Play tab now
    """A parent's children in order: the ticked ones (in its menu), or every one."""
    return [b for b in load() if b.get("parent") == parent_id and (b.get("shown", True) or not ticked_only)]


def is_parent(button):
    return any(b.get("parent") == button["id"] for b in load())


def nest(child_id, parent_id):
    """
    Puts a playlist under another: off the row and into the parent's menu, after any children it
    has. One level deep: a child can't take children, and a playlist with children can't be nested.
    Returns whether it happened.
    """
    items = load()
    by_id = {b["id"]: b for b in items}
    child, parent = by_id.get(child_id), by_id.get(parent_id)
    if child is None or parent is None or child is parent or parent.get("parent") or is_radio(parent):
        return False   # Radio's arrow lists its lanes, so it takes no children
    if any(b.get("parent") == child_id for b in items):
        return False
    items.remove(child)   # after the parent's last child, whatever its place in the list was
    last = max(k for k, b in enumerate(items) if b["id"] == parent_id or b.get("parent") == parent_id)
    items.insert(last + 1, child)
    child["parent"] = parent_id
    child["default"] = ""
    save(settle(items))
    return True


def unnest(child_id):
    """Brings a child out onto the row, right after its parent's group. Returns whether it happened."""
    items = load()
    child = next((b for b in items if b["id"] == child_id), None)
    if child is None or not child.get("parent"):
        return False
    parent_id = child["parent"]
    items.remove(child)
    last = max(k for k, b in enumerate(items) if b["id"] == parent_id or b.get("parent") == parent_id)
    items.insert(last + 1, child)
    child["parent"] = ""
    for b in items:
        if b["id"] == parent_id and b.get("default") == child_id:
            b["default"] = ""
    save(settle(items))
    return True


def set_default(parent_id, child_id):
    """What a parent's button runs: one of its children, or "" for the parent itself."""
    items = load()
    for b in items:
        if b["id"] == parent_id and not b.get("parent"):
            b["default"] = child_id if any(c["id"] == child_id and c.get("parent") == parent_id for c in items) else ""
    save(items)


def set_subtitle(button_id, text):
    """A parent's alternate title, shown for its own row in its menu ("Top 12, Random Order")."""
    items = load()
    for b in items:
        if b["id"] == button_id:
            b["subtitle"] = (text or "").strip()
    save(items)


def menu_rows(parent):
    """
    What a parent's drop-down lists, in order: the parent itself (its alternate title if it has one),
    then its ticked children. Each row is (playlist, text shown, is the default).
    """
    default = parent.get("default") or ""
    rows = [(parent, parent.get("subtitle") or parent["name"], default == "")]
    rows += [(c, c.get("subtitle") or c["name"], c["id"] == default) for c in children(parent["id"])]   # Title in Menu
    return rows


def runs(button):
    """
    The playlist a button's main part builds: the parent's default child if it has one, else itself.
    A blank slate with children (a pure group) runs its first child.
    """
    if button.get("default"):
        child = get(button["default"])
        if child is not None and child.get("parent") == button["id"]:
            return child
    if button.get("kind") is None:
        kids = children(button["id"])
        if kids:
            return kids[0]
    return button


def siblings(items, button):
    """The playlists at the same level as this one, in order: the top level, or one parent's children."""
    return [b for b in items if (b.get("parent") or "") == (button.get("parent") or "")]


def _group(items, button):
    """A top-level playlist with its children, as one block to move; a child on its own."""
    if button.get("parent"):
        return [button]
    return [button] + [c for c in items if c.get("parent") == button["id"]]


def save(items):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (META_KEY, json.dumps([tidy(x) for x in items])))
    con.commit()


def get(button_id):
    return next((b for b in load() if b["id"] == button_id), None)


def of_kind(kind):
    return [b for b in load() if b["kind"] == kind]


def standard(kind):
    """The standard playlist of a kind (the one made at the upgrade), else the first of that kind, else None."""
    if kind is None:
        return None
    items = of_kind(kind)
    return next((b for b in items if b.get("standard") == kind), items[0] if items else None)


def has_kind(button, kind):
    """Whether a playlist builds this kind (its config's kind; a playlist with several configs, any of them)."""
    return button.get("kind") == kind


def shown():
    """The playlists on the Play tab's row, in the order shown: not nested under another, and not a device's."""
    return [b for b in load() if not b.get("parent") and not b.get("device")]


def buttons_only():
    """Every playlist that's a button (Your Playlist Buttons), in order: not a device's."""
    return [b for b in load() if not b.get("device")]


def for_voice():
    """The playlists a device's phrase can copy: every button but Radio, which has no seed to take a phrase's."""
    return [b for b in buttons_only() if not is_radio(b)]


def of_device(device_id):
    """A device's own playlists (the Device Playlists box), in order."""
    return [b for b in load() if b.get("device") == str(device_id)]


# --- the Play tab's + and right-click ---------------------------------------------------------

def add(name, kind, from_id=None):
    """
    A new playlist at the end of the list, ticked, with the settings and filters of the one it starts
    from: one of yours by id, the standard one of its kind by default, or the kind's shipped defaults
    (from_id TEMPLATE). kind None: a blank slate, no config until its page adds one.
    """
    items = load()
    ready = next((r for r in READY_MADE if from_id == f"{TEMPLATE}:{r['key']}"), None)
    if ready is not None:   # Artist + Guests, Consensus: the standard playlists of its kinds with the recipe laid on top
        new = ready_made_button(ready["key"], {k: standard(k) for k in KIND_NAMES})
        new["name"] = name.strip() or t(ready["name"])
    elif kind is None:
        new = blank(name.strip() or t("New Playlist"), None)
    else:
        new = blank(name.strip() or t(label_of(kind)), kind)
        if from_id == TEMPLATE:
            new["settings"] = template_settings(kind)
        else:
            source = next((b for b in items if b["id"] == from_id and b["kind"] == kind), None) or standard(kind)
            if source:
                new["settings"], new["filters"] = dict(source["settings"]), list(source["filters"])
                new["lane"] = source.get("lane") or ""
                new["configs"] = [{"kind": c["kind"], "settings": dict(c["settings"]), "filters": list(c.get("filters") or [])}
                                  for c in source.get("configs") or []]
                new["mix"] = tidy_mix(source.get("mix"), len(new["configs"]) + 1)
    if is_radio(new):   # a new Radio, from the template too, joins the shared settings of the Radio there is
        there = next((b for b in items if is_radio(b)), None)
        if there is not None:
            new["settings"], new["filters"] = dict(there.get("settings") or {}), list(there.get("filters") or [])
    save(items + [new])
    return new


def template_settings(kind):
    """A kind's settings as 24bit7 ships them: every key at its default."""
    if kind == RADIO:
        return {}   # every Radio setting at the engine's default
    return settings_from(lambda key, default=None: default, kind)


def shipped_settings(kind):
    """How 24bit7 ships a kind for a device's Own Settings (Reset to Default, 2 Dec 2026): the template, Top Tracks as shipped."""
    settings = template_settings(kind)
    if kind == "top":
        settings.update(SHIPPED_TOP)
    return settings


# Track Matching as shipped (Ben, 2 Dec 2026: "there should be no difference between track matching and artist
# matching, it's just how they're configured"): one source a tab, ListenBrainz then YouTube, each half the playlist,
# so thirty in all. The per-artist limit counts across both (engine.STACK_PER). (source, Limit To)
SHIPPED_TRACK_STACK = (("listenbrainz", "15"), ("youtube", "15"))


def ship_tracks(b):
    """A Track Matching playlist laid out as shipped: a tab per source in SHIPPED_TRACK_STACK, on its own settings."""
    base = dict(b.get("settings") or template_settings("tracks"))
    # each tab takes half of Playing Now's six similar tracks a sample too (3 Dec 2026), so thirty in all, not sixty
    tabs = [dict(base, SIMILAR_TRACK_SOURCES=code, SIMILAR_TRACK_MIN_AGREEMENT="1", SIMILAR_TRACK_COUNT=count,
                 PN_TRACKS_PER_SAMPLE="3") for code, count in SHIPPED_TRACK_STACK]
    b["settings"] = tabs[0]
    b["configs"] = [{"kind": "tracks", "settings": s} for s in tabs[1:]]
    b["mix"] = tidy_mix(b.get("mix"), len(tabs))
    return b


# Artist Matching as shipped: Deezer Radio alone at its own Limit To, 42 (Ben, 2 Dec 2026, 21:25: "I wanted to ship
# Deezer on its own for Similar Artists"; 21:26: "Deezer Radio alone at 42"). It reaches furthest and owns most and
# needs no key. 1.46.0 shipped it stacked with ListenBrainz for twelve (_radio_alone undoes that once). Measured
# 1 Dec 2026 on 111 of his seed artists (research_notes/mix_measurement_2026-12-01/). (source, Limit To)
SHIPPED_ARTIST_STACK = (("deezer_radio", str(engine.DEEZER_RADIO_TRACKS)),)
SHIPPED_PER = 30   # the Limit To a single source ships with, which the shipped tabs' figures are shared out from


def ship_artists(b):
    """An Artist Matching playlist laid out as shipped: a tab per source in SHIPPED_ARTIST_STACK, on its own settings."""
    base = dict(b.get("settings") or template_settings("artists"))
    tabs = [dict(base, SIMILAR_SOURCES=code, SIMILAR_MIN_AGREEMENT="1", SIMILAR_ARTIST_TRACK_LIMIT="1",
                 SIMILAR_ARTIST_TRACK_COUNT=count)   # Playing Now's figures are shared .env settings, as Track Matching's
            for code, count in SHIPPED_ARTIST_STACK]
    b["settings"] = tabs[0]
    b["configs"] = [{"kind": "artists", "settings": s} for s in tabs[1:]]
    b["mix"] = tidy_mix(b.get("mix"), len(tabs))
    return b


def ship(b):
    """A playlist (a device's Own Settings) set as 24bit7 ships its kind: Artist and Track Matching as two tabs."""
    b["settings"], b["configs"] = shipped_settings(b["kind"]), []
    b["mix"] = mix_default()
    return {"tracks": ship_tracks, "artists": ship_artists}.get(b["kind"], lambda x: x)(b)


def radio_settings(base=None):
    """
    A new Radio playlist's settings: the standard Similar Artists playlist's Radio keys (what Radio read
    before it was a playlist, so day one sounds the same), with Moderator and Deep Cuts off to start.
    """
    base = standard("artists") if base is None else base
    settings = {k: v for k, v in ((base or {}).get("settings") or {}).items() if k in RADIO_KEYS}
    settings.update({"AI_MODERATOR_ARTISTS": "off", "DEEP_CUTS_ARTISTS": "off", "MATCH_TEMPO_ARTISTS": "off"})
    return without_deezer_radio(settings)


def without_deezer_radio(settings):
    """
    Settings taken from Artist Matching for something that needs artists, not songs (Radio's stations, Consensus):
    Deezer Radio, which Artist Matching ships with as its first tab (sprint item 7b), is left out, and the
    shipped source stands in when it was the only one.
    """
    sources = [c.strip() for c in (settings.get("SIMILAR_SOURCES") or "").split(",") if c.strip()]
    if "deezer_radio" in sources:
        sources = [c for c in sources if c != "deezer_radio"] or [engine.SHIPPED_ARTIST_SOURCES]
        settings["SIMILAR_SOURCES"] = ",".join(sources)
    return settings


def unique_name(base):
    """base, or "base 2", "base 3"... the first not already a playlist's name."""
    return unique_name_in(base, load())


def unique_name_in(base, items):
    names = {b["name"] for b in items}
    if base not in names:
        return base
    n = 2
    while f"{base} {n}" in names:
        n += 1
    return f"{base} {n}"


def rename(button_id, name):
    items = load()
    for b in items:
        if b["id"] == button_id and name.strip():
            b["name"] = name.strip()
    save(items)


def _swap_with_sibling(items, button_id, by, among=None):
    """Moves a playlist past the next sibling (by -1 up, +1 down), its children with it. among: the siblings that count."""
    moving = next((b for b in items if b["id"] == button_id), None)
    if moving is None:
        return items
    sibs = among if among is not None else siblings(items, moving)
    sibs = [b for b in sibs if (b.get("parent") or "") == (moving.get("parent") or "")]
    ids = [b["id"] for b in sibs]
    if button_id not in ids:
        return items
    i = ids.index(button_id)
    j = min(max(i + by, 0), len(ids) - 1)   # a big step stops at the end
    if j == i:
        return items
    block = _group(items, moving)
    other = _group(items, sibs[j])
    for b in block:
        items.remove(b)
    anchor = items.index(other[0]) if by < 0 else items.index(other[-1]) + 1
    return items[:anchor] + block + items[anchor:]


def move(button_id, by):
    """Moves a playlist among its siblings: by -1 is one place up (left on the row), +1 one place down."""
    save(_swap_with_sibling(load(), button_id, by))


def remove(button_id):
    """Deletes a playlist. Its children, if any, come out onto the row where it was."""
    items = load()
    for b in items:
        if b.get("parent") == button_id:
            b["parent"] = ""
        if b.get("default") == button_id:
            b["default"] = ""
    save([b for b in items if b["id"] != button_id])


def move_shown(button_id, by):
    """Moves a playlist along the Play tab's row: by -1 one place left, +1 one place right, past unticked ones."""
    items = load()
    row = [b for b in items if b.get("shown", True) and not b.get("parent")]
    save(_swap_with_sibling(items, button_id, by, among=row))


def move_to(button_id, before_id):
    """Drops a playlist in front of another on the Play tab's row (before_id None: at the end), its children with it."""
    items = load()
    moving = next((b for b in items if b["id"] == button_id), None)
    if moving is None or button_id == before_id or moving.get("parent"):
        return
    block = _group(items, moving)
    for b in block:
        items.remove(b)
    if before_id is None:
        items += block
    else:
        anchor = next((k for k, b in enumerate(items) if b["id"] == before_id), len(items))
        items = items[:anchor] + block + items[anchor:]
    save(items)


def duplicate(button_id):
    """A copy of a playlist, named "<name> 2" (or the next free number), ticked, right after it on the row."""
    source = get(button_id)
    if source is None:
        return None
    new = add(unique_name(source["name"]), source["kind"], button_id)
    items = load()
    moving = next(b for b in items if b["id"] == new["id"])
    items.remove(moving)
    moving["parent"] = source.get("parent") or ""   # a child's copy sits beside it in the menu
    group = _group(items, source)
    items.insert(items.index(group[-1]) + 1, moving)
    save(items)
    return get(new["id"])


def set_settings(button_id, settings):
    """Settings > Buttons saved a button's page: only its kind's keys are kept."""
    items = load()
    target = next((b for b in items if b["id"] == button_id), None)
    for b in items:
        if b["id"] == button_id or (is_radio(target) and is_radio(b)):   # Radio's settings are shared (7 Nov 2026)
            b["settings"] = {str(k): str(v) for k, v in settings.items() if k in keys_of(b["kind"])}
    save(items)


def _share_radio(items, source):
    """Every Radio playlist takes source's settings and filters: they're one set for all of Radio (Ben, 7 Nov 2026)."""
    for b in items:
        if is_radio(b) and b is not source:
            b["settings"], b["filters"] = dict(source.get("settings") or {}), list(source.get("filters") or [])


def set_lane(button_id, lane_id):
    """The lane a Radio playlist plays, by name so a Re-analyse keeps it (an id works too), or "" for the last lane played."""
    items = load()
    for b in items:
        if b["id"] == button_id and is_radio(b):
            b["lane"] = str(lane_id or "")
    save(items)


def set_filters(button_id, ids, index=0):
    """The filters ticked on one of a playlist's configs (index 0 is its own), in the order shown."""
    items = load()
    target = next((b for b in items if b["id"] == button_id), None)
    for b in items:
        if index == 0 and b["id"] != button_id and is_radio(target) and is_radio(b):   # shared, as its settings are
            b["filters"] = [str(i) for i in ids]
        if b["id"] == button_id:
            if index == 0:
                b["filters"] = [str(i) for i in ids]
            elif 0 < index <= len(b.get("configs") or []):
                b["configs"][index - 1]["filters"] = [str(i) for i in ids]
    save(items)


def set_shortcut(button_id, combo):
    """The keyboard shortcut set on a button's page ('Ctrl+Alt+1', or blank for none)."""
    items = load()
    for b in items:
        if b["id"] == button_id:
            b["shortcut"] = (combo or "").strip()
    save(items)


def with_shortcuts():
    """The buttons with a shortcut set, in the order shown."""
    return [b for b in load() if b.get("shortcut")]


def nonstop_config(button):
    """
    Non-stop as a button has it, its settings over .env: {"on", "using", "reseed", "mode"},
    plus "with" for an AI Playlist. A playlist is topped up as the button that built it says.
    """
    import overrides
    cfg = nonstop_own(button)
    return overrides.nonstop(cfg, button)   # the open More Options row's switch, on top


def nonstop_own(button):
    """Non-stop as the playlist's own page has it, with no override laid over it."""
    button = continue_as(button)   # a mix carries on as the config its Mix says
    if button.get("kind") is None:   # a blank slate: nothing to carry on as
        return {"on": False, "using": "artists", "reseed": "last", "mode": "journey"}
    if button.get("kind") == RADIO:   # Radio always plays on, a fresh round from the pillars (nonstop.py)
        return {"on": True, "using": "artists", "reseed": "last", "mode": "journey"}
    merged = dict(_env_values(), **(button.get("settings") or {}))
    return engine.nonstop_settings(lambda name, default="": merged.get(name, default))[button["kind"]]


# The three build shortcuts lived in .env before buttons (Settings > Other > Keyboard Shortcuts)
OLD_SHORTCUT_KEYS = {"HOTKEY_SIMILAR_TRACKS": "tracks", "HOTKEY_SIMILAR_ARTISTS": "artists", "HOTKEY_TOP_TRACKS": "top"}


def _adopt_env_shortcuts(items):
    """Each old build shortcut moves onto the standard button of its kind, once, and leaves .env."""
    import os
    present = [k for k in OLD_SHORTCUT_KEYS if os.environ.get(k) is not None]
    if not present:
        return items
    for key in present:
        combo = os.environ.get(key, "").strip()
        b = next((x for x in items if x.get("standard") == OLD_SHORTCUT_KEYS[key]), None)
        if combo and b is not None and not b.get("shortcut"):
            b["shortcut"] = combo
    save(items)
    _drop_env_keys(present)
    for key in present:
        os.environ.pop(key, None)
    return items


def _drop_env_keys(keys):
    """Removes keys from .env, keeping every other line as it is."""
    try:
        with open(engine.ENV_FILE, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return
    kept = [line for line in lines
            if not ("=" in line and not line.lstrip().startswith("#") and line.split("=", 1)[0].strip() in keys)]
    if kept != lines:
        with open(engine.ENV_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(kept) + ("\n" if kept else ""))


def needs_track(button):
    """Whether a Similar Artists button needs the track typed too (YouTube its only source), under its own settings."""
    if button["kind"] == "tracks":
        return True
    if button["kind"] != "artists":
        return False
    previous = dict(engine.PROFILE)
    engine.use_profile(dict(button.get("settings") or {}, **previous))
    try:
        return bool(engine.similar_needs_track())
    finally:
        engine.use_profile(previous or None)


# --- settings ---------------------------------------------------------------------------------

def settings_from(get_value, kind):
    """
    One kind's settings from a getter (os.getenv, or a dict's get), as .env strings. The
    older single settings (NONSTOP, SKIP_LONG_CLOSERS, AI_MODERATOR) are resolved into
    the kind's own keys, so a button stands on its own without them.
    """
    out = {}
    for key in KIND_KEYS[kind]:
        value = get_value(key)
        if value is not None and str(value).strip() != "":
            out[key] = str(value).strip()
    g = kind.upper()

    def getter(name, default=""):
        value = get_value(name)
        return default if value is None else str(value)
    ns = engine.nonstop_settings(getter)[kind]
    out[f"NONSTOP_{g}"] = "1" if ns["on"] else "0"
    out[f"NONSTOP_{g}_RESEED"] = ns["reseed"]
    out[f"NONSTOP_{g}_MODE"] = ns["mode"]
    if kind == "vibe":
        out["NONSTOP_VIBE_WITH"] = ns["with"]
    else:
        out[f"NONSTOP_{g}_USING"] = ns["using"]
    mode, minutes = engine.closer_settings(getter)[kind]
    out[f"SKIP_LONG_CLOSERS_{g}"] = engine.closer_stored(mode)
    out[f"LONG_CLOSER_MINUTES_{g}"] = str(minutes)
    if kind in engine.MODERATOR_GROUPS:
        out[f"AI_MODERATOR_{g}"] = engine.moderator_settings(getter)[kind]
    return out


def _env_values():
    """.env as it stands (not os.environ, which a running build may have laid a profile over)."""
    from dotenv import dotenv_values
    try:
        return {k: (v or "") for k, v in dotenv_values(engine.ENV_FILE).items()}
    except Exception:
        return {}


def standard_buttons(env=None):
    """The four standard buttons as .env has them: what a user had before buttons."""
    env = _env_values() if env is None else env
    out = []
    for kind, name in KINDS:
        b = blank(t(name), kind)
        b["settings"], b["standard"] = settings_from(env.get, kind), kind
        out.append(b)
    return out


def ready_made_button(key, bases):
    """
    A ready-made playlist (Artist + Guests, Consensus) from the standard playlists of its kinds:
    bases is {kind: the standard playlist or None}. A kind with no standard starts from the
    shipped defaults.
    """
    recipe = next(r for r in READY_MADE if r["key"] == key)
    if recipe["kind"] == RADIO:   # Radio: the standard Similar Artists playlist's settings and filters
        b = blank(t(recipe["name"]), RADIO)
        b["made"] = key
        base = bases.get("artists")
        b["settings"] = radio_settings(base or {})
        b["filters"] = list(base["filters"]) if base else [MAIN_FILTER]
        return b

    def start(kind):
        base = bases.get(kind)
        return dict(base["settings"]) if base else template_settings(kind)
    b = blank(t(recipe["name"]), recipe["kind"])
    b["made"] = key
    b["settings"] = dict(start(recipe["kind"]), **recipe["settings"])
    if recipe["kind"] == "artists":
        without_deezer_radio(b["settings"])
    base = bases.get(recipe["kind"])
    b["filters"] = list(base["filters"]) if base else [MAIN_FILTER]
    b["configs"] = [{"kind": kind, "settings": dict(start(kind), **extra)} for kind, extra in recipe["configs"]]
    b["mix"] = tidy_mix(recipe["mix"], len(b["configs"]) + 1)
    return b


def _shipped_key(button):
    """How SHIPPED_UNDER names a playlist: "standard:tracks", or a ready-made's key."""
    if button.get("standard"):
        return f"standard:{button['standard']}"
    return button.get("made") or ""


def _nest_as_shipped(items, which):
    """Puts each playlist in `which` under the standard playlist it ships under, when that's there and on the row."""
    by_std = {b.get("standard"): b for b in items if b.get("standard") and not b.get("parent")}
    for b in which:
        for parent_kind, keys in SHIPPED_UNDER.items():
            parent = by_std.get(parent_kind)
            if parent is not None and parent is not b and _shipped_key(b) in keys \
                    and not any(c.get("parent") == b["id"] for c in items):
                b["parent"] = parent["id"]


def arrange_shipped(items):
    """
    The shipped arrangement (see SHIPPED_UNDER) laid onto the upgrade's flat list: Artist's Top Tracks
    set to fifteen in random order, the two Top 10s made from it, Similar Tracks named Track Matching,
    the two menu titles, and the nesting. Returns the list in tree order.
    """
    by_std = {b.get("standard"): b for b in items if b.get("standard")}
    top = by_std.get("top")
    if top is not None:
        top["settings"].update(SHIPPED_TOP)
        at = next((k for k, b in enumerate(items) if b.get("standard") == "vibe"), len(items))
        for key in ("top10_first", "top10_last"):
            child = ready_made_button(key, by_std)
            child["filters"] = list(top["filters"])
            items.insert(at, child)
            at += 1
    if not any(is_radio(b) for b in items):   # Radio, after AI Playlist (Ben, 6 Nov 2026)
        at = next((k + 1 for k, b in enumerate(items) if b.get("standard") == "vibe"), len(items))
        items.insert(at, ready_made_button("radio", by_std))
    if "tracks" in by_std:
        by_std["tracks"]["name"] = t(SHIPPED_TRACKS_NAME)
        mine = by_std["tracks"]["settings"].get("SIMILAR_TRACK_SOURCES", engine.SHIPPED_TRACK_SOURCES)
        if mine.strip().lower() == engine.SHIPPED_TRACK_SOURCES:   # as shipped: a tab a source (2 Dec 2026);
            ship_tracks(by_std["tracks"])                            # someone's own sources from before stay as they are
    if "artists" in by_std:   # the same for Artist Matching (sprint item 7b), after Radio has taken its settings
        mine = by_std["artists"]["settings"].get("SIMILAR_SOURCES", engine.SHIPPED_ARTIST_SOURCES)
        if mine.strip().lower() == engine.SHIPPED_ARTIST_SOURCES:
            ship_artists(by_std["artists"])
    for kind, title in SHIPPED_TITLES.items():
        if kind in by_std:
            by_std[kind]["subtitle"] = t(title)
    _nest_as_shipped(items, items)
    ordered = []   # each parent's children in the shipped order (a stable sort: anything else keeps its place)
    for b in items:
        if b.get("parent"):
            continue
        ordered.append(b)
        kids = [c for c in items if c.get("parent") == b["id"]]
        keys = SHIPPED_UNDER.get(b.get("standard") or "", [])
        kids.sort(key=lambda c: keys.index(_shipped_key(c)) if _shipped_key(c) in keys else len(keys))
        ordered += kids
    return settle(ordered)


def missing_shipped():
    """The names of what Restore Default Playlists would put back: nothing, if everything shipped is there."""
    items = load()
    have_std = {b.get("standard") for b in items}
    have_made = {b.get("made") for b in items}
    out = [t(SHIPPED_TRACKS_NAME) if kind == "tracks" else t(name) for kind, name in KINDS if kind not in have_std]
    return out + [t(r["name"]) for r in READY_MADE if r["key"] not in have_made and r["key"] not in RETIRED]


def restore_standard():
    """
    Restore Default Playlists: puts back whatever of what 24bit7 ships has gone, a standard playlist
    or a ready-made one (Artist + Guests, Consensus, the two Top 10s), each under the playlist it ships
    under when that's there, else after the rest. Nothing already there is touched.
    """
    items = load()
    have_std = {b.get("standard") for b in items}
    have_made = {b.get("made") for b in items}
    back = []
    for b in standard_buttons():
        if b["standard"] not in have_std:
            if b["standard"] == "tracks":
                b["name"] = t(SHIPPED_TRACKS_NAME)
                ship_tracks(b)
            elif b["standard"] == "artists":
                ship_artists(b)
            back.append(b)
    bases = {k: next((b for b in items + back if b.get("standard") == k), None) for k in KIND_NAMES}
    back += [ready_made_button(r["key"], bases) for r in READY_MADE
             if r["key"] not in have_made and r["key"] not in RETIRED]
    if back:
        items = items + back
        _nest_as_shipped(items, back)
        save(settle(items))
    return back


# --- the upgrade from Settings > Sources and Playlist ------------------------------------------

_OLD_ALL, _OLD_MAIN = "all", "main"   # a filter's old Applies on list: every device, and Windows (Main)


def _old_devices():
    """
    Alexa devices as they were before buttons: [(device_id, name, zone, own settings, had own
    JRiver Playlists settings)] for those with Own settings ticked, read straight from the
    voice_devices table's own_settings, sources, playlist and saved columns, which nothing else
    reads now.
    """
    try:
        con = engine.db()
        columns = {row[1] for row in con.execute("PRAGMA table_info(voice_devices)")}
        if not {"own_settings", "sources", "playlist"} <= columns:
            return []
        saved = "saved" if "saved" in columns else "NULL"
        rows = con.execute(f"SELECT device_id, name, zone, sources, playlist, {saved} FROM voice_devices "
                           "WHERE COALESCE(own_settings, 0) = 1").fetchall()
    except Exception:
        return []
    out = []
    for device_id, name, zone, sources, playlist, saved_own in rows:
        own = {}
        for raw in (sources, playlist):
            try:
                own.update(json.loads(raw) if raw else {})
            except ValueError:
                pass
        out.append((device_id, name, zone, own, bool(saved_own)))
    return out


def upgrade():
    """
    The first run with playlists: the standard four from .env, Artist + Guests and Consensus, then a
    playlist per kind an Alexa device with its own settings changed, which that device's phrases
    run and which stays off the Play tab; then the shipped arrangement (arrange_shipped). Filters for all devices or Windows (Main) go on the standard
    playlists; a device-only filter goes nowhere, said once. Runs once: saving an empty list
    counts as done.
    """
    import filters
    env = _env_values()
    items = standard_buttons(env)
    by_kind = {b["kind"]: b for b in items}
    at = items.index(by_kind["vibe"])   # before AI Playlist (Ben, 30 Oct): Consensus (Artist + Guests too, until 1 Dec)
    for key in ("headliner", "inner_circle"):
        if key not in RETIRED:
            items.insert(at, ready_made_button(key, by_kind))
            at += 1
    all_filters = filters.stored_raw()   # with their old Applies on lists
    shared = [f["id"] for f in all_filters
              if _OLD_ALL in f.get("devices", []) or _OLD_MAIN in f.get("devices", [])]
    for b in items:
        b["filters"] = list(shared)

    import devices
    device_data = devices.load_raw()
    for device_id, name, zone, profile, saved_own in _old_devices():
        shown_name = name or t("Device")
        if saved_own:
            engine.print(t("Note: {name}'s own Playlists & Albums settings are no longer used; every device follows "
                           "Settings > Playlists & Albums.", name=shown_name))
        for f in all_filters:
            if device_id in f.get("devices", []) and f["id"] not in shared:
                engine.print(t("Note: the filter {filter} applied to {name} only. Filters belong to playlists now: "
                               "tick it on a playlist under Settings > Playlists if you still want it.",
                               filter=f.get("name", ""), name=shown_name))
        record = device_data.setdefault(device_id, devices.tidy({}))   # devices._adopt_use settles what each phrase uses
        if not profile:
            continue
        merged = dict(env, **profile)
        made = []
        for kind, _label in KINDS:
            own_settings = settings_from(merged.get, kind)
            if own_settings == by_kind[kind]["settings"]:
                continue
            phrase = next(ph for ph, k in devices.PHRASE_KINDS.items() if k == kind)
            b = blank(devices.own_name(shown_name, phrase), kind)   # its Own Settings for the phrase (2 Dec 2026)
            b["settings"], b["filters"], b["device"] = own_settings, list(shared), str(device_id)
            items.append(b)
            made.append(b)
            for phrase, phrase_kind in devices.PHRASE_KINDS.items():
                if phrase_kind == kind:
                    record["buttons"][phrase] = b["id"]
        if made:
            engine.print(t("Note: {name} had settings of its own. They're now its Own Settings under Settings > "
                           "Devices ({names}), which its voice commands run.",
                           name=shown_name, names=", ".join(x["name"] for x in made)))
    for b in items:
        b["main_filter"] = ""   # their filters are in the form from before the Main Filter: load() turns them
    save(arrange_shipped(items))   # last, so the devices above were compared with the settings the user had
    devices.save(device_data)
    _set_meta(RADIO_ADOPTED_KEY, "1")   # a fresh install has Radio as shipped: no 1.31.0 step to come
    _set_meta(devices.USE_KEY, "1")     # every device known so far has a record above; one heard later starts on Own


# --- running one ------------------------------------------------------------------------------

def run(button, report=print, seed_info=None, build=None, extra_filters=(), **options):
    """
    Builds a playlist: its settings laid over .env, under its filters. Extra options go to
    the engine's build (AI Playlist's theme and count). A profile already in use (Review
    Mode's column) stays on top and comes back afterwards. build: another engine call to run
    under the playlist in place of its kind's (voice's "only", a Non-stop top-up's steps,
    Blend's search); it gets report=, seed_info= and the options. extra_filters: more filter
    ids (a top-up keeps the filters of the playlist that built the music). The playlist is
    remembered with what it sends, for Non-stop. A playlist of two or more configs builds
    each in turn and weaves them as its Mix says (_run_mix); a top-up or a `build` of its own
    runs as the first config alone.
    """
    if is_radio(button):
        return run_radio(button, report=report, lane_id=options.get("lane"))
    cfgs = configs(button)
    if not cfgs:   # a blank slate: nothing to build until its page adds a config
        report(t(NO_CONFIG_YET, name=button["name"]))
        return None
    import overrides
    if overrides.active() and not (engine.NONSTOP_APPEND or options.get("topup")):   # said once per build, not per top-up
        report(t("More Options: {switches}, over this playlist's own settings.", switches=overrides.summary()))
    if build is not None or len(cfgs) == 1 or engine.NONSTOP_APPEND or options.get("topup"):
        return _run_one(button, button["kind"], button.get("settings") or {}, button.get("filters") or [], report,
                        seed_info, build, extra_filters, options)
    return _run_mix(button, cfgs, report, seed_info, extra_filters, options)


def radio_lane_for(button, lane_id=None):
    """
    The lane a Radio playlist plays: a lane picked from its arrow this once (by id), else the playlist's
    own lane (by name), else the last lane played (the biggest, the first time). (lane, problem line or None).
    """
    import radio
    if lane_id:
        found = radio.lane(lane_id)
        return found, None if found else t("Problem: that Radio station has gone. Re-analyse under Radio's arrow "
                                            "or on its page to make the stations again.")
    if button.get("lane"):
        found = radio.lane_named(button["lane"])
        if found is None:
            return None, t("Problem: {name} plays the station {station}, which isn't there since the stations were made "
                           "again. Pick another under Station on its page (Settings > Playlist Settings).",
                           name=button["name"], station=button["lane"])
        return found, None
    return radio.default_lane(), None


def radio_for_voice():
    """The Radio playlist a voice request plays: the first on the row (their settings are shared), else a fresh one."""
    found = next((b for b in load() if is_radio(b)), None)
    if found is not None:
        return found
    by_std = {b.get("standard"): b for b in load() if b.get("standard")}
    return ready_made_button("radio", by_std)


def run_radio(button, report=print, lane_id=None):
    """
    Radio as a playlist (6 Nov 2026): its settings laid over .env, with the More Options
    switches as for Artist Matching (whose keys they are), under its filters, then a round of its lane. The
    first press ever makes the lanes. A lane played from the arrow, or by a playlist that follows the last
    lane, becomes the last lane played. Non-stop's next round comes back here with the lane it was playing.
    """
    import overrides
    import radio
    if overrides.active() and not engine.NONSTOP_APPEND:
        report(t("More Options: {switches}, over this playlist's own settings.", switches=overrides.summary()))
    previous = dict(engine.PROFILE)
    before = engine.BUILD_BUTTON
    settings = dict(button.get("settings") or {})
    settings.setdefault("MATCH_TEMPO_ARTISTS", "off")   # a Radio from before Match Tempo: not Artist Matching's from .env
    settings.update(overrides.layer(button, RADIO_GROUP, settings))
    engine.use_profile(dict(settings, **previous))
    engine.FILTER_IDS = filter_ids(button)
    engine.BUILD_BUTTON = button["id"]
    try:
        if radio.analysis() is None:   # the first press ever: the lanes first
            if radio.analyse(report).get("resting"):
                return None
        elif radio.outdated() and not engine.NONSTOP_APPEND:   # made by an older version's rules
            lane_id = radio.recut(report, lane_id) if lane_id else (radio.recut(report) and None)
        lane_, problem = radio_lane_for(button, lane_id)
        if lane_ is None:
            report(problem or t("Radio: no stations yet. Re-analyse under Radio's arrow or on its page."))
            return None
        if not engine.NONSTOP_APPEND and (lane_id or not button.get("lane")):
            radio.set_row(default=lane_["id"])
        if not engine.NONSTOP_APPEND:   # the last five, which Needle Drop offers (8 Nov 2026)
            radio.remember_played(lane_)
        return radio.build(lane_["id"], report=report)
    finally:
        engine.FILTER_IDS = None
        engine.BUILD_BUTTON = before
        engine.use_profile(previous or None)


def _run_one(button, kind, settings, filters, report, seed_info, build, extra_filters, options):
    """One config of a playlist, under that config's filters: the Main Filter's, or its own ticks."""
    ids = filter_ids({"filters": filters}, extra_filters)
    previous = dict(engine.PROFILE)
    before = engine.BUILD_BUTTON
    import overrides
    settings = dict(settings or {})
    settings.update(overrides.layer(button, kind, settings))   # the open More Options row's switches, on top of all
    engine.use_profile(dict(settings, **previous))
    engine.FILTER_IDS = ids
    engine.BUILD_BUTTON = button["id"]
    try:
        if build is not None:
            return build(report=report, seed_info=seed_info, **options)
        builder = getattr(engine, BUILDERS[kind])
        if kind == "vibe":
            return builder(options.pop("theme", ""), report=report, **options)
        return builder(report=report, seed_info=seed_info, **options)
    finally:
        engine.FILTER_IDS = None
        engine.BUILD_BUTTON = before
        engine.use_profile(previous or None)


def _run_mix(button, cfgs, report, seed_info, extra_filters, options):
    """
    A playlist of two or more configs: the same seed for each, built one after another. The
    first config's tracks go out as any playlist's would; each later config's are added after
    them, and nothing is sent twice. Drift runs from the config the Mix names and no other.
    Then engine.combine_finish weaves them as the Mix says. An AI Playlist config with no theme
    typed is asked for music like the seed.
    """
    mix = tidy_mix(button.get("mix"), len(cfgs))
    if seed_info is None and any(c["kind"] != "vibe" for c in cfgs):
        seed_info = engine.get_playing_info()   # one seed for every config
        if not seed_info or seed_info.get("PlayingNowPosition") == "-1":
            report(engine.NOTHING_PLAYING)
            return None
    engine.COMBINE_TRACE, engine.COMBINE_INDEX = [], 0
    try:
        for i, cfg in enumerate(cfgs):
            engine.check_cancelled()
            engine.COMBINE_INDEX = i
            settings = dict(cfg["settings"])
            # the playlist's one set of filters (1 Dec 2026): each from the first source that has it, for every source
            settings.update(stack_settings(cfgs, cfg["kind"]))
            if i != mix["drift_from"]:
                settings[f"DRIFT_{cfg['kind'].upper()}"] = "0"
            report(t("Config {n} of {total}: {kind}", n=i + 1, total=len(cfgs), kind=t(KIND_LABELS[cfg["kind"]])))
            opts = dict(options)
            if cfg["kind"] == "vibe":
                if not opts.get("theme") and seed_info:
                    opts["theme"] = (t("music like {artist} - {title}", artist=seed_info.get("Artist", ""),
                                       title=seed_info.get("Name", "")) if seed_info.get("Name")
                                     else t("music like {artist}", artist=seed_info.get("Artist", "")))
            else:
                for key in ("theme", "count", "if_short", "prompt", "check"):
                    opts.pop(key, None)
            engine.HOSTS_PLAYED = bool(i) and cfgs[0]["kind"] == "top"
            # "at most N by one artist" counts across the whole stack (Ben, 2 Dec 2026): what's gone out so far
            engine.STACK_PER = engine.stack_counts(k for _, ks in engine.COMBINE_TRACE for k in ks) if i else None
            try:
                _run_one(button, cfg["kind"], settings, cfgs[0].get("filters") or [], report, seed_info, None,
                         extra_filters, opts)   # one list of library filters for the stack: the first source's
            finally:
                engine.HOSTS_PLAYED, engine.STACK_PER = False, None
        by_config = {}
        for i, keys in engine.COMBINE_TRACE:
            by_config.setdefault(i, []).extend(keys)
        engine.COMBINE_TRACE = None
        engine.combine_finish(by_config, mix["combine"], mix["pattern"], seed_info, report)
    finally:
        engine.COMBINE_TRACE, engine.COMBINE_INDEX = None, 0
    return None


def describe(button):
    """A short line for a hover note: the kind (or kinds, joined with +), then what's on."""
    if is_radio(button):
        s = button.get("settings") or {}
        bits = [t(RADIO_LABEL) + (": " + button["lane"] if button.get("lane") else "")]
        if s.get("AI_MODERATOR_ARTISTS", "off") not in ("off", "", "0"):
            bits.append(t("Moderator"))
        if s.get("DEEP_CUTS_ARTISTS", "off") not in ("off", ""):
            bits.append("Deep Cuts")
        if own_filters(button) and not uses_main(button):
            bits.append(t("Filters"))
        return ", ".join(bits)
    cfgs = configs(button)
    if not cfgs:
        return t("No config yet")
    mix = tidy_mix(button.get("mix"), len(cfgs))
    s = button.get("settings") or {}
    g = button["kind"].upper()
    bits = [" + ".join(t(KIND_LABELS[c["kind"]]) for c in cfgs)]
    if any(c["settings"].get(f"INNER_CIRCLE_{c['kind'].upper()}", "0") in engine.YES for c in cfgs):
        bits.append("Consensus")
    d = cfgs[mix["drift_from"]]
    if d["settings"].get(f"DRIFT_{d['kind'].upper()}", "0") in engine.YES:
        bits.append("Drift")
    if s.get(f"DEEP_CUTS_{g}", "off") not in ("off", ""):
        bits.append("Deep Cuts")
    n = cfgs[mix["continue_as"]]
    if n["settings"].get(f"NONSTOP_{n['kind'].upper()}", "0") in engine.YES:
        bits.append("Non-stop")
    if any(c["filters"] and not uses_main(c) for c in cfgs):   # ticks of its own, not the Main Filter
        bits.append(t("Filters"))
    return ", ".join(bits)


# --- Leaving Last.fm (sprint item 3, Ben, 1 Dec 2026) -------------------------------------------------------------
# From 1 Dec 2026 Last.fm's API answers only keys on a Pro account. Once, at start-up, the key is tried: a key that
# Last.fm still takes is left alone, with everything that uses it. Refused, or with no key, every playlist and the
# shared settings that asked Last.fm move to sources that need no key, and the console says so once.
#  - A config whose own kind asked Last.fm alone becomes the shipped tabs for its kind (Artist Matching: Deezer
#    Radio and ListenBrainz; Track Matching: ListenBrainz and YouTube), its Limit To shared out as shipped
#    (thirty gives forty-two and twelve, or fifteen and fifteen), every other setting and its filters kept.
#  - Anywhere else Last.fm was the only source (Top Tracks, Drift's own sources, Radio, the shared .env) it's
#    replaced: Deezer for top tracks, ListenBrainz for artists, ListenBrainz and YouTube for tracks.
#  - Where Last.fm sat beside other sources it's unticked, and Must agree comes down to what's left.

LASTFM_LEFT_KEY = "lastfm_left"
LASTFM_SWAPS = {"SIMILAR_SOURCES": ("SIMILAR_MIN_AGREEMENT", "listenbrainz"),
                "SIMILAR_TRACK_SOURCES": ("SIMILAR_TRACK_MIN_AGREEMENT", "listenbrainz,youtube"),
                "TOP_TRACK_SOURCES": (None, "deezer")}
for _g in ("ARTISTS", "TRACKS", "VIBE"):
    LASTFM_SWAPS[f"DRIFT_{_g}_ARTIST_SOURCES"] = (f"DRIFT_{_g}_ARTIST_AGREE", "listenbrainz")
    LASTFM_SWAPS[f"DRIFT_{_g}_TRACK_SOURCES"] = (f"DRIFT_{_g}_TRACK_AGREE", "listenbrainz,youtube")
SHIPPED_STACKS = {"artists": ("SIMILAR_SOURCES", "SIMILAR_ARTIST_TRACK_COUNT"),
                  "tracks": ("SIMILAR_TRACK_SOURCES", "SIMILAR_TRACK_COUNT")}


def _codes(value):
    return [c.strip().lower() for c in str(value or "").split(",") if c.strip()]


MAIN_SOURCE_KEYS = ("SIMILAR_SOURCES", "SIMILAR_TRACK_SOURCES", "TOP_TRACK_SOURCES")   # what a build asks (Drift's own
                                                                                      # sources only when set to Custom)


def _swap_lastfm(settings):
    """Last.fm taken out of one set of settings (a config's, a Radio's or .env's). Returns the keys changed."""
    changed = set()
    for key, (agree, instead) in LASTFM_SWAPS.items():
        codes = _codes(settings.get(key))
        if "lastfm" not in codes:
            continue
        rest = [c for c in codes if c != "lastfm"]
        settings[key] = ",".join(rest) if rest else instead
        if agree and agree in settings:
            try:
                settings[agree] = str(max(1, min(int(settings[agree]), len(_codes(settings[key])))))
            except ValueError:
                settings[agree] = "1"
        changed.add(key)
    return changed


def _named(keys, settings):
    """Whether a playlist's change is worth naming: a source its builds ask, or Drift's own while set to Custom."""
    return any(k in MAIN_SOURCE_KEYS or settings.get(k.rsplit("_", 2)[0] + "_SOURCES_MODE") == "custom" for k in keys)


def _shipped_tabs(cfg, env):
    """The shipped tabs that stand in for a config whose own kind asked Last.fm alone, or None for any other."""
    kind = cfg["kind"]
    if kind not in SHIPPED_STACKS or cfg["settings"].get(f"INNER_CIRCLE_{kind.upper()}", "0") in engine.YES:
        return None   # Consensus asks a circle of artists one source: it gets that source, not a stack
    key, count_key = SHIPPED_STACKS[kind]
    if _codes(cfg["settings"].get(key, env.get(key))) != ["lastfm"]:
        return None
    stack = SHIPPED_ARTIST_STACK if kind == "artists" else SHIPPED_TRACK_STACK
    agree = LASTFM_SWAPS[key][0]
    try:
        limit = int(cfg["settings"].get(count_key, env.get(count_key)) or 30)
    except ValueError:
        limit = 30
    tabs = []
    for code, shipped in stack:
        share = max(5, round(limit * int(shipped) / SHIPPED_PER))
        if code == "deezer_radio":
            share = min(share, engine.DEEZER_RADIO_MOST)   # one asking gives a hundred at most; 50 is its box's top
        settings = dict(cfg["settings"], **{key: code, agree: "1", count_key: str(share)})
        _swap_lastfm(settings)   # anything else in it that asked Last.fm (its Drift's sources, say)
        tabs.append({"kind": kind, "settings": settings, "filters": list(cfg["filters"])})
    return tabs


def leave_lastfm_in(items, env):
    """
    Last.fm taken out of every playlist (buttons, device playlists, Radio) and out of env (a dict of .env's values,
    changed in place). Returns the names of the playlists whose builds change (Drift's own sources only count while
    set to Custom); items are changed in place, and the caller saves them whenever anything changed.
    """
    names = []
    for b in items:
        changed, named = False, False
        if b.get("kind") == RADIO:
            keys = _swap_lastfm(b.setdefault("settings", {}))
            changed, named = bool(keys), _named(keys, b["settings"])
        else:
            cfgs, out = configs(b), []
            for cfg in cfgs:
                tabs = _shipped_tabs(cfg, env)
                if tabs is not None:
                    out += tabs
                    changed = named = True
                else:
                    keys = _swap_lastfm(cfg["settings"])
                    changed, named = changed or bool(keys), named or _named(keys, cfg["settings"])
                    out.append(cfg)
            if changed:
                b["settings"], b["filters"] = out[0]["settings"], out[0]["filters"]
                b["configs"] = [{"kind": c["kind"], "settings": c["settings"], "filters": c["filters"]} for c in out[1:]]
                b["mix"] = tidy_mix(b.get("mix"), len(out))
        if named:
            names.append(b["name"])
    _swap_lastfm(env)
    return names


def _set_env_keys(updates):
    """Sets keys in .env, keeping every other line as it is (a key not there yet goes at the end)."""
    try:
        with open(engine.ENV_FILE, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return
    seen, out = set(), []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in updates:
            out.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in updates.items() if k not in seen]
    with open(engine.ENV_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def leave_lastfm(report=print):
    """
    Once, at start-up: if Last.fm doesn't take the key (or there is none), Last.fm leaves every playlist and the
    shared settings, said in one line. A key Last.fm takes leaves everything as it is. Last.fm not answering at
    all (no internet) leaves it for the next start.
    """
    con = engine.db()
    if con.execute("SELECT 1 FROM meta WHERE key=?", (LASTFM_LEFT_KEY,)).fetchone():
        return None
    why = "none"
    if engine.LASTFM_KEY:
        engine.LASTFM_REFUSED = None
        try:
            engine.lastfm({"method": "artist.getsimilar", "artist": "Radiohead", "limit": 1})
            why = None   # Last.fm takes the key: a Pro account, left alone
        except engine.LastfmRefused as e:
            why = str(e) or "pro"
        except Exception as e:
            engine.debug(f"Leaving Last.fm: no answer from Last.fm ({e}), so asked again at the next start")
            return None
    names = []
    if why:
        from dotenv import dotenv_values
        try:
            env = {k: (v or "") for k, v in dotenv_values(engine.ENV_FILE).items()}
        except Exception:
            env = {}
        before = dict(env)
        items = load()
        was = json.dumps(items, sort_keys=True)
        names = leave_lastfm_in(items, env)
        if json.dumps(items, sort_keys=True) != was:
            save(items)
        updates = {k: v for k, v in env.items() if before.get(k) != v}
        if updates:
            _set_env_keys(updates)
            for k, v in updates.items():
                os.environ[k] = v
            engine.load_settings()
        if names or updates:
            report(tn("Note: Last.fm now answers only keys on a Pro account, so {count} playlist that asked it uses "
                      "sources that need no key: {names}.",
                      "Note: Last.fm now answers only keys on a Pro account, so {count} playlists that asked it use "
                      "sources that need no key: {names}.", len(names), names=engine.and_list(names))
                   if names else t("Note: Last.fm now answers only keys on a Pro account, so the settings that asked "
                                   "it use sources that need no key."))
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (LASTFM_LEFT_KEY, why or "kept"))
    con.commit()
    return names