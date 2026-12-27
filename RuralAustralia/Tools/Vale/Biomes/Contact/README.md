# Meadow contact

The authoring and runtime code share one field of local contacts. The
first three footprints follow a grounded visitor. Four smaller contacts
follow the closest walking residents, grazing muzzles or planted hooves.
Their positions are measurements in centimetres. The field has no map
coordinates, terrain textures, overlap volumes or per-plant tick.

## Authoring and verification

Run from the workspace root with a matching UE 5.9 native build.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $python -B .\RuralAustralia\Tools\Vale\Biomes\Contact\test_pressure.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Contact/check_pressure.py -Label BuildPressure -Extra '-BuildPressure'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Contact/check_pressure.py -Render -Label RenderPressure -Extra '-RenderPressure'
```

The first command samples generated geometry at multiple scales and
checks the C++ field layout. The editor build adds `MPC_Vale_Pressure`,
`M_StudyMeadow` and `M_StudyFlight` under `/Game/Vale/Biomes/Contact`.
The two study materials are independent copies. The fixture checks
hashes for both originals, the wildflower instance, the crop material
and the climate collection. It creates a transient world of real
instanced grass, clover, daisy and butterfly meshes. No map is saved.

The rendered test records `Pressure_*.png`, `PressureKit.json` and
`PressureMotion.json` under `Saved/ValeBiome`. Fixed exposure and
viewpoints let us compare a run, a fading trail and release, a muzzle
that lowers into clover, frost and a butterfly on a displaced flower.
The study uses deliberate contact positions and a dark background.
Use the game to test the automatic player, resident and flock inputs.

## Data sent to the materials

[ValeMeadow.cpp](../../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeMeadow.cpp)
writes a second [Material Parameter Collection](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-material-parameter-collections-in-unreal-engine).
The meadow and flight graphs retain their ordinary weather data in
`MPC_Vale`. The sixteen contact vectors occupy 256 bytes. Current and
previous inputs are selected using Previous Frame Switch for velocity
output during vertex deformation.

| Vector | Values |
| --- | --- |
| `Gate` | Centre XY and half-extents in world centimetres covering the active contacts. The empty field has zero extents. |
| `Stride` | XYZ from the walkable floor hit and the applied strength. Radius 46 cm. |
| `TrailA`, `TrailB` | Interpolated samples of the measured path 58 ms and 116 ms earlier. |
| `NearA` through `NearD` | Positive strength for a 34 cm walker contact, negative for a 15 cm hoof or lip, zero for inactive. |
| `Last*` | Values of the same eight vectors one frame earlier. A camera cut resets both frames. |

The contacts use the existing character movement floor, walker roots
and the posed sheep rig. No extra scene traces or instance writes are
required. Approaching contacts fade out between 7.2 and 10 m from the
view. A point above a bridge or on a different floor has a limited
vertical reach. Teleports discard history. Falling, swimming and
mounting remove the walking input. The world clears the field on exit.

[pressure.py](pressure.py) combines direction and compression from
overlapping contacts, weighted by the strongest nearby input. Wet grass
yields more and frost stiffens it. Vertex alpha fixes the roots and
the length of the instance's local up vector scales the response on
heavily grazed plants. Deflection blends with the existing directional
gust before the final grass flutter. The insect uses the original
perch as a rigid anchor, preserving its independent flight and wing
motion. The response is temporary. It records no hoofprints in the
save and consumes no simulated forage.

For a Development game, pass `-ValePressure` and examine the
`VALE_PRESSURE` line at shutdown. It reports frame counts, accumulated
resident, jaw and hoof samples, the largest field rectangle and mean
CPU microseconds. A run with `-NoValePressure` skips the runtime
field updates. It still includes the material's empty-field check.
Compare against an unmodified build as well to measure that fixed cost.
Do not infer a GPU cost from a commandlet silhouette.

Before installing the production graphs, `-ValePressureStudy` replaces
only the GameWorld instance material slots with the isolated copies
and logs their membership. It uses a single shared flower instance to
preserve the blossom response. Use an editor game where the two study
materials are available. The project packaging rules can exclude them.

```powershell
.\RuralAustralia\Tools\Vale\Review.ps1 -Label MeadowBase -Native -Test '-ValeShelter=5 -ValePressure'
.\RuralAustralia\Tools\Vale\Review.ps1 -Label MeadowLive -Native -Test '-ValeShelter=5 -ValePressureStudy'
& $python -B .\RuralAustralia\Tools\Vale\Biomes\Contact\activity.py --pair MeadowBase MeadowLive
```

The comparison reports all five repeated full-scene medians and the
spread of their paired differences in `Saved/ValeBiome/PressureGame.json`.
Replace `-ValeShelter=5` in both runs with `-ValeProfile` for the
eight viewpoints. This checks camera position, yaw, active avatar,
view mode, upscaling and frame cap before comparing seven-second
medians and each individual second. A single pass cannot exclude
background variation. Repeat noisy pairs in reverse order.
Use additional sessions with `-ValeCheck`, `-ValeFlock` or `-ValeWorkers`
and the same pressure switch to test the moving inputs. Pass their session
names to `activity.py` before `--require trail resident jaw hoof` to check
the four motion sources collectively.

## Installing a measured profile

After inspecting the isolated renders and paired timings, the installer
can apply the measured stages to `M_Vale_Meadow` and `M_Vale_Flight`.
It verifies both original hashes, checks parentage of
`MI_Vale_Wildflower`, backs up the two masters in `Saved/ValeBiome/Backups`
and preserves the separate animation on oats. Subsequent owner refreshes
reconstruct the installed graph from the `ValeInstalledContact` tag.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Contact/install.py -Label MeadowInstall -Extra '-InstallPressure'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Contact/install.py -Label MeadowRead
```

Only when the [isolated grass study](../Botany/README.md) has also passed,
append `-InstallCrowns` in the same `-Extra` string for the first command and
`-Extra '-VerifySward'` on the second. These optional steps install the
two distant LODs on four meshes and read back all nine pasture species.
Each step checks its own owner tags, render studies and unchanged assets.
Use `-ValePressure` on the live build. A `-ValeMarket=1` or `-ValeMarket=2`
session includes walking residents during departure. Review the counters
and the records in `PressureLive.json`, `PressureReadback.json` and
`SwardKit.json` under `Saved/ValeBiome`.
