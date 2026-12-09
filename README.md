# 24bit7

**Perfect playlists and music discovery for JRiver Media Center.**

If you host your whole music library locally in JRiver, you get bit-perfect playback and none of the discovery. Streaming services will happily tell you what to play next; JRiver will not. 24bit7 fills that gap, using recommendation data from Deezer, ListenBrainz, YouTube Music, Tidal and an AI model, matched against the music you already own. None of it needs a paid account.

[![Watch the 24bit7 demo](https://img.youtube.com/vi/_7KZt4paaGY/hqdefault.jpg)](https://youtu.be/_7KZt4paaGY)

**It works live.** Play any track in JRiver, press a button, and Playing Now is rebuilt around it while the music keeps going. There is nothing to export, no listening history to upload and no second app to keep in sync: whatever is playing right now is the seed. Run it mid-album, mid-track, whenever the mood shifts.

**New in 1.11.0: a console that keeps everything, and a manual.** Every build is written the same way, with problems in red and notes in amber, and the console has a tab for the Main Window, each Alexa device and a Log of the last 50 builds from each. The zip now includes a user manual as a PDF, opened from the new Settings > About.

You don't have to own the seed either. Type any artist and track into the Search tab and 24bit7 builds a playlist around it, from your library or, with Output set to YouTube, from YouTube. That second route needs no library, no keys and no JRiver.

Everything it can't find in your library is logged, so the misses become a shopping list.

The name is a throwback to an old username. Read it as 24-bit and 24/7: audiophile and always on.

The **[user manual](docs/MANUAL.md)** explains every part of the app, page by page. The Windows download includes it as a PDF, opened from Settings > About.

---

## What it does

A row of playlists on the **Play** tab, three to start with, two of them with a menu of more behind a small arrow, and as many of your own as you like, plus **More Options**. The seed is whichever of the three small tabs is showing when you press one: **Now Playing** (whatever JRiver is playing right now), **JRiver Playlists** (one of your own playlists, to play as it is or embellished with new tracks) or **Search** (any artist and track you type, owned or not).

| Action | What you get |
|---|---|
| **Similar Artists** | A playlist built from artists similar to the seed, blended from whichever sources you have enabled. Each artist (the seed included) contributes a random pick from its top tracks, so the same seed gives a different playlist every run. Its arrow opens a menu: Artist Matching (the button itself), then the three below. |
| **Track Matching** | In Similar Artists' menu. A playlist of tracks like the seed track, suggested track by track by ListenBrainz and YouTube Music (or Tidal, or AI), stacked, so a playlist follows the song rather than the artist's reputation. |
| **Consensus** | In Similar Artists' menu. The seed's three closest artists, then only the artists their own lists agree on. Tight, and sometimes short, which the console says. It's Artist Matching with Consensus on. |
| **Artist's Top Tracks** | Fifteen of the artist's most popular tracks that you actually own, in random order (its menu calls the button Top 15, Random). From the Search tab it needs only the artist. |
| **Top 10, Best First** and **Top 10, Best Last** | In Artist's Top Tracks' menu: the ten most popular, best first, or the same ten with the least popular first. |
| **AI Playlist** | Type a mood or scene, pick More tracks like the song that's playing, or pick one of three AI suggestions, and the AI picks a playlist to match from your library. |
| **Radio** | No seed: a station of what you listen to, made from your plays and MusicBrainz's genres, each station with pillar artists, your own most played. Each round is Consensus over a few pillars, and it plays on all evening. A playlist of its own kind, so it drags, deletes and comes back like the others. Its page sets how many stations there are, renames them, and holds one set of settings for every Radio button. The arrow lists the stations, to split, join back or add as buttons. |
| **+** and right-click | **+** opens the Add a Playlist window: **From Existing** (every playlist, the devices' own included: Add or Create Copy puts a copy on the row), **From Template** (the four kinds as shipped, Consensus or a Top 10, on the row at once) or **New** (a blank slate: its page opens under Settings > Playlist Settings with the name box ready, and choosing a Kind and a Source says what it builds). Right-click a playlist to rename, duplicate, move or delete it; hold one to drag it along the row, the others moving aside as you go, onto the Settings or Delete pill that appears over the console (or Use Its Settings, while More Options is open), or over another playlist for a moment to nest it there: the other's button grows an arrow and a menu, runs the row you make its default, and every page has a Title in Menu for how its row reads in a menu. Each playlist is a whole recipe: one source or several stacked (each a Kind and where its suggestions come from, with its counts), its filters, what happens when it comes up short or ends, and a shortcut. |
| **More Options** | Opens a row underneath with **Seed** (Current Track or Playing Now), **Mode** (Play or Review), then **Moderator**, **Deep Cuts** and **Non-stop**, which override every playlist's own settings while the row is open (closed, each playlist's page decides), **Show Credits** (producer, engineer and other credits for the current album, from Discogs; not offered from the Search tab, which has no album to look up), **Top-Up** (the next playlist goes into what's left of Playing Now instead of replacing it), **+ Add JRiver Playlist** (see below) and a **?** that switches the hover notes on. It remembers whether it's open. |

**Output**, to the right of the Zone line, decides where the finished playlist goes: **Same zone** (the default: the zone you seeded from), any JRiver zone by name, or **YouTube**, which opens it in your browser as an instant playlist. The **Zone** dropdown on the Now Playing tab picks which zone you seed from.

Two supporting tabs:

- **Discover** lists every track a run looked for, whether it was found (hit) or not (miss), filterable by session and searchable across all fields. Select a row and every site you have ticked has its own button along the bottom: one click, one browser tab. Stores (Bandcamp, Qobuz, Bleep, Beatport and more) and YouTube search for the artist and track; reference sites (Wikipedia, Discogs, AllMusic, MusicBrainz) search for the artist, so you can browse the discography. If your favourite site is missing, add up to three of your own under Settings > Discover. Misses are one click from purchase. **Label** finds who released the selected track and opens the label on Bandcamp (see below). Tick any rows (or Select all) and **Create YouTube playlist** opens them in your browser as one playlist, so you can hear the misses before you buy; **Create Tidal Playlist** puts them in your Tidal playlist called 24bit7 instead. **Clear all** empties the history, and **Clear selected** removes just the ticked rows; both ask first.
- **Settings** holds all keys and preferences, in boxed sections; rest the pointer on a setting's title for its explanation. **Playlist Settings** lists your playlist buttons, and **Devices** what each Alexa device runs, with one page per playlist: Source and Playlist Selection, Filters with + Add Filter, The Finished Playlist and More Options. Changes save immediately and the running app picks them up without a restart.

---

## How it works

24bit7 is a small set of Python files:

- `engine.py` does all the work: talks to JRiver, queries the recommendation sources, matches results against your library, builds the playlist, sends it to JRiver or YouTube, and logs the outcome. It has no user interface and reports progress through a callback, so it can be driven by any front end.
- `gui.pyw` is the Tkinter desktop app: the main window with its three tabs, the Now Playing and Search panel, and a log pane fed by the engine. `settings_gui.py` and `discover_gui.py` hold the Settings and Discover tabs.
- `tabs.py` draws the tab bars. Windows flattens the standard ones and ignores their colours, so the app draws its own. Every tab colour lives in one palette in that file.

### Blending

Each enabled source returns a ranked list of similar artists. 24bit7 merges them with position weighting: an artist near the top of one list scores well, an artist appearing on several lists scores better. It fetches deeper than it needs and trims the result, so the final list reflects agreement between sources rather than the quirks of any one of them.

With Several Sources chosen, **Must agree** (on a playlist's page) sets how many of them have to suggest an artist before it is used: Off, 2, 3 and so on, up to the number of sources ticked. Higher means a smoother playlist with fewer wildcards, but less chance of discovering something new. If too few artists clear the bar, 24bit7 relaxes it one step at a time, never below 2, and says so in the log. Session-based recommenders in particular will offer whatever else their listeners had on that day, and this is what keeps that noise out of the playlist.

### Track Matching

Similar Artists asks "who sounds like this artist?". Track Matching asks "what sounds like this song?", which follows the mood of the seed far more closely: two songs by the same artist lead to different places.

- **Its sources**: ListenBrainz (similar recordings from listening data), YouTube Music (its up next queue), Tidal (its similar tracks), AI (picks from the AI you choose under Settings > Keys > AI, using a little of your credit per build, or nothing with Ollama) and Last.fm with a Pro account's key. ListenBrainz and YouTube Music need no key, and the shipped Track Matching stacks the two, fifteen each.
- **Blended by track.** A track two or three sources agree on ranks above one only a single source suggests. **Sources that must agree** works as it does for artists, and if too few agreed tracks are in your library it is relaxed a step at a time, with a line in the log.
- **A Track Matching source** sets the length, the most tracks any one artist gets (the seed artist included), the order (shuffled, or most similar first) and Drift, for when the library falls short.

### Fast start

With nothing playing on the output zone, a playlist used to arrive all at once when it was finished. Now the first track found starts straight away and the rest of the playlist follows it into Playing Now as it is built, so music starts within a second or two. It applies to searches, voice commands and AI Playlists, with JRiver output (a YouTube link is made once, so it still waits for the full list). Artist's Top Tracks uses it in popular order, starting on the most popular track you own. "Shuffle songs by" opens on a random pick from the artist's top five. There is no setting: when music is already playing, there's nothing to wait for anyway.

### Drift

Similar Artists, Track Matching and AI Playlist each have a target length, and a library doesn't always have enough to reach it. With **Drift** switched on (on each playlist's page, Off by default), 24bit7 searches again from what it has already found, three seeds a round, looking up either their similar tracks or their similar artists, whichever **Drift using** is set to. **Keep It Tight** seeds only from the first round's tracks, so nothing strays more than two steps from your seed (it can finish short, and says so). **Spread** seeds from across the whole playlist, Drift's own finds included, so it travels further while branching in several directions. **Rounds** sets how many times it tries, from 1 to 6. More rounds fill more gaps but wander further from where you started, which is why it stops at 6 regardless. With JRiver output the first pass is queued straight away and each round is added to the end as it is found, so the music never waits for Drift.

**Drift sources** sets where those rounds look. **Same as the Sources**, the default, uses the playlist's own sources. **Custom Sources** gives Drift its own source ticks and its own **Sources that must agree**, so the first pass can stay steady and Drift's rounds can be more adventurous: Deezer alone for Similar Artists, say, with Deezer and ListenBrainz agreeing on 2 to fill the gaps. The ticks follow Drift using, similar-artist or similar-track sources, and each set is kept separately. The log names the sources each round used.

In an AI Playlist, Drift using similar artists or similar tracks adds more from your music sources, not the AI, and the settings and log say so: "Similar artists (no AI)". It can also drift using **AI**: each round asks the AI again with your description, telling it what has already been found or tried so it suggests something new. That uses a little AI credit per round (nothing with Ollama), so it's never the default; pick it if you want it.

### Deep Cuts

The sources lean towards the well known, so in a big collection some corners never come up. **Deep Cuts** (Off, Spaced or Shuffled, on the page of every playlist but an Artist's Top Tracks one) adds to each build from them, by **Add Deep Cuts by** on the same page (10% to start, so three more on a 30-track playlist; 100% is an even mix). The genre is the seed track's own Genre tag. Similar Artists picks from the fifth of that genre's artists you've played least in the last year, across all their tracks, then plays one of their best known tracks; Track Matching and AI Playlist pick from the genre's least played fifth of tracks. One per artist, nothing already in the playlist, no short interludes or hidden closers, and your Filters, Skip Played and the Moderator all apply. It uses only your library and its tags, so it works best when your genres are well organised; with no genre to go on, the console says so and nothing is added.

### Moderator

Most playlists are right apart from one track: the stadium anthem in the middle of a run of acoustic songs. The Moderator is an optional check that catches it. When it's on, each playlist (and each Drift round) goes to the AI's quick model once (Claude Haiku on Anthropic, or the quick model of the AI you chose), with the seed and the list of tracks, and it removes the ones that would jolt a listener out of the mood. It judges tone, energy and mood only, and genre is never a reason on its own: a folk song and an electronic track can sit together, and two songs in the same genre can clash. It keeps anything it doesn't know well enough to judge, and logs each removal with its reason. How hard it looks is up to you:

- **Relaxed** removes only clear clashes, at most a fifth of the tracks.
- **Balanced** removes anything that noticeably shifts the tone, energy or mood away from the seed, at most two fifths.
- **Strict** keeps only tracks that sit close to the seed, however many that leaves. Drift can top a short playlist up.

It's **Off** by default. A few extra tracks are found up front, more at the stricter levels, so the ones it removes are replaced. The fast start track is never checked, and Artist's Top Tracks isn't moderated, since it's one artist.

It needs the AI set up under Settings > Keys and uses a little credit each time, a fraction of a penny per playlist (nothing with Ollama); the first time you switch it on, 24bit7 says so. Without that the option is greyed out. If the check fails or the credit runs out, the playlist builds as normal and the log says why. Add it with + Add Filter on the playlist's page. It applies to Artist Matching and Track Matching. An AI Playlist's own picks are never checked, because the AI has already picked every track against your description, but its Drift section has **Moderator on Drift tracks** for what Drift adds from your sources. It's greyed out unless Drift is on and isn't using the AI. A voice command follows the playlist its device runs (see Voice Commands below).

### The console

The console on the Play tab shows what each build did, written the same way every time: the time and what was built on the first line, the steps beneath it, `Note:` (amber) for something to know, `Problem:` (red) for something that went wrong, AI lines in magenta, and one closing line: `Done: 30 tracks queued in Speakers, 62 not in library, 14 s.` **Simple** hides the debug lines and **Advanced** shows them; they're always recorded, so switching works on the build already there.

A small green arrow at the top of the console opens its tabs: **All**, **Main Window**, one per Alexa device, and **Log**. Each tab shows its own latest build, so a voice command in the kitchen doesn't wipe a build you're reading at the PC, and a command that fails shows under its device with what Alexa said. The **Log** lists the last 50 builds from each source, newest first, with the zone, button, sources, tracks queued and missed, what the Moderator did and any problems. Each time Non-stop adds more, the round is numbered in its chain (001, 002, 003). Double-click a row, or click **Load to Console**, to open that build, then Copy, Query or Export it.

### Console Query

When a playlist comes out short or odd, you can ask why. Tick **Enable Console Query** in Settings > Other (it's off by default, and asks before it switches on), then click into the console and press **Query**. Type a question under the console and press Enter: "Why was this track included?", "Why was the playlist so short?", "What did the Moderator remove?". The answer appears in the console in magenta, and the box stays open for follow-ups.

The AI's main model, the one AI Playlist uses, is sent what's in the console, what's playing, your settings as builds use them (every playlist with its sources and filters, the More Options switches and Radio's stations, with every key, token, password and user name left out), and 24bit7's manual in the language the app is in, so it knows the rules and names controls as the screens do. It explains what most likely happened and suggests up to three changes, each with where it is, which playlist and source, and what to set it to. Plain music questions, such as which album a song is from, are answered from general knowledge. Running from source, it reads the manual in the folder; the packaged app downloads it once from GitHub, for the version you're running. Query reads the build on screen, which can be any of the last 50 opened from the Log; switching the console to Advanced first sends the debug lines too. It costs a few pence for the first question and, with Anthropic, much less for follow-ups within a few minutes. It isn't available with Ollama, as it sends more than a local model can hold. Clear empties the console, and with it what the AI can see.

### Reporting a problem

Do the thing that went wrong (or open the build from the console's Log), then click into the console and press **Export to Log**; with the console's tabs open, it's at the top right. 24bit7 writes a dated file to the `logs` folder beside it (version, Python, Windows and JRiver versions, library size, your settings with every key and password hidden, and the build on screen, debug lines included) and opens the folder with the file selected. Attach that file, or paste it, when you report the problem. Keys never appear in it.

Running from source, `py -m pytest tests` runs 24bit7's test suite against a fake JRiver, fake music services and a mock Alexa, without touching your library, settings or keys; tests\README.md explains it.

### Hidden tracks

Some albums end on a track that runs on after a long silence into a hidden bonus track, which feels completely out of place in a playlist. The sources can't help, because they report the long album version too. So the Hidden Tracks section on each playlist's page skips the last track on an album when it runs longer than a set number of minutes, 6 by default, and each playlist can set its own. Albums, songs and playlists you ask for by name always play in full.

### Skip tracks played recently

Each playlist's page can leave out anything JRiver has played in the last so many days, 1 by default, so a favourite doesn't come round again the same evening. It reads JRiver's Last Played date from the library 24bit7 holds in memory, so it costs nothing. The seed track is never left out, and Drift, if it's on, fills the gaps. It's off by default.

### Non-stop

A playlist used to end. With **Non-stop** switched on for a playlist on its page, 24bit7 watches the zone, and when the last track of a playlist it built starts playing, it adds more to the end. **Keep It Tight** reseeds each time from a track of the original playlist, a different one each time, so the evening stays close to where it started; once every track has been used it carries on as **Wander**, which follows the music wherever it leads. Each playlist sets how it carries on:

- **Similar Artists and Track Matching** add more using similar artists or similar tracks (**Play using**). Wander seeds from the **last track**, so the music wanders as the evening goes on, or the **2nd track**, the first pick after the original seed, so it stays closer to how it started.
- **Artist's Top Tracks** can first play the rest of the artist's songs in your library, shuffled (up to 20 by default, or unlimited), then carries on from their most popular track.
- **AI Playlist** can ask the AI for more (More from the AI), or carry on with similar artists or similar tracks, which use no credit.

A playlist keeps following the Non-stop settings of the playlist that built it, all evening (a stack of several sources carries on as its first source), and every round passes through that playlist's filters and skips anything the zone already had. Only playlists 24bit7 sent get more: an album or playlist you start in JRiver yourself ends as normal. Each last track triggers one round, so a paused or repeated track can't set off a pile of builds.

### Filters

Filters are named and shared, made under Settings > Global Filters. Every playlist goes by the **Global Filters** unless its page says Use Global Filters: No, when it goes by its own ticks. A build runs under its playlist's filters, Drift rounds and what Non-stop adds included. Where several apply, a track must pass them all. Each filter has:

- **Only pick from:** a JRiver playlist or smartlist, so only its tracks can be used. Set up any filtering you like in JRiver's smartlist editor and 24bit7 respects it.
- **Rules**, matching all or any: Rating (any of 0 to 5, where 0 is unrated), Year, Last played, Play count, Date imported, Genre, Artist, Album, Duration, File type, Bit depth, Sample rate and File location. "Sample rate at most 48 kHz" saves JRiver converting on the fly for a Sonos.

Tick **In Global Filters** on a filter and it applies to every playlist that uses them. **Skipped Tracks** comes ready-made and off: it leaves out a track you've skipped by voice twice, and an artist with three such tracks (both numbers set on its page), and lists what it's leaving out, each with Let Back In.

A track with no value for a field (no year, say) passes that rule, and the log counts them. The seed track is never filtered out. Each build's log names the filters that applied and how many tracks they left out. Albums, songs, shuffles and JRiver playlists asked for by voice play as asked.

### Keyboard shortcuts

Each playlist can have a key of its own, set in the Shortcut row of its page under Settings > Playlist Settings. Settings > Other > Keyboard Shortcuts gives Shuffle Songs by Artist, Switch Zones, Switch Profiles, Keep It Going and each saved profile a key. They work anywhere in Windows, even with 24bit7 in the tray, so a remote that sends key presses (a Flirc, a Harmony, a phone app) can start a playlist from the sofa. Nothing is assigned until you choose; letters and numbers need Ctrl, Alt, Shift or Win, and F-keys and media keys can be used on their own. If another program already owns a combination, 24bit7 says so beside it.

Shortcuts act on one zone (**Shortcuts apply to which zone**: the zone shown in Now Playing, or one you pick) and seed from its current track. If its Playing Now is empty, they seed from the last track JRiver played, and so do the Play tab's playlists.

### Label

Buying from a label's Bandcamp page supports the artist and the people who put the record out. The **Label** button in Discover finds who released the selected track: MusicBrainz first (the track's earliest official album, then single or EP, skipping compilations), then Discogs if you have a token. It opens the label's own Bandcamp page when MusicBrainz links one, or a Bandcamp search for the label otherwise. A self-released track opens the artist on Bandcamp, and if no source knows the label, it falls back to a Google search. Each answer is cached, so a second click is instant.

### YouTube Music as a source

The other sources answer "who is similar to this artist?". YouTube Music has no such question, so 24bit7 asks it a different one: "if someone is playing this track, what would you play next?" The answer is a queue of around fifty tracks chosen for the mood of the track, not the reputation of the artist, so two songs by the same artist can lead to different places.

- **Ticked alongside other sources**, the queue is boiled down to its artists in order of appearance, and that list votes in the blend like any other. YouTube's own pick for an artist joins the pool of their top tracks and is drawn at random with the rest.
- **Ticked on its own**, Similar Artists plays the queue as is: each track is looked up in your library and the hits are queued in YouTube's order, with no blend and no shuffle. YouTube weaves the seed artist through its queue at about one track in four. A library tips that balance, because you probably own everything by the artist you are playing and only some of the rest, so 24bit7 keeps the seed artist to about a quarter of the finished playlist.

It needs no key and no sign-in. It does rely on an unofficial library, ytmusicapi, which imitates the YouTube Music website. When YouTube changes something it can break until that library catches up.

### Output: a JRiver zone, YouTube or Tidal

With Output set to YouTube the playlist is built exactly as before. Then each track's video is looked up and the whole list opens in your browser as an instant playlist: no sign-in, nothing saved to an account, and up to 50 videos, which is the most YouTube allows in one playlist link (**YouTube playlist length** in Settings > Other > Additional Outputs sets the number). Tick **Prefer official music videos** there to play the artist's own video where YouTube has one; videos can run longer than the song, and a few may not play in every country. JRiver isn't touched. There is no library check, so nothing is a miss: every track found is logged to Discover as a hit. A video is only accepted if the artist matches, because a cover is worse than a gap.

Be clear about what this is for. YouTube audio is lossy, and 24bit7 exists because of a library of music worth owning. YouTube output is the way to hear something before you buy it, or to build a playlist for someone who doesn't own any of it.

Tidal works the same way, but into a real playlist in your Tidal account: each build replaces the tracks of your playlist called **24bit7** (made the first time), so it's there in the Tidal app, on the web and on your phone. Tracks are found on Tidal by artist and title with the same rules as everywhere else, the studio version first; a test on real builds found about 96 in 100. Tidal answers about two requests a second, so a first build of 30 new tracks takes around half a minute, and repeats are quick from the cache. Rename the playlist in Tidal to keep it: 24bit7 only ever fills the one called exactly 24bit7. Setting up takes a one-off **Sign In to Tidal** under Settings > Keys (its **?** has the steps for your developer.tidal.com app), then tick Tidal under Settings > Other > Additional Outputs.

### Library matching

Recommendations arrive as names. Names are messy. 24bit7 handles accents (Trüby Trio, with or without the umlaut), typographic punctuation (MusicBrainz spells alt-J with a Unicode hyphen that looks identical and matches nothing) and version suffixes on track titles (including soundtrack credits such as "- From 'Casino Royale' Soundtrack"), and it treats "&" and "and" as the same word before deciding whether you own something. It deliberately matches on names rather than MusicBrainz IDs, because most personal libraries aren't tagged with them.

Since 1.3.0 the whole library is also held in memory when 24bit7 starts, about a second's work for a library of well over 100,000 tracks, and refreshed in the background. Track Matching and voice commands match against it instantly, and it finds compilation copies of a track, including libraries that tag compilations as "Artist - Title" under the series name.

Two cases earned their own rules in 1.2.0:

- **Inverted sort names.** A library tag of "XX, The" is flipped to "The XX" before any source sees it. A source handed a name it doesn't recognise will guess at the nearest popular artist, and its suggestions then describe the wrong act entirely.
- **Dotted initials.** Sources say UNKLE; the library says U.N.K.L.E. Every spelling is searched and the results are merged, because a search for the undotted name finds remix credits and compilation titles but not the artist's own tracks.

Bracketed words in a title count either way. "Long Cool Woman (in a Black Dress)" finds a library tagged "Long Cool Woman in a Black Dress", and the reverse, while brackets holding a version tag or a credit, such as (Remastered), (Live) or (feat. ...), are still ignored. On the development library, 4,196 of 4,390 such titles used to miss whenever a source wrote them the other way.

JRiver's multi-value fields are understood too. An artist tagged `Angus Stone;Dope Lemon` is treated as either name, not a combined one: both are seeded, both match in the library, and a track that surfaces under each is queued once.

Band credits are matched both ways round. A source's "The Jimi Hendrix Experience" finds a library tagged "Jimi Hendrix", and the reverse, when the title matches too. Only three shapes count: "The" plus the name plus a band word (The Jimi Hendrix Experience), the name followed by and, & or + (Bob Marley & The Wailers matches Bob Marley), and the name after one of those at the end (it also matches The Wailers). "Of" never counts, so Eagles of Death Metal won't match Eagles, and nor does a bare suffix such as Boston Pops. "At most N per artist" counts the artist as tagged in your library, so both credits share one allowance. Each such match is logged as "Matched on band name".

### Queueing

New tracks are queued around the current one: everything else in Playing Now is cleared, the current track keeps playing with no gap, and the new playlist follows it. The result is that Playing Now is exactly "what I was listening to plus what 24bit7 chose", which saves cleanly as a JRiver playlist.

A playlist built from the Search tab follows the same rule: whatever is playing is never interrupted. Only if JRiver is stopped does the new playlist start by itself, opening with the track you searched for if you own it, and with fast start it begins playing before the rest is found.

With more than one JRiver zone, the finished playlist goes to the zone Output names. A stopped zone starts playing it straight away. A busy zone keeps its current track and queues the playlist after it. If you seed from one zone and send to another, the seed track opens the playlist on the new zone. Settings > Other sets which zones appear, which zone Now Playing opens on, and whether it follows JRiver's active zone. A DLNA speaker such as a Sonos works as a zone once DLNA Controller is ticked in JRiver.

### Adding your own playlists

Open **More Options** and press **+ Add Playlist** to join a JRiver playlist or smartlist to the next build from the Play tab. Each row has a handle to drag it up or down, the playlist, and how it joins:

- **Add before**: its tracks play first, in the playlist's own order.
- **Add after**: its tracks follow 24bit7's, in their own order.
- **Mix**: its tracks are woven through 24bit7's. **Spaced evenly** spreads both lists over the whole playlist so they finish together; with equal lengths that's one of each in turn. **Mixed randomly** scatters them.

Rows play in the order they're listed, so two Add after playlists follow one another, top to bottom. The picker shows the playlists you use most first, then the rest A to Z, with a search box; the x at the right of a most used playlist takes it out of that list, nothing more. Each change is noted in the console, saying what the next build will do.

The playlists come through exactly as JRiver gives them, so a smartlist's own rules (ratings, play history and so on) decide what's in it. 24bit7's filters, recent-play skip and hidden-track check leave them alone. The only thing it drops is a song already in its own picks, so nothing plays twice. With a playlist added, Drift finishes before anything is sent, so Add after really does come last. With Add before and a stopped zone, fast start plays that playlist's first track.

If nothing matches your library, the added playlists still play on their own, so a build never leaves you with silence.

Added playlists are for the Play tab only, and only with JRiver output. Voice, keyboard shortcuts and non-stop don't use them, and YouTube output leaves them out with a note in the log. The rows are remembered between runs, and a line under them says what the next build will do.

### Run after building

Each playlist's page can run a file of your choice once its playlist is in JRiver: a .bat, an .exe, or a PowerShell or Python script. It runs in the background after every build, whether or not anything matched, and isn't told anything about the playlist, so it can do whatever you like. A playlist of your own has its own, so a voice command's playlist can run something different. It doesn't run when Non-stop adds more.

### Voice Commands (optional, advanced)

24bit7 can take commands from an Alexa skill you host yourself. This is not a one-click setup: you need your own Amazon developer account and Alexa-hosted skill, a Tailscale Funnel (or similar) to let Amazon reach 24bit7 on your PC, and 24bit7 left running, which Start with Windows and the tray take care of. The skill's code and interaction model are in the `alexa` folder of this repository. The user manual's **[Voice Commands](docs/MANUAL.md#voice-commands)** chapter explains what it does, and **[Setting up the Alexa skill](docs/MANUAL.md#setting-up-the-alexa-skill)** takes you through every step. Both are linked from Settings > Voice Commands and Settings > About too.

Settings > Voice Commands holds the key the skill sends. Each Alexa device has a tab under Settings > Devices: its name, the zone it plays to, and what each phrase runs: the device's Own Settings, any of your playlists as it is, or another device's settings. Two rooms can run two sets of settings side by side, for A/B testing or for different people.

Once it is set up, each device plays to its zone:

| Say | You get |
|---|---|
| "songs by *artist*" | The device's Songs By (Artist's Top Tracks to start with) |
| "music like *artist*" | The device's Music Like (Artist Matching), seeded from the artist's most popular track |
| "tracks like *song*" (or "*song* by *artist*") | The device's Tracks Like This (Track Matching) |
| "genre *anything*" | The device's Genre (AI Playlist) |
| "album *name*", "song *title*" | Plays it now, replacing what's playing |
| "playlist *name*" | Plays one of your JRiver playlists or smartlists now, with its settings from Settings > JRiver Playlists |
| "shuffle songs by *artist*" | Every track by the artist in your library, shuffled |
| "skip", "next" | The next track in that device's zone |
| "who is this", "what's playing" | Alexa says the track, artist and album playing there |
| "more like this" | Track Matching from what's playing, queued after the current track |
| "switch", "switch to *zone*" | Moves what's playing to another zone, at the same song |
| "stop", "pause", "resume the music" | On that device's zone |
| "keep it going" | Non-stop, once, for whatever is playing there |
| "radio *station*", or "radio" | One of your Radio stations; "radio" alone lists the last five played |
| "top up", then a command | The next command joins what's left of Playing Now instead of replacing it |
| "list commands" | Alexa reads the commands once |

When a command is accepted, Alexa plays a short tone rather than talking over the music, which with fast start follows almost at once. When several albums or songs share a title, Alexa asks which artist, and you answer with the name ("Godsmack", or "by Godsmack"). When two playlists share a name, she asks which one, and you answer "by smartlist", "by playlist" or "by" and the folder.

**Settings > JRiver Playlists** decides how your own playlists play when you ask for them: **Shuffle**, **Blend** (new music woven through the playlist, one for one, from similar artists or similar tracks, up to 50 songs), **Non-stop** (No, Similar artists or Similar tracks), **Reseed from** and **Skip recent**, either one row for every playlist or a row each. The table shows each playlist's folder and whether it's a smartlist, sorts by folder or name, and can show one folder at a time. A playlist with nothing changed plays exactly as JRiver has it. No command starts with "play", because Alexa tends to hand anything starting "play" to a music service instead of the skill. The skill name is up to you; the one in this repository is "needle drop", chosen because Alexa kept mishearing the first one.

### Start with Windows and the tray

Settings > Other > Windows has three ticks. **Start with Windows** launches 24bit7 when you sign in (a per-user startup entry, so no admin rights). **Start in the tray** keeps the window hidden when Windows starts it. **Close to tray** makes the window's close button hide 24bit7 rather than quit, so voice keeps listening; quit from the tray icon instead. For voice after a restart, set JRiver Media Center or Media Server to start with Windows as well. Media Server on its own is enough for everything 24bit7 does.

### Speed

A first run on a new seed has to ask every source about every artist. 24bit7 asks them all at once, within each service's limits: a few artists at a time for Deezer, and a single lane for MusicBrainz, which asks for no more than one lookup a second. That rule makes ListenBrainz the slowest source on a first run, because every artist needs a MusicBrainz ID before ListenBrainz can be asked about them. The IDs are remembered for good, so each artist only ever costs that second once. With YouTube output, the video lookups run several at a time as well.

On the development PC, a first run of twenty similar artists with YouTube output went from about 90 seconds to 38 with ListenBrainz ticked, and from 38 seconds to 17 without it.

### Cache and history

Every response from every source is cached in a local SQLite database with a configurable TTL (30 days by default). Repeat runs on the same seed cost nothing and hit no external service. The same database records every session and every hit and miss, which is what the Discover tab reads.

---

## Sources

| Source | Used for | Key needed | Notes |
|---|---|---|---|
| JRiver MCWS | Now playing, library search, queueing | No (localhost by default) | Requires Media Network enabled in JRiver. Not needed for Search with YouTube output. |
| Deezer | Similar artists, Deezer Radio, top tracks, discographies, name verification | No | Also used to verify AI-suggested artists exist. Deezer Radio gives songs, about a hundred an asking. Where two Deezer artists share a name, the one whose songs you own wins. |
| ListenBrainz / MusicBrainz | Similar artists, similar tracks, top recordings and listen counts, genres, record labels | Only for top recordings and listen counts (free) | Open data. All-time listening. Select From Hits needs the token. MusicBrainz's genres make Radio's stations. The slowest artist source on a first run. |
| Last.fm | Similar artists, similar tracks, top tracks | A Pro account's key | Since December 2026 Last.fm's API answers only keys on a Pro account. 24bit7 no longer ships a key. |
| Tidal | Similar artists, similar tracks, top tracks | Yes (free developer app) | Marked **!!** in Similar Artists: its artist suggestions are weaker than its track suggestions. |
| YouTube Music | Similar artists and similar tracks from the up next queue, playlist output, Discover playlists | No | No sign-in. Uses the unofficial ytmusicapi library, so it may break now and then. |
| Discogs | Album credits, record labels | Yes (free) | Credits, and a second source for the Label button. |
| Anthropic (Claude) | AI-suggested similar artists and tracks, AI Playlist, Moderator, Console Query | Yes (paid, pennies per run) | Every suggestion is verified against Deezer before it is trusted. The moderator uses Claude Haiku, a fraction of a penny per playlist. |
| OpenAI, Google Gemini or Ollama | The same, in place of Anthropic (Settings > Keys > AI) | OpenAI and Gemini: yes (paid). Ollama: none, it runs on your PC | Untested so far; reports welcome. Console Query isn't available with Ollama. |

Choose a source on each playlist's page, or stack several. Deezer, Deezer Radio, ListenBrainz and YouTube Music need no keys, so 24bit7 works out of the box: Similar Artists ships as Deezer Radio, Track Matching as ListenBrainz and YouTube Music.

Not sure which to choose? **Source Info** on a playlist's page says what each source gives, is good at and needs.

---

## Setup

### JRiver

Enable Media Network in JRiver: Tools > Options > Media Network > **Use Media Network to share this library**. The default port is 52199. 24bit7 talks to JRiver on the same PC by default; if JRiver runs elsewhere, change the host in Settings > Other.

JRiver is only needed for the Now Playing seed and for JRiver output. The Search tab with Output set to YouTube works without it.

### Path A: download and run (Windows)

1. Download the latest `24bit7-v...-windows.zip` from the [Releases](../../releases) page. It's under **Assets** at the bottom of the release, below the two "Source code" downloads, which are only the Python files.
2. Unzip it anywhere you like and run `24bit7.exe`.
3. Windows will most likely show a blue **"Windows protected your PC"** box the first time, because the exe isn't code-signed. Click **More info**, then **Run anyway**. It only asks once.
4. On first run the app opens on Settings. Add keys for the sources you want; each field has a **?** button with instructions for getting that key. Deezer, ListenBrainz and YouTube Music work with no key at all, and a fresh install uses only those.

Your keys and history live in two files next to the exe: `.env` (settings and keys) and `24bit7.db` (cache and discoveries). When you upgrade to a new version, copy those two files into the new folder and you'll carry everything over. Settings from older versions are migrated automatically: the single digital store from 1.0.x becomes the first ticked store, the on/off agreement setting from 1.1.0 becomes 2 or Off, Track Matching' "Top up from Similar Artists" from 1.3.0 becomes Drift, using similar artists, one round, and the single Moderator, Hidden Tracks and Non-stop settings become the starting value on every button.

### Path B: run from source

1. Python 3.10 or newer.
2. `pip install -r requirements.txt` (requests, python-dotenv, anthropic, ytmusicapi, and pystray with Pillow for the tray icon).
3. Run `gui.pyw`. First run behaves as in Path A.
4. Optional: pin to the taskbar with a shortcut targeting `pythonw.exe` and `gui.pyw` as the argument. An icon is included.

All settings live in a `.env` file next to the app. The Settings tab is the intended way to edit it, but it is plain text if you prefer.

---

## What's new in 1.48.0

- **The Phone Remote**, under Settings > Other: a page on your phone, on the home WiFi, with what's playing, Stop and Skip Track, a search of your library, up to six of your playlists and Send To any zone. Scan the QR code, type the code once, add it to the home screen.
- **Recent Playlists**, under Settings > Other: builds kept as JRiver playlists in Playlists > 24bit7 Recent, the last one to twelve or all, so JRemote or Panel on a phone can play them. Save Every Build keeps each one as it finishes; the remote's Save Playlist to JRiver builds without playing.

## What's new in 1.47.0

- **Same Genre**, a new filter for Artist Matching and Track Matching: only songs in the seed track's genre, read from your own Genre tags, song by song. Or the seed's genre and its **Genre Families**, so Trip-Hop can bring Downtempo and Lounge with it.
- **Genre Families**, a new tab under Settings > Global Filters: make families of genres that play nicely together, from the genres in your library. A genre can be in several.

## What's new in 1.46.2

- **Only the filters that do something.** A filter none of a playlist's sources can use no longer shows: Adaptive Selections is gone from a playlist that asks Deezer Radio alone, and from + Add Filter there. Its setting is kept for a source that can use it.
- **Reset to Factory Settings**, under Settings > Other: back to a fresh download, keeping what you tick (keys, devices, zones and start-up, shortcuts, language and theme, the cache with Radio's genres). Your settings are saved as a dated profile first, and **Restore From a Reset** brings any part back.
- **Test My Sources is gone.** Its score measured how many of a source's suggestions you own, which rewards the loosest source rather than the best playlist. Source Info on a playlist's page says what each source is good at.

## What's new in 1.46.1

- **Similar Artists ships as Deezer Radio alone** (42 tracks), not stacked with ListenBrainz, which brings in the big names a seed's fans also play. A 1.46.0 playlist still holding the two tabs as shipped keeps Deezer Radio alone, said once in the console.

## What's new in 1.46.0

- **Life without Last.fm.** Since December 2026 Last.fm's API answers only keys on a Pro account, so 24bit7 no longer ships a key of its own and needs no paid account for anything. The first start moves any playlist that relied on Last.fm onto sources that need no key and says so once. A Pro key of your own still works; a key Last.fm turns away is said once a build, never cached as "nothing found", and Last.fm is greyed with the reason.
- **New defaults.** Similar Artists ships as Deezer Radio (42 tracks) stacked with ListenBrainz (12); Track Matching as ListenBrainz and YouTube Music, fifteen each; Artist's Top Tracks on Deezer.
- **Deezer Radio**, a new source for Artist Matching: songs from the seed artist's radio, about a hundred an asking, picked from the ones you own.
- **One page shape for every playlist.** Kind and Source (with a line under each source saying what it gives, and **Source Info**), Playlist Selection, then Filters with **+ Add Filter**, The Finished Playlist and More Options. **+ Add Source** stacks sources as tabs, shuffled together, nothing twice. Simple and Advanced, the tour, the Mix section and Artist + Guests are gone; nothing you build changes at the upgrade.
- **Devices: Own Settings.** Each Alexa device has its own settings for each phrase, or **Use:** one of your playlists as it is, or another device's.
- **Global Filters**, the Main Filter's new name.
- **Select From Hits on ListenBrainz's listen counts**, which needs the free ListenBrainz token.
- **Radio on MusicBrainz's genres**, pillars all your own most played, and **Match Tempo on Radio**. Discover's Sound uses the same genres.
- **Sources that can't be asked are greyed**, with what they need and where to add it.
- **Deezer finds the right artist** when several share a name (the one whose songs you own), and a composer's name in front of a classical title ("Einaudi: Berlin Song") no longer hides a song you own.
- **The console drops lines in one at a time.** Drift reads past artists the playlist already has. ListenBrainz's Recent choice is gone.

### Earlier: 1.45.0

- **A phone that moves is found again.** When the router gives a phone a new address, 24bit7 finds it across your home network (when it starts and every five minutes), so the Devices tab comes up as it should. Update the phone app too: it now keeps who it is and its code through a reinstall.
- **"Which phone is it?"** A phone with the 24bit7 app that 24bit7 can't tell (a new code, a reset or a new phone) brings up the Devices tab with a line asking which of your phones it is, and its code. It takes over that phone's name, folder and limit.
- **Devices in Settings > Other**: On or Off, so a phone charging by USB needn't bring the tab up, and **+ Add a Device...**, to add a phone before anything has been copied to it.
- **Search's stack settings**: **# Tracks** is a box you type in (one to twenty), then Select From Hits, then Go, under a **Stack Settings** heading. Enter with nothing typed no longer pops up "Type an artist first."

### Earlier: 1.44.0

- **A Devices tab**, after Settings, while a phone answers (plugged in by USB, or with the 24bit7 app open on the WiFi; since 1.44.1). Every device with a green or grey dot for whether it's answering, Rename and Forget, how much is on it against your limit, and two lists side by side: Albums and Playlists. Tick and Delete, with an amber line saying what goes first. A box over Albums adds an artist, album or track you own straight to the phone.
- **Albums and Playlists on the phone.** Save copies a playlist into Music/Playlists, each song named "Artist - Title"; albums you add go into Music/Albums. **Clear Playlists First** clears Playlists only, so your albums stay. What older copies left is sorted into the two once, the first time.
- **Select From Hits**, in place of Most Played: an artist's songs are picked at random from their hits, so each build is different. Off, ↓ (fewer for an artist with fewer hits) or ↕ (up to half as many again for one with plenty).
- **+ Add a Phone Over WiFi looks twice** before saying no phone answered.
- A wrong key in the Alexa skill is explained, rather than heard as 24bit7 not answering; copying one track says "1 track".

### Earlier: 1.43.0

- **Copy to your phone over WiFi.** The new 24bit7 phone app (an APK on the release page) is one screen: open it, and Save's **+ Add a Phone Over WiFi...** finds it by the code it shows, no cable needed. A phone used by USB too stays one device, with one name, folder and limit.
- **A folder on this PC** as a place to copy to, for Syncthing and the like.
- **Clear First keeps what the new playlist needs**, so only what's missing is copied. Without it, the other playlists in the folder lose songs no longer there, and a playlist emptied in JRiver comes off the phone when saved.
- **Open Folder and Manage Folder**, beside Browse: Explorer at the folder, or the folder as its playlists, artists and albums, to tick and delete. Deleting an album takes it out of every playlist that lists it.

### Earlier: 1.42.0

- **Stack albums and playlists.** On Playlists & Albums, each row of the list has **+ Add**: add as many albums and playlists as you like, and Play, Embellish or Save takes the lot. Play Ordered plays them back to back, each in its own order.
- **One Save.** Save Playlist and Copy to Phone are now one **Save**, with **As a JRiver Playlist** and **Copy Tracks To** in its window, so one save can do both. It saves what the last playlist played or, once you've picked or stacked something since, what's in the box, without playing it.

### Earlier: 1.41.0

- **Copy to Phone from Playlists & Albums.** Pick an album or playlist and **Copy to Phone** copies it straight to your phone, without playing it or saving anything in JRiver.
- **Artist and album folders on the phone.** Copied tracks go into artist and album folders, with the playlist's .m3u8 at the top of the folder, and a window shows how the copy is going, with **Stop**. A copy that's stopped or cut off picks up the rest next time.
- **Browse** for the folder on the phone, for music kept somewhere other than Music.
- **Play's arrow plays at once**, as Embellish's does, and stacking artists on Search says one short line each.

### Earlier: 1.40.0

- **Copy a playlist to your phone.** Save Playlist has a **Copy Tracks To** tick: plug in an Android phone by USB and the tracks go into a folder named after the playlist, with an .m3u8 beside them. Name each phone, set a folder and a limit in GB, and tick Clear Music First for a clean slate. Saving the same playlist again copies only what's new.
- **Several artists from Search.** Click into the Artist box for your own artists, **+ Add** a few, and a green **Go** plays so many songs you own from each, shuffled with the artists spread out.
- **Change Zone**, beside Stop and Skip Track, moves what's playing to another zone or to Multiroom: this track from the top, or from the next track.
- **Most Played**, the new name for Use Adaptive Selections, keeps an artist to their widely played songs, and Artist's Top Tracks has a tick of its own for it, so a one-hit wonder gives just the hit.
- **A Radio listen is one session** in Discover, however many rounds it plays, and Deezer finds bands whose names it spells with different punctuation, such as P.O.D.

### Earlier: 1.39.0

- **The Main Filter.** Filters have their own page again, under Settings > Filters. Tick **In Main Filter** on a filter and every playlist that uses the Main Filter, which is all of them to start, goes by it. A config that needs something different says **Use Main Filter: No** and ticks its own.
- **The original plays when you own several copies.** The title asked for comes first, then an album without "live" in its name, then the earliest year, so a later live album or remix no longer slips in.
- **Missing Artists says which album to buy first:** "Most are on Satellite (6 of 7), then Testify (1)", from the artist's discography on Deezer.
- **Radio's stations open with a box.** Click the box, or anywhere left of a station's name, to see its narrower stations; a near miss no longer plays the station.
- **Multiroom carries on when the DAC won't open.** The console says so once, the Sonos plays on, and the main system joins in when its DAC is back.
- **Alexa checks her own connection.** 24bit7 notes the address the skill calls and says in the console if it stops answering. It also says when the skill is older than the one this version ships, and "Which artist?" can be answered with just the name.
- After 24bit7 has had to start JRiver again, the console says what Windows recorded about the crash, and the update window speaks the language 24bit7 is set to.

### Earlier: 1.38.0

- **24bit7 updates itself.** When a newer version is out, the console lists every release since yours with its headline, so you can see whether it's worth it, and **Update Now** downloads it, checks it against the fingerprint published with it, swaps it in and starts it again, keeping your settings, history and profiles and your old copy as a backup. It first appears when the version after 1.38.0 comes out.
- **Restore JRiver**, under Settings > Other: if JRiver on this PC isn't answering, 24bit7 starts its Media Server (the default), or tells you and leaves it (Off), or also restarts a JRiver that's stuck.
- Alexa says whether JRiver isn't running or isn't answering, rather than that she can't find the zone.

### Earlier: 1.37.0

- **Hidden Tracks are found, not guessed.** With **Listen for Them**, the new default, an album's last track over five minutes is checked for a silence with a bonus track after it. If there is one, the song plays and 24bit7 moves on where the silence starts; if not, it plays in full. Before, every long closer was left out, real songs included; **Over Minutes** keeps that rule if you prefer it. Your files are only read, never changed.
- **Long Tracks**, a ready-made filter, off to start: turn it on to keep tracks over fifteen minutes out of your playlists.
- **Multiroom joins in step.** When your main system joins something the Sonos is already playing, both rooms start the track together (or the next one, past halfway), so there's no echo.
- **Discover: Refresh** on Missing Artists and Gaps in Your Artists reads your library again, and a song you've bought since a build missed it now counts as matched. The chosen row is easier to see.
- **The console tidies itself.** Lines that aren't part of a build clear after ninety seconds, while the window is showing.
- Stop turns into Clear Playing Now as soon as the zone stops, not ten seconds later; Edit Filters opens at the size its filter needs; Play and Embellish are one line tall, with a wider box beside them.

### Earlier: 1.36.0

- **Albums on the Play tab.** The JRiver Playlists tab is now **Playlists & Albums**: type part of a name to find an album or a playlist, or an artist's name for their albums. Play plays an album in order to start.
- **Embellish an album** (Play & Embellish is now **Embellish**): **With Their Hits** shuffles the artist's widely played songs from their other albums through it, **And Their Hits** plays them after it, biggest first, and the amounts work on albums too.
- **One artist is no longer a dead end.** An album, or a playlist of one artist, is embellished from the artist and two of the five artists most like them, picked at random each time.
- **Use Adaptive Selections**, on to start: a one-hit wonder gives you its hit, not the rest, by Last.fm's play counts. It only ever takes fewer.
- Play and Embellish are outlined like Clear Playing Now, and Play has no Non-stop of its own: More Options' switch turns it on.

### Earlier: 1.35.0

- **Review says why each track is there.** A **Found By** column names the sources that suggested it, or Seed, Deep Cuts or AI; rest the pointer on it for the whole story, such as "Last.fm named Staind as like 3 Doors Down - When I'm Gone."
- **The Moderator works again with Anthropic**, now on Claude Haiku 5.5, at about a tenth of the cost. Since October every check had stopped before it was sent, while the Log said "0 removed"; it now says "didn't run" for those builds.
- **A source that keeps failing says so** when 24bit7 opens: one that had trouble answering in each of your last three builds gets a line in the console. No setting.
- **The new-version line gives the release's headline**, so you can see what it does before you download it.
- **Play & Embellish has a Non-stop column**, beside Shuffle, Deep Cuts and the Moderator. It starts as Artist Matching's Non-stop was, so nothing changes at the upgrade.
- **"Multiroom" by voice works from either room**: with only the main system playing, the music moves to the Sonos and the main system follows it.
- **Blend shows up in Discover** like any other build, every suggestion it checked listed.
- Smaller: the console names each build Artist Matching or Track Matching, Discover's tables fit their columns and shade every other row, and the arrow over the console no longer covers its first line.

### Earlier: 1.34.0

- **Discover > Missing Artists**: the artists the sources keep naming that you don't own, ranked by how many of your artists point to them, with the songs named and your store buttons. **Discover > Gaps in Your Artists** shows the songs you don't have by artists you do.
- Narrow them by **Genre** (Radio's stations), **Period**, **Zone** (with who asked), all three shared by the two tabs, and **Sound**, the artists' own Last.fm tags shared by three or more, spellings merged and decades kept. Your library's Genre tags aren't needed.
- The old Discover is the **Sessions** tab beside them, unchanged. Each build now keeps the zone it played in and who asked; earlier builds take theirs from the console's Log.

### Earlier: 1.33.0

- **Play & Embellish has settings of its own.** Settings > JRiver Playlists > Play & Embellish is a table: **Shuffle**, **Deep Cuts** with its share, and the **Moderator**, on one All amounts line for every amount, or untick **Use the same settings for every amount** and give +10% to Build It Out a line each. Deep Cuts top up what Embellish added, and the Moderator checks only the new tracks against your playlist.
- **Shuffle is the default** wherever a JRiver playlist plays: Play & Embellish, and a playlist or smartlist asked for by voice on a fresh install. What you had chosen before is kept.
- **No build waits in silence.** On a stopped zone Play & Embellish starts the playlist's own first track, Radio starts a pillar's song, and AI Playlist makes a quick first request for an opener that plays while the full list is found.
- **Radio and Play & Embellish show their working**: each pillar and agreeing artist is a line in the console, each top track In library or Not in library, and every one is listed in Discover.
- **Voice requests stay in their own room.** With Output left on Multiroom, music asked for at the Sonos's Echo played on the main system too. Now it plays in the room of the Echo that heard it: a main system that's following finishes its track and drops out, and "multiroom" by voice brings it back.
- **Multiroom's running commentary** is in the Advanced console only. Its problems, and notes about something you can hear, show in Simple too.

### Earlier: 1.32.0

- **Multiroom** (experimental): your main system plays what your Sonos plays, in step. Tick it on under Settings > Other > Multiroom, pick the zone that plays to the Sonos and the zone whose DAC follows, and Output gains **Multiroom**. A build goes to the Sonos as usual and 24bit7 plays the same music on the other DAC, placed on the Sonos's own clock, at the file's own sample rate with your DSP, from a second JRiver DLNA server you set up once. Gapless changes stay gapless, jumps are followed, a pause anywhere stops both rooms. Tested on one Sonos One and a Chord Hugo TT over ASIO; **Check Clock** says whether another speaker's clock can be followed.
- **Calibrate** measures Multiroom's three timing numbers for your own kit from one phone recording of about three minutes: clicks in both rooms, the recording loaded back in, the numbers out, with how well two fresh starts agree. Nothing changes until you press Use These Numbers.
- **Stop** and **Skip Track** on the Now Playing row, for any zone. Stop becomes **Clear Playing Now**, in red, once the zone is stopped. Skip Track counts for the Skipped Tracks filter.
- **Zone** gains a Multiroom entry showing the leader's track, picked by itself when the Speakers start following.
- **Multiroom and Single Room by voice**: "ask needle drop multiroom" joins the main system to what the Sonos plays; "single room" keeps the music in the room of the Echo that heard it. Paste the skill's new interaction model and code into the Alexa console.

### Earlier: 1.31.0

- **Radio**, a playlist that needs no seed. 24bit7 sorts the artists you play into stations by the sources' genres (Classic Rock, Downtempo and so on), each with pillar artists: your own most played first, then the genre's best that you own. Edit a station's pillars from its page, adding any artist in your library. Each round is Consensus over a few pillars, about an hour, and it carries on from the pillars all evening; an artist that belongs in another station is left out. Stations split and join back, and any station can be a button of its own. Like any playlist it can be moved, deleted or added from a template. Its page sets how many stations there are, renames them, and holds the sources, how many of each artist's top tracks to pick, filters, the Moderator and Deep Cuts, one set for every Radio button. It rests, greyed, until you've played enough.
- **JRiver Playlists**, a third seed tab: pick one of your JRiver playlists and **Play** it, shuffled or in order, or **Play & Embellish** it, with new tracks woven in from artists the playlist's own artists agree on: **+10%**, **+20%**, **+50%**, **Double**, **Triple** or **Build It Out**, the arrow's choices and the default set under Settings > JRiver Playlists.
- **Save** after any build to a JRiver zone saves that zone's Playing Now as a JRiver playlist, copies it to a phone, or both.
- **Top-Up**, on the More Options row: click it, then a playlist, and the new tracks go into what's left of Playing Now instead of replacing it. Lasts one playlist.
- **Match Tempo** for Artist Matching and Track Matching: Off, Prefer or Strict, from your BPM tags, half and double time counting.
- **Radio and Top-Up by voice**: "ask needle drop for radio folk", or "radio" alone to hear your last five stations and pick one; "top up", then any command, adds to what's playing. Paste the skill's new interaction model and code into the Alexa console.
- **Voice skips count.** "Ask needle drop to skip" is counted in JRiver, and the **Skipped Tracks** filter (off to start) leaves out what you skip twice. Any filter can now apply to **Every playlist**.
- **At least**: a filter can ask for a share instead of leaving tracks out, "at least 20% of each playlist matches", and its rules can read **Other field**, any JRiver field by name, your own included. Short of the share, the usual tracks fill up and the console says by how much.
- **Console Query** reads each playlist's own settings and the manual, so its suggestions name the right control, playlist and config. It uses your AI's main model, as AI Playlist does.
- **Settings > Devices** is a tab of its own again, so Playlist Settings is quieter. Non-stop now "adds more", leaving "top up" to Top-Up, and the German uses JRiver's own names for Playing Now and Media Network.


### Earlier: 1.30.0

- **Playlist Settings** replaces Settings > Playlists and Settings > Devices: **Your Playlist Buttons** (no ticks: a playlist is a button or a device's) over **Device Playlists**, a tab per Alexa device with its zone, Switch To and the playlist each phrase runs, greyed as Standard until the device has its own.
- **Simple or Advanced**, one switch for you. Simple shows each playlist as one config with Sources, Playlist Selection and Filters, and nothing else runs. Advanced shows every section, open when it's on and closed when it's off, each header with a two-sentence note, and **Take a Tour** walks them on Artist + Guests.
- **Each config is a box**: sources across, Must agree under them, Playlist Selection as sentences ("Limit To 30 tracks, from 20 artists, pick 3 of each artist's top 5 tracks"), one tick for Separate Settings for Review Mode, and Filters of its own at the end. **Name**, **Title in Menu** and a **Preview** of the button top every page.
- **More Options** gets its **Moderator**, **Deep Cuts** and **Non-stop** switches back as overrides: open, they beat every playlist's settings; closed, the pages decide. A third drop pill, **Use Its Settings**, sets them from a playlist.
- **Consensus** (was Inner Circle) can finish a short playlist with plain matching; **Artist + Guests** was Headliner. Seed on Playing Now colours what follows it in teal, or leaf green if your accent is teal.
- Rows that wrap when the page is narrow, and a German fix: the Mix section's Pattern row shows and saves the right Combine.

### Earlier: 1.29.0

- **Playlists you own, nested behind two buttons.** The Play buttons are playlists you own, and a playlist can sit under another. The row starts as **Similar Artists** (with Track Matching, Consensus and Artist + Guests in its menu), **Artist's Top Tracks** (fifteen in random order, with Top 10, Best First and Top 10, Best Last in its menu) and **AI Playlist**. Press the button to build or pick a row from the menu; right-click a row to make it the button's default.
- **Settings > Playlists** replaces Sources, Playlist and Filters: every playlist with a tick each (ticked is on the Play tab), nested ones indented, one page per playlist with its configs, Mix, Drift, Deep Cuts, Non-stop, filters, shortcut and, on a parent, an Alternate Title. **+ Add Another Config** and **Mix** build things like Artist + Guests yourself.
- **Drag**: hold a button to move it along the row, hold it over another to nest it, or drop it on the Settings or Remove pill over the console. **Add a Playlist** offers From Existing, From Template and New (a blank slate).
- **Settings > Devices** replaces Zones: each Alexa device has a page with its zone, Enable Switch To and the playlist each phrase runs. Show, Default and Follow are back under Other.
- **More Options** keeps Seed, Mode, Show Credits, + Add JRiver Playlist and ?: a playlist's Moderator, Drift, Deep Cuts and Non-stop are on its own page.
- **Non-stop follows the playlist** that built the music; **shortcuts** are set on each playlist's page; **Profiles** carry playlists and devices.
- **Output moves up** to the right of the Zone line, and the AI usage figure sits on the row with the Now Playing and Search tabs. Switches that are Off, and ones you can't click, are a lighter grey.

### Earlier: 1.28.0

- **Know when there's a new version**: when 24bit7 opens, it checks GitHub, and if a newer version is out, the console says so with a link to download it. Nothing is said when you're up to date.
- **The source test's ready line waits its turn**: if Test My Sources finishes during a build, its line now comes after the build, not in the middle of it.

### Earlier: 1.27.0

- **See your voice requests**: while a voice command builds a playlist, a small badge in the top right of the screen, over Theater View too, shows what you asked for, stays up while Drift adds more, then says how many tracks went in or why none did.
- **Songs you own twice get past your filters**: if a filter leaves out one copy of a song (a surround FLAC, say), your other copies are tried, so the stereo MP3 plays instead.
- **"only ACDC" finds AC/DC**, "Guns and Roses" finds Guns N' Roses, and an artist tagged with both kinds of apostrophe is one artist.

### Earlier: 1.26.0

- **A softer green, or a colour of your own**: the dark theme's green is gentler, as the old one glared on many screens. Settings > Other > Accent Colour picks any colour for the dark theme and the console, with a preview to choose by. The AI buttons stay magenta.

### Earlier: 1.25.0

- **Voice playlists wait for the playing song**: the song finishes, what was queued after it is cleared, and the new playlist follows. Settings > Voice Commands > New Playlists sets it back to Play now.
- **Two new Alexa commands**: "only chill Led Zeppelin" builds an AI Playlist from one artist's tracks in your library, and "more artists like this" builds Similar Artists from what's playing. Paste the new skill files into the Alexa console to use them.
- **No two in a row**: every playlist except Artist's Top Tracks is spread so the same artist never plays twice running, where that can be avoided.
- **AI Playlist** has its own Most tracks per artist setting, three to start.

### Earlier: 1.24.0

- **24bit7 in German**: Settings > Other > Language switches the screens and console to German (Deutsch), with a German manual, 24bit7_Handbuch.pdf, beside the English one. Song, artist and album names stay as they are, and Alexa stays English. Want another language? Ask on the JRiver forum or GitHub.
- **An empty saved playlist** now says when JRiver refused the tracks for want of a login, and how to set one up.

### Earlier: 1.23.0

- **Zones in profiles**: a profile now holds the Default zone and Follow tick under Settings > Other > Zones, and the zone the keyboard shortcuts apply to, so a surround profile plays to a different zone from a stereo one.
- **A shortcut per profile**: Settings > Other > Keyboard Shortcuts has a Load box for each saved profile. It loads that profile and restarts 24bit7, or does nothing if it's already loaded, so a remote always lands on the profile it means.

### Earlier: 1.22.0

- **Close Review**, at the top right of Review, drops the list and puts the console back cleared.
- **Added playlists**: the console now says what the next build will do with them, once per change, in place of the line under the rows. In the picker, an x at the right of a most used playlist takes it out of that list.
- **The console greeting** is no longer cut in half by start-up lines in Advanced mode.
- **Name boxes**: Save as Playlist, Save Profile, New Filter and Rename Filter ask in a box drawn like the rest of 24bit7.

### Earlier: 1.21.0

- **Last.fm built in**: 24bit7 now comes with a Last.fm key, so a fresh install finds similar artists with Last.fm and similar tracks with Last.fm and YouTube Music straight away. A key of your own under Settings > Keys is still used if you add one.

### Earlier: 1.20.0

- **Deep Cuts**: playlists can be topped up from the corners of your collection you rarely play. Switch it on in the Play tab's More Options, **Spaced** or **Shuffled**; Similar Artists adds the artists in the seed's genre you've played least lately, Similar Tracks and AI Playlist the genre's least played tracks. **Top Up with Deep Cuts by** under Settings > Playlist sets how many, 10% to 100%. It uses your own Genre tags, so it works best when they're well organised.
- **Moderator**: the AI Moderator is now just the Moderator, still magenta while it's on.
- **∞**: Non-stop's button on the Play tab is a bigger, bold infinity sign.
- **?** at the right of the More Options row switches the Play tab's hover notes on; they're off until you want them.

### Earlier: 1.19.1

- **Tidal playlists open straight away**, in the Tidal app or on its website (Settings > Other > Additional Outputs > Tidal > Open In).

### Earlier: 1.19.0

- **Output to Tidal**: pick Tidal under Output and a build fills your Tidal playlist called **24bit7**, in place of what was there, ready in the Tidal app, on the web or on your phone. The console then offers **Open in Tidal app** and **Open in Tidal web**. Tracks are found on Tidal by name, as with YouTube, so it's for listening beyond your library. Rename the playlist in Tidal to keep it; the next build makes a fresh one. It needs a one-off **Sign In to Tidal** under Settings > Keys, and Tidal ticked under Settings > Other > Additional Outputs.
- **Tidal on Discover**: **Create Tidal Playlist** puts the ticked rows in the same 24bit7 playlist, and a **Tidal** button searches the selected track there. Both are ticked under Settings > Discover.
- **Settings > Discover** replaces Settings > Search. **Record Label** moves in with the reference sites, and **Create Playlist** picks which playlist buttons Discover shows.
- **Additional Outputs** (Settings > Other) picks the services in the Output list. YouTube's settings live there now, and YouTube stays ticked.
- **Review**: **Send to Tidal** when Output is Tidal.
- **Name matching**: every mode treats accents, "$" and "+" alike (JAŸ-Z and JAY-Z, Travi$ Scott and Travis Scott, Halcyon + On + On and Halcyon And On And On), and Tidal lookups forgive a title one letter out by the same artist.
- **Console**: with YouTube or Tidal output, lines say "On Tidal" and "Not on Tidal" rather than "In library".
- **Settings > About** names Tidal among the sources and in the credits.

### Earlier: 1.18.1

- **Settings on high-resolution screens**: notes that wrapped into narrow columns on a display scaled above 100% (Drift's sources note, the Test My Sources notice, hover notes and a few small windows) now fit the window.

### Earlier: 1.18.0

- **Tidal** is a source for Similar Tracks, Similar Artists and Artist's Top Tracks. It needs a free Client ID and Client Secret from developer.tidal.com (Settings > Keys). In Similar Artists it's marked **!!**, as its artist suggestions are weaker than its tracks.
- **Test My Sources**: a button on each Sources section tests every source against your own library, using seed tracks across 17 genres, and shows each source's **Score**, **Best At** and **Worst At** beside it, with **Full Results** for every genre. It runs in the background. Until you run it, the figures come from the developer's library.
- **Drift rescue**: with Drift on Custom Sources, a first round that finds nothing no longer stops Drift; it starts again from the seed with Drift's own sources.
- **If All Else Fails** now offers **Shuffle Genre**, **Run File** or **Play Playlist**, and is off by default.
- **A second try from the AI**: when none of its suggestions are in your library, the AI is asked once more for different ones (Similar Artists, Similar Tracks and Drift's AI rounds).
- **Better seed matching** for joint credits, ListenBrainz (through MusicBrainz) and Tidal title variants, and a clearer note on Drift's sources.
- **Support**: a Ko-fi fund towards a pair of PMC Prodigy speakers, alongside PayPal for AI credits.
- **Fixes**: AI list replies with extra words around them are read properly instead of being reported as "cut short"; YouTube gets a seed track in Playing Now and Drift; a new install's first Test My Sources run can no longer lose a source's answer to a database error.

### Earlier: 1.17.0

- **Seed: Playing Now**: under **More Options**, **Seed** switches Similar Artists and Similar Tracks between the track that's playing and your whole Playing Now list. A few artists or tracks are sampled at random and each brings its own share of similar ones, so nothing repeats; tracks already in Playing Now are left out. Settings > Playlist has **Playing Now** columns for the figures, and Review Mode its own pair. While it's on, the two buttons' bars turn teal.
- **If All Else Fails**: when a build finds nothing (or only the seed), it can shuffle songs in the seed's genre at a similar tempo where BPM tags allow, run a file of your own, or play one of your JRiver playlists, instead of stopping. Off by default, per playlist type, in Settings > Playlist. Tick **Say why in the room first** and a voice command or shortcut hears why before the music.
- **Only library artists count**: a similar artist only counts towards Number of artists once it gives a track from your library; the next one down is read instead.
- **Cancel**: while a build runs, the console's strip shows **Cancel**, which stops it at its next step and says what had already gone out.
- **More Options as buttons**: Seed, Play Mode / Review Mode, Moderator, Drift and Non-stop step through their choices with a click (right-click steps back).
- **Search by artist alone** for Similar Artists, rounded buttons and softer search boxes on Discover, with **A-** and **A+** for the text size.
- **Fixes**: the Moderator now checks a Drift round that found a single track (Balanced and Strict; Relaxed says when it skips); with OpenAI, Google Gemini or Ollama chosen, nothing mentions Anthropic credit.

### Earlier: 1.16.0

- **AI from OpenAI, Google Gemini or your own PC**: Settings > Keys > AI has a **Provider** choice: Anthropic, OpenAI, Google Gemini or **Ollama**, which runs a model on your own computer for free. Every AI feature uses the one chosen. Only Anthropic has been fully tested so far; OpenAI, Gemini and Ollama should work, and reports on how they do are very welcome on the JRiver forum or GitHub. Console Query isn't available with Ollama.
- **Show Credits, by track or album**: Settings > Other > **Show Credits** lists the playing track's credits or every track's, alongside the album's, in the order you choose. Credits Discogs marks for some tracks only now appear on those tracks.
- **Switch Profiles**: a keyboard shortcut that loads the next profile ticked under **Enable Switch To**, waiting for any build in progress to finish.
- **Thanks**, here and in Settings > About.
- **Fixes**: Use AI and Run After Building are kept after a restart; hidden control characters in tags no longer stop a library loading; the AI cost note wraps inside the window.

### Earlier: 1.15.0

- **Review, in 24bit7**: with Behaviour on **Review** (under More Options, for every build from the Play tab), the tracks are listed in the console area instead of being sent. Tick them in the order you want, then **Add as Up Next**, **Add to End**, **Finish This Song, Load as New**, **Stop Song, Play Now** or **Save as Playlist**; the actions follow Output, and with YouTube they become **Play on YouTube**. **Preview in** plays a track in another zone (headphones, a Sonos) before you add it. The list follows the theme, with **A-** and **A+** for its text size.
- **The AI Playlist window**: **Create** from a theme with idea chips, or **Steer** what's playing in a direction: a seed (the current track or Playing Now), an optional tone with **Assess Tone**, direction chips that combine (Dancier, Faster, Darker, Older...), your own words, and A Little or A Lot, with a BPM check on Faster and Slower. **Tracks** and **If Short** (Ask Again, Drift or Leave Short) in both modes, and everything remembered.
- **Review's own figures**: Settings > Playlist has Play and Review columns for the track counts, so a Review build can aim for a shortlist (fewer artists, fewer picks per artist) while Play keeps the full playlist. Same as Play by default.
- **Profiles** in Settings > Other: save your settings as DJ, Explore, No AI and so on, and Load switches between them.
- **Use AI** in the AI box: Off pauses every AI feature without removing the key.
- **Notes on titles**: the ? marks are gone; rest the pointer on a setting's title for its note, in wider, shorter popups.
- **Polish**: the top strip runs to the very top of the window, Settings > Keys shows AI Usage and the Guide as proper tables, and the AI Playlist window opens in one go.

### Earlier: 1.14.0

- **Review before you play**: Behaviour on the Search tab was Play Instantly or **Review Mode**, which loaded the playlist into JRiver's Playing Now and left it stopped on track one (replaced by Review in 1.15.0).
- **Variety is optional for Similar Tracks**, and off by default: the closest matches, in order. Turn it on in Settings > Playlist or under More Options, per device.
- **Limit total tracks** for Similar Artists: untick it to keep every track found; with 5 of 5 (or any equal pair) there's no random pick at all.
- **Cleaner boxes and buttons**: thin flat borders instead of 3D edges.

### Earlier: 1.13.0

- **A new look**: black and green in the dark theme, blue and grey in the light, with header bars on every Settings section and table, and new tick boxes.
- **A built-in title bar**: the tabs run to the top of the window, with minimise, maximise and close. Settings > Other > **Use the Windows title bar** brings Windows' own back.
- **Switch to a Sonos without starting again**: a DLNA zone now carries on from the same point, fine-tuned with **Switch Timing Adjustment**.
- **Keep It Tight**: Drift is Off, Keep It Tight or Spread; Non-stop is Off, Keep It Tight or Let's See Where This Goes; JRiver playlists can reseed from the **Whole playlist**.
- **Moderator on Drift tracks** for Similar Artists and Similar Tracks, a moderator that compares with the playlist so far, and chains that went off course dropped.
- **AI Usage** in Settings > Keys: tokens per feature, estimated costs, a per-run guide and a Query, with an optional total in Now Playing.
- **More variety** from Similar Tracks (optional from 1.14.0).
- **Set as Default** on JRiver Playlists; dropped-g titles match; the cache can be kept for a month, a year or permanently, and cleared by age; Discover opens on the latest session; Label is an option; **Support** replaces Buy me a coffee.

### Earlier: 1.12.0

- **Switch zones by voice**: "Alexa, ask needle drop to switch" moves what's playing to another zone at the same song (and point, on local zones). Pick the zones under Settings > Voice Commands > **Enable Switch To**.
- **Stop, pause and resume** by voice, on the speaker's own zone.
- **Keep it going**: Non-stop, once, for anything playing, even an album you started in JRiver.
- **Blend** for JRiver playlists: new music woven through, one for one, up to 50 songs.
- Alexa no longer reads every command when it doesn't understand; say "list commands".
- New shortcuts: Switch Zones and Keep It Going.
- Long album closers are skipped while a playlist is built, so it reaches its full length.
- A test suite in `tests`.

### Earlier: 1.11.0

- **A new console.** Every build is written the same way: time and heading, `Note:` (amber), `Problem:` (red), AI lines in magenta, and a closing `Done:` line. A small green arrow opens tabs for **All**, **Main Window**, each Alexa device and the **Log**, which keeps the last 50 builds from each source, with Non-stop top-ups numbered in their chain. See The console above.
- **A user manual**, as a PDF in the zip, opened from **Settings > About**. The Voice Commands and Alexa setup guides are now chapters of it.
- **Settings > About**: version, links, the voice commands at a glance and credits.
- **Simple / Advanced** in the console strip replaces the Debug tick; debug lines are always recorded and always exported.
- **Failed voice commands** now show in the console, with what Alexa said.
- **AI is magenta** throughout, and the tagline is now Perfect Playlists and Music Discovery.

### Earlier: 1.10.0

- **Debug works in the app.** Every `[debug]` line and every source's result reach the console; before, they went to a stdout that doesn't exist under pythonw.
- **Export to Log.** Click into the console: a dated file in `logs\` with versions, library size, settings (keys hidden) and the console, for reporting a problem (see Reporting a problem above).
- **AI replies were being cut off.** Claude's thinking was using most of the 2,000-token limit, so Similar Tracks and AI Playlist replies came back cut short, couldn't be read and were discarded; a later run that fitted was cached, which is why AI alone could fail, then work. The list calls now run with thinking off, the limit is 4,000, a reply that can't be read whole keeps every complete entry, and the console says what happened.
- **One copy at a time.** Launching 24bit7 while it's running closes the old copy, so keyboard shortcuts and the tray belong to the one you can see.
- **"AI request sent, cogitating..."** while a request is out; a Similar Tracks summary line; shortcut refusals show the Windows error code.

### Earlier: 1.9.1

- **AI for Similar Tracks.** AI can be ticked as a Similar Tracks source, as it already could for Similar Artists. Its picks blend and vote with the other sources. Off by default; it uses a little Anthropic credit per build.
- **Up to 4 sources can agree** on a track.
- **AI ticks are purple** in both source lists.
- **Drift's Custom Sources never include AI.**

### Earlier: 1.9.0

- **Moderator levels.** Off, Relaxed, Balanced or Strict, on the Play tab and per device. Off by default; if you had it on, it's now Balanced (see Moderator above).
- **Drift with Custom Sources.** Each Drift section can use its own sources and its own "must agree", or stay the same as Settings > Sources (see Drift above).
- **Vibe Playlist is now AI Playlist.** Its first suggestion is More tracks like the song that's playing. The AI's own picks are never moderated, and its Drift says plainly when it's using your sources rather than the AI, with an optional Moderator for those tracks.
- **Bracketed titles match both ways.** "Long Cool Woman (in a Black Dress)" finds "Long Cool Woman in a Black Dress", and the reverse.
- **Nothing found still finishes the job.** Run After Building runs after every build, matches or not, and added playlists play on their own when nothing matched.

### Earlier: 1.8.0

- **Console Query.** Ask Claude why a playlist came out the way it did, and get suggested setting changes. Off by default: Settings > Other > Enable Console Query (see Console Query above).
- **Copy and Clear.** Click into the console to copy what you've highlighted (or all of it), or to clear it.
- **Drift and Non-stop on the Play tab.** Both sit in More Options beside the Moderator and change Settings > Playlist for every Play option at once.
- **Band names matched both ways.** "The Jimi Hendrix Experience" finds a library tagged "Jimi Hendrix", and the reverse. "At most 3 per artist" counts them as one artist.
- **Playlists and smartlists set apart.** "Use global playlist settings" has a row for each, so a random-album smartlist can keep its own order.
- **Now Playing refreshes on click,** on its tab or anywhere in its panel.
- **Rounded buttons and tabs.**

### Earlier: 1.7.0

- **Your own playlists in a build.** Add JRiver playlists and smartlists before, after or mixed through any Play tab build, spaced evenly or at random, in the order you list them. The ones you use most come first in the picker.
- **More options.** One row for Show Credits, the Moderator and Add playlist, opened from where Show Credits was. It remembers whether it's open, and counts what's on when it's closed.
- **Moderator on the Play tab.** Switched on or off as you go, for Similar Artists and Similar Tracks. Voice devices with settings of their own keep theirs.
- **Run after building.** Settings > Playlist can run a file once a playlist is in JRiver, per Play option and per device.
- **Purple for AI.** Anything that spends Anthropic credit is marked in purple: the Moderator, Vibe Playlist's bar and the Anthropic key.
- **Tidier header.** The tagline sits beside the logo, and the track title in Now Playing is smaller.

### Earlier: 1.6.2

- **Band names.** Similar Tracks now finds a library tagged with the band's full name when a source gives the shorter one: "Jimi Hendrix" finds The Jimi Hendrix Experience. Whole words only, so Queen never finds Queens of the Stone Age, and the title still has to match. The log shows each one as "Matched on band name".
- **Quieter in the background.** 24bit7 asks JRiver far less often. The Now Playing panel checks every 10 seconds and not at all while 24bit7 is minimised or in the tray, the zone list is read once a minute, and Non-stop checks every 15 seconds.

### Earlier: 1.6.1

- **Skip by voice.** "Alexa, ask needle drop to skip" (or "next") moves that device's zone to the next track. A plain "Alexa, skip" goes to the speaker, which can't skip a JRiver stream; an Alexa Routine can shorten the phrase.
- **Who is this?** Alexa says the track, artist and album playing in the device's zone, without remaster or soundtrack tags, and reads compilations tagged "Artist - Title" properly.
- **More like this.** Similar Tracks seeded from what's playing. The current track carries on and the new playlist replaces what was queued after it.

### Earlier: 1.6.0

- **Non-stop.** When the last track of a playlist 24bit7 built starts, more are added, set per Play option: similar artists or similar tracks from the last or 2nd track, the rest of an artist after their top tracks, or more of the same vibe.
- **Filters.** Named filters with Applies on, Only pick from a playlist or smartlist, and rules on rating, year, plays, dates, genre, artist, album, duration, file type, bit depth, sample rate and location.
- **Keyboard shortcuts.** Global keys for a remote, aimed at one zone, seeding from the last track played when Playing Now is empty.
- **JRiver Playlists.** Shuffle, Non-stop, Reseed from and Skip recent for the playlists you ask for by voice, per playlist or for all of them, with folders, types, sorting and a folder filter. Alexa asks which one when two share a name.
- **A tab per Play option.** Settings > Sources and Playlist have Similar Artists, Similar Tracks, Artist's Top Tracks and Vibe Playlist tabs, each with its own Drift, Non-stop, Hidden Tracks and Moderator. Sources are listed one per line, with the ListenBrainz algorithm beside ListenBrainz.
- **AI Drift for vibe playlists.** Drift can ask the AI again with your description, avoiding repeats. Never the default, as it uses a little credit per round.
- **Changed.** The Play tab buttons seed from the last track played when Playing Now is empty. Number of tracks has a ? explaining it's a target. Vibe playlists no longer use the Moderator. Settings tabs now run Sources, Playlist, Filters, Search, Keys, Voice Commands, JRiver Playlists, Other.

### Earlier: 1.5.2

- **Shared credits.** A track credited to "Paul McCartney & Wings" or "Mark Ronson feat. Amy Winehouse" now finds a library tagged with just the first-named act. The title still has to match, and the log shows each one as "Matched on primary artist".
- **Clear Discover history.** Clear all and Clear selected on the Discover tab, each with an "Are you sure?" first. Your cache and settings are left alone.

### Earlier: 1.5.1

- **Voice commands take over their zone.** A new build command replaces whatever is in Playing Now for that device's zone and starts straight away, even after "Alexa, stop", which pauses the speaker without JRiver always noticing. A newer command for the same zone stops an older build still running, so its tracks no longer trickle in afterwards.
- **Misheard artists.** "Songs by" and "music like" match the artist Alexa heard against your library, so "the beetles" plays The Beatles. The log shows what was heard.

### Earlier: 1.5.0

- **Dark theme.** Settings > Other > Theme switches between Light and Dark, with a restart offered straight away. Dark is charcoal with matrix green text, black dropdowns, text boxes and Discover table, and green ticks.
- **A new look in both themes.** Folder-style tabs that open into the page below, redesigned Play buttons, the 24bit7 icon in the title bar and taskbar, and Track, Artist and Album labels in Now Playing.
- **Official music videos.** Settings > Other > Prefer official music videos plays the artist's own video where one exists, when Output is set to YouTube. Off by default.
- **Sharper matching.** Titles ending "- From ... Soundtrack" match the plain title, and "&" matches "and".
- **Changed.** YouTube's pick for an artist no longer takes a guaranteed slot; it joins the pool with that artist's top tracks. Discover's Misses, Hits and All buttons are now a Show dropdown.

### Earlier: 1.4.0

- **Fast start.** With nothing playing, the first track starts within a second or two and the rest of the playlist follows it in. Voice "shuffle songs by" opens on one of the artist's top five.
- **Drift.** Similar Artists, Similar Tracks and Vibe Playlist can search again from what they found when a playlist comes up short, using similar tracks or similar artists, for 1 to 6 rounds. Off by default.
- **Moderator.** An optional Claude Haiku check that removes tracks clashing with the seed's tone, energy and mood, never on genre alone, with each removal and its reason in the log. Switched on under Settings > Sources.
- **Settings per device.** Tick Own settings for an Alexa device and it gets its own Sources and Playlist tabs, copying the Windows app's settings until you change them.
- **Skip tracks played recently.** Each Play mode can leave out anything JRiver has played in the last so many days, 1 by default. Off by default.
- **Hidden Tracks.** Long album closers, where a hidden bonus track follows a long silence, are skipped from built playlists.
- **Label.** A Discover button that finds who released a track and opens the label on Bandcamp.
- **Voice Commands guides.** [How Voice Commands work](docs/VOICE_COMMANDS.md) and [Setting up the Alexa skill](docs/VOICE_SETUP.md), linked from the app.
- **Changed.** Settings is laid out in boxed sections, with each note behind a ? popup. Voice is now Voice Commands, and speakers are devices. Similar Artists has a Number of tracks setting (30 by default). Similar Tracks' top-up and Vibe's automatic backfill are now their Drift settings. Voice acknowledges a command with a short tone instead of "You got it".

### Earlier: 1.3.0

- **Similar Tracks.** A new Play button that builds a playlist of tracks like the seed track, from Last.fm, ListenBrainz and YouTube Music, with its own sources, agreement number and playlist settings.
- **Zones.** Output lists every JRiver zone by name, Now Playing has its own Zone dropdown, and Settings > Other sets which zones show, the default zone and whether to follow JRiver's active zone.
- **Voice control.** An optional, self-hosted Alexa skill for top tracks, similar artists, similar tracks, genres, albums, songs, playlists and shuffles, each speaker playing to its own zone. Advanced setup; see Voice Commands above.
- **Discover to YouTube.** Tick rows, or Select all, and Create YouTube playlist opens them as one playlist.
- **Start with Windows and the tray.** Start with Windows, start hidden in the tray, and close to the tray, so 24bit7 is always there for voice.
- **Settings.** Every Settings page scrolls. Sources is split into Similar Artists, Similar Tracks and Artist's Top Tracks, each with its own ListenBrainz algorithm where it applies.
- **Library in memory.** Matching for Similar Tracks and voice runs against the whole library held in memory, and finds compilation copies too.

### Earlier: 1.2.1

- **Show Credits works again.** Its function had gone missing from the engine before the first public release, so the button failed in 1.0.1, 1.1.0 and 1.2.0.
- **Missing keys are named in the log.** A feature that needs a key now says which one and where to add it. Before, it failed quietly or blamed the service. A ticked source with no key is named once and then skipped, and Settings > Sources marks it "(no key yet)".
- **A fresh install starts on sources that work.** Deezer and YouTube Music are ticked, since neither needs a key, with the agreement filter off. Existing settings are not touched.

### Earlier: 1.2.0

- **YouTube Music as a fifth source.** Seeded by the track, not just the artist, so it follows the mood. Ticked with other sources it votes in the blend and its own pick for an artist is guaranteed a slot. Ticked on its own it plays its up next queue as is, with the seed artist kept to about a quarter of the playlist.
- **Search tab.** Build a playlist from any artist and track, owned or not. The searched track opens the playlist if you own it, and lands in Discover as a miss if you don't. Whatever JRiver is playing is never interrupted.
- **Output: JRiver or YouTube.** Send any playlist to YouTube as an instant playlist of up to 50 videos, with no sign-in. Works without a library, without keys and without JRiver.
- **Sources that must agree.** The on/off agreement filter is now a number (Off, 2, 3 and up), limited to the sources you have ticked, and it relaxes itself when too few artists qualify.
- **Discover.** One button per ticked site instead of a single Search that opened every site at once. YouTube added as a search option, plus three custom site rows under Settings > Search. Double-clicking a row no longer opens anything.
- **Faster first runs.** Top tracks are fetched for every artist at once, MusicBrainz IDs are remembered for good, and YouTube lookups run several at a time.
- **Matching fixes.** "Name, The" artists are flipped for every source, which fixes Deezer describing the wrong act. Dotted acts such as U.N.K.L.E. are found when a source drops the dots.
- **Look.** Tabs drawn by the app so they read as tabs, the track title in the logo blue, and the donate link moved to the top right of the tab row.

### Earlier: 1.1.0

- **Similar Artists** asks your top-track sources for each similar artist's top tracks and picks from those, rather than taking whatever the library search returned first. The seed artist gets the same treatment. Every pick is logged, so Discover shows hits and misses per track.
- **Agreement filter**: optional filter (on by default) that keeps one source's oddball suggestions out of the playlist. It became the Sources that must agree number in 1.2.0.
- **Multi-value artists**: `Artist1;Artist2` tags are treated as either artist, with duplicates removed.
- **Search sites**: tick any number of stores and reference sites in Settings > Search. Bleep and Beatport added.
- **Typographic punctuation** folded to ASCII before matching, fixing false misses on names from MusicBrainz.
- Settings > Playlist grouped by Play mode; the track-selection count can no longer exceed the top-tracks count.
- Discover's session picker is wider and shows the full seed.

## Status

**Solid**: Similar Artists, Artist's Top Tracks, Show Credits, Discover, Settings, cache, mid-album queueing, multi-value artists, the agreement number.

**Newer**: Drift's Custom Sources, the Moderator's levels, added playlists, run after building, non-stop, filters, keyboard shortcuts, JRiver Playlists settings, the dark theme, fast start, Drift, the Moderator, settings per device, skipping recent plays, Hidden Tracks, the Label button, Similar Tracks, zones, voice control, Discover's YouTube playlists, the tray, the Search tab, YouTube Music as a source and YouTube output. All are in daily use on the development PC. Voice Commands are the least plug-and-play part, as their setup guide says, and the YouTube parts rest on an unofficial library, so expect the occasional breakage. AI Playlist works well and is still learning its limits.

**Removed**: a producer-based playlist mode built on Discogs credits. Discogs credit data is too patchy to be reliable, so it was dropped rather than shipped half-working.

### Roadmap

- Remembering Deezer artist IDs, for quicker first runs
- Voice: "add this track to a playlist"
- Voice and keyboard on/off switches for non-stop, shuffle and the Moderator
- A web browser as a Now Playing source
- More players and outputs beyond JRiver and YouTube (distant)
- A shared recommendation database built from the hit/miss data (very distant)

## Thanks

- **datdude**, for early testing and ideas, including Switch Profiles.
- **Helmut**, for shaping Review.
- **Denis**, for the local AI work, testing it with Ollama and Gemma 3 4B, and testing 24bit7 against a 187,000-track library.

---

## Licence

Released under the MIT Licence. See LICENSE. Provided as is, without warranty of any kind, as the licence says.

## Support the project

24bit7 is free and always will be. If you'd like to support it, there are two ways. Donations through PayPal (https://paypal.me/24bit7) go towards the AI credits I use building and testing 24bit7's AI features. Ko-fi (https://ko-fi.com/24bit7) is for something more fun: a fund towards a pair of PMC Prodigy speakers. The **Support** link at the top right of 24bit7 says more.
