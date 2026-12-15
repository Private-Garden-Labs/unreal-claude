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

## Working in the district

- Open the pause menu with Esc or the controller Menu button. Pick a **Project** or press P / Y to cycle. Use M / View to expand the map. Keys 1, 2 and 3 travel to Agents Headquarters, US Region and EU Region.
- Inside headquarters, E / X opens recruitment. Choose Claude Code, Codex or OpenCode with 1–3, the mouse or the D-pad and A. R / Y visits the ten-bay control center. Additional floors appear as needed.
- Aim at a person or their glass and press left click / LT to focus. Scroll with the wheel or D-pad. Press F / A while focused to message the NPC. You can also use F on a roster row. Type a task or use LB and RB for suggested read-only requests. Enter / A sends. Esc / B backs out.
- Each project has a separate roster. An NPC keeps its provider session across tasks, floors and project switches during this game. The second glass displays reported tools and file activity. The HUD announces completed or failed turns. Open a busy NPC's prompt to stop a turn. Closing the game or dismissing an NPC stops its running process. This does not undo file edits.
- In a service house, E / X shows or hides its local diagnostic NPC. Approach it and press F / A to message its Codex session. The region and service name are included as simulated context. The same session is accessible at headquarters. Houses and couriers simulate requests and do not read cloud telemetry.
- E / X near a bike mounts or dismounts. WASD or the left stick rides and steers, Space or LT brakes, RT accelerates, V / Y switches view and mouse / right stick looks around.

## Projects and CLI access

`AgentProjects.json` contains the project list. To make private changes copy it to `AgentProjects.local.json` and edit the copy. Restart the game to reload. Folders can be absolute or relative to the list. Missing directories are skipped. To recreate the sample project on a new checkout run `./New-SignalBoard.ps1` from PowerShell. Signal Board has its own Git history under `Projects/SignalBoard`.

Each entry sets a name and a folder. The eight optional service names label the existing load balancer, web server, API, queue, worker, cache, object store and database in that order. Both regions use those names. The network layout and meshes are shared. The map, headquarters, control center and glass screens follow the active project. Project choice is saved locally.

Sending a task runs a real CLI on this computer under your Windows account. The selected folder is its working directory. **Use trusted projects only.** CLI tools can send project content to a remote provider, incur charges or change files according to their permissions. Selecting a project or spawning a character does not send anything. Agents in one project work on the same files, so avoid simultaneous edits to the same file.

The game uses Node.js in Program Files, the existing Claude Code install, the npm Codex CLI, and `@opencode/cli` v2. Sign in using the provider CLIs. No keys go in the project registry. Claude uses read and edit tools, Codex uses built-in automatic approval review with the workspace-write sandbox, and OpenCode uses its configured permissions. Optional `openCodeModel` chooses the model for that project. Signal Board specifies a free hosted model. Other projects use the CLI default unless overridden. The adapter runs per turn over a local pipe with no network listener. The providers may retain their sessions independently of the game.

## Building

Launch the latest test build from `Builds/Preview/RuralAustralia.exe` and the published game from `Play/RuralAustralia.exe`. Windows Firewall remembers each executable by its full path. Unreal's Development build listens for trace commands, and standalone play needs no incoming connections. If Windows asks on a new checkout, decline access. Running archived copies directly can prompt again.

Follow the staging and publication steps in AGENTS.md. Keep the registry at the checkout root when testing a staged build. To see the original scripted glass demonstration, launch with `-OfficePreview`. Normal gameplay uses the real CLI panels. The development-only `-LiveAgentCheck` requires Signal Board as the first active project and a temporary `.git/allow-live-check` marker there. It sends real requests and writes three sample modules. Use only a disposable copy and remove the marker after verification.
