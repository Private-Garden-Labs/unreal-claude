# Rural Australia for Apple Silicon

This is a source port for Unreal Engine 5.9. The Mac build and GPU tests still need to run on macOS. The Windows package and build script are separate.

## Build and test

Clone the public source repository and copy the separately supplied `RuralAustralia-Content-*.zip` and `.zip.sha256` files to Downloads. Verify the checksum and extract the archive into a fresh clone. Substitute the actual timestamp for `STAMP`.

```bash
git clone https://github.com/Private-Garden-Labs/unreal-claude.git
cd unreal-claude
archive=RuralAustralia-Content-STAMP.zip
(cd ~/Downloads && shasum -a 256 -c "$archive.sha256") && ditto -x -k "$HOME/Downloads/$archive" .
```

The resulting `RuralAustralia/Content` folder must be beside the `.uproject`. Keep this folder out of Git. The editor tools generate portions of the district but cannot recreate the base maps, rigs or animation library. If you have the full Mac source export instead, copy only its `RuralAustralia/Content` directory into the checkout so Git remains the source of the code.

Install the Mac version of Unreal Engine 5.9, full Xcode and its Metal Toolchain component. Launch Xcode once to complete setup. Epic lists Xcode 26.1.1 as recommended and flags 26.4 as incompatible in its [macOS requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine).

In Terminal, change to the repository root containing `Build-Mac.sh` and run

```bash
bash Build-Mac.sh --check
bash Build-Mac.sh --verify
```

The default engine folder is `/Users/Shared/Epic Games/UE_5.9`. For another location, set `export UE_ROOT="/path/to/UE_5.9"` before both commands. If the Metal compiler is missing, install Metal Toolchain in Xcode's Components settings.

The script packages a local Development build and prints the path to `RuralAustralia.app` under `Builds/Mac/`. Double-click the app to play. Keep the archived output together. This script does not submit, notarize or distribute the app. Each build has its own output directory and log. Use `bash Build-Mac.sh` to build without launching the game.

## Rendering

On a fresh profile the game starts borderless at desktop resolution with a 60 FPS limit. The Mac menu has two controls.

- **Upscaler** chooses Unreal TSR (F6) or MetalFX Temporal (F7). Use Fn with the function keys if macOS maps them to system controls. MetalFX is preferred on supported devices. Unsupported devices use TSR. If the scaler fails, the game switches to TSR for the session and logs a warning.
- **Render scale** offers 50%, 58% or 67% for either method. The default 67% uses two thirds of each output dimension, about 2560×1440 at 4K. These settings are starting points. Frame rate and image quality have not been measured on the M5 Pro.

The game stores `MacUpscaler` and `MacScaleIndex` in the Mac profile's `[RuralExplorer]` section. Windows keeps its own DLSS choices. To recover from a MetalFX launch problem, run `open -n "/path/to/RuralAustralia.app" --args -RuralTSR` and select TSR in the menu to save the preference.

## Checks on the Mac

`--verify` launches the packaged game three times with separate test data, querying the frame cap and anti-aliasing setting. It exercises movement, camera switching, pause and resume. It checks TSR selection, simulated lack of MetalFX support, then a completed MetalFX GPU frame. It expects a MetalFX-capable Mac for the third run. The upscaler overrides apply only to the test process. To repeat without rebuilding, run

```bash
bash Build-Mac.sh --test "/path/to/RuralAustralia.app"
```

Inspect the logs under `TestSaved` or the printed test directory. For a visual comparison, follow the same route through foliage with F6 and F7 at the same scale. Look for trails around the avatar, shimmering leaves and brightness changes. Check the menu, change resolution and scale, switch views, then relaunch to verify saved preferences. The menu FPS counter can help compare the two modes with the cap unlocked. Restore the desired cap afterward.

The source snapshot uses the current project cook list and starting map. The optional CLI features require Node.js in `/opt/homebrew/bin` or `/usr/local/bin`, the chosen CLI, and a local project configured in `AgentProjects.local.json` alongside the app. The game can run offline. The transfer excludes local project folders, credentials, saved games, NVIDIA plugins and engine caches.
