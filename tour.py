"""
The section notes (Ben, 2 Nov 2026): what each section of a playlist's page does, then why you'd want it, shown
as the hover note on its title. They were also the pop-ups of Take a Tour, which walked through Advanced's
sections on Artist + Guests' page until 1 Dec 2026, when Simple and Advanced went and a playlist's page showed
only what the playlist uses, so there was nothing left to tour.
"""

from i18n import N_, t

# Two sentences each: what it does, then why you'd want it. Keyed by the section's English title.
SECTION_NOTES = {
    "Sources": N_("Which services suggest artists or tracks, and how many must agree before a suggestion counts. "
                  "Tick more for richer, slower playlists; fewer for quicker ones."),
    "Playlist Selection": N_("How many tracks the playlist aims for and how they're chosen from the artists found, with a "
                             "second line for Seed on Playing Now. Change these when playlists come out too long, too short "
                             "or too samey."),
    "Filters": N_("Rules every track this config finds must pass, such as stereo only or nothing played this month. A "
                  "config uses the Global Filters, the one set for every playlist, unless it's given filters of its own, "
                  "so one can draw on the whole library while another stays strict."),
    "Mix": N_("Two or more configs are shuffled together, and nothing plays twice. Mix says which one Drift runs from "
              "and which one Non-stop carries on as."),
    "Consensus": N_("Takes the seed's closest few artists and keeps only the artists their own lists agree on, so every "
                    "pick is vouched for twice over. Tight and sometimes short, so there's a fallback to plain matching "
                    "if it finds too few."),
    "Moderator": N_("Checks the finished playlist once with your AI and removes tracks that clash with the seed's tone, "
                    "energy and mood, saying why. Worth having on when a playlist keeps landing one jarring track; it "
                    "spends a little AI credit each time."),
    "Drift": N_("When a playlist comes up short, searches again from what's already been found, round by round, until "
                "it reaches its length. Have it on when seeds run short and you'd rather the playlist filled out than "
                "stopped."),
    "Deep Cuts": N_("Tops the playlist up with tracks you've played least in the seed's genre, spaced through it or "
                    "shuffled in. It gives the corners of your collection a turn."),
    "Non-stop": N_("When the last track of a playlist starts, more are added to the end so the music doesn't stop. Keep "
                   "It Tight stays close to the original playlist; Wander follows the music as the evening goes on."),
    "Shortcut": N_("Keys that build this playlist from anywhere in Windows, even with 24bit7 in the tray. Useful for the "
                   "one you reach for most."),
    "Hidden Tracks": N_("Some albums hide a bonus track after a silence at the end of their last track. Listen for "
                        "Them checks an album's last track over five minutes and moves on where the silence starts. "
                        "It can cost you the end of a song with a long silence before its final section. A file "
                        "Windows can't read (DSD, APE, WavPack) is left out instead. Over Minutes leaves out every "
                        "album's last track longer than the minutes you set, songs and all. Albums you ask for by "
                        "name always play in full, and while 24bit7 is closed the hidden track plays. To leave out "
                        "long tracks altogether, turn on Long Tracks under Settings > Global Filters."),
    "If All Else Fails": N_("What happens when a build finds nothing: shuffle the seed's genre, run a file or play a JRiver "
                            "playlist. Have it on so a quiet seed never leaves the room silent."),
    "Run After Building": N_("Runs a file of yours once the playlist is in JRiver, such as a script that dims the lights. "
                             "Only when the build worked, and never when Non-stop adds more."),
}


def note_for(title):
    """The note for a section's English title, in the chosen language, or None."""
    text = SECTION_NOTES.get(title)
    return t(text) if text else None
