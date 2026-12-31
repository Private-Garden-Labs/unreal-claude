# Aster Vale for Apple Silicon

This is a source port for Unreal Engine 5.9. It builds and passes its gameplay checks on an M5 Pro with macOS 27.2.1 and Xcode 27.3. The Windows package and build script are separate.

## Transfer a local revision

Before the private assets and corresponding source revision have been pushed, a fresh clone will still contain the last published world. For a private transfer of this working tree, run `.\Export-Mac.ps1 -Check` on Windows first. It checks project files and LFS hydration without writing a ZIP. Then `.\Export-Mac.ps1` creates the local source archive and SHA-256 file under `Builds/MacSource`. Check the digest after copying it to the Mac. Extract it into an empty folder and follow the engine and build steps below. Keep the ZIP private. It contains licensed content.

While the previous asset revision is still checked out, the file check accepts a missing tracked package only if it exists by name in both the completed retirement manifest and its mirror under `AsterVale/Saved/Vale/Retired/Content`. The archive is local. It is excluded from transfers and Git. Clean checkouts of the new asset revision do not depend on it.

## Build and test

Use an account with read access to the private `Private-Garden-Labs/unreal-claude-assets` repository. Authenticate Git for GitHub HTTPS first. If you use Homebrew, install Git LFS with `brew install git-lfs`. For a fresh checkout run

```bash
git lfs install
git clone --recurse-submodules https://github.com/Private-Garden-Labs/unreal-claude.git
cd unreal-claude
git -C AsterVale/Content lfs pull
git -C AsterVale/Content lfs fsck
```

For an existing source checkout with no local asset edits, pull the source and run `git submodule update --init -- AsterVale/Content` before the two LFS commands above. If you previously unpacked a ZIP into that folder, use a fresh clone to avoid overwriting it. The public repository records only the private repository URL and pinned revision. Keep the actual maps, rigs and animation library private.

Install the Mac version of Unreal Engine 5.9, full Xcode and its Metal Toolchain component. Launch Xcode once to complete setup. Epic lists Xcode 26.1.1 as recommended and flags 26.4 as incompatible in its [macOS requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine).

In Terminal, change to the repository root containing `Build-Mac.sh` and run

```bash
bash Build-Mac.sh --check
bash Build-Mac.sh --verify
```

The default engine folder is `/Users/Shared/Epic Games/UE_5.9`. For another location, set `export UE_ROOT="/path/to/UE_5.9"` before both commands. If the Metal compiler is missing, install Metal Toolchain in Xcode's Components settings.

The script packages a local Development build and prints the path to `AsterVale.app` under `Builds/Mac/`. Double-click the app to play. Keep the archived output together. This script does not submit, notarize or distribute the app. Each build has its own output directory and log. Use `bash Build-Mac.sh` to build without launching the game.

## Rendering

On a fresh profile the game starts borderless at desktop resolution with a 60 FPS limit. The Mac graphics menu has three controls of its own.

- **Upscaler** chooses Unreal TSR (F6) or MetalFX Temporal (F7). Use Fn with the function keys if macOS maps them to system controls. MetalFX is preferred on supported devices. Unsupported devices use TSR. If the scaler fails, the game switches to TSR for the session and logs a warning.
- **Render scale** offers 50%, 58% or 67% for either method. The default 67% uses two thirds of each output dimension, about 2560×1440 at 4K.
- **Visual quality** is High by default. Balanced lowers global illumination, reflections and shadows by one Unreal quality level. Most of the picture stays the same, but trees in the shade look darker.

On an M5 Pro at 1728×1084 with MetalFX at 67%, the eight-stop profile averaged 31 FPS on High and 45 FPS on Balanced. Balanced averaged 39 FPS in a run while other apps were in use.

The game stores `MacUpscaler` and `MacScaleIndex` in the Mac profile's `[RuralExplorer]` section. Visual quality uses Unreal's own `[ScalabilityGroups]` in the same file. Windows keeps its own DLSS choices. To recover from a MetalFX launch problem, run `open -n "/path/to/AsterVale.app" --args -RuralTSR` and select TSR in the menu to save the preference.

## Play with Claude and Codex

The packaged app is sandboxed and cannot start other programs. `Play-Mac.sh` runs the local village server beside it and stops that server when you quit the game.

```bash
bash Play-Mac.sh --check
```

```bash
bash Play-Mac.sh
```

`--check` reports whether Claude Code and Codex are installed and signed in, without asking either a question. Either one is enough. When one is missing or out of usage, the other speaks for everybody. The first launch may show a macOS prompt about access to another app's data, because the server leaves a small link file in the game's own folder. Add `--offline` to play without the server, `--budget 60` to lower the daily limit of 160 replies, or `--forget` to clear what the residents remember. [CODEX.md](AsterVale/Tools/Vale/Life/CODEX.md) lists what each tool is allowed to see and do.

## Checks on the Mac

`--verify` launches the packaged game three times with separate test data, querying the frame cap and anti-aliasing setting. It exercises movement, camera switching, pause and resume. It checks TSR selection, simulated lack of MetalFX support, then a completed MetalFX GPU frame. It expects a MetalFX-capable Mac for the third run. The upscaler overrides apply only to the test process. To repeat without rebuilding, run

```bash
bash Build-Mac.sh --test "/path/to/AsterVale.app"
```

Inspect the logs under `TestSaved` or the printed test directory. The packaged app runs in the macOS App Sandbox and can only write to its own container, so test saves and screenshots go to a separate `ValeTest` folder under `~/Library/Containers/com.YourCompany.AsterVale/Data/tmp`. The script prints the path. Leave the keyboard and mouse alone while the checks run, since a stray key press or mouse movement fails them. For a visual comparison, follow the same route through foliage with F6 and F7 at the same scale. Look for trails around the avatar, shimmering leaves and brightness changes. Check the menu, change resolution and scale, switch views, then relaunch to verify saved preferences. The menu FPS counter can help compare the two modes with the cap unlocked. Restore the desired cap afterward.

The map is `/Game/Vale/Regions/L_AsterVale`. The content includes the baked PCG Biome tiles, the Electric Dreams derivatives and the Epic Water actors. Offline play uses the native life simulation. The optional local server sources live under `AsterVale/Tools/Vale/Life`. The transfer excludes credentials, saved games, NVIDIA plugins and engine caches.

The Mac build cooks Metal SM6 only, like Windows. `Config/Mac/MacEngine.ini` removes SM5. The landscape material exceeds its 16-sampler limit, and `MI_HornbeamLeaves` stops an SM5 cook with a missing `FAnisotropyPS`. Epic lists software Lumen and TSR for M1 and later. Nanite and virtual shadow maps have beta support on M2 and later in the [Mac requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine). Compare canopies and trunk collision on the actual device, especially the Nanite assemblies and masked virtual textures. Check water depth, the four swim transitions and the frame cap. Collect a separate `-ValeTour` log to cover all eight spawn points. No Mac performance or rendering parity is inferred from Windows measurements.
