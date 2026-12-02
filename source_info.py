"""
Source Info (Ben, 1 Dec 2026): a short note on a source's shape, for the kind of build it's picked for. What it
gives, what it's good at, what to watch for and what it needs, opened from the Source Info link on a source's
Source row (settings_gui). The sources stopped being alike when Last.fm's API went behind Pro: Deezer gives twenty
artists, its radio gives songs, ListenBrainz gives a long list that's only good near the top. The figures come from
the measurements of 1 Dec 2026 (research_notes/mix_measurement_2026-12-01).
"""

from i18n import N_, t

FIELDS = (N_("Gives"), N_("Good at"), N_("Watch for"), N_("Needs"))

# {kind: {source code: (gives, good at, watch for, needs)}}
INFO = {
    "artists": {
        "deezer": (
            N_("Up to twenty artists related to the seed artist, closest first."),
            N_("The closest free match to Last.fm, and at its best in the first ten."),
            N_("Twenty is all there is, and a few small artists have no list at all. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("Nothing."),
        ),
        "deezer_radio": (
            N_("Songs, not artists: about a hundred each time it's asked, by fifty or so artists, and different every time."),
            N_("Reach. On a big collection most of what it names is on the shelf."),
            N_("A little looser than Deezer, and thin where Deezer's crowd isn't yours. It has no top tracks to choose between, so Select From Hits and Consensus don't apply. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("Nothing."),
        ),
        "listenbrainz": (
            N_("Up to a hundred artists that listeners play alongside the seed artist."),
            N_("Big collections: you'll own most of what it names."),
            N_("It leans to the big names, so Radiohead can follow Foo Fighters. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("Nothing."),
        ),
        "youtube": (
            N_("The up-next queue for the track that's playing, read as artists in the order they appear. About ten."),
            N_("Following the mood of one song."),
            N_("It needs a seed track, and the list is short."),
            N_("Nothing."),
        ),
        "ai": (
            N_("As many similar artists as the sentence asks for."),
            N_("Artists the other sources know little about."),
            N_("It can name artists that aren't close, and answers vary between builds. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("An AI key under Settings > Keys. It uses AI credits."),
        ),
        "tidal": (
            N_("Up to two hundred similar artists, closest first."),
            N_("Depth: it goes far further down than Deezer's twenty."),
            N_("How close its lists are hasn't been measured against the others yet. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("A Client ID and Secret, free from developer.tidal.com, under Settings > Keys."),
        ),
        "lastfm": (
            N_("Up to fifty similar artists, closest first."),
            N_("The best match of any source, for those with a Pro account."),
            N_("Since December 2026 its API answers only keys from a Last.fm Pro account. It knows the artist, not the song. For a band that spans genres, use Track Matching."),
            N_("A key from a Last.fm Pro account under Settings > Keys."),
        ),
        "several": (
            N_("Every ticked source is asked, and the artists named by as many as Must agree come first."),
            N_("A tight list, when two sources name the same artist."),
            N_("With two that must agree the list is often short, so the playlist can be too."),
            N_("Whatever each ticked source needs."),
        ),
    },
    "tracks": {
        "listenbrainz": (
            N_("Up to fifty songs that listeners play around the seed track."),
            N_("It follows the song, not the band, so it copes with artists that span genres."),
            N_("It has no answer for about one song in five. Stack it with YouTube."),
            N_("Nothing."),
        ),
        "youtube": (
            N_("The up-next queue for the track that's playing: a few dozen songs."),
            N_("It answers for nearly every song, and follows the song's mood."),
            N_("It rarely names the same songs as ListenBrainz, so don't ask the two to agree."),
            N_("Nothing."),
        ),
        "ai": (
            N_("Songs like the seed track, as many as asked."),
            N_("Songs the other sources have no answer for."),
            N_("It can name songs that don't exist. Those are never played."),
            N_("An AI key under Settings > Keys. It uses AI credits."),
        ),
        "tidal": (
            N_("Tidal's similar tracks for the seed track."),
            N_("It follows the song, not the band."),
            N_("How close its lists are hasn't been measured against the others yet."),
            N_("A Client ID and Secret, free from developer.tidal.com, under Settings > Keys."),
        ),
        "lastfm": (
            N_("Up to fifty tracks similar to the seed track."),
            N_("It follows the song, not the band."),
            N_("Since December 2026 its API answers only keys from a Last.fm Pro account."),
            N_("A key from a Last.fm Pro account under Settings > Keys."),
        ),
        "several": (
            N_("Every ticked source is asked, and the songs named by as many as Must agree come first."),
            N_("More songs to choose from, when no one source has enough."),
            N_("The sources rarely name the same song, so asking them to agree leaves little."),
            N_("Whatever each ticked source needs."),
        ),
    },
    "top": {
        "deezer": (
            N_("The artist's songs in the order Deezer's listeners play them."),
            N_("Free, and it knows most artists."),
            N_("Classical titles come with the composer in front, which 24bit7 sets aside."),
            N_("Nothing."),
        ),
        "listenbrainz": (
            N_("The artist's songs by how many times listeners have played them."),
            N_("Real play counts, which Select From Hits uses to tell the hits from the rest."),
            N_("A smaller crowd than Last.fm's, so little-known artists have thin counts."),
            N_("Your free ListenBrainz token under Settings > Keys."),
        ),
        "ai": (
            N_("The artist's best-known songs, as the AI knows them."),
            N_("Artists too small for the other lists."),
            N_("It has no play counts, so Select From Hits can't tell hits from the rest."),
            N_("An AI key under Settings > Keys. It uses AI credits."),
        ),
        "tidal": (
            N_("The artist's songs in Tidal's order of popularity."),
            N_("It knows most of what's on Tidal."),
            N_("A song can come back in several versions. 24bit7 keeps the first."),
            N_("A Client ID and Secret, free from developer.tidal.com, under Settings > Keys."),
        ),
        "lastfm": (
            N_("The artist's songs by how many times Last.fm's listeners have played them."),
            N_("The biggest crowd, so the counts are the surest."),
            N_("Since December 2026 its API answers only keys from a Last.fm Pro account."),
            N_("A key from a Last.fm Pro account under Settings > Keys."),
        ),
        "several": (
            N_("Every ticked source's list, blended into one."),
            N_("A steadier order, where one source's list is odd."),
            N_("A longer list counts for more in the blend."),
            N_("Whatever each ticked source needs."),
        ),
    },
    "vibe": {
        "ai": (
            N_("A playlist from your description, chosen from songs it believes you may own."),
            N_("A mood or an occasion that no seed track sums up."),
            N_("Answers vary between builds, and what you don't own is left out."),
            N_("An AI key under Settings > Keys. It uses AI credits."),
        ),
    },
}


def note(kind, code):
    """[(label, text)] for a source of a kind, in the chosen language, or [] when there is none."""
    fields = INFO.get(kind, {}).get(code)
    return [(t(label), t(text)) for label, text in zip(FIELDS, fields)] if fields else []
