"""
24bit7 - Simple and Advanced, retired on 1 Dec 2026.

From 2 Nov 2026 the playlist pages had two modes. Simple was a mode, not a view: a playlist built from its first
config alone and the advanced sections were off in every build, their settings kept for a return to Advanced.
With the page rebuilt as a stack of sources that shows only what a playlist uses (+ Add Source, + Add Filter, one
More Options fold), there is nothing left for a mode to hide (Ben: "get rid of advance and make it simple by
design"). What stays here is the upgrade for a listener who was on Simple, so their playlists build as they did:
what Simple kept switched off is written into each playlist as off (buttons._retire_simple).
"""

# What Simple turned off in every build, per kind: the key that holds it and its off value. G is the kind's group.
SIMPLE_OFF = [("AI_MODERATOR_{G}", "off"), ("DRIFT_{G}", "0"), ("DEEP_CUTS_{G}", "off"), ("NONSTOP_{G}", "0"),
              ("INNER_CIRCLE_{G}", "0"), ("SKIP_LONG_CLOSERS_{G}", "0"), ("IF_ALL_ELSE_FAILS_{G}", "0"),
              ("RUN_AFTER_{G}", "0")]


def simple_off(kind, keys):
    """The settings Simple laid over one config of `kind` for a build, kept to `keys` (the kind's own)."""
    g = kind.upper()
    out = {tmpl.format(G=g): off for tmpl, off in SIMPLE_OFF if tmpl.format(G=g) in keys}
    if f"MATCH_TEMPO_{g}" in keys:
        out[f"MATCH_TEMPO_{g}"] = None   # Strict built as Prefer in Simple: see buttons._retire_simple
    return out
