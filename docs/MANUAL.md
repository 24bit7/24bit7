# 24bit7 User Manual

24bit7 builds playlists from your own JRiver library around whatever is playing. Press a button and Playing Now is rebuilt around the current track while the music keeps going, using recommendations from Deezer, ListenBrainz, YouTube Music, Tidal and, if you want it, AI. Anything it recommends that you don't own is logged, so the misses become a shopping list.

This manual explains every part of the app. The [README](https://github.com/24bit7/24bit7#readme) on GitHub has the overview and what's new in each version.

## Contents

1. [Getting started](#getting-started)
2. [The Play tab](#the-play-tab)
3. [The Discover tab](#the-discover-tab)
4. [Settings](#settings)
5. [The Devices tab](#the-devices-tab)
6. [How playlists are built](#how-playlists-are-built)
7. [The phone remote](#the-phone-remote)
8. [Multiroom](#multiroom)
9. [Voice Commands](#voice-commands)
10. [Setting up the Alexa skill](#setting-up-the-alexa-skill)
11. [When something goes wrong](#when-something-goes-wrong)
12. [Sources and your data](#sources-and-your-data)

---

## Getting started

### What you need

- A Windows PC.
- JRiver Media Center or Media Server, with Media Network switched on: in JRiver, Tools > Options > Media Network > **Use Media Network to share this library**. 24bit7 talks to JRiver on the same PC by default, on port 52199.
- Nothing else to begin with. Deezer and YouTube Music need no keys, so a fresh install builds playlists straight away.

You can try 24bit7 without JRiver at all: the Search tab with Output set to YouTube needs no library.

### Installing

1. Download the zip for the latest version from the [Releases](https://github.com/24bit7/24bit7/releases) page. It's under **Assets** at the bottom of the release, below the two "Source code" downloads, which are only the Python files.
2. Unzip it anywhere you like and run `24bit7.exe`.
3. Windows will probably show a blue **"Windows protected your PC"** box the first time, because the exe isn't code-signed. Click **More info**, then **Run anyway**. It only asks once.

To run from source instead, you need Python 3.10 or newer. Run `pip install -r requirements.txt`, then run `gui.pyw`.

### The first run

24bit7 opens on Settings and says hello once. Nothing needs a key to start: Similar Artists starts on Deezer Radio, Track Matching on ListenBrainz and YouTube Music, and Artist's Top Tracks on Deezer. A free ListenBrainz token under **Settings > Keys** is well worth adding, as Select From Hits needs it. Each key has a **?** button with the steps for getting it.

24bit7 came with a Last.fm key built in until 1.46.0. From December 2026 Last.fm's API only answers keys on a Pro account, so the built-in key is gone. If you have a Pro account, put your own key in and Last.fm works as before. If not, the first time 1.46.0 starts it moves any playlist that relied on Last.fm onto sources that need no key, and says so once in the console: see [Sources and your data](#sources-and-your-data).

### Upgrading

From 1.38.0 on, 24bit7 updates itself. When a newer version is out, the console lists every release since yours, newest first, each with its headline, so you can tell whether it's worth it, with **Update Now**, **Release Notes** and **Hide** underneath. The note stays until you hide it or build a playlist. **Update Now** asks first, then downloads the new version beside your 24bit7 folder and checks it against the fingerprint published with it, so a damaged or tampered download is refused. 24bit7 then closes, a small window shows the update, and 24bit7 starts again, in about a minute. JRiver keeps playing throughout; Alexa and Non-stop pause until 24bit7 is back. Your old copy is kept beside the new one as, say, `24bit7 1.38.0 backup`, and everything of yours comes across: `.env`, `24bit7.db`, profiles and logs. Delete the backup once you're happy. If anything stops the update part-way, your antivirus perhaps, the old copy is put back and started, and the console says what happened and links to the release page so you can download it by hand instead.

To upgrade by hand, or from a version before 1.38.0: your settings and history live in two files next to the app: `.env` (settings and keys) and `24bit7.db` (cache and Discover history). Copy both into the new version's folder and everything carries over. Settings from older versions are converted automatically. When a release changes the Alexa skill, as 1.31.0 and 1.32.0 do, paste the new `alexa\interaction_model.json` and `alexa\lambda_function.py` into the Alexa developer console as in [Steps 4 and 5](#step-4-add-the-interaction-model), then Build and Deploy. You don't have to remember which releases those are: when a skill older than your 24bit7 calls in, the console says so once, with what the new files bring, and Settings > Voice Commands shows **Skill: older than this 24bit7** under the listener's status until the new files are in. Alexa herself says nothing about it.

You don't have to keep an eye out for new versions: each time 24bit7 opens, it asks GitHub for its releases, and if there are any newer than yours, the console lists them as above. When you're up to date, or offline, it says nothing. It also says when one of your sources has had trouble answering in each of your last three builds, such as "Deezer had trouble answering in each of your last three builds". While your sources answer, it says nothing.

---

## The Play tab

![The Play tab](images/play.png)

### The seed

Every playlist starts from a seed. The seed is whichever of the three small tabs is showing when you press one.

- **Now Playing** shows what JRiver is playing. **Zone** picks which JRiver zone you seed from. If that zone's Playing Now is empty, the playlists seed from the last track JRiver played.
- **Playlists & Albums** plays one of your albums, or one of your own JRiver playlists or smartlists, as it is or with new tracks woven in. See [Playing your albums and playlists](#playing-your-albums-and-playlists). The row's playlist buttons grey out on this tab, as there's no artist or track to seed from; Radio still plays.
- **Search** lets you type any artist and track, whether you own it or not. Similar Artists and Artist's Top Tracks need only the artist. Press Enter for Similar Artists (with both boxes empty, Enter does nothing). If the artist you typed isn't in your library but one close to it is, such as Finger Eleven for "eleven finger", the console asks **Did you mean Finger Eleven?** at the end of the build: click it to build again from that artist. Search's own line about this shows in the console while the tab is open.
- **Several artists at once**, also on Search: click into the Artist box and your own artists are listed, narrowing as you type, each with **+ Add**. Add as many as you like; the console says "Pearl Jam added to the stack. Add more, or click Go.", then a line for each one after with the count ("Seether added to the stack, now 11 artists."), and the list shows what's added, ticked, with **Remove**. Once one is added, **Stack Settings** appear after the Track box: **# Tracks**, how many songs from each artist (type a number from one to twenty; five to start), **Select From Hits**, which picks each artist's songs at random from their hits, and a green **Go**. Go plays the songs you own by each, shuffled with the artists spread out, to Output like any build, so Save can keep it, and the list clears for next time. The number and the tick are remembered.

**Seed**, under **More Options**, is **Current Track** or **Playing Now** for Similar Artists and Track Matching on the Now Playing tab. Current Track starts from the track that's playing. Playing Now starts from your whole Playing Now list: a few artists (or, for Track Matching, tracks from different artists) are picked at random, and each in turn brings its own share of similar ones, read from the top of its own list, so no artist is used twice. Tracks already in Playing Now are left out, and the new playlist replaces Playing Now as usual (use Review Mode to add to it instead). While it's on, the bars under the two buttons turn teal. With fewer than two tracks in Playing Now, the current track seeds instead. Artist's Top Tracks, AI Playlist, Search, voice commands, shortcuts and Non-stop always use the current (or typed) track. The figures are on the standard playlist's page, in the Playing Now column.

**Play Mode** or **Review Mode**, also under More Options, applies to every build from the Play tab. Play Mode sends the playlist to JRiver as it's found. Review Mode sends nothing: the tracks are listed in 24bit7 instead, in the console area, with a **Console | Review** switch to flip between them. Voice commands, shortcuts and Non-stop always play straight away.

### Playing your albums and playlists

![The Playlists & Albums tab](images/play_jriver_playlists.png)

On the **Playlists & Albums** tab, click into the **Album or Playlist** box for a list: the five albums and playlists you played here most recently at the top, then your JRiver playlists and smartlists A to Z, each with its folder. Type part of a name to find an album or a playlist, or an artist's name for their albums. Each row says which it is, as in "OK Computer · Radiohead (album)" or "Indie-Chill (playlist)". Then:

- **Play** plays the album or playlist as it is. Its arrow plays it at once with **Play Shuffled** or **Play Ordered** and remembers which for the button, apart for albums, which start in order. Play has no Non-stop of its own, so an album ends with its last track; for more after it, open [More Options](#more-options) and set its Non-stop switch: Wander carries on from the last track, Keep It Tight from the album's or playlist's own tracks. Before 1.36.0 Play carried on as the standard Artist Matching playlist's Non-stop said.
- **Embellish** plays the album or playlist with new tracks woven in. The new tracks are found the way [Consensus](#consensus) finds them, with the playlist's own artists as the circle: an artist that several of them have on their similar lists is one they agree on, and it brings its top tracks that you own. The button adds the default amount, and the arrow picks another for this once: **+10%**, **+20%** and **+50%** add one new track for every ten, five or two on the playlist; **Double** adds as many as there are and **Triple** twice as many; **Build It Out** adds every agreeing artist's top tracks you own, ten artists at a time, saying what each stage added, and **Cancel** keeps what's in. Which amounts the arrow offers, and the default (+50% to start), are set under [Settings > Playlists & Albums](#playlists--albums). The playlist's first track plays first, and on a stopped zone it starts at once while the rest is found. **Shuffle**, **Deep Cuts** and the **Moderator** for Embellish are set there too, for every amount together or for each: with Shuffle unticked your order is kept, the new tracks between. The console names each agreeing artist and each of its top tracks, In library or Not in library, and the Discover tab lists them.
- For an album, Embellish's arrow also offers **With Their Hits**, the album with the artist's widely played songs from their other albums shuffled through it, its first track still first, and **And Their Hits**, the album in order and then those songs, biggest first. A hit is a song with at least three tenths of the ListenBrainz listens of the artist's biggest, as [Select From Hits](#filters-on-a-playlist) counts them, so these two need the free ListenBrainz token. Up to ten you own are added, matched by artist and title, and a song already on the album isn't added again. With Their Hits is an album's default to start. The amounts work on an album too, as on a playlist of its tracks.

![An album and a playlist stacked, the list open](images/play_stack.png)

**Several at once.** Each row of the list has **+ Add** at its right. Add albums, playlists or both, as many as you like: the box clears for the next one and the list stays open, with what's added at the top under Stacked, each with **Remove**. The console says "Abbey Road by The Beatles added to the stack. Add more, or click Play, Embellish or Save.", then a line for each one after with the count. Clicking a name itself still picks that one on its own, which clears the stack, and the console says so. Leave the box and it reads "Abbey Road · The Beatles and 1 more". Play, Embellish and Save then take the lot:

- **Play Ordered** plays them back to back in the order you added them, each in its own order; **Play Shuffled** mixes them all. A stack of albums keeps the albums' choice, in order to start.
- **Embellish** takes them as one playlist, with the amounts. With Their Hits and And Their Hits are for an album on its own.
- A track on two of them plays once, and the stack clears after any of the three.

**Save**, at the top right of the row, saves what's in the box, or the stack, without playing it, to your phone or as a JRiver playlist: see [Save](#the-playlists) under The playlists.

Play and Embellish follow Play Mode or Review Mode, Output and Top-Up like any other build. The console is plain about what it found: when every agreeing artist is already on the playlist it says so, when it adds fewer than asked it says why, and when it adds nothing, what was asked for plays as it is. An album, or a playlist of one artist, has no artists to agree with each other, so Embellish makes a circle of the artist and two of the five artists most like them, picked at random so it changes from one time to the next. The console names the two, and their own top tracks join the agreeing artists'. If your sources know too few artists like them, it says so. A big playlist is sampled, ten artists at a time, as Seed: Playing Now samples Playing Now.

### Review

![Review](images/play_review.png)

Tick the tracks you want, in the order you want them (each tick shows its number), with **Select All** and **Select None** for the lot, then choose what happens to them:

- **Add as Up Next**: after the current song, in tick order.
- **Add to End**: at the end of Playing Now.
- **Finish This Song, Load as New**: Playing Now becomes your ticked tracks once the current song ends.
- **Stop Song, Play Now**: the current song stops and your ticked tracks play straight away.
- **Save as Playlist**: a new JRiver playlist of the ticked tracks, nothing played. Newer JRiver builds may only let 24bit7 add the tracks with a Media Network login: if a saved playlist comes out empty, set a username and password in JRiver (Tools > Options > Media Network > Authentication) and enter them in Settings > Keys.

**Close Review**, at the top right above Stop Preview, drops the list and puts the console back, cleared.

The actions go wherever **Output** says when you press them (a zone, or the Now Playing zone for Same zone). With Output on **YouTube**, the four play actions become one, **Play on YouTube**, which opens the ticked tracks as a YouTube playlist in your browser. With Output on **Tidal**, they become **Send to Tidal**, which puts the ticked tracks in your Tidal playlist called 24bit7.

**Preview in** picks a zone with its own speakers or headphones, so you can hear a track before you add it. Choose a zone and a play mark appears on every row: click one and that track alone plays there, without ticking it, while the main room carries on; the previewing row turns orange, and **Stop Preview** stops it. The zone Output sends to is never offered. The preview zone needs its own output device; one sharing a sound card with the main room in WASAPI exclusive mode won't play. **A-** and **A+** set the text size of the list. The BPM column comes from your files' tags; JRiver can fill them in for the whole library with **Library Tools > Analyze Audio** (choose only files not yet analyzed), which also gives Steer's Faster and Slower something to check against.

**Found By**, the last column, says why each track is there: which sources named it for this build, or Seed (the track you started from), Seed artist (one of that artist's own top tracks), Deep Cuts, AI, Radio or Embellish. Rest the pointer on it for the whole story, such as "Last.fm named Staind as like 3 Doors Down - When I'm Gone."

![The Search tab](images/play_search.png)

### The playlists

The Play tab's row is a list of playlists you own. Three buttons come ready-made, and two of them have a small arrow at the right: pressing the button builds, and the arrow opens a menu of more playlists nested under it. Seven playlists in all (Artist + Guests, the eighth until 1.46.0, is gone: see [Playlist Settings](#playlist-settings)):

| Playlist | What you get |
|---|---|
| **Similar Artists** | A playlist from artists similar to the seed. Each artist, the seed included, adds a random pick from its top tracks, so the same seed gives a different playlist every time. Its menu reads Artist Matching for the button itself, then the three below. |
| **Track Matching** | In Similar Artists' menu. Tracks like the seed track, suggested song by song, so the playlist follows the song rather than the artist's reputation. |
| **Consensus** | In Similar Artists' menu. The seed's three closest artists, then only the artists their own lists agree on: what the things you're listening to have in common. Tight, and sometimes short, which the console says; Drift fills in if it's on. It's Artist Matching with [Consensus](#consensus) on. |
| **Artist's Top Tracks** | Fifteen of the artist's most popular tracks that you own, in random order; its menu reads Top 15, Random for the button itself. Its page sets the count and the order. From Search it needs only the artist. |
| **Top 10, Best First** and **Top 10, Best Last** | In Artist's Top Tracks' menu: the ten most popular, best first, or the same ten with the least popular first. |
| **AI Playlist** | Opens the AI Playlist window, with two modes. **Create**: describe a mood or a scene, or click an idea chip (More tracks like the song that's playing, then the AI's suggestions), and the AI chooses a playlist from your library. **Steer**: move what's playing in a direction. Needs the AI set up under Settings > Keys. See below. |

**Nesting.** Any playlist can sit under another, one level deep. While dragging a playlist, hold it over another button for a moment and it nests there: its own button leaves the row and it appears in the other's menu. The parent's button runs its **default**, which is the parent itself to start; right-click a row in the menu and **Make Default**, and the button's face carries that name instead. A row in the menu builds once. Right-click also offers **Out to the Row** and **Settings**, and any row but the default drags out of the menu: onto the row, into another button's menu, or onto the Settings pill. The parent's own row reads as its name, or as its **Title in Menu** if you set one on its page under Settings > Playlist Settings ("Top 15, Random", say), so the menu reads as a list of choices. Rest the pointer on a parent and it says what its default has on and how many more the arrow lists.

Each playlist is a whole recipe: one source or several stacked (each a Kind, such as Artist Matching, Track Matching, Artist's Top Tracks or AI Playlist, with where its suggestions come from and how many), the filters it runs under, what happens when it ends, and a keyboard shortcut. Similar Artists, Track Matching, Artist's Top Tracks and AI Playlist are the standard playlists of their kinds, and ordinary playlists otherwise: what an Alexa device runs is set on the device's own page (see [Devices](#devices)).

**+**, at the end of the row, opens the **Add a Playlist** window, with three tabs. **From Existing** lists every playlist with what it has on, the devices' own included, and puts a copy on the row: **Add** for a device's playlist, **Create Copy** for one that's on the row already, as "Name 2" right after it. **From Template** lists the four kinds as 24bit7 ships them, then Consensus, Top 10, Best First, Top 10, Best Last and Radio; Add puts the chosen one on the row at once, under its own name, with its default settings. **New** is a blank slate: a playlist with no source yet. Its page opens under [Settings > Playlist Settings](#playlist-settings) with the name box ready to type in, and choosing a **Kind** and a **Source** says what it builds. Until it has one it sits in grey on the row, and pressing it opens its page. Right-click a playlist to rename it, duplicate it, open its settings, move it left or right, or delete it. Hold a button and it drags: along the row, where the others move aside as you go so the gap shows where it will land, onto the pills that appear over the console, **Settings**, **Delete** (it asks first) and, while More Options is open, **Use Its Settings**, or over another playlist, held a moment, to nest under it. Rest the pointer on a playlist and it says what it has on.

Every playlist except Artist's Top Tracks is spread so the same artist never plays twice in a row, moving tracks as little as it can. When one artist is all that's left near the end, they play back to back.

**Save**, with a floppy disk, appears at the top right of the row. After a build that went to a JRiver zone it saves that zone's Playing Now. On Playlists & Albums, once you pick or stack something after the last build, it saves that instead, without playing it. Whichever is newer wins, and the first line of its window says what's being saved, such as "What's playing in Speakers (30 tracks, 2.1 GB)." or "The album OK Computer by Radiohead (12 tracks, 480 MB), without playing it." Save Playlist and Copy to Phone were two buttons until 1.42.0.

![Save with Copy Tracks To](images/save_playlist_copy.png)

- **Name** names the JRiver playlist and the .m3u8 on the phone alike. After a build one is suggested ("Road Trip (Embellished)", "Downtempo Radio" or "Agnes Obel Mix", say); from the box it's the album's or playlist's name, or the stack's ("Abbey Road and Road Trip").
- **As a JRiver Playlist** saves it in JRiver, so a chain of Top-Ups, an embellished playlist or an evening of Radio can be kept. It starts ticked after a build and unticked for the box, where a single JRiver playlist can't be saved again (it is one already).
- **Copy Tracks To** copies the tracks to a phone plugged into the PC by USB (unlocked, and set to File Transfer), to a phone over WiFi with the [24bit7 phone app](#the-24bit7-phone-app), or to a folder on this PC. It starts ticked for the box and unticked after a build.

Tick either or both: Save waits until one is ticked and there's a name. With Copy Tracks To ticked, more lines open:

- **Device**: the phones plugged in, marked (USB); the phones added over WiFi that aren't plugged in, marked (WiFi); **This PC**; and at the foot, **+ Add a Phone Over WiFi...**. **Rename** gives a phone a name of your own (Ben's Phone, Jo's Phone), so two of the same model are told apart; how much space is free is beside it. With no phone plugged in or added, a line under the tick says how to plug one in.
- **Folder**: where on the phone, Music to start. **Browse** opens the phone's folders: double-click one to go in, click a name in the path at the top to go back, and **Use This Folder** takes the one selected or the one you're in. It won't take the phone's top level, as Clear First would then empty the whole phone. For This PC, Browse opens Windows' own folder picker, and the folder must be one of its own: never a whole drive, and never one holding your library's music. **Open Folder** opens it in Explorer, on this PC or on a phone by USB (Explorer can't reach a phone over WiFi). **Open Devices** closes Save and opens the [Devices tab](#the-devices-tab) at that device.
- **Limit**: the most to copy, in GB, blank for none, with the playlist's size beside it. Tracks are copied in playlist order until the limit or the free space is reached, and the console says what didn't fit.
- **Clear Playlists First**, in amber: takes the playlists already in the folder's Playlists off before copying, with their songs, but keeps what the new playlist lists at the same name and size, so only what's missing is copied. Albums is never touched, and the line under it says so: "Takes off the playlists already on Jo's Phone. Your albums stay." It asks once, saying what it will take off and how many tracks it keeps.

Without Clear First, the other playlists in Playlists are checked at every copy: a song no longer in the folder is taken out of the playlist that lists it, and a playlist left with none is taken off. Only lines pointing into the folder are touched, so a playlist made elsewhere keeps its other lines. A playlist emptied in JRiver can still be saved to a phone: its .m3u8 comes off, with the tracks no other playlist there lists.

With both ticked, the playlist is saved in JRiver first. The tracks go into **Playlists** in the chosen folder, side by side, each named "Artist - Title" (The Doors - Riders On The Storm.flac), beside an .m3u8 named after the playlist, so the phone's player lists them as a playlist. Albums you add on the [Devices tab](#the-devices-tab) go into **Albums**, in artist and album folders. A window shows how it's going: the track being copied, a bar, the tracks and GB done and roughly how long is left. **Stop** finishes the track under way and stops, with what got there listed in the .m3u8. At the end it says Copied, Stopped, or that the phone went away and how many tracks are on it, then **Close**. Closing the window early leaves the copy going, and the console says how it ends. Copy the same playlist again and only the new tracks are copied, so a stopped or cut-off copy picks up where it left off, and any that left the playlist are taken out, unless another playlist copied to that phone lists them. Each phone remembers its own folder, limit and Clear First. 24bit7 copies into Albums and Playlists only. Anything else already in the folder, your own music or what a 24bit7 before 1.44.0 copied there, stays where it is, and shows on the Devices tab under Other Files.

#### The 24bit7 phone app

To copy over WiFi, put the 24bit7 phone app on an Android phone: download **24bit7-phone-vX.Y.Z.apk** from the release page on the phone and open it (Android asks once to allow installs from your browser). The app is one screen. The first time it asks for All files access, which it needs to tidy and clear what earlier copies left in Music. Then it shows **Ready for 24bit7**, with a four-digit code.

On the PC, choose **+ Add a Phone Over WiFi...** at the foot of Save's Device list, type the code and a name, and **Add**: 24bit7 looks for the phone on your home network, which takes a few seconds (if nothing answers, it looks once more, more slowly, before saying so), and lists it as "Ben's Phone (WiFi)". The code means nobody else on the WiFi can write to the phone. Keep the app open while copying: it keeps the screen on, with a quiet notification, as Android stops apps working in the background. If the router gives the phone a new address, 24bit7 finds it again by itself: it looks across your home network when it starts and every five minutes. If it can't, Save says to open the app.

A phone you also plug in by USB is one device: once it has been plugged in after the app was opened, it keeps one name, folder, limit and record of what's been copied, whichever way it's reached. The app follows the phone's language. A new app comes with each release: install it over the old one. The app keeps who it is and its code in a hidden file in Music, so even if you uninstall it and put it back, 24bit7 still knows the phone.

### Radio

**Radio** needs no seed. It plays a station of what you listen to. It's a playlist of its own kind, at the end of the row to start with: drag it where you like, delete it, add another from the Add a Playlist window's From Template tab, and Restore Default Playlists brings it back. 24bit7 takes the artists you've played ten or more times, gives each its genres as MusicBrainz tags them (your own Genre tag only for an artist MusicBrainz doesn't know) and groups them into stations, such as Classic Rock or Downtempo. Each station has about twenty pillar artists, your own most played in the station. Compilations are never pillars. MusicBrainz needs no key; it's read through ListenBrainz, a batch of artists at a time. Genres kept from Last.fm before 1.46.0 stay, so your stations don't move.

Each round takes three pillars at random and builds by [Consensus](#consensus) over them, adding pillars up to six until there's about an hour, and opens on a pillar's song. Each pillar gives two songs picked at random from its five best known; each artist the pillars agree on gives a few of its top tracks that you own, picked at random, so a station sounds different each round. An agreeing artist that another station fits more than twice as well, by its genres, is left out, and the console names it ("Left out 2 agreeing artists whose genres don't fit Electronic / Ambient: Coldplay, Radiohead."), so a round stays in its station with or without the Moderator. Radio always plays on: when it reaches its last track, the next round comes from the pillars again, so a station keeps its sound all evening, whatever Non-stop is set to. The console names each pillar and agreeing artist and each top track it looks up, In library or Not in library, and the Discover tab lists them.

The first press makes the stations and plays the biggest. That takes a while the first time, as MusicBrainz is asked about each artist; later it only asks about artists it hasn't seen. After that a Radio button plays the last station you played, or the station set on its page. The arrow lists every station with its share of your plays. A station with a small box at its left splits into the narrower stations it was made from (Rock into Blues, Grunge, Classic Rock and Hard Rock, say): click the box, or anywhere left of the name, to open it in place, and again to close it. A narrower station that would sound much like the one it came from gives way to its own narrower stations, so a split always shows something new. Click a station's name to play it. Right-click for **Split** or **Join Back**, and **Add as a Button**, which puts a Radio button for that station on the row after this one. **Re-analyse**, at the foot of the list, makes the stations again from what you've played since. In between, artists you start playing join the nearest station's pillars by themselves.

Radio's page under [Settings > Playlist Settings](#playlist-settings) has two boxes. **This Button** holds what's this button's own: its **Station** (Last Played, or one station always) and its **Shortcut**. **All Radio Buttons** holds what every Radio button shares, so a change on any Radio's page changes them all: **Stations**, **Sources** with Must agree, **Playlist Selection** (pick so many of each artist's top tracks, Select From Hits, Skip tracks played in the last few days and **Match Tempo**) and **Filters**, the **Moderator**, which checks each round's other artists against the pillars' songs, and **Deep Cuts**, which adds tracks from lesser-played artists in the round's most common genre. **Stations** sets how many there are (Show [13] stations): fewer joins the closest together, more splits the biggest, and it takes seconds, as the genres are kept from the last analysis. If your music won't stand that many, the console says how many it made. Beside it are **Re-analyse** and when it last ran, then a row per station with its share of your plays, its artists and its first pillars. Click a station's name to rename it; the genre name stays beside it in grey, the name comes back with the station after a Re-analyse, and a Radio button set to that station follows the new name. **Edit** at the end of a row opens the station's pillars: search them and **Remove** one (it goes from the station's narrower stations too, and doesn't come back by itself), or search every artist in your library on the right, with how many tracks you own, and **+ Add** one. Your additions say "added by you", a station keeps at least three pillars, as each round starts from three, and **Restore Pillars** puts back the ones the analysis chose. Changes are saved as you make them and kept through a Re-analyse. The box beside a station is Split, as on the Play tab. Radio has no seed track, so its **Match Tempo** keeps a round near the BPM of the pillar song that opens it, with the same Off, Prefer and Strict as [Match Tempo](#filters-on-a-playlist) on a playlist: Prefer picks the pillars' and agreeing artists' songs closest in tempo first, Strict leaves out songs more than ten per cent away. It's Off to start. Radio starts with the standard Similar Artists playlist's sources and selection, with the Moderator and Deep Cuts off. It has no stacked sources, Drift, Consensus or If All Else Fails, nothing nests under it (its arrow lists the stations), and no voice phrase runs it.

Radio rests, greyed with a note, until there are forty artists you've played ten or more times. It follows Play Mode or Review Mode, Output and Top-Up like the other buttons.

### The AI Playlist window

![AI Playlist, Create](images/ai_playlist_create.png)

![AI Playlist, Steer](images/ai_playlist_steer.png)

**Create** takes a theme, **Tracks** (how many to ask for) and **If Short**. **Steer** starts from a **Seed**, the current track or Playing Now (All, up to 50 tracks around the current one), with an optional **Tone**: **Assess Tone** asks the AI to describe the seed's tone and puts the phrase in the box, which you can edit; left empty, the AI works from the seed and direction alone. **Direction** is a row of chips that combine (Dancier, Calmer, Faster, Slower, Darker, Brighter, Older, Newer, Deeper Cuts, Better Known), a box for your own words, and **A Little** or **A Lot** for how far to move. Faster and Slower are checked against BPM tags where both the seed and a pick have them, and a pick heading the wrong way is left out with a console line.

Both modes ask the AI for about twice the count, since some picks won't be in your library, and keep the first matches. **If Short** says what happens when fewer match than asked: **Ask Again** asks the AI for more, up to two more rounds, telling it what it already suggested; **Drift** adds more from your music sources with your Drift settings; **Leave Short** stops with what matched. Everything in the window is remembered for next time, the mode included, and it all belongs to Profiles. A build from the window follows Play Mode / Review Mode and Output like any other.

### Output

**Output**, at the right of the Zone line (and of the Artist and Track boxes on Search), decides where the finished playlist goes:

- **Same zone**, the default: the zone you seeded from.
- **Any JRiver zone** by name.
- **YouTube**: the playlist opens in your browser as an instant YouTube playlist. JRiver isn't touched. See [YouTube output](#youtube-output).
- **Tidal**: the playlist goes into your Tidal playlist called 24bit7, and the console offers **Open in Tidal app** and **Open in Tidal web**. JRiver isn't touched. See [Tidal output](#tidal-output).
- **Multiroom**: the playlist goes to the zone that plays to your Sonos, and your main system plays the same music in step. See [Multiroom](#multiroom).

YouTube and Tidal only appear here while they're ticked under Settings > Other > Additional Outputs; Multiroom while it's enabled under Settings > Other > Multiroom.

### Stop, Skip Track and Change Zone

Three buttons sit between the track and Output on the Now Playing row, for whichever zone the row shows. **Stop**, in amber, stops the zone; in Multiroom both rooms stop. Once the zone is stopped the same button reads **Clear Playing Now**, in red, and one click empties the zone's Playing Now, with no confirmation, so it's red for a reason. It reads Stop again as soon as the zone plays. **Skip Track** moves to the next track in the zone's list and is greyed while the zone is stopped or nothing follows. A Skip Track is counted for the [Skipped Tracks](#edit-filters) filter, as a voice skip is. Each click puts one line in the console.

![Change Zone](images/play_change_zone.png)

**Change Zone** moves what the zone is playing somewhere else, the rest of Playing Now with it. **To** lists your other zones, and Multiroom while it's set up. **When** is **Restart This Track**, which stops here at once and starts the same track from the top there, or **From the Next Track**, which lets this track finish here and carries on there from the next one. Moving from the Sonos to Multiroom needs no When, as the Speakers join mid-track the way "multiroom" by voice does; while Multiroom is playing, the choices are the Sonos alone or the Speakers alone. It's greyed while the zone is stopped.

The **Zone** list gains a **Multiroom** entry while Multiroom is enabled. It shows the leader zone's track, seeds go to the leader, and it's picked by itself when the Speakers start following.

### More Options

**More Options** opens a second row, under a thin line. It remembers whether it was open, and that matters: while the row is open, its **Moderator**, **Deep Cuts** and **Non-stop** switches override every playlist's own settings, for every build, whether from the Play tab, a voice command, a shortcut or Non-stop adding more; closed, each playlist's page decides. Opening the row says so in the console, and the first time a small window explains it. Every switch on the row shows its setting and steps through the choices with a click; a right-click steps back. On the three overrides, Off turns the thing off for every playlist, and any other setting runs for every playlist, with what it leaves open (Deep Cuts' share, what Non-stop plays using) taken from the playlist's own page. Each build says what the row applied. While the row is open a third pill, **Use Its Settings**, appears over the console when you drag a playlist: drop it there and the switches take that playlist's settings. A playlist's own Moderator, Drift, Deep Cuts and Non-stop are on its page under [Settings > Playlist Settings](#playlist-settings): drag the playlist onto the Settings pill to get there.

![More Options open](images/play_more_options.png)

- **Seed: Current Track** or **Seed: Playing Now** (teal, or leaf green if your accent is teal). See [The seed](#the-seed).
- **Play Mode** or **Review Mode** (orange). See [The seed](#the-seed) and [Review](#review).
- **Moderator** (Off, Relaxed, Balanced or Strict, in magenta as it uses the AI), **Deep Cuts** (Off, Spaced or Shuffled) and **Non-stop** (Off, Keep It Tight or Wander): the overrides described above.
- **Top-Up** (teal while it waits): click it, then any playlist or Radio, and the new playlist goes into what's left of Playing Now instead of replacing it. The track playing carries on, the tracks already played are left alone, and the rest is shuffled in with the new ones, with nothing added twice and the same artist kept from playing twice in a row. It lasts one playlist; click it again to cancel, and closing More Options lets go of it too. In Review Mode the list shows only the new tracks, with a **Top-Up** action first that shuffles the ticked ones in. It's greyed while Output is YouTube or Tidal.
- **Show Credits** lists the producer, engineer, musicians and other credits for what's playing, from Discogs, in two lists: the playing track's own credits (or every track's, under its number and title) and the album's. Credits Discogs marks for some tracks only, such as a drummer on tracks 2 to 4, go to those tracks. Settings > Other > Show Credits chooses the current track or all tracks, and which list comes first. It needs a Discogs token.
- **+ Add JRiver Playlist** joins one of your JRiver playlists to the next build. See [Adding your own playlists](#adding-your-own-playlists).
- **?**, at the right-hand end of the row, switches the Play tab's hover notes on and off. On, resting the pointer on anything in the Play tab explains it; off, the default, nothing pops up. Notes saying why something is greyed out (no AI key, for example) always show. It remembers its setting.

### The console

The black panel shows what each build did: which sources answered, what matched in your library, and where it went. Every build is written the same way, so it reads at a glance:

- The first line has the time and what was built, such as `21:14  Track Matching: The Beatles - Here Comes The Sun`.
- The steps are indented beneath it, in green.
- `Note:` lines, in amber, are something to know. `Problem:` lines, in red, are something that went wrong. Where a setting would help, it's named at the end, such as `the playlist's page`.
- AI lines, such as the Moderator's, are magenta.
- Every build ends with one line: `Done: 30 tracks queued in Speakers, 62 not in library, 14 s.`

Lines drop in one after another, a moment apart, rather than in a block, and a long Console Query answer comes in a line at a time too. When a lot arrives at once it speeds up, so the screen is never more than about a second behind. Copy, Export to Log and the Log always have everything, whether it's on screen yet or not.

Click into the console for a strip of buttons:

- **Copy** copies what's on screen, or just what you've highlighted.
- **Clear** empties the screen. Nothing kept in the Log is deleted.
- **Export to Log** saves a report for when something goes wrong. See [Reporting a problem](#reporting-a-problem).
- **Query** asks the AI why a playlist came out the way it did. It only shows once Console Query is switched on. See [Console Query](#console-query).
- **Simple** or **Advanced**: Simple hides the debug lines, which are dim grey and start `[debug]`, and Multiroom's running commentary; Advanced shows them. A Multiroom problem, or a note about something you can hear, shows in both. They're always recorded, so switching works on the build already there, and Export to Log always includes them. Your choice is remembered.

While a build runs, the strip shows **Cancel** on its own. It stops the build at its next step, usually within a second or two (an AI request already out finishes first, and the console says so), and the last line says what, if anything, had already gone out: nothing, the first track that fast start began, or tracks a Drift round had sent. A cancelled Review build's list is dropped, and the Log shows the build as Cancelled.

#### The console's tabs

![The console's tabs, on a build loaded from the Log](images/console_tabs.png)

The small green arrow at the top middle of the console opens a row of tabs:

- **All**: the latest build from anywhere.
- **Main Window**: the latest build from the Play tab or a keyboard shortcut.
- **One per Alexa device**: that device's latest build, including commands that came to nothing. A device gets its tab after its first build.
- **Log**: every build kept, below.

A build only clears the screen when its own tab, or All, is showing, so a voice command in the kitchen won't wipe a build you're reading at the PC. Lines that aren't part of a build, such as Stop, Skip Track, Multiroom notes and start-up notes, clear themselves after ninety seconds. The clock only runs while the window is showing and the mouse isn't over the console, so nothing goes before you've had the chance to read it. A build's lines and a Console Query answer stay. With the tabs open, the strip sits at the top right. New lines don't pull you down while you're scrolled up. Open or closed is remembered.

#### The Log

![The console's Log](images/console_log.png)

The Log lists the last 50 builds from each source, newest first: when, who asked (Main Window, Shortcut, an Alexa device, or Non-stop), the zone, the playlist, the sources used (hover for the full list), tracks queued and not in library, what the Moderator did, and how many problems and notes it had.

A Non-stop playlist shows as a chain. The build that started it becomes Non-stop 001 and each time it adds more takes the next number, so you can see how long an evening ran and spot which round went wrong.

Double-click a row, or click **Load to Console**, to open that build in its tab. A line at the top says it came from the Log, with **Back to Latest** to return. Copy, Query and Export to Log then work on that build.

### Adding your own playlists

Open **More Options** and press **+ Add JRiver Playlist** to join a JRiver playlist or smartlist to the next build from the Play tab. Each row has a handle to drag it up or down, the playlist, and how it joins:

- **Add before**: its tracks play first, in the playlist's own order.
- **Add after**: its tracks follow 24bit7's, in their own order.
- **Mix**: its tracks are woven through 24bit7's. **Spaced evenly** spreads both lists over the whole playlist so they finish together. **Mixed randomly** scatters them.

Rows play in the order they're listed. The picker shows the playlists you use most first, then the rest A to Z, with a search box; the x at the right of a most used playlist takes it out of that list, nothing more. Each change is noted in the console, saying what the next build will do.

Added playlists come through exactly as JRiver gives them, so a smartlist's own rules decide what's in it. 24bit7's filters, recent-play skip and hidden-track check leave them alone, and the only thing dropped is a song already in 24bit7's picks. If nothing in the build matches your library, the added playlists still play, so you never get silence.

They are for the Play tab only, with JRiver output. Voice, keyboard shortcuts and non-stop don't use them, and YouTube output leaves them out with a note in the console.

---

## The Discover tab

![The Discover tab](images/discover.png)

Discover has three tabs. **Sessions** lists every track a build looked for and whether you own it, one build at a time. **Missing Artists** and **Gaps in Your Artists** add them up across builds.

### Sessions

Radio, Embellish and Blend are builds like any other here, with Radio, Embellish or Blend as the source. A Radio listen is one session: each round that follows on in the same zone adds to it, and so does pressing the same station again while it's playing there; play it again after something else, or another day, and it's a new session. The Seed column tells the rounds apart. Several artists played from Search read **Search:** and their names.

- **Show** picks Misses (tracks you don't own), Hits, or All.
- **Session** narrows it to one build. It opens on the latest build until you pick one yourself, with **All sessions** first in the list and the rest newest first. **Search** looks across every column. A build seeded from Playing Now reads **Playing Now (Multiple Tracks)**, and each of its rows shows the Playing Now track it came from as its Seed.
- Select a row and each site you've ticked under Settings > Discover has a button along the bottom. Stores, YouTube and Tidal search for the artist and track; reference sites such as Wikipedia and Discogs search for the artist, for the discography.
- **Label** finds who released the selected track and opens the label on Bandcamp, so you can buy from the people who put the record out. It asks MusicBrainz first, then Discogs if you have a token. A self-released track opens the artist on Bandcamp. Each answer is remembered, so a second click is instant. Untick Record Label under Settings > Discover > Reference if you don't want it.
- Tick rows, or **Select All**, and **Create YouTube Playlist** opens them in your browser as one playlist, so you can hear the misses before you buy. **Create Tidal Playlist** puts them in your Tidal playlist called 24bit7 instead, in place of what was there, with **Open in Tidal app** and **Open in Tidal web** beside the line that says how it went. Which of these buttons show is set under Settings > Discover > Create Playlist.
- **Clear All** empties the history and **Clear Selected** removes just the ticked rows. Both ask first.
- **CSV** saves the list as a spreadsheet file. **A-** and **A+**, at the top right, set the size of the table text.

### Missing Artists

![Discover > Missing Artists](images/discover_missing_artists.png)

Artists the sources named that aren't in your library, across every build. It's checked against the library itself, so an artist you own with a missing song is a gap, not a missing artist. The ones most of your artists point to come first. **Your Artists** says how many of the artists you own led to it, and **Builds** how many builds it came up in. Select a row to see which of your artists have it on their lists and the songs the sources named, with Label and your store and reference buttons underneath. **Most are on** says which of the artist's albums holds most of those songs: "Odessey and Oracle (3 of 4), then Begin Here (1)", the album to buy first. Each song counts for the album it first came out on, as Deezer lists the artist's albums: the original recording (a live, acoustic or remixed copy doesn't count, a remaster does), not an album named live, the earliest release, with deluxe and other editions counted as the album they're an edition of. It's looked up the first time you open the artist, a few seconds, and kept. When no album holds two of the songs it says they're spread about, and when Deezer doesn't know the artist or doesn't answer there's no line.

**Refresh**, at the right of the line above the table, reads your library from JRiver again, so artists and songs you've added since drop off. 24bit7 does this every thirty minutes anyway; hover over the button to see when it last did.

### Gaps in Your Artists

Artists you own that the sources named, with how many songs matched and the songs you don't have, the most missed first. Each song is checked against your library, so one you've bought since a build missed it counts as matched. Select a row for the same buttons, and **Refresh** works as on Missing Artists.

### Narrowing them down

Both tabs share Genre, Period and Zone, so a choice made on one holds on the other. Sound is each tab's own.

- **Genre**: Radio's stations, each with a count. A missing artist counts under the stations of your artists that point to it, and Your Artists is counted again inside the station. On Gaps, an artist counts under its own station. A build with no seed artist, such as an AI Playlist or Radio, only counts under All genres. Greyed while Radio is resting.
- **Period**: All time, the last six months or the last twelve.
- **Zone**: where the build played, with who asked beside it: the Main Window, a shortcut, an Echo or Non-stop. Builds from before 1.34.0 take this from the console's Log, which began on 5 October 2026; any it can't place show under Not known.
- **Sound**: the artists' own MusicBrainz genres that three or more of them share, most common first. Different spellings count as one (synthpop and synth pop), and a genre that only restates the station (metal in a Metal station) is greyed. Click one to show just those artists, and click it again to clear it. The first time either tab opens, 24bit7 asks MusicBrainz in the background for the genres of any artist it doesn't know yet, a minute or two on a long history, and keeps them with Radio's, so neither asks twice. Tags kept from Last.fm before 1.46.0 are used as they are.

Neither Genre nor Sound reads your library's own Genre tags, which can be anything from tidy to empty.

---

## Settings

Settings are grouped into pages, each made of boxed sections. Rest the pointer on a setting's title for its explanation (the pointer turns to a question mark where there is one). Everything saves as you change it, and the running app picks it up without a restart.

### Playlist Settings

![Settings, Playlist Settings](images/settings_buttons.png)

Your playlists on the left and the chosen playlist's page on the right.

**Your Playlist Buttons** lists every playlist on the Play tab, in row order. A playlist nested under another is indented beneath it, with a small box on the parent to fold its children away and a **default** tag on the one the parent's button runs. The chosen one has a green border. Beside the list: **+** opens the Add a Playlist window (From Existing, From Template or New, as on the Play tab), **Delete** removes the chosen playlist after asking, **▲** and **▼** move it among its neighbours, **▶** nests it under the playlist above it, and **◀** brings it out onto the row again. Right-click a nested playlist for Make Default and Out to the Row. **Restore Default Playlists**, under the list, puts back anything 24bit7 ships that's missing (a standard playlist, Consensus, a Top 10 or Radio), under the playlist it came under; nothing already there is moved. There are no ticks: a playlist is either a button on the Play tab or a device's (see [Devices](#devices)).

Click a playlist and its page is on the right. At the top, **Name** is the playlist's name everywhere (its button, the list, the console and what Alexa says), **Title in Menu** is how its row reads when it sits in a button's menu (a parent's own row too), and beside them **Preview:** shows the button with its menu open and this playlist's row outlined. Top right are **A-** and **A+**, which set the text size of every Settings screen. Rest the pointer on a section's or a row's title for a note on what it does and why you'd want it.

The page is the same for every playlist, top to bottom: **Source** and **Playlist Selection** in a box, then **Filters**, **The Finished Playlist** and **More Options**. There's no Simple or Advanced any more, and no tour: the page shows what a playlist uses, and **+ Add Filter** and **+ Add Source** add the rest when you want it. Up to 1.45, Simple turned the advanced settings off for every playlist; at the upgrade they're switched off in your playlists for you, so nothing you build changes.

#### Source

**Kind** says what the playlist does: **Artist Matching** (artists like the seed's, and their songs you own), **Track Matching** (songs like the seed song), **Artist's Top Tracks** (the seed artist's own best known songs) or **AI Playlist** (the AI picks from a description). **Source** says where the suggestions come from, and lists only the sources that suit the Kind, each with a line under its name saying what it gives. A new playlist starts with both blank: choose a Kind, then a Source, and the rest of the box fills in. Changing the Kind keeps the Source if it suits the new Kind and clears it if not.

| Source | For | Gives |
|---|---|---|
| **Deezer** | Artist Matching, Top Tracks | Up to twenty related artists. The closest free match to Last.fm. |
| **Deezer Radio** | Artist Matching | Songs from the seed artist's radio, about a hundred each time it's asked and different every time. Reaches further, a little looser. |
| **ListenBrainz** | All three | What listeners play alongside. Broad, and leans to the big names. |
| **YouTube Music** | Artist Matching, Track Matching | The up-next queue for the track that's playing. |
| **AI** | All three | Asks the AI. Uses AI credits. |
| **Tidal** | All three | Tidal's similar artists or tracks: a long list, up to two hundred deep. Needs its free keys. |
| **Last.fm** | All three | Needs a key from a Last.fm Pro account. |
| **Several Sources** | All three | Tick more than one, and say how many must agree. |

A source that can't be asked yet is greyed, with a line saying what it needs and where to add it ("Needs your free ListenBrainz token. Add it under Settings > Keys."), shown whether or not the Play tab's notes are on. Once Last.fm has turned a key away, its line says why: the key isn't a valid one, or Last.fm's API now answers only keys on a Pro account. A greyed source already chosen stays chosen and is skipped, and the build says so. **Source Info**, at the right of the Source row, opens a short page on the source chosen for this Kind: what it gives, what it's good at, what to watch for and what it needs. Every source that knows the artist but not the song says so there: for a band that spans genres, use Track Matching.

**Several Sources** shows a tick for each source and **Must agree**, how many ticked sources must suggest an artist or track before it's used: higher means a smoother playlist with fewer surprises. See [Blending](#blending).

#### Playlist Selection

How many songs, and how they're picked, as sentences with the numbers in them. The numbers change with the Kind and the Source:

- **Artist Matching**: **When Seed is Current Track**, "Limit To [30] tracks, from [20] artists, pick [3] of each artist's top [5] tracks". A similar artist only counts once it gives a track from your library; one that doesn't is skipped and the next one down is read instead. Untick Limit To to keep every track found; with the last two the same (say 5 of 5) as well, there's no random pick at all. Deezer's list stops at twenty artists and ListenBrainz's at thirty, since that's as far as they're any good, so the artists box stops there too. A second line in teal, **When Seed is Playing Now**, reads "Limit To [30] tracks, sample [5] artists from Playing Now, take [4] similar artists each, pick [3] of each artist's top [5] tracks". Each playlist, and each source of a playlist with several, keeps its own Playing Now figures, so a copy has its own to change (a device's playlists don't have the line, as voice always starts from the current track).
- **Artist Matching on Deezer Radio**: "Limit To [42] tracks from the seed artist's radio, at most [3] by one artist", up to fifty. 24bit7 asks the radio two to four times, as many as it needs, and picks from the songs you own, the ones named most often the most likely, so each build is different. "At most" includes the seed artist. For Playing Now: "Limit To [42] tracks, sample [5] artists from Playing Now, at most [3] by one artist", the artists' radios taking turns. Choosing Deezer Radio moves a Limit To still at 30 to 42, and choosing another source moves it back; a number you set yourself stays.
- **Track Matching**: "Limit To [30] tracks like the seed track, at most [3] by one artist", and for Playing Now, "Sample [5] tracks from Playing Now, take [6] similar tracks each, at most [3] by one artist".
- **Artist's Top Tracks**: "Limit To [10] of the artist's top tracks".
- **AI Playlist**: how many tracks and the most any one artist gets, so a mood the AI links to one band doesn't fill up with them.

On a standard playlist that reviews (Artist Matching, Track Matching and Artist's Top Tracks), **Review Mode uses the same settings** sits on the line below, ticked to start. Untick it and an orange box opens with Review Mode's own lines, so Review Mode can offer a shortlist while Play Mode builds the full playlist.

#### Several sources stacked

**+ Add Source**, at the right of the Source bar, stacks another source onto the playlist: say Deezer Radio and ListenBrainz, or Artist Matching and Artist's Top Tracks. The page gets a tab for each, named by its source (with the Kind beside it where they differ, as "ListenBrainz · Tracks"), each with its own Source and Playlist Selection, and + Add Source moves to the end of the tabs. A new source starts blank, as "New Source", with the Kind of the tab that was showing. **Remove This Source** takes one off. A playlist holds up to five.

Each source finds its own number of tracks, and the playlist is what they add up to: **The Finished Playlist** shows the total. They come out shuffled together, with the artists spread out and nothing twice. The filters, what happens when the playlist ends and the rest of the page are the whole playlist's. Drift runs from the first source that has it, and Non-stop carries on as the first source. One source on its own is the same box without tabs.

The **Similar Artists** playlist ships as **Deezer Radio** alone (Limit To 42). **Track Matching** ships as a stack of two: **ListenBrainz** and **YouTube Music**, fifteen each. "At most so many by one artist" counts across the whole stack, so the second source never doubles up an artist the first already gave its share.

Until 1.46.0 a playlist could have several configs and a **Mix** section to combine them (Shuffle, Append or Alternate with a Pattern, Drift From, Continue As). A config is now a source, and a stack is always shuffled together. A playlist that used Append or Alternate keeps all its sources and comes out shuffled; the console says which, once, at the upgrade. The shipped **Artist + Guests**, the only playlist that alternated, is deleted at the upgrade, also said once; a playlist of your own with that name stays.

#### Filters on a playlist

**Use Global Filters** heads the section: **Yes**, to start, means every track the playlist finds must pass the [Global Filters](#global-filters), Drift and what Non-stop adds included. Choose **No** and a line of ticks opens underneath, starting as a copy of the Global Filters: tick your own, and this playlist goes by them alone, so one playlist can draw on the whole library while another stays stereo only. Back to Yes keeps your ticks for next time. Filters themselves are made and changed under [Settings > Global Filters](#global-filters).

Under it are the filters this playlist uses, a row each, with **Remove** straight after the row's settings. **+ Add Filter**, at the foot, lists the rest, each with a line saying what it does; pick one and it's added with its usual setting. One set of filters covers the whole stack. A filter that doesn't suit one of its sources says so under its row ("Not applied to Deezer Radio"). One that suits none of them isn't there at all, neither a row nor in the list, so Adaptive Selections doesn't show on a playlist that asks Deezer Radio alone; its setting is kept, and comes back with a source that can use it.

- **Adaptive Selections**: **Select From Hits**, for Artist Matching and Artist's Top Tracks. An artist's songs are picked at random from their hits, so each build is different: a hit is a song with at least three tenths of the ListenBrainz listens of the artist's biggest, so the Beatles have dozens and a one-hit wonder has one. **↓ Fewer if they have fewer** (as added) gives fewer songs when an artist has fewer hits than the pick asks for, so a one-hit wonder gives you the hit, not the rest. **↕ Fewer or more, up to half again** does that too, and gives up to half as many again, rounded up, when they have plenty: a pick of five gives up to eight. While it's on, the numbers it works with in the sentence above show in the Seed colour. The console says what it did ("Select From Hits: The Beatles has 20 hits, so 5 picked from those."). It needs the free ListenBrainz token, which gives the listen counts; without it, it's greyed with a note saying so, and a build that has it on picks as if it were off and says so once. Not for Deezer Radio or YouTube Music, which give songs rather than artists. Before 1.46.0 the hits were counted from Last.fm's plays, a fifth of the biggest.
- **Match Tempo**, for Artist Matching and Track Matching, uses your files' BPM tags to keep near the seed track's tempo, half and double time counting as a match. **Prefer** puts the closest tempos first wherever there's a choice, such as which of an artist's top tracks to pick, and leaves nothing out. **Strict** takes only tracks within ten per cent of the seed's BPM and leaves out tracks with no BPM tag, so the playlist may come up short, and the console says how many went. A seed with no BPM tag gets a console note saying Match Tempo isn't in effect; JRiver can fill BPM tags in for the whole library with Tools > Library Tools > Analyze Audio.
- **Same Genre**, for Artist Matching and Track Matching, keeps the playlist to the seed track's genre, read from your own Genre tags. It goes by each song's own tag, not its artist's, so a trip-hop band's dance remix is left out of a trip-hop playlist while its trip-hop songs stay. **Only the Seed's Genre** keeps that genre alone; **The Seed's Genre or Family**, which it starts as, also keeps the genres in the seed's [Genre Families](#genre-families), so Trip-Hop can bring Downtempo and Lounge with it. A song with two genres counts if either is kept. A song with no Genre tag is left out too, and the console says how many went, so a build can come up short; Drift, if it's on, fills under the same rule. With Seed on Playing Now, every genre in Playing Now counts. A seed with no Genre tag gets a console note saying Same Genre isn't in effect. **Genre Families** beside the setting opens the tab where families are made. Radio's page doesn't offer it, as its stations are genres already.
- **Deep Cuts**: **Spaced** or **Shuffled**, and **Add Deep Cuts by**, 10% to 100%. See [Deep Cuts](#deep-cuts).
- **Variety**, for Track Matching, offered only while the playlist has a Track Matching source: a different pick each build, chosen at random from twice as many matches, the closest the most likely. Without it Track Matching takes the closest matches in order, so the same seed gives the same playlist. Artist Matching and Deezer Radio already pick at random, so they don't need it.
- **Skip Tracks Played** "in the last [1] days" leaves out anything JRiver has played recently, so a favourite doesn't come round again the same evening; the seed track is never left out.
- **Consensus**, for Artist Matching and Track Matching: see [Consensus](#consensus). **Circle** (3 to 5) is how many of the seed's closest make the circle, and **Must agree** (2 up to the circle) how many of their lists a neighbour must be on. **If Consensus finds fewer than [10] tracks, finish the playlist with plain Artist Matching** (off to start) stops a tight circle leaving you short: the rest of the playlist comes from the seed's own list, and the console says how many came from each. Not for Deezer Radio or YouTube Music.
- **Moderator**: Relaxed, Balanced (as added) or Strict, in magenta as it uses the AI. See [Moderator](#moderator).

![Settings, Playlist Settings, the rest of the page](images/settings_buttons_playlist.png)

#### The Finished Playlist

- The total, once two or more sources are stacked, with "shuffled, artists spread, nothing twice".
- **Order**, for Track Matching and Artist's Top Tracks on their own: Track Matching **shuffled** or **similar first** (the order the sources agreed on, strongest matches first); Artist's Top Tracks **popular** (most played first), **reverse** or **random**.
- **If It Comes Up Short**: **Leave It Short**, **Drift: Keep It Tight** or **Drift: Spread**. Drift searches again from what's already been found when your library falls short of the target; using and rounds show once it's on. See [Drift](#drift).
- **When This Playlist Ends**: **Stop**, **Non-stop: Keep It Tight** or **Non-stop: Wander**. With Non-stop on, what it plays using and what it reseeds from show beside it. See [Non-stop](#non-stop).

#### More Options

Plain rows for the housekeeping:

- **Shortcut**: keys that build this playlist from anywhere in Windows, even with 24bit7 in the tray. Click the box and press the keys; Esc cancels. The zone they play to is under Settings > Other > Keyboard Shortcuts. See [Keyboard shortcuts](#keyboard-shortcuts).
- **Hidden Tracks**: some albums hide a bonus track after a silence at the end of their last track, which feels out of place in a playlist. Choose how 24bit7 handles them:
  - **Listen for Them**, to start: when a playlist has an album's last track over five minutes long, 24bit7 checks the file in the background for a gap with sound after it: ten seconds or more of quiet anywhere, or two and a half seconds or more of complete silence in the second half of the track. If it finds one, the song plays and 24bit7 moves on where the silence starts, and the console says so: "Aerials by System Of A Down: plays to 3:53, its hidden track left out." Each file is checked once and remembered, and checked again if it changes. The file itself is only read, never changed. The cost: a song with a long silence before its final section could lose that section. A file Windows can't read (DSD, APE or WavPack) or can't reach is left out, with a line saying why.
  - **Over Minutes**: every album's last track longer than the minutes you set (6 to start) is left out, songs and all, as 24bit7 did before 1.37.0. Nothing is checked.
  - **Off**: closers play in full.

  Albums, songs and playlists you ask for by name always play in full, and while 24bit7 is closed the hidden track plays. To leave out long tracks altogether, turn on the [Long Tracks](#global-filters) filter.
- **If All Else Fails**, off to start: tick **If nothing is found** and choose what happens when a build finds nothing, or nothing beyond the seed track itself. **Shuffle Genre** shuffles songs from your library in the seed's genre: the seed track's Genre tag, or the artist's most common genre in your library, at a similar tempo when the seed has a BPM tag and enough tracks are within 10% of it. It plays that kind's usual number of tracks, with Skip Recently Played, Filters and the per-artist limit applied and the seed artist left out. **Run File** starts a file of your own, such as a .bat, and Run After Building is skipped for that build. **Play JRiver Playlist** plays one of your JRiver playlists or smartlists, picked with **Choose...**, as JRiver gives it. Tick **Say why in the room first** (off to start, one setting for every kind) and a voice command or keyboard shortcut hears why before the music: Windows' own voice, saved as a short WAV file and played on that zone, so it shows in Playing Now. It needs JRiver on the same PC. With If All Else Fails unticked, the console says "I couldn't find a match. Please try another seed." and a build from the app shows the same in a message. It doesn't run when an added JRiver playlist has already played.
- **Run After Building** runs a file of your choice once a playlist is in JRiver: a .bat, an .exe, or a PowerShell or Python script. It's told nothing about the playlist, so it can do whatever you like. It doesn't run when Non-stop adds more.

![Settings, Playlist Settings, AI Playlist](images/settings_buttons_ai_playlist.png)

An AI Playlist's Source says it comes from the AI alone, and its If It Comes Up Short has its own choices, including drifting with the AI, and **Moderator on Drift tracks** for what Drift adds from your music sources.

### Devices

![Settings, Devices](images/settings_devices.png)

The **Devices** box on the left has a tab per Alexa device; a device appears the first time it speaks to 24bit7. Click a tab to see that device, double-click it to rename the device. Under the tabs, **Plays to** is the JRiver zone its commands play in, with **Remove**, which forgets the device (it comes back, blank, the next time it speaks), then **Enable Switch To**, whether "switch" can move the music to that zone. Four rows follow, one per phrase as you'd say it: **Music like**, **Songs by**, **Tracks like this** and **Genre** ("play something jazz", and "only <artist> <mood>" too). Each row says what that phrase runs on this device: "Music like: Own Settings", a playlist's name, or another device's name ("Sonos settings").

Every device has **Own Settings** for each phrase from the first time it speaks: a playlist of its own, set as 24bit7 ships that kind, which never shows on the Play tab. Click a row and its page opens on the right. Its top row is **Use:** with a list:

- **Own Settings**, to start: the page below is the device's own, to change as you like, the same page as on Playlist Settings. **Reset to Default**, at the right of the Use row, puts them back as 24bit7 ships them, after asking; it can't be undone.
- **One of your playlists**: the phrase runs that playlist as it is, any kind, and a line says so ("Runs Track Matching as it is."); the rest of the page goes. The device's Own Settings are kept behind it for when you choose them again.
- **Another device's settings**, such as "Sonos settings": the phrase runs that device's Own Settings for the same phrase. It's offered only while that device's row is on its Own Settings, and not on a device something already follows, so one device never follows another that follows a third.

Delete a playlist a device uses and the question says which rows go back to their Own Settings. Which zones are shown, the default zone and Follow are under [Settings > Other](#other).

Until 1.46.0 a device's rows ran the standard playlists unless you gave it **Copy Settings From** a playlist or a copy of its own, and **Restore Default Device Playlists** put them all back. At the upgrade a device's own copies become its Own Settings, and a row on a standard playlist becomes "Use: that playlist", with fresh Own Settings behind it, so every device runs what it ran before.

### Discover

![Settings, Discover](images/settings_discover_sites.png)

The sites that get a button on the Discover tab: **Stores** (at least one stays ticked), **Reference** sites for discographies, with **Record Label** among them (the Label button, ticked by default), and **Listen** sites (YouTube and Tidal). **Create Playlist** picks which buttons appear when you tick rows: YouTube opens them as one playlist in your browser, and Tidal puts them in your Tidal playlist called 24bit7 (sign in under Keys first). **Custom sites** adds up to three of your own: search for anything on the site, copy the address from your browser, and replace your search words with `{query}`.

### Keys

![Settings, Keys](images/settings_keys.png)

Keys and passwords for each service, hidden until you tick **Show**. Each **?** explains where to get the key:

- **Last.fm**: only for a Last.fm Pro account. Since December 2026 Last.fm's API answers only keys on a Pro account, so leave it empty unless you have one. 24bit7 shipped a key of its own until 1.46.0; it no longer does. If Last.fm turns your key away, the console says so once a build, and Last.fm is greyed in the Source lists with the reason.
- **ListenBrainz**: free, and well worth adding: Select From Hits needs it, as do the hits for an album's With Their Hits and ListenBrainz as an Artist's Top Tracks source.
- **Discogs**: free, for album credits and a second source for Label.
- **Tidal**: free. At developer.tidal.com, sign in with a Tidal account, open Dashboard and choose Create App, then copy the Client ID and Client Secret into the two Tidal fields. Tidal needs both. To send playlists to Tidal as well, press **Sign In to Tidal** on the Tidal account row, after adding the redirect address and playlist scopes its **?** describes to your app at developer.tidal.com. Tidal's own sign-in page opens in your browser; 24bit7 never sees your password, and remembers the sign-in until you press **Sign Out**.
- **AI**: needed for AI Playlist, AI as a source, the Moderator and Console Query. It sits last, in its own box, starting with **Provider**: **Anthropic** (Claude), **OpenAI**, **Google Gemini** or **Ollama (Local)**. Only the chosen provider's fields show, and every key stays saved, so switching back loses nothing. The cloud providers are paid, a few pence at most per build, and each needs its own key (the **?** says where to get it). **Ollama** runs a model on your own PC for free: install it from ollama.com, pull a model (for example `ollama pull gemma3:4b`), then pick it under **OLLAMA_MODEL**, where **Refresh** lists what Ollama has installed. The address is filled in for you. Smaller local models give rougher results: they know less about music, so expect some songs credited to the wrong artist and some moods misjudged, though the library check keeps the wrong ones out of your playlist. Console Query isn't available with Ollama, as it sends more than a local model can hold. If Ollama isn't running, or the model isn't installed, the console says so. Only Anthropic has been fully tested so far: OpenAI, Google Gemini and Ollama should work, and reports on how they do are very welcome on the JRiver forum or GitHub. **Use AI** under the provider, On or Off, pauses everything that spends AI credits without removing the key: AI Playlist and the Moderator dropdown grey out, the AI as a source is skipped, Drift using the AI falls back to the sources, and Console Query and Assess Tone stand down, with one console line per build saying so. Switch back On and every setting is as you left it. **AI Usage** sits underneath: the tokens each AI feature has used since you last cleared the count, with estimated costs, and a **Guide** to what $1 buys and what each feature costs per run (your own average once you've used it three times). **Query** asks the AI where the tokens go and which settings would use fewer, and answers in the console. **Show in Now Playing** puts the total at the right of the row with the Now Playing and Search tabs, in dollars or tokens; click it to switch. The costs are estimates from the chosen provider's standard rates on the date shown, which may have changed since; your provider's own console has your actual bill. With Ollama the Guide shows Free.
- **JRiver** user name and password: only if you set them in JRiver under Tools > Options > Media Network > Authentication. Newer JRiver builds may need them for Review's **Save as Playlist**.

Keys never leave your PC except to the service they belong to, and they never appear in a log.

### The Voice Commands page

![Settings, Voice Commands](images/settings_voice_commands.png)

24bit7 keeps an eye on the connection itself. It notes the address Alexa's requests arrive on, with nothing to set, and tries it at start-up and each hour. If it stops answering, the console says "Problem: Alexa can't reach 24bit7 at (the address). Has the PC's name or the tunnel changed?", once, and says when it's back. Renaming the PC is the usual cause: a Tailscale address follows the PC's name, so the tunnel and the address in `skill_settings.py` both want setting again. It's tried from inside your house, so it can't see trouble on Amazon's side.

Switches voice on, holds the key the Alexa skill sends and sets **New Playlists**; the devices' zones and playlists are under [Settings > Devices](#devices). **Switch Timing Adjustment** fine-tunes switching to a Sonos or other DLNA speaker: if it repeats the last moment you heard in the other room, move it towards minus; if it skips a little, towards plus. **New Playlists** decides what a playlist asked for by voice does when the zone is already playing: **After this track** (the default) lets the song finish, clears what was queued after it and plays the new playlist next; **Play now** takes over straight away. A stopped or paused zone starts at once either way, and albums, songs, your JRiver playlists and shuffles always play at once. **Test** sends a pretend command, as if a device had heard it. See [Voice Commands](#voice-commands) and [Setting up the Alexa skill](#setting-up-the-alexa-skill).

### Playlists & Albums

![Settings, Playlists & Albums](images/settings_jriver_playlists.png)

**Embellish** is a table with a line for each amount. **In the Menu** ticks the amounts the arrow beside the Play tab's Embellish offers, and **Default** is the one the button itself adds. At least one stays ticked; leave just one and the arrow goes. The other columns say how an amount builds. **Shuffle** plays the result shuffled; unticked, your playlist keeps its order with the new tracks woven in. **Deep Cuts** (Off, Spaced or Shuffled) adds tracks you've played least, from the genre most of the playlist shares, and the percentage beside it is how many, as a share of what Embellish added. The **Moderator** (Off, Relaxed, Balanced or Strict) checks the new tracks against the playlist and removes any that clash; it uses AI credits, and rests until the AI is set up. **Non-stop** (No, Similar artists or Similar tracks) adds more when the playlist reaches its last track, from artists or tracks like the one playing. Before 1.35.0 an Embellished playlist carried on as the standard Artist Matching playlist's Non-stop said, so the column starts as that did. **Use the same settings for every amount** is ticked to start: the **All amounts** line sets all six, and the amounts' own lines are greyed and show it. Untick it and each amount has a line of its own, a copy of the All amounts line until you change it. While the [More Options](#more-options) row is open its switches beat these, as for any playlist. Shuffle is on to start; if Play Ordered was your choice before 1.33.0, Embellish starts with it unticked, so nothing changes at the upgrade. Under **Albums**, **With Their Hits** and **And Their Hits** have lines of their own: In the Menu, **Default** (what Embellish runs for an album, With Their Hits to start) and Non-stop. The amounts above serve albums as they serve playlists; with neither of the two ticked, an album runs the amounts' default. Rest the pointer on the title for what each amount adds.

How your own JRiver playlists and smartlists play when you ask for them by voice: **Shuffle**, **Blend**, **Non-stop**, **Reseed from** (Last track, 2nd track, or **Whole playlist**, which is Keep It Tight: each time, it seeds from one of the playlist's own tracks) and **Skip recent**. Shuffle is ticked on a fresh install; rows saved before 1.33.0 keep what they say. **Set as Default** on the All playlists and All smartlists rows copies that row into the playlists of its type shown in the table (filter by folder first to set just one folder), and new playlists start with it. **Blend** weaves new music into the playlist, one of yours then one new, from similar artists or similar tracks, up to 50 new songs: the playlist starts at once and the new songs join a few seconds later. Rest the pointer on Blend or Non-stop for an explanation of each. Tick **Use global playlist settings** to set them all at once, or untick it and give each playlist its own row. The table shows each playlist's folder and type, sorts by folder or name, and can show one folder at a time. A playlist with nothing changed plays exactly as JRiver has it.

### Global Filters

![Settings > Global Filters](images/settings_filters.png)

The **Global Filters** tab: named filters that narrow what 24bit7 picks, Drift rounds and what Non-stop adds included. **Your Filters** lists them, with **New**, **Rename**, **Duplicate** and **Delete** underneath; click one and its page is on the right.

**The Global Filters** are the set of filters most playlists share (called the Main Filter until 1.46.0; nothing about them changed but the name). Tick **In Global Filters** on a filter and it's one of them; the list says "(Global)" beside it, or "(Global, off)" while the filter's **On** is unticked. Every playlist whose Use Global Filters is Yes, which is every playlist to start, goes by the Global Filters, so a filter added to them reaches all of them at once. A playlist set to No goes by its own ticks instead (see [Filters on a playlist](#filters-on-a-playlist)). **Used by**, under the ticks, says where a filter applies: "the Global Filters (6 playlists), Kitchen Tracks". On an upgrade from 1.38 or earlier, the Global Filters are every filter that had Every playlist ticked plus any filter ticked on every config of every playlist; a config whose ticks came to exactly that is set to Yes, any other to No with its ticks kept.

Each filter has:

- **What It Does**: **Leave out tracks that don't match**, or **At least [20]% of each playlist matches** (below).
- **Only pick from**: a JRiver playlist or smartlist, so only its tracks can be used. Anything you can set up in JRiver's smartlist editor, 24bit7 respects.
- **Rules**, matching all or any: Rating, Year, Last played, Play count, Date imported, Genre, Artist, Album, Duration, File type, Bit depth, Sample rate, File location and **Other field**. For example, "Sample rate at most 48 kHz" saves JRiver converting on the fly for a Sonos. Other field reads any JRiver field by its name, your own included: type the name, and its values in your library are listed to pick from, with how many tracks and artists have one. A name JRiver doesn't know is pointed out.

**At least.** A filter set to At least leaves nothing out. The playlist is built as usual, then 24bit7 makes sure at least that share of it matches: a filter "Kiwi Music, at least 20%, Country is New Zealand" makes six of thirty tracks Kiwi. Tracks that match are swapped in for the last of those that don't, from artists you own found deeper in the similar-artist lists already fetched, and spread through the playlist rather than left at the end. Where there aren't enough, the usual tracks fill the rest and the console says how far short it fell: "Kiwi Music: 3 of 30 tracks (10%), short of the 20% asked for". A track with no value for a rule's field doesn't count towards the share. On a playlist's page the tick reads "Kiwi Music (at least 20%)". Drift rounds and what Non-stop adds aim for the same share; Artist's Top Tracks, all one artist, says the share doesn't apply.

**Skipped Tracks** comes ready-made, off to start, in the Global Filters. It leaves out any track you've skipped by voice twice or more, and every track by an artist with three such tracks. Both numbers are yours under **What It Leaves Out**, from one to nine: "Leave out a track skipped by voice [2] times or more" and "Leave out every track by an artist with [3] tracks left out". Only tracks left out count towards an artist, so a band you skipped once or twice on an off day stays. Each skip you ask the skill for is counted in a field of 24bit7's own in JRiver, **24bit7 Voice Skips**, which you can see there too. Its page lists what it's leaving out now, under **Left Out Now**, each with **Let Back In**, which clears the count.

**Long Tracks** comes ready-made too, off to start, in the Global Filters for when you turn it on. It keeps tracks shorter than fifteen minutes, so a twenty-minute live jam doesn't take over a playlist. Change the minutes, or delete it; once deleted it doesn't come back.

A track with no value for a field passes that rule. The seed track is never filtered out. Each build's console says which filters applied and how many tracks they left out. Where several apply, a track must pass them all. Albums, songs, shuffles and JRiver playlists asked for by voice play as asked.

### Genre Families

![Settings > Global Filters > Genre Families](images/settings_genre_families.png)

The Global Filters tab has two tabs of its own: **Filters**, above, and **Genre Families**, for the [Same Genre](#filters-on-a-playlist) filter. A family is genres that play nicely together: Trip-Hop, Downtempo and Lounge, say, or Industrial, Heavy Rock/Metal and Grunge. A playlist with Same Genre set to The Seed's Genre or Family keeps to the seed's genre and every genre in a family with it.

**+ New Family...** makes one and asks its name; **Rename** and **Delete** are at the right of its card. Each card shows its genres, with a cross on each to take it out. **Your Genres** lists every genre in your library's Genre tags, with how many tracks have it and the families it's in. Tick some, choose a family beside **Add ticked to** and click **Add**. A genre can be in several families, Downtempo in a Chill family and an Ambient one, say. Families don't chain: a Trip-Hop seed brings in its own families' genres, not the families of those. There are none to start, as every library names its genres its own way. Families are kept with your settings, so a profile carries them.

### Other

![Settings, Other](images/settings_other.png)

- **Profiles**: save your settings as a profile (DJ, Explore, No AI...) with **Save As**, and switch between them with **Load**, which restarts 24bit7 to apply the profile; JRiver keeps playing. Tick **Enable Switch To** beside the profiles you want the **Switch Profiles** keyboard shortcut to step through (new profiles start ticked). A profile holds your playlists with their sources, settings and filters, each device's Use choices and Own Settings, the Global Filters, Playlists & Albums, the Play tab options and Add JRiver Playlist rows, the Preview zone, the Default zone and Follow setting, the zone the keyboard shortcuts apply to, the AI Playlist window's choices, Use AI, cache and console settings. Keys, the JRiver connection, which zones are shown, the devices' names and zones, keyboard shortcuts (a playlist's included) and appearance stay as they are. A profile saved before 1.29.0 loads into the standard playlists and leaves your own alone. **Current** names the profile in use, with "(changed)" once anything differs from it. Profiles are small files in a `profiles` folder beside 24bit7, so they survive updates and can be copied to another PC.
- **General**: **Keep Cache For** (1 Month, 1 Year or Permanent) with **Clear Cache...** (older than a month, older than a year, or everything), the JRiver host if JRiver runs on another PC, **Restore JRiver** (what a voice request or a build does when JRiver on this PC isn't answering: **Off** says so and leaves it to you, which you may prefer if JRiver stopping could be a sign of something else; **Start If Closed**, the default, starts JRiver's Media Server, the part 24bit7, JRemote and other PCs use, without opening its window, and carries on with the request; **Start If Closed, Restart If Hung** also closes a JRiver that's running but hasn't answered for ten seconds, by force if it won't close, and starts it again. A forced close while JRiver is writing to its library could damage the library, so keep JRiver's automatic library backups switched on. When 24bit7 has had to start JRiver again, it also looks at what Windows recorded, and if JRiver crashed or hung in the last day the console says so once, such as "Note: Windows recorded JRiver crashing at 13:27, in ntdll.dll (0xc0000005)." That's the line to quote if you report it to JRiver; if JRiver was simply closed, there's no record and no line. A JRiver started less than two minutes ago is never closed, and 24bit7 restarts it at most once in ten minutes. Alexa says "uno momento" at once and your request plays once JRiver is back), **Language** (English or Deutsch, applied with a restart; beside it, where to ask for another language), the **Theme** (Light or Dark, applied on restart), **Accent Colour** (the colour of the dark theme's tabs, buttons and titles, and of the console in either theme: **Choose Colour** opens Windows' colour picker, **Use the Default** goes back to the green, and a preview underneath shows the logo, two buttons and the console in your colour before you restart; a colour too dark to read is made lighter, one close to magenta is moved away from it, as magenta marks anything that uses AI credits, and it's saved in Profiles), **Use the Windows title bar** (unticked, the tabs run to the top of the window with their own minimise, maximise and close), **Show Credits** (Album/Current Track or Album/All Tracks, with **Show First** set to Tracks or Album), **Enable Console Query**, and **Devices** (On, the default, shows the [Devices tab](#the-devices-tab) while a phone answers; Off, it never comes up by itself) with **+ Add a Device...**, which opens the tab.
- **Recent Playlists**: builds saved as JRiver playlists in a folder of their own, Playlists > 24bit7 Recent, so JRemote or Panel on a phone can play them. **Keep the Last** (1 to 12, or ∞; 12 to start) is how many of 24bit7's playlists the folder holds, whoever saved them: when there are more, the oldest goes, and ∞ never deletes any. **Save Every Build**, off to start, saves every build that plays in a JRiver zone as it finishes, voice builds included; not Review, YouTube or Tidal, a plain album or playlist play, or each round of Non-stop. The [phone remote](#the-phone-remote)'s Save Playlist to JRiver always lands here. The name is **Name Starts With** (24bit7 to start, yours to change or empty), then the **Date**, **Time** and **Seed** as ticked, such as "24bit7: 2026-12-09 10:05 Teardrop", year first so A to Z is oldest to newest; an example underneath shows what a build from Air would be called. Two builds that come out with the same name are one playlist, the newer replacing the older. 24bit7 only deletes what it saved there itself, and only while it's still in the folder: move one out in JRiver and it's yours to keep.
- **Phone Remote**: **On** serves the [phone remote](#the-phone-remote) on the home network, and shows the **Address** (this PC's number on the home network and the port), a QR code of it to scan with the phone's camera, and the **Code**, made the first time it's switched on and typed once on each phone. Off to start. The first time it's switched on, Windows may ask whether 24bit7 may use the network: allow it on private networks.
- **Additional Outputs**: the services the Play tab's Output list offers besides your zones. **YouTube**, ticked to start with, has its **playlist length** (up to 50) and **Prefer official music videos** under it. **Tidal** says whether you're signed in, and **Open In** picks where a filled playlist opens: the Tidal app (the default) or Tidal's website. Untick the one Output is set to and Output goes back to Same zone. Discover's playlist buttons are set separately, under Settings > Discover.
- **Multiroom**: the experimental section described under [Multiroom](#multiroom): Enable Multiroom, the Leader and Follower zones, what was found on the network, Check Clock, the DLNA server, and the Adjustments with Nudge. Kept on this PC, not in profiles.
- **Zones**: which JRiver zones the Zone and Output lists show (untick one to hide it; **Rescan** asks JRiver for its zones again, and a DLNA speaker such as a Sonos only appears once DLNA Controller is ticked in JRiver, under Tools > Options > Media Network > Advanced), the **Default** zone Now Playing opens on when 24bit7 starts (picking a zone by hand always wins), and **Follow JRiver's active zone**, which makes Now Playing track whichever zone JRiver has active, so no zone is the default. Kept on this PC, not in profiles.
- **Windows**: **Start with Windows** launches 24bit7 when you sign in. **Start in the tray** keeps it hidden when Windows starts it. **Close to tray** makes the window's close button hide 24bit7 instead of quitting, so voice keeps listening; quit from the tray icon.
- **Keyboard Shortcuts**: a key each for Shuffle Songs by Artist, **Switch Zones** (moves what's playing to the next zone ticked under Enable Switch To), **Switch Profiles** (loads the next profile ticked under Enable Switch To in Profiles, A to Z, restarting 24bit7 while JRiver keeps playing; pressed during a build, the console says it will switch once the build has finished), **Keep It Going** (Non-stop, once, for whatever the shortcut zone is playing) and a **Load** box for each saved profile, which loads that profile the same way, or does nothing if it's already loaded, so a remote or an automation always lands on the profile it means. A playlist's own key is set in the **Shortcut** box on its page under Playlists. They work anywhere in Windows, even with 24bit7 in the tray, so a remote that sends key presses (a Flirc, a Harmony, a phone app) can start a playlist from the sofa. Click a box and press the keys; Esc cancels. Letters and numbers need Ctrl, Alt, Shift or Win; F-keys and media keys work on their own. If another program already owns a combination, 24bit7 says so.
- **Reset**: **Reset to Factory Settings...** puts 24bit7 back as a fresh download, keeping the parts you tick: **Keys and Connections** (Settings > Keys, JRiver's address, user and password, the Tidal sign-in and Alexa's key), **Devices** (Alexa devices' names and zones, phones and their codes), **Zones, Multiroom and Start-up**, **Keyboard Shortcuts** (a shipped playlist that comes back keeps its key), **Language and Theme**, and **Cache and Radio's Genres** (so builds stay quick and your stations stay put). Everything else starts as on a first install: your playlists, Global Filters, Playlists & Albums, the Play tab's choices, each device's Own Settings, Radio's station names and pillar edits, hidden tracks, and Discover and the Log. First your settings are saved as a profile named for the day, such as 2026-12-03-backup (unticked under Enable Switch To), and the whole .env and 24bit7.db are kept in backupsefore-reset-<date>; then 24bit7 restarts and the welcome window shows. **Restore From a Reset...** brings back any part you tick from one of those copies, including what a profile doesn't hold, after keeping a copy of how things are now in backupsefore-restore-<date>, so a restore can be undone the same way. JRiver and your music are never touched.

### About

![Settings, About](images/settings_about.png)

The version you're running, links to this manual, GitHub and the release notes, the voice commands at a glance, credits for the services 24bit7 uses, and thanks to the people who have helped shape it.

---

## The Devices tab

![The Devices tab](images/devices.png)

The **Devices** tab appears after Settings while a phone answers: one plugged in by USB, or one added over WiFi with the 24bit7 app open on it. 24bit7 looks every half minute. When none answers the tab goes, though never while you're on it: it waits until you leave. **Open Devices** in Save brings it up for a phone that isn't answering, or for a folder on this PC, and so does **+ Add a Device...** in Settings > Other, which is the way to add a phone before anything has been copied to it. Set **Devices** there to **Off** and the tab never comes up by itself, so a phone charging by USB doesn't bring it up; Save's Copy Tracks To still works.

If a phone with the 24bit7 app answers but 24bit7 can't tell which it is, the tab comes up with a line asking. A phone you've added whose app has a new code (a reinstall that lost the hidden file) gets "Ben's Phone has a new code. Type the code shown on the phone." A phone 24bit7 has never seen (one that was reset, a new phone, or one not added yet) gets "A phone with the 24bit7 app is answering. Which is it?", with your phones and **A New Phone** to choose from, and a **Code** box. Choose one of yours and it takes over that phone's name, folder, limit and record of what's been copied; choose A New Phone and you're asked for a name.

At the top is every device 24bit7 knows, with a green dot for one answering now and a grey one for one that isn't: a phone that isn't plugged in says so, and a phone over WiFi that can't be found says "not found". Click one to show it. **+ Add a Phone Over WiFi...** is beside them, as in Save. Under them is the device's folder, with **Rename** and **Forget**. Forget takes the device off 24bit7's list, with its name, folder, limit and record of what's been copied, and touches nothing on the phone; if its app is still open, the tab asks about it straight away. A phone over WiFi that isn't answering also has **Type Its Code...**: type the code on the phone's screen and 24bit7 looks for it across your home network and reconnects it, keeping its name, folder and records. Opening the tab looks across the network too, unless it did in the last half minute. Then how much the folder holds against your limit, with a bar, and the free space.

A phone over WiFi that isn't answering gets a line in amber, "Jo's Phone isn't answering. Open the 24bit7 app on it.", and what it held when last read stays in grey.

The first time the tab shows a folder, a note explains how 24bit7 uses it: Albums and Playlists, Clear Playlists First emptying Playlists only, and anything else left where it is. It comes once, then not again.

The folder holds two lists, side by side:

- **Albums**: artist and album folders, each artist with its albums and size. Click an artist to open its albums and an album to open its tracks. An album says which of your playlists list it, and one that's only part there says so ("2 tracks of L.A. Woman", or "2 of 10 tracks"). Above the list is a box: type part of an artist, album or track you own, pick one with **+ Add**, and it's copied straight into Albums, its row saying how far it's got. A track on its own goes into its album's folder.
- **Playlists**: what Save put there, each with its tracks and size. Click one to open its songs; a song another playlist lists too says so.

Under them, **Other Files** lists anything else in the folder, such as music that was on the phone before 24bit7, or a Signal folder. 24bit7 never moves it. Folders open to what they hold, and you can tick and delete them as in Albums. With nothing else there, Other Files doesn't show.

Tick what to take off, then **Delete**. The amber line above Delete says what will go, so there's no further question: "Deleting OK Computer takes 4 tracks (0.3 GB) off Jo's Phone. Your playlists don't use them."

- A playlist ticked takes its .m3u8 and the songs in Playlists that no other playlist lists. Nothing in Albums goes.
- A song ticked under a playlist comes out of that playlist. Its file goes too, if it's in Playlists and no other playlist lists it.
- An artist, album or track in Albums ticked goes, and comes out of every playlist that lists it. A playlist left with none is taken off.

The console says what went, and the folder is read again. **Open Folder** opens it in Explorer, on this PC or a phone by USB; it's hidden for a phone over WiFi, which Explorer can't reach. Manage Folder, in Save until 1.44.0, is this tab now.

## How playlists are built

### Blending

Each ticked source returns a ranked list. 24bit7 merges them with position weighting: near the top of one list scores well, appearing on several lists scores better. It fetches more than it needs and trims, so the result reflects agreement between sources rather than the quirks of one.

**Must agree** sets how many sources must suggest an artist or track before it's used. If too few clear the bar, 24bit7 relaxes it one step at a time, never below 2, and says so in the console. This is what keeps out the noise some services add, such as whatever else their listeners happened to play that day.

When the AI is a source and none of its suggestions are in your library, 24bit7 asks it once more, listing what missed and asking for different ones. This applies to Similar Artists, Track Matching and Drift's AI rounds, and the console says when it happens.

### Track Matching

Similar Artists asks "who sounds like this artist?". Track Matching asks "what sounds like this song?", which follows the mood of the seed far more closely: two songs by the same artist lead to different places. Its sources are ListenBrainz, YouTube Music, Tidal, AI, and Last.fm with a Pro key. Deezer has no similar tracks, so it isn't offered. Picked as Several Sources, a track two or three sources agree on ranks above one only a single source suggests. By default it takes the closest matches in order, so the same seed gives the same playlist. With the **Variety** filter added, it collects up to twice as many matches as it needs and picks at random, the closest the most likely, so the same seed gives a different playlist each time.

### YouTube Music as a source

YouTube Music is asked "if someone is playing this track, what would you play next?". The answer is a queue of around fifty tracks chosen for the mood of the track.

- **Ticked with other sources**, the queue is boiled down to its artists, and that list votes in the blend like any other.
- **Ticked on its own**, Similar Artists plays the queue as it comes: each track is looked up in your library and the hits are queued in YouTube's order. The seed artist is kept to about a quarter of the playlist.

It needs no key and no sign-in. It relies on an unofficial library, ytmusicapi, so when YouTube changes something it can break until that library catches up.

### Consensus

A filter you add to an Artist Matching or Track Matching playlist. Instead of reading the seed's own list of similar artists (or tracks) from the top, it takes the seed's closest few, the **Circle** (3 to 5), fetches each one's own similar list, and keeps only what **Must agree** or more of those lists have in common, closest agreement first, after the circle itself. It's a tighter idea of "similar": not what's near the seed, but what the things near the seed are all near. With **Seed** on Playing Now, the sampled artists or tracks are the circle, so it finds what your whole Playing Now has in common. A neighbour that's really a circle member under another name (Nick Cave & The Bad Seeds beside Nick Cave) is skipped. Fewer in the circle and more agreeing is tighter and can come up short; the console says what the circle agreed on and how many, and Drift fills in if it's on. Tick **If Consensus finds fewer than** on its row and a short circle doesn't leave you short: the rest of the playlist is plain matching from the seed's own list, and the console says how many came from each. The ready-made **Consensus** playlist is Artist Matching with a circle of three agreeing on two.

### Fast start

With nothing playing on the output zone, the first track found starts straight away and the rest follows into Playing Now as it's found, so music starts within a second or two. If something is already playing, it carries on and the new playlist queues behind it. YouTube output waits for the full list, since the link is made once. With Behaviour on Review, nothing is sent at all: the tracks go to the Review list for you to pick from.

No build waits in silence. Embellish starts the album's or playlist's own first track, Radio starts a pillar's song, and AI Playlist makes a quick first request for an opener, which plays while the full list is found ("Playing first, while the AI finds the rest"). The quick request is left out when music is already playing, in Steer, and with Ollama, where two requests at once would slow each other down.

### Queueing

New tracks are queued around the current one: the rest of Playing Now is cleared, the current track keeps playing with no gap, and the new playlist follows it. Playing Now then holds exactly "what I was listening to, plus what 24bit7 chose", which saves cleanly as a JRiver playlist. A stopped zone starts the playlist straight away. If you seed from one zone and send to another, the seed track opens the playlist on the new zone.

### Crossfade

24bit7 doesn't change how JRiver moves from one track to the next, but a crossfade makes a mix flow nicely. In JRiver, under Tools > Options > Audio > Track Change, set **Switch tracks** to **S-Curve** at about six seconds, and keep **Use gapless for sequential album tracks** ticked. Mixes then fade from one song into the next, while albums played in order stay seamless. **S-Curve (aggressive)** brings the next track in harder, closer to a DJ. The setting belongs to each zone, so set it on every zone you want it in. It doesn't reach a Sonos or other DLNA speaker, which plays each track itself.

### Drift

A library doesn't always have enough to reach the target length. With Drift on (**If It Comes Up Short** on a playlist's page), 24bit7 searches again from what it has already found, three seeds a round, looking up their similar tracks or similar artists, whichever **Drift using** says. A round reads further down each seed's list, past the artists the playlist already has, so a seed whose closest artists are all used still brings someone new.

- **Keep It Tight** seeds only from the first round's tracks, so nothing strays more than two steps from your seed. If the first round was short it can run out of seeds and finish short; the console says when.
- **Spread** seeds from across the whole playlist, Drift's own finds included, so it can travel further while branching in several directions. **Rounds** sets how many times it tries, from 1 to 6. More rounds fill more gaps but wander further from the seed. With JRiver output, the first pass is queued straight away and each round is added as it's found.

**Drift sources** can follow the playlist's own sources, or use **Custom Sources** with their own **Sources that must agree**, so the first pass stays steady and Drift's rounds are more adventurous. The same sources keep Drift's picks closest to the seed; Custom Sources give Drift a different route.

If the first round finds nothing at all, Drift on **Custom Sources** starts again from the seed itself, with its own sources, and carries on from whatever that finds. On the same sources as the playlist it would only repeat the search that just failed, so the console says so instead.

In an AI Playlist, Drift can add more from your music sources, which uses no credit, or ask the AI again, telling it what's already been tried.

### Deep Cuts

However good the sources are, they lean towards the well known: ListenBrainz and Deezer are built on what millions of people play, and an artist's top tracks are their hits. In a big collection that leaves corners that never come up. **Deep Cuts** tops each playlist up from those corners, using only your library and its own tags, no AI and no outside data.

- **Switching it on:** add **Deep Cuts** with + Add Filter on a playlist's page: **Spaced** (evenly through the playlist, so the start keeps the seed's feel) or **Shuffled** (in at random). The first track always leads. It covers Artist Matching (Deezer Radio included), Track Matching and AI Playlist, and what Non-stop adds to them; Artist's Top Tracks is built round one artist, so it never gets deep cuts.
- **How many:** **Add Deep Cuts by** on its row: 10% to start, up to 100%. They're added on top: 10% of 30 tracks adds 3, and 100% adds as many again, an even mix.
- **The genre** is the seed track's own Genre tag (a tag like "Dub; Reggae" counts as both). For a searched track you don't own, it's the artist's most common genre in your library; for an AI Playlist, which has no seed track, the genre most of the AI's picks share. With no genre to go on, the console says so and nothing is added. It works best when your genres are well organised: a broad genre such as "Rock/Pop" gives looser deep cuts than a tidy "Trip-Hop".
- **Similar Artists** takes the artists in that genre whose tracks have been played least in the last year, judged across all their tracks, so one song played last week doesn't make an artist "recent". From the least played fifth it picks at random, then plays one of their best known tracks that you own.
- **Track Matching and AI Playlist** take the genre's least played tracks: fewest plays, then played longest ago, never played first. From the least played fifth they pick at random.
- **What's left out:** anything already in the playlist, tracks under a minute and a half (intros and interludes), hidden closers when Hidden Tracks is on, anything your Filters or Skip Played leave out, and more than one track per artist. A track on a various artists album named "Artist - Title" counts as that artist.
- **The Moderator**, if on, checks deep cuts like any other track, and replaces any it takes out.
- **YouTube and Tidal:** with Output set to either, each deep cut is looked up there too; ones it hasn't got are left out.
- **In the console:** *Deep Cuts (Trip-Hop, spaced): 6 from tracks you rarely play: Tosca - Chocolate Elvis, …*, or the reason none were added. Discover lists them with "Deep Cuts" as the source.

### Moderator

Most playlists are right apart from one track: the stadium anthem in the middle of a run of acoustic songs. The Moderator sends each playlist to the AI once (the chosen provider's quick model), with the seed, and removes tracks that would jolt a listener out of the mood. It judges tone, energy and mood, never genre on its own. Tracks it doesn't know well enough to judge are kept, and each removal is logged with its reason.

- **Relaxed** removes only clear clashes, at most a fifth of the tracks.
- **Balanced** removes anything that noticeably shifts the tone, energy or mood, at most two fifths.
- **Strict** keeps only tracks close to the seed, however many that leaves. Drift can top a short playlist up.

A few extra tracks are found up front so removals are replaced. It costs a fraction of a penny per playlist (nothing with Ollama). If the check fails, the playlist builds as normal and the console says why. A single track is checked too on Balanced and Strict; Relaxed skips it and says so, as at most a fifth of one track is none of it. Whenever the Moderator is set but can't run (no AI set up, or Use AI Off), the console says why once per build.

Drift rounds are checked against the playlist so far as well as the seed, which makes an odd one out much easier to spot. **Moderator on Drift tracks** (Similar Artists and Track Matching) can check Drift harder than the first round, or not at all; Same as build follows the build's own level. When half or more of what one seed brought in is off course, the rest of it goes too (the console names each track) and Drift doesn't seed from that chain again, within the level's limit. It never does this when it would leave the round with nothing: then only the flagged tracks go. The Moderator asks the AI for its most consistent answer, so the same tracks get the same verdict as far as each provider allows, and Strict keeps a track that's only borderline.

### Non-stop

With **Non-stop** on, 24bit7 watches the zone, and when the last track of a playlist it built starts playing, it adds more. **Keep It Tight** reseeds each time from a track of the original playlist, a different one each time, so the evening stays close to where it started; when every one has been used, it carries on as **Wander** and the console says so. Wander follows the music:

- **Similar Artists and Track Matching** carry on using similar artists or similar tracks, seeded from the **last track** (so the music wanders as the evening goes on) or the **2nd track** (so it stays closer to where it started).
- **Artist's Top Tracks** can first play the rest of the artist's songs in your library, shuffled, then carry on from their most popular track.
- **AI Playlist** can ask the AI for more, or carry on with similar artists or similar tracks, which use no credit.

A playlist follows the Non-stop settings of the playlist that built it, all evening; a stack of several sources carries on as its first source. A round that builds another kind (a Similar Artists playlist carrying on with similar tracks) runs the standard playlist of that kind, under the original playlist's filters. Every round passes through those filters and skips anything the zone already had. Only playlists 24bit7 sent get more: an album you start in JRiver yourself ends as normal.

### Library matching

Recommendations arrive as names, and names are messy. 24bit7 handles accents (JAŸ-Z and JAY-Z), look-alike punctuation, version tags such as "(Remastered)", "&" and "+" against "and", "$" for "s" (Travi$ Scott), bracketed words either way round, dotted initials (UNKLE and U.N.K.L.E.), sort names ("XX, The"), JRiver's multi-value artists, band credits ("The Jimi Hendrix Experience" finds "Jimi Hendrix"), a dropped "g" ("Smokestack Lightnin'" finds "Smokestack Lightning"), a version after a dash ("Don't Stop Me Now - Remastered 2011"), and a composer's name in front of a classical title (Deezer's "Einaudi: Berlin Song" finds "Berlin Song" by Ludovico Einaudi), tried only when the title as given finds nothing. The whole library is held in memory when 24bit7 starts, so matching is instant.

When you own a song more than once, the copy that plays is picked in this order: the title asked for, and a title with no version in brackets before one with ("Blue Monday" before "Blue Monday (Hardfloor Remix)", but "Another Brick In The Wall (Part 2)" when that's what was asked for); then an album without "live" in its name; then the earliest year, so the studio album wins over a later live album or best-of that doesn't say so (Led Zeppelin IV's Black Dog before Celebration Day's); then your artist's own album before a compilation. A version named in the request itself is ignored, so "Black Dog (Live)" from a source plays the original.

### YouTube output

With Output set to YouTube, the playlist is built as usual, then each track's video is looked up and the list opens in your browser as an instant playlist: no sign-in, nothing saved to an account. A video is only accepted if the artist matches, because a cover is worse than a gap. YouTube audio is lossy, so this is for hearing something before you buy it, or for someone who doesn't own the music.

### Tidal output

With Output set to Tidal, the playlist is built as usual, then each track is found on Tidal by artist and title, the studio version first, and the list goes into your Tidal playlist called **24bit7**, in place of what was there, which then opens in the Tidal app (or on Tidal's website, as **Open In** under Settings > Other says; the website too if the app isn't installed). It's made the first time, and 24bit7 only ever fills the one with exactly that name, so rename it in Tidal to keep a playlist you like. Tracks Tidal hasn't got are left out, and the Done line counts them. Tidal answers about two requests a second, so a first build of 30 new tracks takes around half a minute; tracks found before come from the cache. If Tidal stops accepting your sign-in, the console says to sign in again under Settings > Keys.

### Cache and history

Every answer from every service is kept in a local database for a month by default (Keep Cache For, under Settings > Other: 1 Month, 1 Year or Permanent), so a repeat build on the same seed costs nothing, AI credit included. **Clear Cache...** removes answers older than a month, older than a year, or all of them. Last.fm's answers are kept a month at most, whatever the setting, as its terms ask. An answer that MusicBrainz doesn't know an artist is always rechecked after a month. The same database records every build and every hit and miss, which is what Discover shows.

---

## The phone remote

A page on your phone for the playlists you've set up in 24bit7, on the home WiFi. Switch it on under Settings > Other > Phone Remote, point the phone's camera at the QR code there and tap the link, then type the code once. **Add to Home screen** from the browser's menu puts it beside your apps; it's a bookmark, so there's nothing to install and nothing to update. It answers only on the home network, and only while 24bit7 is running.

- **Playing Now**: a zone list, what's playing there, **Stop** and **Skip Track**.
- **Seed**: **Playing Now** builds from the track playing in the zone above, and the buttons show in teal; **Search** looks through your library for an artist, track, album or playlist. Until a result is picked, the buttons that need a seed are greyed with "search first".
- **Your Buttons**: up to six of your playlists. The cog at the right lists every playlist set up in 24bit7: tick the six you want. **Columns** (One or Two) and **Accent Colour** are there too. Each phone keeps its own choice. A track or Playing Now lights every button; an artist lights all but Track Matching; an album or playlist gives **Play** and **Play & Embellish**. Radio opens its stations, and AI Playlist asks for a description.
- **Send To**: a zone, where the playlist plays as a build from the Play tab does (in a zone that's playing, after the song playing now), or **Save Playlist to JRiver**, which plays nowhere and saves it in Playlists > 24bit7 Recent (see [Recent Playlists](#other)), ready for JRemote or Panel. With Save Playlist to JRiver chosen, tapping a button picks it, and a **Save** button underneath says what it will save; tap it to build and save. An album or playlist from Search is saved as it is with Play, or with Play & Embellish's extra songs.
- A line at the foot says what happened. The build's own lines are in 24bit7's console as usual, under "Phone remote".

**If the page won't open.** Three things can stop a phone reaching it, all on the phone's or the PC's side:

- **Chrome on the phone may need leave to reach your home network.** Newer Android asks once; if you missed it, press and hold Chrome, tap App info, then Permissions, and allow **Nearby devices** (or **Local network**).
- **Windows' firewall may block it** without saying so. In PowerShell, run as administrator on the PC, this lets devices on your home network reach the remote's port and nothing else:

  `New-NetFirewallRule -DisplayName "24bit7 Phone Remote" -Direction Inbound -Protocol TCP -LocalPort 52181 -Profile Private -Action Allow`

  It applies only while Windows calls your network Private (Settings > Network & internet); on a Public network it stays shut.
- **A VPN on the phone** can send everything away from the home network. Switch it off, or let it allow local traffic.

A phone can't tell 24bit7 what it's playing itself (JRemote's "This device" or Panel's "Here"), so Track Matching from a phone works from a search or a zone's Playing Now.

---

## Multiroom

Multiroom plays what your Sonos plays on your main system too, in step, so the kitchen and the lounge sound like one room. It's experimental: tested on one Sonos One and a Chord Hugo TT over ASIO, and it needs a Sonos for now. Nothing changes for anyone who leaves it off.

### How it works

JRiver plays to the Sonos exactly as it does today. 24bit7 starts a small program of its own, the follower, which reads the Sonos's own clock about a hundred times a second, fetches each track from a second JRiver DLNA server with your DSP applied, at the file's own sample rate and 24-bit, and plays it to your DAC placed on that clock. Nothing is resampled; drift is held to a millisecond by dropping or repeating single samples now and then, and the samples are bit-perfect in between. JRiver's own zone for that DAC is stopped while it follows, so the DAC is free.

What you hear: the two rooms start within a few milliseconds of each other and stay there through a whole album. Gapless albums stay gapless. A jump within a track is followed. A pause anywhere, in JRiver, from the Sonos app or the button on the Sonos, stops both rooms, and play starts the track from the top in both, since a resumed track can't be placed as surely. A build sent to the Sonos alone while Multiroom plays lets the main system finish its track and drop out; a new build with Output on Multiroom starts it following again. When the main system joins something already playing, both rooms start together, since a join part way through a track can come out a little apart: under halfway through the track, both start it again from the top; halfway or more, both go on to the next track. The console says which, and neither counts as a skip.

### Setting up

Two steps in JRiver, once:

1. Tools > Options > Media Network > Add or configure DLNA servers: add a server called **Multiroom**, with Format set to PCM 24-bit.
2. Save your main system's DSP Studio settings as a preset, and load that preset into the Multiroom server's DSP Studio. JRiver keeps the two separate, so a later change to the main system's DSP means loading the preset again.

![Settings, Multiroom](images/settings_multiroom.png)

Then in 24bit7, under Settings > Other > Multiroom: tick **Enable Multiroom**, pick the **Leader** (the zone that plays to the Sonos) and the **Follower** (the zone whose DAC follows). The **Speaker** row shows the Sonos found on the network and its profile, with **Check Clock** beside it; **Plays through** shows the DAC matched from JRiver's device for the follower zone, ASIO by preference (WASAPI is untested); **DLNA server** says whether the Multiroom server was found. Under **Adjustments**, **Start**, **Resume** and **DAC delay** come from the profiles for your kit and can be typed over; **Nudge** moves Start by five milliseconds while music plays, so the rooms can be lined up by ear, and the line underneath says where the numbers came from. **Calibrate...** measures them from a phone recording: see [Calibrating](#calibrating).

**Check Clock** reads the speaker's clock for ten seconds while something plays and says whether it can be followed: green for a millisecond clock that keeps time, amber for one that counts whole seconds (worth trying, but the rooms may sit a few hundredths of a second apart), red when it doesn't answer or doesn't keep time with your PC.

### Calibrating

![Calibrate Multiroom](images/settings_calibrate.png)

**Calibrate...** under the Adjustments measures the three numbers for your kit from one phone recording of about three minutes, made where you listen. Sit there with both rooms on and start a voice recording on your phone. Press **Play Test Sound**: clicks play in both rooms, the Sonos's at one pitch and the main system's at another, through a fresh start, a jump, a stop and start again, and a change of the DAC's rate to 192 kHz, so each stretch measures one thing. The click track goes into JRiver's library for the run and comes out again at the end. Stop the recording when the clicks stop, get it onto the PC (Drive, email, a cable) and press **Load Recording...**: a plain WAV is read as it is, and a phone's m4a, mp3 or FLAC is decoded by Windows itself, nothing to install.

The result reads like "Calibrated. Start 93 ms, Resume 100 ms, DAC delay 1,746 samples. Starts repeat within 1 ms." Nothing changes until you press **Use These Numbers**. **Copy a Line for the Forum** puts a one-line summary on the clipboard for the thread or an issue, so numbers for other kit can become profiles. A recording that can't be trusted (a room too faint, too few clicks found, too much spread) is refused with the reason and what to change, and nothing changes. The numbers include where the phone sat, which is the point: the rooms meet there. Redo it if you change the DAC, its driver settings or the main system's DSP; a restart or a new day doesn't need it. On the developer's kit two recordings agreed within a millisecond on Start and Resume and within thirty samples on the DAC delay, one of them from a run deliberately given the wrong numbers.

### Using it

Set Output to **Multiroom** on the Play tab and build as usual: the playlist goes to the Sonos, the console, in Advanced, says "Multiroom: Speakers following Sonos" and the main system comes in within half a second of the first note. Zone's **Multiroom** entry shows what the Sonos is playing. Stop on the Now Playing row stops both rooms; Skip Track moves both on. By voice, "ask needle drop multiroom" joins the main system to whatever the Sonos is playing, from either room; with only the main system playing, the music moves to the Sonos first, from the same track and point, and the main system follows it, and "single room" keeps the music in the room of the Echo that heard it. Music asked for by voice plays in the room of the Echo that heard it, whatever Output says: asked for in the Sonos's room while the main system is following, the main system finishes the track it's on and drops out, and "multiroom" brings it back. More like this and Top-Up add to what's playing, so they leave the rooms as they are.

### Good to know

- The Sonos gets whatever JRiver's DLNA sends it (44.1 kHz, 16-bit, in the set-up it was tested on); the main system gets the file at its own rate and 24-bit. They play different renderings of the same track.
- The follower stops when 24bit7 quits. The Sonos carries on if JRiver is still playing to it.
- If the main system's DAC is switched off or won't open, the console says so once, the Sonos plays on, and the follower tries again quietly every thirty seconds; when the DAC opens it joins in step and says "The Speakers' DAC is back." A DAC that goes away in the middle of a track isn't caught yet.
- A Sonos group made in the Sonos app, other Sonos models, other DACs and WASAPI are untested. Check Clock and your ears are the test; please say how it goes.
- The profile numbers were measured with a microphone on one Sonos One and one Hugo TT. Any Chord Hugo matches that profile, so another Hugo model should calibrate; another DAC starts at a delay of zero until you nudge or type one.

## Voice Commands

Voice Commands let you ask for music out loud. Say "Alexa, ask needle drop for music like Agnes Obel" in the kitchen, and a playlist from your own library starts on the kitchen speaker a second or two later.

It works through an Alexa skill of your own, which you set up once. That isn't a one-click job: [Setting up the Alexa skill](#setting-up-the-alexa-skill) takes you through it. 24bit7 works fully without it.

### How it fits together

1. You speak to an **Alexa device**.
2. **Your Alexa skill**, hosted by Amazon, hears the command and sends it with a secret key and the device's ID to your PC's address on the internet.
3. **Tailscale Funnel** gives your PC that address and passes the request to 24bit7. Your router needs no changes.
4. **24bit7** checks the key, looks up which zone that device plays to and which playlist it runs for the phrase, then builds or plays the music there.

### What you can say

Open the skill first ("Alexa, open needle drop"), then say the command, or say it all in one breath: "Alexa, ask needle drop for music like Agnes Obel".

| Say | You get |
|---|---|
| "songs by *artist*" | Artist's Top Tracks |
| "music like *artist*" | Similar Artists, seeded from the artist's most popular track |
| "tracks like *song*", or "tracks like *song* by *artist*" | Track Matching |
| "genre *anything*", such as "genre nu metal with grunge" | AI Playlist (needs the AI set up) |
| "only *artist and mood*", such as "only chill Led Zeppelin" or "only Queen anthems" | An AI Playlist of that one artist: the AI chooses from their tracks in your library, so nobody else gets in. The artist must be one you own. With no mood ("only Led Zeppelin"), their best known songs (needs the AI set up) |
| "album *name*" | Plays the album now, in track order |
| "song *title*" | Plays the song now, then stops |
| "playlist *name*" | Plays one of your JRiver playlists or smartlists now, with its settings from Settings > Playlists & Albums |
| "shuffle songs by *artist*" | Every track by the artist in your library, shuffled, opening on one of their best known songs |
| "skip", "next" or "next song" | The next track in that device's zone. The skip is counted for the [Skipped Tracks](#global-filters) filter |
| "who is this" or "what's playing" | Alexa says the track, artist and album playing in that device's zone |
| "more like this" or "more of this" | Track Matching from what's playing. The current track carries on and the new playlist replaces what was queued after it |
| "more artists like this" or "music like this" | Similar Artists from what's playing, after the current track in the same way |
| "switch", or "switch to *zone*" | Moves what's playing to another zone, at the same song and point; the zone it left stops |
| "multiroom" | Your main system joins what the Sonos is playing, in step, from either room. With only the main system playing, the music moves to the Sonos first. See [Multiroom](#multiroom) |
| "single room" | Keeps the music in the room of the Echo that heard it: said in the main system's room, the music moves there and the Sonos stops; said in the Sonos's room, the main system drops out |
| "stop the music", "pause the music" or "resume the music" | Stops, pauses or resumes that device's zone |
| "keep it going", "non stop" or "go continuous" | Turns on Non-stop for whatever is playing in that device's zone, once |
| "radio *station*", "*station* radio", or just "radio" | Plays one of your [Radio](#radio) stations, with Radio's settings and Non-stop. "Radio" alone lists the last five stations played, numbered, and you answer with a name or "the second one" |
| "top up", then any command | Alexa asks "Top up with what?", and what you say next ("music like Radiohead", "radio jazz", "album Abbey Road") goes into what's left of Playing Now instead of replacing it, as the Play tab's Top-Up does |
| "list commands" or "help" | Alexa reads the commands once |

**Radio** finds a station by the name you gave it, its genre name, or a part of either: "radio folk" finds Folk / Singer-Songwriter. When several match, it takes the one played most recently, then the biggest. If none does, Alexa says so and reads the list. A station is spoken with "and" for its slash, so Folk / Singer-Songwriter is read as "Folk and Singer-Songwriter"; rename a station on Radio's page for a name that's easier to say.

**Top up** works with every command that plays music. If nothing is playing in the zone, the command simply plays.

**Switch** moves the music from the zone that's playing (the asking device's own, if it is) to another zone ticked under **Enable Switch To**. With two zones it goes straight to the other one; with three or more, Alexa asks which and you answer "to the kitchen", or say it up front: "switch to the kitchen". It carries on from the same song and point, a paused zone arrives paused, and Non-stop follows the music. A Sonos or other DLNA zone carries on from the same point too: it starts quietly, jumps to the right place once it's playing, and the room you left stops a moment later. Fine-tune it with Switch Timing Adjustment under Settings > Voice Commands. A plain "Alexa, stop" goes to the speaker itself, so stopping a JRiver zone needs "ask needle drop to stop the music".

When several albums or songs share a title, Alexa asks which artist, naming them if there are five or fewer, and you answer with the name ("Godsmack", or "by Godsmack"). If she mishears the answer as another command, she asks again rather than doing it. When two playlists share a name, she asks which, and you answer "by smartlist", "by playlist" or "by" and the folder. To skip the question, say it up front: "playlist vocal jazz smartlist".

No command starts with "play". Alexa tends to hand anything starting with "play" to a music service instead of the skill.

Skip, who is this and the "more like this" commands always need the skill's name: "Alexa, ask needle drop to skip". A plain "Alexa, skip" goes to the speaker itself, which has no queue of its own when it's playing a JRiver zone. An Alexa Routine can give you a shorter phrase: set "next song" to run the custom action "ask needle drop to skip".

The skill name is up to you. This one is "needle drop" because Alexa kept mishearing the first choice.

### What you hear

- **"Ready."** when the skill opens and is waiting.
- **"Sorry, I didn't catch that. Say list commands to hear them."** once, when a command isn't recognised. The full list is only read when you ask for it.
- **"Which zone?"** after "switch" when three or more zones are ticked.
- **A short tone** when a command is accepted. The music follows almost at once.
- **"Please wait, request pending."** if another playlist is still building. Yours runs as soon as it finishes.
- **"That's *track* by *artist*, from *album*."** after "who is this".
- **"Nothing's playing on *zone*."** after skip, who is this or a "more like this" command when the zone is stopped, and **"Nothing to skip to."** on the last track.
- **A spoken explanation** when something is wrong, such as a device without a zone. [Troubleshooting voice](#troubleshooting-voice) lists each one.

Albums, songs, playlists and shuffles need no building, so they replace whatever is playing at once. Playlists that are built use [fast start](#fast-start) and queue behind anything already playing.

### What you see

While a voice command builds a playlist, a small 24bit7 badge sits in the top right of the main screen, on top of everything, JRiver's Theater View included. It shows what you asked for and the zone, with a dot in your accent colour that moves while it works. It stays up while [Drift](#drift) is still finding tracks, so you know when more are on the way. When the playlist is done it says how many tracks went in, or why none did, then fades after a few seconds. A command that comes to nothing shows there too, with what Alexa said.

The badge never takes focus, and clicks go straight through it, so the remote and JRiver carry on as normal. It's for voice only: at the desk the console shows the same thing. Its colours follow your accent colour (Settings > Other).

### Keeping it going

With **Non-stop** on for the playlist that built it, a playlist a voice command built carries on when it reaches its last track. "Shuffle songs by" carries on the same way once the shuffle runs out, as the device's Songs By playlist says. Your own JRiver playlists can keep going too, set per playlist under Settings > Playlists & Albums. Albums and songs end as normal, unless you say **"keep it going"**: that turns on Non-stop once for whatever the zone is playing, even an album you started in JRiver, using the Non-stop settings of the device's Tracks Like This playlist: Wander if Non-stop is Off there, otherwise the mode chosen there. It ends when something else replaces the music.

A JRiver playlist with **Blend** set doesn't wait for its end: new songs are woven through it from the start, one of yours then one new, until up to 50 new songs run out.

### Devices and zones

Every Alexa device that speaks to 24bit7 appears under **Settings > Devices** the first time it's used. Give it a name (double-click its tab) and choose the JRiver zone it plays to, and from then on its commands play there. Its four rows say what each phrase runs (Music like, Songs by, Tracks like this, Genre): to start with the device's Own Settings, set as 24bit7 ships each kind, until you choose one of your playlists or another device's settings instead. The Play tab and keyboard shortcuts send to whichever zone Output or the shortcut setting names, and Non-stop follows the playlist that built the music wherever it plays.

So to give the kitchen its own sound, click the kitchen Echo's **Tracks like this** row and change its Own Settings on the page: they're the kitchen's own, off the Play tab, so give them a Moderator and a filter of their own. To have the kitchen run a playlist from the Play tab instead, choose it under **Use:**. Two rooms make it easy to compare two sets of settings: the same command in the kitchen and the lounge, one with the Moderator on and one without. Keys, search sites and Playlists & Albums stay shared.

### Good to know

- Voice only works while 24bit7 and JRiver are running. **Settings > Other > Windows** can start 24bit7 with Windows, hidden in the tray.
- Playlists are built one at a time, from the app or from voice.
- Every playlist a voice command builds shows in the console, under the device's own tab and in All. A command that comes to nothing shows there too, with what Alexa said.

---

## Setting up the Alexa skill

This sets up the Alexa skill that sends spoken commands to 24bit7. It takes about an hour the first time and costs nothing, but it isn't a one-click setup: you create your own skill on Amazon's developer site and open a secure route from the internet to 24bit7 on your PC.

Amazon rearranges its developer console from time to time, so these steps describe what to do rather than every button's exact name. If a label doesn't match, look for the nearest equivalent.

### What you need

- A Windows PC running 24bit7, with JRiver Media Center or Media Server on the same PC.
- An Amazon developer account (free), signed in with the **same Amazon account as your Alexa devices**. A skill in development only works on devices registered to the account that created it.
- A Tailscale account (free for personal use).
- At least one Alexa device. Anything with Alexa built in works, including a Sonos speaker with Alexa.

### Step 1: switch on Voice Commands in 24bit7

1. Go to **Settings > Voice Commands**.
2. Tick **Voice Commands**. A key is made for you, and the status line should say it's listening on 127.0.0.1:52180.
3. Under **Test**, type an artist, pick a zone and press **Send test**. The playlist should build on that zone. This proves the listener works before anything else is involved.

The key is hidden. Tick **Show** beside it, or use **Copy**, when you need it in Step 5.

### Step 2: give your PC an address with Tailscale Funnel

1. Install Tailscale on the PC from tailscale.com and sign in.
2. In the Tailscale admin console, on the DNS page, switch on **MagicDNS** and **HTTPS certificates**.
3. Open PowerShell and run:

   ```
   tailscale funnel --bg 52180
   ```

   The first time, Tailscale asks you to approve Funnel for your network, with a link to follow. Approve it, then run the command again.
4. Check it and note your address:

   ```
   tailscale funnel status
   ```

   It shows an address like `https://your-pc.your-tailnet.ts.net`, proxying to `http://127.0.0.1:52180`.
5. Test it from outside your home network. On your phone, with Wi-Fi off, open your address followed by `/ping`. A reply saying **wrong key** is exactly right: the request reached 24bit7, and 24bit7 refused it because the browser didn't send the key.

`--bg` keeps Funnel running in the background, and it comes back by itself after a restart.

### Step 3: create the skill

1. Go to the Alexa developer console at developer.amazon.com and sign in with the same Amazon account as your devices.
2. Create a new skill:
   - **Name:** anything you like. Only you see it.
   - **Language:** the one your devices use, such as English (UK).
   - **Type:** a custom skill.
   - **Hosting:** **Alexa-hosted (Python)**, so Amazon runs the code for free and you don't need an AWS account. Pick the region nearest you.
   - **Template:** start from scratch.
3. Wait a minute or so while Amazon sets it up.

### Step 4: add the interaction model

The interaction model is the list of phrases the skill understands.

1. Open [alexa/interaction_model.json](https://github.com/24bit7/24bit7/blob/main/alexa/interaction_model.json) on GitHub and copy all of it.
2. In the console, go to **Build**, then **Interaction Model**, then **JSON Editor**. Paste over everything there, then **Save** and **Build**.
3. The file sets the invocation name, the words that open the skill, to **needle drop**. You can change it on the `invocationName` line before building. Keep it to plain lower-case words.

Pick words Alexa can't mistake for something else. This project first used "bit seven", and Alexa heard "bet seven" every time. If the skill doesn't open, the Alexa app's voice history shows exactly what Alexa heard.

### Step 5: add the code

1. Go to the **Code** tab. On the left is a folder called `lambda` holding `lambda_function.py`.
2. **Create the settings file first.** In the `lambda` folder, create a file called `skill_settings.py`. Copy in [alexa/skill_settings.py](https://github.com/24bit7/24bit7/blob/main/alexa/skill_settings.py) from GitHub, then fill in two values:
   - `BIT7_URL`: your address from Step 2, starting with `https://`, in quotes, with nothing after `.ts.net`.
   - `BIT7_KEY`: the key from Settings > Voice Commands, in quotes.

   Leave `CHIME` empty and Alexa says "Ready" when the skill opens. To use a different acceptance tone, pick one from the Alexa Skills Kit Sound Library and put its `soundbank://` address in an `ACK_TONE` line, as the file shows.
3. Open `lambda_function.py` and paste over it with [alexa/lambda_function.py](https://github.com/24bit7/24bit7/blob/main/alexa/lambda_function.py) from GitHub.
4. **Save**, then **Deploy**.

Your address and key only ever go in `skill_settings.py`. The code in `lambda_function.py` holds neither, so it's safe to share.

### Step 6: test it

**In the console first.** Go to the **Test** tab and set testing to **Development**. Type `open needle drop`. It should answer "Ready". Then type a command such as `album dummy`. The console isn't a device 24bit7 knows yet, so the reply should be **"This device isn't set up yet"**, which proves the whole route works. The console then appears in Settings > Voice Commands as a new device: give it a zone to keep testing from the console, or press **Remove**.

**Then on a device.**

1. Say "Alexa, open needle drop". It should say "Ready".
2. Say a command, such as "music like Agnes Obel". The first time, you hear "This device isn't set up yet".
3. In 24bit7, go to **Settings > Voice Commands** and press **Refresh** under Devices. The device appears as "New device 1". Name it and choose its zone.
4. Try the command again. Alexa plays a short tone and the music starts on that zone within a second or two.

Repeat for each device.

### Step 7: keep it running

Voice only works while 24bit7 and JRiver are running, so let both start on their own:

- In 24bit7, **Settings > Other > Windows**: tick **Start with Windows**, and leave **Start in the tray** ticked. **Close to tray** stops the window's close button switching voice off by accident.
- In JRiver, set Media Center or Media Server to start with Windows. Media Server on its own is enough.
- Tailscale Funnel already comes back by itself after a restart.

Restart the PC and try a command without opening anything. If the music plays, you're done.

### Troubleshooting voice

Every command that comes to nothing also appears in the console, under the device's tab and in the Log, with exactly what Alexa said back.

| Alexa says or does | What it means | What to try |
|---|---|---|
| "24bit7 isn't answering. Is it running on the media PC?" | The skill couldn't reach 24bit7. | Check 24bit7 is running and Settings > Voice Commands says it's listening. Run `tailscale funnel status`. Check `BIT7_URL` in `skill_settings.py` letter by letter. |
| "24bit7 didn't accept the key..." | The key in the skill doesn't match 24bit7's. | Copy the key from Settings > Voice Commands into `skill_settings.py` again, then Save and Deploy. You always need to do this after pressing **New key**. |
| "This device isn't set up yet..." | 24bit7 doesn't know which zone this device plays to. | Settings > Voice Commands, **Refresh**, choose a zone for the device. |
| "I can't find the ... zone in JRiver." | The zone has been renamed. | Choose the zone again. |
| "JRiver isn't running on the media PC." | JRiver has stopped, and Restore JRiver is Off. | Start JRiver, or set Settings > Other > Restore JRiver to Start If Closed. |
| "JRiver's running but not answering. It may be stuck." | JRiver is stuck. | Restart JRiver, or set Restore JRiver to Start If Closed, Restart If Hung. |
| "I couldn't reach JRiver. Is it running on the media PC?" | JRiver runs on another PC and isn't answering. | Check JRiver on that PC. 24bit7 only starts a JRiver on its own PC. |
| "Sorry, something went wrong in the skill." | The skill's code failed. | Usually `skill_settings.py` is missing, misnamed or has a typo. It must sit in the `lambda` folder next to `lambda_function.py`. The Code tab links to the skill's logs, which name the error. |
| "Please wait, request pending." | Another playlist is still building. | Nothing: yours runs next. |
| The skill doesn't open at all | Alexa didn't recognise the invocation name. | Check what it heard in the Alexa app's voice history, and choose a clearer name. |
| Music comes from Amazon Music or Spotify instead | The command started with "play", or the skill name was missed. | Leave out "play". Use "ask needle drop for ..." if the skill keeps being missed. |
| Silence after "Alexa, stop" and a new request, on a Sonos or other DLNA speaker | With **New Playlists** on After this track, the new playlist waits for the current track to finish. A plain "Alexa, stop" pauses the speaker itself, but JRiver can still think the track is playing, so it never finishes. | Say "ask needle drop to stop the music" instead, which stops the zone in JRiver, or set **New Playlists** to Play now under Settings > Voice Commands. |

To check the route from the PC itself, this sends the same request the skill does (with your own address and key):

```
Invoke-RestMethod https://your-pc.your-tailnet.ts.net/ping -Headers @{'X-24bit7-Key'='your-key'}
```

A reply with `ok: True` and 24bit7's version means everything on the PC side works.

### Keeping it private

- 24bit7's listener only accepts connections from the PC itself. The only way in from outside is the Funnel address, and every request must carry your key or it's refused.
- Treat the key and the address like a password. Keep `skill_settings.py` out of screenshots, and never commit your real values to a public repository.
- If the key is ever exposed, press **New key** in Settings > Voice Commands, put the new key in `skill_settings.py` and Deploy. The old key stops working at once.
- To switch voice off, untick Voice Commands. To close the route as well, run `tailscale funnel reset`.

---

## When something goes wrong

### Common problems

| What happens | What to try |
|---|---|
| Now Playing says nothing is playing, or the Zone list is empty | Check JRiver is running with Media Network on. If JRiver runs on another PC, set its address under Settings > Other > JRiver host. If you set a user name and password in JRiver, add them under Settings > Keys. |
| A source is skipped, with "no key" in the console | Add its key under Settings > Keys, or choose another source on the playlist's page. |
| AI options are greyed out | They need the chosen provider set up under Settings > Keys > AI: its key and credit on the account, or for Ollama a model. |
| YouTube Music stops returning anything | YouTube has probably changed something. It usually comes back with the next update of the ytmusicapi library; untick it meanwhile. |
| A playlist comes out short | Your library may not hold enough of what the sources suggest. Lower **Must agree**, tick more sources, or switch on **Drift**. |
| "I couldn't find a match" | Nothing the sources suggested is in your library, and there was no genre to fall back on (or If All Else Fails is off). Try another seed, add a Genre tag to the seed's tracks, or tick **If All Else Fails** on the playlist's page. |
| One track sounds out of place | Try the **Moderator** on Relaxed or Balanced. |
| Review's **Save as Playlist** makes an empty playlist | JRiver made the playlist but wouldn't add the tracks without a login. Set a username and password in JRiver (Tools > Options > Media Network > Authentication), then enter them under Settings > Keys. |
| A speaker such as a Sonos is missing from the zones | Tick DLNA Controller in JRiver (Tools > Options > Media Network > Advanced), then press **Rescan** under Settings > Other > Zones. |
| Windows says "Windows protected your PC" | Click **More info**, then **Run anyway**. The app isn't code-signed. |

### Console Query

When a playlist comes out short or odd, you can ask why. Tick **Enable Console Query** under Settings > Other (it asks first, as it uses AI credit; it isn't available with Ollama), click into the console and press **Query**. Type a question and press Enter: "Why was this track included?", "Why was the playlist so short?", "What did the Moderator remove?". The answer appears in the console in magenta, and the box stays open for follow-ups.

The AI is sent the build on screen, what's playing, your settings as builds use them (every playlist with its sources and filters, the More Options switches and Radio's stations, with every key and password left out), and this manual in the language 24bit7 is in, so it knows the rules and names controls as the screens do. It suggests up to three changes, each with where it is, which playlist and config it belongs to, what it's set to now and what to change it to. Ask for ideas too: "Which settings would give me more variety?" The build on screen can be any of the last 50, opened from the Log. Switch the console to **Advanced** first and it gets the debug lines too. The first question costs a few pence; with Anthropic, follow-ups soon after cost much less.

### Reporting a problem

1. Do the thing that went wrong. For a build that happened earlier, open it from the Log instead.
2. Click into the console and press **Export to Log**. With the console's tabs open, it's at the top right.

24bit7 writes a dated file to the `logs` folder beside it, with the version, Windows and JRiver details, library size, your settings with every key and password hidden, and the build on screen, debug lines included. The folder opens with the file selected. Attach it when you report the problem on [GitHub](https://github.com/24bit7/24bit7/issues).

---

## Sources and your data

| Source | Used for | Key |
|---|---|---|
| JRiver | Now playing, library search, queueing | No (on the same PC by default) |
| Deezer | Similar artists, Deezer Radio, top tracks, albums for Missing Artists, checking names | None |
| ListenBrainz and MusicBrainz | Similar artists, similar tracks, top recordings and their listen counts (Select From Hits), genres (Radio and Discover's Sound), record labels | Free, only for top recordings and listen counts |
| Last.fm | Similar artists, similar tracks, top tracks | A Last.fm Pro account's key |
| Tidal | Similar artists, similar tracks, top tracks | Free |
| YouTube Music | Similar artists and tracks, YouTube output | None |
| Discogs | Album credits, record labels | Free |
| Your chosen AI: Anthropic (Claude), OpenAI, Google Gemini or Ollama | AI suggestions, AI Playlist, Moderator, Console Query | Paid, pennies per build; Ollama is free and runs on your PC |

**Leaving Last.fm.** Last.fm's API has answered only keys on a Pro account since December 2026. The first time 1.46.0 starts, it asks Last.fm once whether your key works (one of your own on a Pro account is left alone). If there's no key, or Last.fm turns it away, every playlist and device that relied on Last.fm alone moves to sources that need no key: Artist Matching to Deezer and ListenBrainz with two that must agree, Track Matching to ListenBrainz and YouTube Music on the same rule, Artist's Top Tracks to Deezer, and Consensus to ListenBrainz. Where Last.fm sat beside other sources it's unticked, or every build would say it had been refused. The console says once what moved. If a key stops working later, the build says so in one line, Problem, and Last.fm's answers are never kept as "nothing found", so a key put right works straight away.

**Deezer's namesakes.** When Deezer has more than one artist of the same name, 24bit7 takes the one whose top songs and albums you own, as long as it wins clearly, and the one with the most fans otherwise. So the New Zealand Pitch Black, not the hip-hop group of the same name. It asks once per name and keeps the answer. One Deezer page that mixes two acts can't be put right.

Your music files never leave your PC. Services are sent the artist and track names they're asked about, and Console Query sends the console as described above. Everything 24bit7 learns is kept in `24bit7.db` beside the app, and your keys in `.env`. Neither file is ever included in a log or a release.
