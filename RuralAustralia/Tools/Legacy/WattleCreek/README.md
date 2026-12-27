# Rural Australia

This repository contains UE 5.9 source, configuration, shaders and authoring tools. The game also needs the **private Git LFS submodule** at `RuralAustralia/Content`. You need read access to `Private-Garden-Labs/unreal-claude-assets` to build. A normal public clone downloads only the source.

Install Git LFS, authenticate Git with GitHub, then run these commands from the source checkout. Start with an empty or absent Content directory. If you have an older ZIP extraction, keep it as a backup and use a fresh checkout.

```sh
git lfs install
git submodule update --init -- RuralAustralia/Content
git -C RuralAustralia/Content lfs pull
git -C RuralAustralia/Content lfs fsck
```

After pulling source changes, run the submodule update again to select the matching assets. Close Unreal first and preserve any local asset edits. To publish asset changes, create a branch in the submodule, commit there, and push to the private remote first. Once the asset commit is available, commit the updated submodule pointer in the source repository. Never copy raw assets or LFS pointer files into the public source history.

For Apple Silicon, follow [the Mac setup and verification guide](MAC.md). For an offline transfer, `.\Export-Mac.ps1 -ContentOnly` creates a private archive from hydrated local assets.

Windows builds also require the local NVIDIA DLSS and StreamlineNGXCommon plugins for UE 5.9 and the SDK described in AGENTS.md. On a machine with the packaged game, start `Play/RuralAustralia.exe` and keep the Play directory together. The game runs without Unreal Editor. The local project registry sits beside Play.

## Wattle Creek

The Exchange sits between two streets. Take the road out to Redgum Yard, an old rail siding with a working press, or ride across to the library under the gums on Bell Street. **The Flood Edition** starts with a courier carrying a misdated photograph. Approach a courier outdoors and press E / X once to greet them and again to take the photograph. Open the map for the latest clue. The next shop is marked in amber on its street map. Go inside and use E / X to hand over the item. All six deliveries work offline.

| Action | Keyboard and mouse | Controller |
|---|---|---|
| Walk, sprint | WASD, hold Shift | Left stick, hold LB |
| Swim, swim faster | WASD, hold Shift | Left stick, hold LB |
| Dive, rise | Hold C, hold Space | LT, RT |
| Look, observe closely | Mouse, hold right click | Right stick, hold RB |
| Switch camera | V | Y |
| Greet, ring a counter bell, hand over mail, mount or dismount | E | X |
| Speak to a nearby courier or a resident at the counter | F | A |
| Pedal, brake, ring the bike bell | W, Space, Q | RT, LT, RB |
| Pause, map | Esc, M | Menu, View |
| Travel to the Exchange, Redgum Yard, Bell Street | 1, 2, 3 | Map, D-pad and A |
| Travel to the spring, falls, bridge, inlet or bay | 4, 5, 6, 7, 8 | Map, D-pad and A |
| Toggle the mini map during play | H | D-pad right |

F9 cycles full, light and disabled controller feedback. Windows uses GameInput for compatible Xbox impulse triggers and falls back to ordinary rumble. A standard wired DualSense can receive adaptive brake and pedal resistance when Windows exposes the USB gamepad to the game. It still needs an input mapping recognized by Unreal. Bluetooth DualSense and Edge are outside the USB implementation.

## From Mt Tallow to Glasshouse Bay

Press **4** to find the spring on Mt Tallow. Follow the outlet east to **Split Rock Falls (5)**. Below the plunge pool the river turns through the gums and passes under the stock road at **Drovers Bridge (6)**. Downstream, the channel opens into **Pelican Inlet (7)**. The long beach at **Glasshouse Bay (8)** looks out across the sea stacks.

Open **M** and click a numbered label, a pin or an entry in the travel list. You can also press the number directly while exploring. The mini map opens automatically on a river trip until you choose its visibility with **H**. North stays up and the arrow follows your view. On the full map, use the wheel to zoom and drag to pan.

### Swimming

Press **8** and walk straight out from the sand. You start swimming when the water reaches your chest. The island ahead is one of four along the coast. Watch for the silver fish over the seagrass between the beach and the island. Swim into the shallows on the other side to stand up.

Hold **C** to dive. Let go to glide and slowly float back up, or hold **Space** to rise faster. **V** switches to the swimmer's view. There is no breath timer. At **Drovers Bridge (6)**, enter the channel and take your hands off the controls. The current is strongest near the middle. Steer across it toward the shallower inside bank to climb out.

## Working with agents

- In the pause menu, pick a **Project** or press P / Y to cycle. N changes the playable character.
- Inside the Exchange, E / X opens recruitment. Choose Claude Code, Codex or OpenCode with 1–3, the mouse or the D-pad and A. R / Y visits the ten-bay control center. Additional floors appear as needed.
- Aim at a person or their glass and press left click / LT to focus. Scroll with the wheel or D-pad. Press F / A while focused to message the NPC. You can also use F on a roster row. Type a task or use LB and RB for suggested read-only requests. Enter / A sends. Esc / B backs out.
- Opening a conversation does not contact the provider. Sending runs a real CLI. The second glass at the Exchange displays reported tools and file activity. Open a busy person's prompt to stop a turn. Closing the game or dismissing that person stops the process. Earlier edits remain.
- Each project has its own roster. Local introductions, completed task counts, last status and provider session IDs are saved in `Saved/SaveGames/WattleCreek-v1.json` alongside shared story progress. This file omits prompts, replies and tool transcripts. Resuming a thread depends on the provider keeping it available.
- Local couriers choose jobs using waiting time, other couriers' destinations, distance, trade and shift. Their ordinary rounds run locally. Ask one to choose a delivery in a submitted conversation to let the provider nominate their next stop. The game recognizes only a final line of the form `STOP n` for one of the eight shops on that street. A roster visit takes you to the courier's delivery entrance.
- Each shop has a local specialist. Ring the bell to reveal the project's simulated service panel. F / A opens the same Codex thread accessible from the roster. The simulated counters use in-game deliveries and do not read live infrastructure.

## Projects and CLI access

`AgentProjects.json` contains the project list. To make private changes copy it to `AgentProjects.local.json` and edit the copy. Restart the game to reload. Folders can be absolute or relative to the list. Missing directories are skipped. To recreate the sample project on a new checkout run `./New-SignalBoard.ps1` from PowerShell. Signal Board has its own Git history under `Projects/SignalBoard`.

Each entry sets a name and a folder. The eight optional service names label the load balancer, web server, API, queue, worker, cache, object store and database in that order. Both streets use those names on their diagnostic panels. Redgum Yard represents the US region and Bell Street represents the EU region. Project choice is saved locally.

Sending a task runs a real CLI on this computer under your Windows account. The selected folder is its working directory. **Use trusted projects only.** CLI tools can send project content to a remote provider, incur charges or change files according to their permissions. Selecting a project or spawning a character does not send anything. Agents in one project work on the same files, so avoid simultaneous edits to the same file.

The game uses Node.js in Program Files, the existing Claude Code install, the npm Codex CLI, and `@opencode/cli` v2. Sign in using the provider CLIs. No keys go in the project registry. Claude uses read and edit tools, Codex uses built-in automatic approval review with the workspace-write sandbox, and OpenCode uses its configured permissions. Optional `openCodeModel` chooses the model for that project. Signal Board specifies a free hosted model. Other projects use the CLI default unless overridden. The adapter runs per turn over a local pipe with no network listener. The providers may retain their sessions independently of the game.

## Building

Launch the latest test build from `Builds/Preview/RuralAustralia.exe` and the published game from `Play/RuralAustralia.exe`. Windows Firewall remembers each executable by its full path. Unreal's Development build listens for trace commands, and standalone play needs no incoming connections. If Windows asks on a new checkout, decline access. Running archived copies directly can prompt again.

Follow the staging and publication steps in AGENTS.md. Keep the registry at the checkout root when testing a staged build. To see the original scripted glass demonstration, launch with `-OfficePreview`. Normal gameplay uses the real CLI panels. The development-only `-LiveAgentCheck` requires Signal Board as the first active project and a temporary `.git/allow-live-check` marker there. It sends real requests and writes three sample modules. Use only a disposable copy and remove the marker after verification.
