"""
Genre Families and the Same Genre filter (Ben, 3 Dec 2026).

Same Genre keeps a playlist to the seed's own genre, read from your Genre tags: Deezer Radio
from Massive Attack wanders off trip-hop, and a family lets genres that play nicely together
count as one ("Trip-Hop, Downtempo and Lounge", or Jo's "Industrial, Heavy Rock/Metal and
Grunge"). The filter is a playlist's, with two settings: Only the Seed's Genre, or The Seed's
Genre or Family. It goes by each song's own Genre tag, not the artist's, so a band's dance
remix is left out of a trip-hop playlist while its trip-hop songs stay.

A family is a name and a list of genres, made in Settings > Global Filters > Genre Families.
A genre can sit in several families (Downtempo with Trip-Hop in one, with Ambient in
another). Families don't chain: a Trip-Hop seed takes Trip-Hop's own families, not the
families of the genres in them. Nothing ships; the list starts empty, since genres are
named differently in every library.

Kept in the database's meta table as JSON, beside the Global Filters, so a profile carries it.
"""

import json
import uuid

import engine

META_KEY = "genre_families"
MODES = ("off", "genre", "family")   # the filter's settings, as kept in SAME_GENRE_ARTISTS and the rest


def mode_of(value):
    value = str(value or "").strip().lower()
    return value if value in MODES else "off"


def fold(genre):
    """A genre as compared: case and outer spaces don't matter ("Trip-hop" is "Trip-Hop")."""
    return " ".join(str(genre or "").split()).casefold()


def split(value):
    """A Genre field's genres, as JRiver keeps several: "Trip-Hop; Downtempo"."""
    return [g.strip() for g in str(value or "").split(engine.MULTI_VALUE_SEP) if g.strip()]


def tidy(item):
    """A family as kept: an id, a name and its genres, each once, in the order added."""
    seen, kept = set(), []
    for g in item.get("genres") or []:
        g = " ".join(str(g).split())
        if g and fold(g) not in seen:
            seen.add(fold(g))
            kept.append(g)
    return {"id": str(item.get("id") or uuid.uuid4().hex[:8]),
            "name": " ".join(str(item.get("name") or "").split()) or "Family",
            "genres": kept}


def load():
    """Every family, in the order made."""
    try:
        row = engine.db().execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
        items = json.loads(row[0]) if row and row[0] else []
        return [tidy(x) for x in items if isinstance(x, dict)]
    except Exception:
        return []


def save(items):
    con = engine.db()
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (META_KEY, json.dumps([tidy(x) for x in items])))
    con.commit()


def new(name, genres=()):
    return tidy({"name": name, "genres": list(genres)})


def families_of(genre, items=None):
    """The families a genre is in."""
    items = load() if items is None else items
    return [f for f in items if fold(genre) in {fold(g) for g in f["genres"]}]


def allowed(seed_genres, mode, items=None):
    """
    The genres a build may keep, folded, and the families that widened it. "genre": the seed's own; "family":
    those and every genre in a family with one of them.
    """
    keep = {fold(g) for g in seed_genres if g}
    used = []
    if mode == "family":
        for f in (load() if items is None else items):
            if keep & {fold(g) for g in f["genres"]}:
                used.append(f)
        for f in used:
            keep |= {fold(g) for g in f["genres"]}
    return keep, used


def library_genres():
    """
    Every genre in the library held in memory, with its number of tracks, most first: [(genre, count)]. A track
    with two genres counts towards both. The spelling kept is the one most tracks use.
    """
    import library   # here rather than at the top: library imports engine
    counts, spellings = {}, {}
    with library._lock:
        rows = list(library._by_key.values())
    for row in rows:
        for g in split(row.get("Genre")):
            k = fold(g)
            counts[k] = counts.get(k, 0) + 1
            spellings.setdefault(k, {})
            spellings[k][g] = spellings[k].get(g, 0) + 1
    out = [(max(spellings[k].items(), key=lambda s: s[1])[0], n) for k, n in counts.items()]
    return sorted(out, key=lambda x: (-x[1], x[0].lower()))


def track_genres(key):
    """A library track's genres, or []."""
    import library   # here rather than at the top: library imports engine
    try:
        library.ensure_loaded()
        return split((library.track_row(key) or {}).get("Genre"))
    except Exception:
        return []
