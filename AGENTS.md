# Rural Australia

For Apple Silicon builds follow `MAC.md` and use `bash Build-Mac.sh --verify`.
The Windows packaging and publication steps below apply only to Windows.
Keep both platforms working. The public GitHub repo contains source only.
Keep Unreal content in the private Git LFS submodule at `RuralAustralia/Content`.
Run `git submodule update --init -- RuralAustralia/Content` on a fresh checkout
with Git LFS installed. Push private asset commits before updating the public
submodule pointer. Keep vendor plugins, builds and local data out of Git.

Keep this a standalone Windows exploration game. The user launches
`Play/RuralAustralia.exe` without opening Unreal Editor. Keep the whole
`Play/` folder together.

## Editing

- Work from `RuralAustralia/RuralAustralia.uproject` and its sibling
  `Content/`, `Config/` and `Plugins/` directories. Unreal Engine 5.9 is
  installed at `%USERPROFILE%\Epic Games\UE_5.9`.
- Use Unreal's headless Python tools for routine scene edits. No MCP server
  is required. See `RuralAustralia/Saved/Inspection/check_scene_edit.py`
  for a tested example of placing a mesh and verifying it after reload.
- Back up affected maps before saving edits. Use Unreal APIs for binary
  assets. Reopen edited maps to check placement and avoid duplicate actors.
- Check plugin compatibility against the installed engine build. Keep
  plugins project-local and rebuild native modules when needed.

## Defaults to preserve unless requested otherwise

- Start on foot in third person in bushland. Keep WASD movement, mouse look,
  Space to jump, V to switch first/third person, Esc to pause or resume,
  and keys 1–4 for bushland, river canyon,
  country road and the asset showcase. Use Enhanced Input.
  Keep map bindings in `DefaultInput.ini` aligned with `DefaultGame.ini`'s cook list.
- Epic's UE 5.9 Game Animation Sample is integrated in RuralAustralia.
  Keep `/Game/Blueprints/GM_Sandbox` and its `SandboxCharacter_CMC` pawn,
  `PC_Sandbox`, motion matching and `IMC_Sandbox` input. Keep
  `DDCvar.PawnClass` at 0. Match the game mode's visual list to the
  menu and `ExplorerViewport.cpp` in order (0 Twinblast, 1 Kellan, 2 Echo).
  Press M to cycle or select one in the menu. Use the original presets.
  WASD walks by default. Hold either Shift key to sprint and release it
  to walk again. C crouches. Keep `ExplorerPlayerInput` in
  `DefaultInput.ini` so sprint release clears the sample's run fallback.
  Verify the forward gait on the country road before, during and after
  Shift (200, 700 and 200 cm/s) after changing the input or sample assets.
- Use a complete library avatar. The default visual is the sample's original
  `/Game/Blueprints/RetargetedCharacters/BP_Twinblast`. Leave its head,
  outfit and rig intact. `/Game/RuralPlayer/BP_Explorer` is retired.
  The pawn mesh scale of 1.003130 targets 188 cm from soles to crown
  in the reference pose, excluding hair. Keep its capsule half-height
  at 94 cm. Preserve the other two presets' proportions. Check these
  settings and both game mode class lists after any
  sample update. See `RuralAustralia/Saved/Inspection/verify_preset.py`.
- Check spawns in packaged gameplay. The canyon uses ridge collision above
  the landscape that headless traces can miss. The working spawn is
  (5860, 1500, 3180). The original maps are in `RuralAustralia/Saved/BeforeCharacter`.
- Keep the `RuralExplorer` project plugin and its viewport and local player
  class settings in `DefaultEngine.ini`. The Slate menu handles map travel,
  character, camera, FPS limit and counter, DLSS, display mode, resolution
  (at most five options) and quitting. Keep the map card textures in
  `/Game/RuralMenu` in the cook list. Borderless uses the desktop size.
  Keep Esc out of the debug quit bindings. Test V and Esc during gameplay
  and while paused. Use `Shot SHOWUI` for screenshots of the menu.
- Default to 3840×2160 fullscreen, DLSS Balanced at 58% render scale and a 60 FPS
  cap. F6/F7/F8 select Balanced, Quality and DLAA. The menu saves resolution
  and FrameRateLimit (30/60/120 or 0 for unlocked) in GameUserSettings.ini.
  The `[RuralExplorer]` section stores DLSS, ShowFPS and Character. Preserve
  explicit player choices on subsequent builds. Update project defaults in
  `Config/` and check for overrides in
  `Play/RuralAustralia/Saved/Config/Windows/GameUserSettings.ini`.

## Packaging and verification

- From the workspace root run `.\Build.ps1 -Check` to inspect the project
  and config hashes, then `.\Build.ps1` to package Win64 Development from
  `RuralAustralia/RuralAustralia.uproject`. The old `Saved/DLSS/Build-DLSS.ps1`
  forwards to this script. Keep the SDK under `RuralAustralia/Saved/DLSS/NetFxSdk`.
  The nested `Saved/DLSS/Project` is an outdated experiment.
- Launch `Builds/Preview/RuralAustralia.exe` and test changed behavior.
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
