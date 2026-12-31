# Aster Vale

Start with [VALE-INDEX.md](VALE-INDEX.md) and `.\Vale.ps1 status` for current
builds, authoring commands and targeted tests. Default to one agent and one
agreed milestone. Use compact reports and matching views, then inspect the
specific failures. Finish the requested verification and delivery before
starting unrelated improvements.

For Apple Silicon builds follow `MAC.md` and use `bash Build-Mac.sh --verify`.
The Windows packaging and publication steps below apply only to Windows.
Keep both platforms working. The public GitHub repo contains source only.
Keep Unreal content in the private Git LFS submodule at `AsterVale/Content`.
Run `git submodule update --init -- AsterVale/Content` on a fresh checkout
with Git LFS installed. Push private asset commits before updating the public
submodule pointer. Keep vendor plugins, builds and local data out of Git.

Keep this a standalone Windows exploration game. The user launches
`Play/AsterVale.exe` without opening Unreal Editor. Keep the whole
`Play/` folder together.

## Editing

- Work from `AsterVale/AsterVale.uproject` and its sibling
  `Content/`, `Config/` and `Plugins/` directories. Unreal Engine 5.9 is
  installed at `%USERPROFILE%\Epic Games\UE_5.9`.
- Use Unreal's headless Python tools for routine scene edits. Start with
  `AsterVale/Tools/Vale/Run.ps1` and the workflow in `VALE.md`.
  Run `.\Build.ps1 -EditorOnly` after changing local modules, with no editor
  or game instance using those binaries. No MCP server is required.
- Aster Vale uses Epic Water, PCG Biome Core and Sample, and Electric Dreams.
  Keep the original samples available for reference. Extend the existing
  graphs and authoring layers. Preserve the source package paths of imported
  dependencies. Create project derivatives under `/Game/Vale`.
- `Tools/Vale/basin.py` is the canonical survey. The region builder reads
  the live Water bodies before reconstructing terrain and habitat. Capture
  manual water edits before rebuilding. Use the smallest appropriate pass,
  measure it, and check the map after reopening. Keep studies outside the
  cook list. See `CATALOG.md` before making new assets.
- Back up affected maps before saving edits. Use Unreal APIs for binary
  assets. Reopen edited maps to check placement and avoid duplicate actors.
- Check plugin compatibility against the installed engine build. Keep
  plugins project-local and rebuild native modules when needed.

## Defaults to preserve unless requested otherwise

- Start on foot in third person at Millrace. Keep WASD, mouse look,
  Space to jump, V for first/third person, Esc to pause or resume, E to
  interact and T to talk. Use Enhanced Input. The only player map is
  `/Game/Vale/Regions/L_AsterVale`. Keep 1–8 aligned with the named stops in
  `basin.py`, the survey, `ExplorerViewport.cpp` and `DefaultInput.ini`.
  All stops are places on that same map. Tab opens the full survey.
- Epic's UE 5.9 Game Animation Sample is integrated in AsterVale.
  Keep `/Game/Blueprints/GM_Sandbox` and its `SandboxCharacter_CMC` pawn,
  `PC_Sandbox`, motion matching and `IMC_Sandbox` input. Keep
  `DDCvar.PawnClass` at 0. Match the game mode's visual list to the
  menu and `ExplorerViewport.cpp` in order (0 Twinblast, 1 Kellan, 2 Echo).
  Press M to cycle or select one in the menu. Use the original presets.
  WASD walks by default. Hold either Shift key to sprint and release it
  to walk again. C crouches. Keep `ExplorerPlayerInput` in
  `DefaultInput.ini` so sprint release clears the sample's run fallback.
  Verify the forward gait on the Greenbank farm lane before, during and after
  Shift (200, 700 and 200 cm/s) after changing the input or sample assets.
- Use a complete library avatar. The default visual is the sample's original
  `/Game/Blueprints/RetargetedCharacters/BP_Twinblast`. Leave its head,
  outfit and rig intact. Resident outfits belong to separate characters.
  The pawn mesh scale of 1.003130 targets 188 cm from soles to crown
  in the reference pose, excluding hair. Keep its capsule half-height
  at 94 cm. Preserve the other two presets' proportions. Check these
  settings and both game mode class lists after any
  sample update. See `AsterVale/Tools/Vale/verify_preset.py`.
- Check every arrival in packaged gameplay. Also test the crossings,
  water entry and exit, residents and the continuous walk after layout changes.
  Preserve the player's settings, save history and backups. Never use a
  player's live world for tests. Use `-ValeSeries` for the restart checks.
- Keep the `RuralExplorer` project plugin and its viewport and local player
  class settings in `DefaultEngine.ini`. The Slate pause menu has Resume,
  Settings and Quit. Preserve the nested controls and at most five resolution
  options. Borderless uses the desktop size. H toggles the bottom-left inset.
  Keep the survey texture and supporting assets in the cook list.
  Keep Esc out of the debug quit bindings. Test V and Esc during gameplay
  and while paused. Use `Shot SHOWUI` for screenshots of the menu.
- Default to 3840×2160 fullscreen, DLSS Balanced at 58% render scale and a 60 FPS
  cap. F6/F7/F8 select Balanced, Quality and DLAA. The menu saves resolution
  and FrameRateLimit (30/60/120 or 0 for unlocked) in GameUserSettings.ini.
  The `[RuralExplorer]` section stores DLSS, ShowFPS and Character. Preserve
  explicit player choices on subsequent builds. Update project defaults in
  `Config/` and check for overrides in
  `Play/AsterVale/Saved/Config/Windows/GameUserSettings.ini`.

## Packaging and verification

- From the workspace root run `.\Build.ps1 -Check` to inspect the project
  and config hashes, then `.\Build.ps1` to package Win64 Development from
  `AsterVale/AsterVale.uproject`. The old `Saved/DLSS/Build-DLSS.ps1`
  forwards to this script. Keep the SDK under `AsterVale/Saved/DLSS/NetFxSdk`.
  The nested `Saved/DLSS/Project` is an outdated experiment.
- Launch `Builds/Preview/AsterVale.exe` and test changed behavior.
  Keep this test path stable for Windows Firewall. The build ID is in
  `Builds/Preview/BuildId.txt`. A later build moves an unpublished preview
  back to `Builds/<id>/Windows` before replacing it.
  Close the game and run `.\Build.ps1 -Publish <id>` with the printed build ID.
  The script copies player config and saves from `Play` at staging and publication,
  checks project config hashes and keeps the previous build in
  `Builds/<id>/PreviousPlay`. Test-only saved data goes to `Builds/<id>/TestSaved`.
  Rebuild after changing source or assets.
- For graphics changes, verify the runtime log shows a DLSS feature with
  `NGXPerfQuality=Balanced(1)` and a 3840×2160 destination. Query
  `t.MaxFPS` in the running build to confirm the cap. Report any untested changes.
- Use `AsterVale/Tools/Vale/Review.ps1 -Preview` for individual game
  checks or `Proof.ps1` for a suite. Compare real game frames at matching
  viewpoints. The gallery and catalogue are local reports in
  `AsterVale/Saved/Vale`. Refresh the registry, package audit, catalogue
  and `PROGRESS.md` when their inputs change.
- `Play-Mac.sh` and `Play-Minds.ps1` let the player's own Claude and Codex
  command line tools answer for residents. Builds, tests and proofs must never
  call either tool. A live check needs the user's request. The neighbours in
  `ValeVillage.Model.h` hold no goods and stay out of the kernel and its saves.
- Never store service credentials in the client or package. Keep provider
  requests opt-in and server-side. The current offline simulation and the
  optional authority share the same validated state model.
