# Aster Vale

Start **`Play/AsterVale.exe`** on Windows. Keep the whole `Play` directory together. The game runs offline without Unreal Editor.

If you have a shortcut to an earlier release, point it to `Play/AsterVale.exe`. The Windows build script carries settings and saved games forward from the previous installation and keeps that installation in `Builds/<id>/PreviousPlay`.

You arrive on the millrace below Bell Bridge. Follow the east bank past the mill to Seven Veils, or take the bridge to Greenbank. On the way back, look for a second tower out on the Mere. The stumps beside the jetty mark the course of a road that used to cross dry land.

## Controls

| Action | Keyboard and mouse |
| --- | --- |
| Walk, sprint, jump, crouch | WASD, hold either Shift, Space, C |
| Look, look closer | Mouse, hold right mouse |
| First or third person | V |
| Cycle Twinblast, Kellan and Echo | M or N |
| Pause or resume | Esc |
| Open the survey, zoom, pan | Tab, wheel, drag |
| Hide or show the small map | H |
| Speak, accept a sack, deliver it, inspect a marker or ride a bicycle | E |
| Ask a resident about work, supplies, past visits or the ford | T, then 1–4 or click |
| Ask Tom to decide whether to run the mill | T, then Enter or click the question below the topics |
| Pedal, steer, brake, ring the bell, dismount | W, A/D, Space, Q, E |
| Swim, swim faster, dive, rise | WASD, Shift, C, Space |
| DLSS Balanced, Quality and DLAA on supported Windows systems | F6, F7, F8 |
| Cycle controller feedback strength | F9 |

Press **Esc → Settings** for display, graphics, audio, camera, character, map size and controls. The inset follows your position with north at the top. On a controller, use X to interact, Y to switch views, Menu to pause and View to open the survey.

| Key | Place | Look for |
| --- | --- | --- |
| 1 | Millrace | The bell tower, high bridge and waterfall |
| 2 | Seven Veils | The plunge pool beneath the upper beck |
| 3 | Greenbank | Iona, the grain fields and the approach to the low ford |
| 4 | Weirfold | Tom at the mill and the stock tally near the market |
| 5 | Greywood | The climbing path through the shelter belt |
| 6 | The Mere | A submerged crossing and the island tower |
| 7 | Snipe Fen | Mallards, reeds and damselflies |
| 8 | Bell Crag | A view down into the valley |

All eight stops belong to one continuous landscape. The numbered shortcuts and map pins are optional.

## An afternoon in Weirfold

A new world opens at 08:20 on a spring morning. Press **3** for Greenbank. Visit Iona near the fields and press **E** twice within 90 seconds to carry grain. Press **4** for Weirfold, then greet Tom outside the mill with **E** to leave the sack. Press **T**, then **Enter** to ask about his plans. If he promises to grind a sack, the panel shows when to watch him collect it. Follow him inside. The buckets lift grain to the hopper above the stone. The slate beside it shows sacks and flour. Come back the following day to see what changed and ask Tom about it.

Ask Nell what the river is doing. The first afternoon storm raises the river and interrupts the low crossing. Watch the barrier, waterwheel, stores and Bell Bridge. Residents can fund and install lights there even if you leave them to it.

Four neighbours keep their own hours. Wren tends the ewes above the village, Osric fishes the Mere, Maud bakes at the Corn Exchange and Corin makes barrels at the Salt Loft. They come to the square at midday, run for the market roof when it rains and go home at dusk, when their windows light and chimneys start to smoke. Press **E** to greet anyone and **T** to talk. Stand near two people and you can overhear them.

## Let Claude and Codex speak for them

If you use Claude Code or the Codex command line tool, the residents can answer in their own words. Sign in to either tool once. Then run `bash Play-Mac.sh` on a Mac or `.\Play-Minds.ps1` on Windows instead of opening the game directly. Press **T** beside somebody, then **Tab**, and type anything. They answer as themselves in about three to seven seconds, remember what you said and pass news on to each other. Ask a neighbour to wait, walk with you, meet you in the square or go home, and they may agree.

Your words go to Claude or Codex under your own login and count towards your own usage, up to 160 replies a day. Nothing is sent in the ordinary game. `bash Play-Mac.sh --check` shows which tools are ready, and `--forget` clears the residents' memories of you. This mode has its own copy of the village, so your usual save stays as it is.

The simulation follows the saved clock and accounts for time away when you return. The local world lives in `Play/AsterVale/Saved/SaveGames`. Keep that directory with its backup files. Default play needs no external model or account. The [resident and server guide](AsterVale/Tools/Vale/Life/README.md) explains the optional local authority and how to opt into hosted conversations. It also describes the limits on what a reply can change.

## Building the game

The public checkout contains source and configuration. The private Git LFS submodule at `AsterVale/Content` holds Unreal packages, including the sample dependencies. Use a matching pair of source and asset revisions. Keep the engine, licensed samples, vendor plugins, credentials, player data and packaged games outside public history.

On a **fresh checkout** with Git LFS installed and private access configured, run

```sh
git lfs install
git submodule update --init -- AsterVale/Content
git -C AsterVale/Content lfs pull
git -C AsterVale/Content lfs fsck
```

Preserve local asset edits before changing submodule revisions. Push private asset commits first. Only then update the public submodule pointer.

The Unreal project is [AsterVale/AsterVale.uproject](AsterVale/AsterVale.uproject). When updating a checkout that predates the rename, initialize the submodule at the new path. Git leaves local files behind in the previous directory. On Windows, keep your local `DLSS` and `StreamlineNGXCommon` plugins under `AsterVale/Plugins` and the SDK under `AsterVale/Saved/DLSS/NetFxSdk`. Rebuild the editor modules with `.\Build.ps1 -EditorOnly`.

* [Quick reference](VALE-INDEX.md) lists the commands for build status, settlement studies, resident replay and checks.
* [Build and test instructions](AGENTS.md) cover UE 5.9, the local DLSS plugins, preview testing and publication.
* [Apple Silicon](MAC.md) covers the separate platform build and transfer workflow.
* [World building](VALE.md) explains the hydrology, terrain, biome and assembly pipeline.
* [Library](CATALOG.md) explains the searchable local catalogue, ownership and reuse.
* [Development history](PROGRESS.md) tracks tests, limitations and the next work.

The only playable world is `/Game/Vale/Regions/L_AsterVale`. The other levels in the private content library are authoring studies and sample assemblies. They stay out of the game package.
