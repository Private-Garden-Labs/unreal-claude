# Vale water authoring

Start with the [scene authoring guide](SCENE_AUTHORING.md) for a live
spline edit, real water queries and measured gameplay results.

The region generator calls `Water.vale_water.build` inside Unreal Editor. It
authors ordinary Epic Water actors in the caller's current world. The caller
is responsible for backing up its level, deciding when to save, and reopening
the level to verify the result. The reusable module never saves the game map.

For a source emerging from rock, use the [spring sockets](SCENE_AUTHORING.md#springs-at-a-channel-head).
The geometry author and water author can share the same live coordinate
frame without importing Unreal into the offline planning pass. The
regional gameplay audit checks projected jet landings and visible foam
against the separate GPU water capture.

## Survey and regeneration

Add the project's `Tools/Vale` directory to the editor Python search path.
Coordinates are world metres. River stations are ordered upstream to
downstream. Each gives X, Y, water level, **full** width, bed depth, and
speed in metres per second. Water level and bed elevation are different.
This sample includes a drop, an inlet, and a buoyant limb.

```python
from Water import vale_water as water

survey = dict(
    region="Headwaters",
    rivers=[
        dict(name="Spill", style="Torrent", points=[
            (0., -74., 20., 4.8, 1.1, 1.9),
            (0., -39., 19., 7.6, 1.2, 2.46)]),
        dict(name="Tail", points=[
            (0., -37.3, 6., 11.6, 2.75, .96),
            (0., -35., 6., 12., 3., 1.4),
            (0., -16., 5.7, 11., 2.4, 1.3),
            (2., 12., 5., 8., 2., .9),
            (2., 20., 5., 9., 2., .7)])],
    lakes=[dict(name="Pool", level=5., depth=6.,
                points=[(-12., 16.), (8., 13.), (22., 31.),
                        (10., 49.), (-10., 46.), (-21., 29.)])],
    falls=[dict(name="Drop", lip=(0., -39., 19.),
                pool=(0., -35., 6.), width=6.)],
    floats=[dict(name="Limb", location=(-1., -25., 5.9), yaw=76.)])

actors = water.build(**survey)
before = water.read_field(region=survey["region"])
distance, stage = before(2., -16.)
# After moving a Water spline point programmatically
water.commit_body(actors["River_Spill"])
after = water.read_field(region=survey["region"])
dirty = after.changed_bounds(before, margin=36.)
# After the caller saves and reloads the level
water.verify(**survey)
```

The level generator uses stable feature names. Repeating the same survey
updates the managed actors in place. Passing `prune=True` explicitly allows
removing omitted water features from that region. Duplicate names, missing
features without this flag, and malformed input cause an error. Give unrelated
regions different names. Keep a single zone per connected catchment.

Choose a body-specific `style`. The table lists exposed surface presets. They
change the rendering and wave response while preserving the survey geometry.

| Body | Style | Typical use |
|---|---|---|
| River | `River` | Deep lowland reach with broad green reflections |
| River | `Torrent` | Fast broken surface with higher normal contrast |
| River | `Spring` | Cold headwater with less scattering and fine foam |
| River | `Creek` | Shallow warm bed with finer normal and flow features |
| Lake | `Lake` | Clear lowland water, sheltered Gerstner waves and caustics |
| Lake | `Tarn` | Colder, clearer water with less scattering and stronger caustics |
| Lake | `Pond` | Smooth surface, six low-amplitude waves and little foam |
| Lake | `Marsh` | Murky wetland with depth-damped waves |
| Ocean | `Ocean` | Open water with Epic's ocean wave spectrum |
| Ocean | `Shelf` | Coastal green water with shorter waves and broad foam |

`Inlet` and `Estuary` are the automatic lake and sea transitions. Lakes accept
an open or explicitly closed ring of XY points. The tool fixes orientation.
River handles preserve monotone stage and give the mesher nonzero endpoint
tangents. Use `smooth=False` for straight segments. Supply depths and velocities
from the survey. This tool does not solve catchment erosion.

For an island or estuary, supply an optional `ocean` dictionary with `name`,
`level`, `depth`, `offshore` and an XY ring in `points`. The coast encloses
land. Epic's WaterBodyOcean fills the exterior within its WaterZone. The
offshore distance reserves shelf coverage in metres, with another margin
for WaterInfo capture. Use one ocean per world and place all its tributaries
in that catchment. The final stations should be level with the sea and extend
past the coastline. The builder assigns Epic's ocean wave spectrum and a
river-to-ocean transition. See `check_coast.py` for the working inlet survey.
The inland Aster map has no ocean.

The callable returned by `read_field` samples the live splines once, then uses
metre-space bins and polygon winding tests. Distance is negative on water
and positive on land. It saturates beyond 56 m by default, where stage
falls back to the lowest surveyed value. Set `band` to cover the longest
desired habitat falloff. The default sampling interval is 2.5 m. Use smaller
intervals where tight bends meet a refined bank. Changed bounds are the
union of changed old and new segments with width and a configurable margin.
They are suitable for bounded terrain and habitat updates. They do not model
a change propagating down an entire drainage network.

Use `field.channel(x, y)` when wildlife or placement rules need a local
river current. The optional lookup returns `None` off the active ribbon
and past the two cut ends. Otherwise, `name`, `stage`, `width`, `depth`,
`speed`, `velocity` and `bank` describe the reach. The velocity is a 3D vector
in metres per second. It follows the measured sample chord, so use a finer
sampling interval for tight bends. Depth is the channel metadata. Habitat
rules should subtract the actual terrain height from stage. The raster
distance function rounds terminal caps to give surrounding habitat a smooth
falloff. The current ends at the physical inlet even where a lake continues.

Run `Water/export_field.py` in a headless commandlet to sample the Aster
survey in a new unsaved world. The resulting `Saved/ValeWater/Aster.json`
can be loaded with `Water.field.HydroField.load(path)` in ordinary Python.
Each sampled river row contains X, Y, stage, **half** width, speed and depth.
Lake entries contain a stage and the sampled perimeter. Ocean entries
also include the finite bounds of their WaterZone. Use
`field.dump(path)` on a live editor snapshot to export another catchment.

In UE 5.9 the spline's K2 change notification uses an interactive edit.
It can change collision and leave the previous WaterInfo mesh in a
headless bake. Finish scripted edits with `commit_body`. This applies a
property notification on the component after the spline update. A rendered
`verify` checks the actual mesh asset bounds against every knot. A null RHI
cannot generate this mesh, so use a rendering commandlet before saving.

## Landscape and runtime

1. Spawn the Water zone and bodies. Use the same survey or live field to
   carve the bed and banks into a real Landscape. Where possible, create
   the Landscape after the bodies to avoid an extra editor brush manager.
2. The generation pass disables Water's separate terrain cutting brush to
   prevent a second excavation. The WaterZone still captures Landscape
   depth. Run a rendering commandlet and read
   `landscape.get_heightmap_data(land, "")` after writing the named layer
   to force merging before saving. A null RHI generation can leave the
   merged terrain and physical ground flat.
3. Give compatible objects the actor tag `ValeWaterTerrain` or add that
   component tag to a mesh. Mixed PCG tiles use the component tags
   `Vale_rock`, `Vale_scree` and `Vale_fallen`. The runtime registers those
   primitives with Epic Water's terrain pass. It omits trees and foliage
   on the same actor. The same registration runs for later actor spawns
   and loaded sublevels. For a new component added to an existing actor,
   call **Refresh Bank Actor** after the component is registered. Destroyed
   primitives leave the contact list on the next local search.
   A short list of nearby objects receives current-aligned
   foam and local Niagara impulses. These wakes approximate eddies near a
   rock from its bounds, stage and velocity. They do not redirect the entire
   river or solve flow around every individual triangle.
   The strongest nearby eddy can emit a brief spatial splash or bubble at
   the active contact. This is limited to one emitter per pulse inside
   11.2 m. The current, the exposed radius and the gauge influence its gain.
   Look for `ValeWater eddy` in an audit to locate these individual events.
   Up to twelve local decals darken stone and wood at the current stage.
   Their damp margin retreats more slowly than a falling river, especially
   during rain. The scanned material assets remain unchanged.

   For up to nine nearby obstacles, `SurfaceCurrent` adds a local
   approximation of potential flow around a cylinder and slows the flow
   in its lee. It samples the live spline velocity separately on each side.
   Nearby stones can speed up a shared gap. The correction reaches zero
   at four waterline radii, 1.8 m below the surface, and across breaks in
   water level. Its axial and lateral changes are limited to 26 and 12
   percent of the lesser of local speed and 1.95 m/s. The lateral term
   tapers off at the channel edge. This affects the wake texture, splash
   impulses, pressure rings and a swimmer's drift. The swimmer receives
   48 percent of the surface correction, further damped near the bed.
   Epic's spline velocity, vertical velocity, boat physics and rigid-body
   buoyancy remain independent of this approximation.

   Surface rings match the grade at their centre and resample while moving.
   The water query projects elevation along the spline tangent before
   refining the nearest key. This avoids shifting a swimmer downstream
   when a dive moves them farther below a sloping reach. At a bend, a
   patch near the inner bank drops the same height over a shorter run.
   Two tangents at ±0.02 spline key approximate the turn. The estimated run
   stays within 70–130% of the central run. This correction applies only
   to rings and foam, leaving the underlying current and buoyancy intact.
   The bank search caches seven local surface planes along each of three
   foam strips per obstacle. Each vertex interpolates between neighbouring
   planes and loses opacity near a dry edge or abrupt fall. A gauge change
   shifts the rings and invalidates these planes before the next draw.
   `VALE_RIVER alignment` compares a 62 cm ring on the steepest usable
   reach against 24 independent queries. The same test compares visible
   pressure wake vertices against their target 2.8 cm above the level.
   The runoff test repeats the wake check at high and receding water.
   `VALE_RIVER banks` tests both banks 79% of the way from the centre
   at 25%, 50% and 75% of each sloping segment. It checks up to twelve
   vertices per location against fresh water queries. The Development
   audit requires at least 500 wet samples, p95 vertical error below 3 cm
   and p95 time under 2 ms per 64 game-thread queries. The query timing
   excludes draw calls, actor searches and setup. This is a local CPU
   budget check. Measure frame rate separately without the audit flags.
4. `AValeWaterInteractions` accepts `RiverGauge`, `RainIntensity` and `Wind`.
   Gauge 0.38 is the surveyed stage. A default 60 cm gauge span moves all
   reaches and the cascade together in 2 cm increments, then refreshes the
   water mesh, depth texture and GPU data. Gauge 0.95 gives +34 cm. A zero
   span disables vertical changes. Runoff increases scattering and foam.
   The width of each spline remains authored, so allow lateral clearance
   for the waterline on a floodplain.
5. Floats start at their supplied surface elevation plus an optional
   `release` height, default 12 cm. The original Epic buoyancy Blueprint
   provides the simulation. The project variant has a bark-covered limb,
   a single collision capsule, 49 kg mass and four 29 cm pontoons. When
   Electric Dreams is present, `scan_timber.py` mounts the original
   `SM_OldFallenTree_01` as a noncolliding visual over the simulated limb.
   Overlap notifications at level streaming are important when a float
   starts partly submerged.
6. Each cascade connects two separate physical Water bodies. Five streams
   accelerate under gravity and narrow as they fall. Fifteen thinner
   filaments diverge from them. One mesh also carries the impact patch,
   mist, individual drops and rising air. Their negative UV bands select
   the corresponding motion in `water_shaders.py`. Four rows at the tail
   dissolve each falling sheet into bubbles at a variable depth. The time coordinate
   makes the texture accelerate with each ribbon. At long range the
   thinnest threads fade to retain gaps. The fall is traversable. Place the
   lower channel inlet far enough behind the nominal landing to cover the
   entire pool. Use an upper reach `dilation` in metres smaller than the
   horizontal gap to the lower station. The 1.7 m separation in Headwaters
   uses 0.61 m upper dilation. This prevents a high boulder near impact
   from lifting lower-river vertices. Authoring fills the catchment's `Plunges` list from the
   survey. Within 20 m these sites send short rings into the current.
   Impacts within 6.9 m also feed a fraction of their downward momentum
   to WaterAdvanced's Niagara simulation. They do not redirect the full
   volume of the upper river through a fluid solver.
   Add `entrainment=True` to a deep fall's survey to release eight groups
   of finer air beneath the inner jets. This creates a separate cascade
   mesh sharing the same material. Rebuild the fall and use
   `check_suspension.py` with a fresh WaterInfo capture to check the bed,
   gauge and entire motion envelope. An outer runnel passing over a shoal
   can be too shallow for these details.
7. Sheltered pools can carry sparse flakes and silt using
   [suspension.py](suspension.py). Each pocket uses one movable mesh
   following the same gauge as its lake. The shader tumbles the flakes
   and slowly circulates the silt. Above-water cameras collapse the cards.
   The component stops drawing beyond 15 m and casts no shadow. There is
   no particle tick or collision. This depicts suspended material without
   modelling deposition or changing the water's chemistry.
8. Short, steep shoals can carry [standing crests](riffles.py). The
   authoring pass scores the local depth, speed, slope and change in width.
   At each local maximum it lays broken, bowed strips onto the native
   WaterInfo triangles. Its shader advects individual patches along
   the stream and lifts the crest by a few centimetres. The crest has
   no collision or independent tick. Gauge movement shifts the whole
   mesh. It fades beyond 37 m and stops drawing at 73 m. These are
   visual details of fast shallow flow. They do not alter buoyancy,
   momentum or the channel level. Supply the survey's optional
   `rock_chutes` as (X, Y, radius) triples in metres to reserve pockets
   where stones constrict flow above a scoured Landscape bed.
9. At Seven Veils, [talus.py](talus.py) fits a broken gneiss rib and its
   debris to the submerged scarp. With `entrainment=True`, two tilted
   shoulders reach the waterline and a lower toe seats the eastern face.
   Twelve solid instances reuse the same five scan batches as the original
   ten submerged stones. Run the geology pass with the water pass.
   The signed groups feed the real bed into WaterInfo. Assembly checks both
   possible Landscape triangle orientations beneath each cut base and
   leaves room for the central swim lane, all five jets, the finer runnels
   and rising air. The two shoulders must clear the swept bounds of both
   triangles on each nearby falling sheet over its entire gauge cycle.
   The offline check reports registered relief above and within 12 cm of
   the pool plane. A placement at a second fall needs its own surveyed fit.

### Rain hitting water

`ValeWaterRain.cpp` uses the actual rendered camera, local water queries,
an upwind collision trace and the current bank margin. Nearby impacts
follow the slope, river drift, gauge and Gerstner displacement. The
sample cone follows the eye even when a camera is detached from the
pawn. It stops outside a radius of 25 m and while the eye is submerged.
The wet contact budget is 384 rings plus 128 young crowns, held in one
procedural mesh section. Rain spawns at most 36 candidates per update
and clears the section after the last 0.36–0.56 s lifetime expires.
The material reflects short arcs of light and shades the intervening
troughs. These local contacts are independent of the atmospheric streaks
and the Niagara impulses from swimmers or floating objects. No attempt
is made to trace every rendered drop from sky to water.

Use `-ValeWeather -ValeWaterAudit` for the regional storm audit or the Headwaters test
below for wave and shelter coverage. The logs report candidate counts,
rejected sheltered points, successful contacts, live rings, crowns, wave
contacts and CPU timings. `-ValeNoRainContacts` disables the contacts for
a visual comparison. Test launches use a separate user directory.

Run `check_rain.py Game.log --silt` for a storm with the Water audit.
It reads the actual River material parameters during clear, flooded and
receding conditions. `ValeWater.cpp` adds a suspended sediment contribution
to the native absorption and scattering rates as the gauge rises from
0.39 to 0.94. It starts from each original profile on every update,
preserving clear-water colour after the flood passes. Heavy rain and
wind strengthen the short normals without shifting their texture phase.
The underwater post-process has its own extinction and colour controls.
These are artistic approximations. The gauge and currents still come
from the watershed and Water plugin.

The surface instances inherit the plugin's Single Layer Water materials.
The lake uses a sheltered ten-wave Gerstner spectrum and caustics. The
underwater pass belongs to Epic Water. Swimming, diving, fish, and moving
pressure rings query live water through `ValeWater::At(World, Position)` in
centimetres. Foot, hand and float interactions supplement WaterAdvanced's
local pawn simulation using its own Niagara collision data channel.
The swimmer emits short clusters of rising air from the head and falling
spray from each hand. Both share `Swim/M_WaterDroplets`. A four-vertex
card expresses the projected silhouette of each drop. The material uses
UV0 X from 0 to 1 for spray and from 2 to 3 for the thin reflective shell
of a bubble. Each drop has its own drift, lifetime and radius. Air fades
before the surface. Hand spray also sends a local fluid impulse.

The paired hands make one splash per active surface catch. Drifting keeps
the current audible without a timed splash. A dive releases air at 33 cm
of depth and re-arms within 10 cm of the surface. The undercurrent fades
at entry and exit. Rock wakes reuse their sampled spline heights while
the contact geometry and waterline stay fixed.

### Underwater light

Each managed body retains Epic's underwater post process. At play time
the catchment binds the profile selected by its surface material. Clear
tarns and springs, lowland reaches and tannin-rich wetlands have different
extinction, ambient light, waterline colour and scattering. Runoff above
gauge 0.39 gradually increases turbidity through gauge 0.94. Profiles in
`ValeWaterOptics.cpp` are artistic settings. They do not model dissolved
material transport or simulate water chemistry.

`light.py` adapts the directional SubUV light function in Epic Water.
Its native graph projects the animated HDR caustics atlas. A second sample
blends between successive frames. The catchment calculates a refracted
sun direction and a local water tangent plane. The effect attenuates
direct illumination with depth, overcast skies, rain and suspended silt.
It fades out by 6.1 m depth and 14.7 m horizontal distance from the lens.
The sun's existing shadows cover the pattern under trees and stone.
This approximates focused sunlight without tracing each ripple.

The function runs only for a submerged camera with a movable sun. A
directional light tagged `Vale.Moon` or using another light function is
left alone. Surfacing restores the light and removes the pass. Pass
`-ValeNoCaustics` to isolate the directional contribution. The existing
Single Layer Water surface effect remains enabled on lake and tarn.

## Reusable assets

The following paths are relative to `/Game/Vale/Water`. The two independent
catchments in `Tests/L_WaterBasic` use the same seven actor roles. West has
a lip at (410, −120, 86) m and East at (1300, 1060, 59) m. East is rotated
90 degrees. Both reference the same 13 m fall mesh, river material and
buoyancy class. Rebuilding West leaves East's spline digest and actor set
unchanged. Reuse requires changing the survey and placing compatible bank
props. Lighting, terrain and biome seeding remain separate authoring tasks.

| Assets or actor | Examples | What to change |
|---|---|---|
| `MI_River`, `MI_Torrent`, `MI_Inlet` | Spill and Below on `Tests/L_Hydrology`, Fell Beck and Aster on `L_AsterVale` | Upstream-first knots, widths, speed, stage and depth |
| `MI_Lake`, `MI_Marsh`, `WW_Sheltered` | Pool and OxBow, Mere and Snipe Fen | Ring, stage, depth and surface style |
| `MI_Ocean`, `MI_Estuary`, `MI_Shelf`, `WW_Shelf` | Sound and Haven on `Tests/L_Shelf`, Weir on the alternate shelf in `check_profiles.py` | Island ring, offshore coverage and a river extension to sea level |
| `M_BrokenWater`, `SM_Cascade_*` | 13 m test spill and 16.3 m Seven Veils | Lip, pool and width. A new cross section produces a different cached mesh |
| `M_Suspended`, `SM_Silt_*` | Snipe Fen and the submerged pack bridge | Set the protected pocket's stage, extent, depth range and seed. Include the barrel profile beneath a crossing |
| `Riffles/M_StandingWater`, `Riffles/SM_Riffle_*` | Headwaters and steeper Aster tributaries | Use the same one-metre spline field and sculpted bed for full and selective passes |
| `Swim/M_RainContacts` | Ford and lake | Drive the interaction actor's rain and wind inputs between 0 and 1 |
| `Swim/M_CurrentLight` | Headwaters and Aster catchments | Keep one movable sun without an active light function. The runtime supplies the grade, direction, level and strength |
| `BP_Driftwood`, `SM_Driftwood`, `M_Driftwood` | Limb and Snag, Alder, Birch and Drift | Position, release height and heading. The Electric Dreams visual is optional |
| `M_SurfaceTouch`, `Swim/M_WetMargin`, `AValeWaterInteractions` | Headwaters boulders and the Millrace root bank | Tag new stone and wood meshes, expose the gauge and weather inputs |
| `Swim/M_SilverBream`, `Swim/M_WaterDroplets`, `Swim/S_Undercurrent` | Headwaters dive and the Mere | The viewport binds the active character. The swim actor reads local depth and current |

### Drowned masonry

The independent [bed treatment](deposits.py) places a dark silt mark at
the lake floor, irregular patches of olive diatoms on the stones and
sparse calcium deposits. Only the tagged old crossing and perry mill get
component overrides. The underlying Hamlet finishes, Nanite data, copper
motifs, movable props and collision stay intact. The saved overrides
reference both derivative finishes and their texture directly.

See the [authoring guide](SCENE_AUTHORING.md#treat-the-submerged-masonry)
for the assembly calls, matching terrain inventory, saved study and
six paired camera comparisons. Run `test_deposits.py` with ordinary
Python for coverage and bed sampling tests. Setting `VALE_DXC` to an
installed dxc executable also checks the material expression as SM 6.6.

## Dependencies and checks

The game needs Water, WaterAdvanced, Niagara and ProceduralMeshComponent.
Authoring uses PythonScriptPlugin, EditorScriptingUtilities, GeometryScript,
and the project's native RuralExplorer module. WaterExtras is only used
by the optional sample inventory. The cook must include
`/Game/Vale/Water/Swim` for the separately loaded fish, droplets, filtered
sound, wet decal, rain contacts and directional caustics. Other production materials and simulation assets are hard
references in the authored level. Keep the fixture maps out of the game.
The engine configuration enables WaterAdvanced's default shallow water
subsystem with a 1600 cm grid and 256 cells on its long axis.

From the workspace root on Windows, run the following after compiling the
editor target. The rendering flag on the first pass is necessary to build
the fixture's collision.

```powershell
$engine = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine'
$python = Join-Path $engine 'Binaries\ThirdParty\Python3\3.13\Win64\python.exe'
$editor = Join-Path $engine 'Binaries\Win64\UnrealEditor-Cmd.exe'
$project = (Resolve-Path .\RuralAustralia\RuralAustralia.uproject).Path
$saved = Join-Path (Split-Path $project) 'Saved\ValeWater'
& $python -B .\RuralAustralia\Tools\Vale\Water\test_water.py -v
& $python -B .\RuralAustralia\Tools\Vale\Water\test_spill.py -v
& $python -B .\RuralAustralia\Tools\Vale\Water\test_riffles.py -v
& $python -B .\RuralAustralia\Tools\Vale\Water\test_talus.py -v
& $python -B .\RuralAustralia\Tools\Vale\Water\test_lakes.py -v
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\export_field.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_controls.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\scan_timber.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_cascades.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_optics.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_profiles.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_profiles.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\wet_margin.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_water.py -Render -Extra '-ValeWaterReuse -ValeWaterCoast'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_water.py -Extra '-ValeWaterRead -ValeWaterReuse -ValeWaterCoast'
& $editor $project /Game/Vale/Water/Tests/L_Hydrology -game -unattended -nosound -nosplash -nop4 -NoAssetRegistryCache -RenderOffscreen -windowed -ResX=1280 -ResY=720 -ForceRes -benchmark -fps=30 -seconds=61 -ValeWaterAudit -ValeWaterCapture -ValeWaterSwimTest -ValeWaterRunoffTest -ValeWaterSpawnTest -ValeWaterPixels -ValeSunBudget "-ExecCmds=Editor.AsyncAssetCompilationFinishAll" "-UserDir=$saved\Session" "-abslog=$saved\Capture.log"
$shots=Join-Path $saved 'Session\Saved\Screenshots\WindowsEditor'
$zone=(Get-ChildItem "$saved\Session\Saved\ValeWater" -Filter 'WaterZone*.csv' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
& $python -B .\RuralAustralia\Tools\Vale\Water\check_runtime.py "$saved\Capture.log" --frames $shots --capture $zone
& $python -B .\RuralAustralia\Tools\Vale\Water\check_rain.py "$saved\Capture.log" --fixture
.\RuralAustralia\Tools\Vale\Water\Measure-Sun.ps1 -Frames $shots
```

`test_spill.py` includes projection, bubble height, swept clearance and
masonry checks in ordinary Python. Set `VALE_DXC` to an installed DXC
compiler to also check all fourteen shader snippets against Shader Model 6.6.
The Unreal shader build and rendered game are separate checks.

After changing a detail shader, use these editor commands. The first
pair requires the exported `Saved/Vale/Aster.json`. It refreshes both
falls, rock wakes, the wet decal and the separate `L_Suspension` fixture.
Use `-ValeOnlySurface` or `-ValeOnlySuspension` to select one subset.
The subsequent pairs update breath and hand spray, underwater light,
rain contacts and standing crests. The first call in each pair backs up
any affected local assets before saving them. Each pass leaves the
production map untouched.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_detail.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_detail.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_spray.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_spray.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_diving.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_diving.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_rain.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\refresh_rain.py -Extra '-ValeWaterRead'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_riffle_fixture.py -Extra '-ValeRiffleMaterial'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_riffle_fixture.py -Extra '-ValeRiffleMaterial -ValeWaterRead'
```

`check_water.py` backs up the isolated level before replacement. It checks
idempotent placement, actual knot edits, gauge displacement, collision
sections, waves, materials, unchanged markers and reload equivalence. The
result is `Saved/ValeWater/Hydrology.json`. The optional reuse pass creates
two independent catchments on `L_WaterBasic`, 27 m apart in altitude and
rotated through 90 degrees. Both reference the same waterfall, river
material and floating limb. The pass rebuilds just one catchment and checks
both before and after reload, writing `Saved/ValeWater/WaterReuse.json`.
The optional coastal check creates an isolated `L_Shelf` with an island
and estuary and writes `Saved/ValeWater/WaterShelf.json`. These two levels
test native authoring, collision and serialization. Only `L_Hydrology`
includes a carved Landscape, lighting and the playable test.

`check_profiles.py` applies a spring, creek, tarn, pond and shelf to an
unsaved island, then restores the standard profiles. It verifies actor
identity, unchanged survey samples, material parameters and the physical
wave lists. The first run creates any missing profile assets. The read
pass checks them against `Saved/ValeWater/WaterProfiles.json` in a fresh
process. This test does not render the individual presets.

The runtime checker measures separate lake and stream trajectories, terrain
contact, rendered interaction targets and camera depth. The swim test binds
the current Game Animation Sample visual, sends W, C and Space through the
viewport and checks immersion, the underwater shoal and capsule restoration
on the bank. This input routine requires both fixture flags and the named
test level in a non-shipping game. Inspect the frames visually as well.
The runoff pass observes the same boulder cluster during a rise and a
44 cm recession. It checks the water plane read directly from the plugin
and the residual wet margin at two times after the rain stops.
The spawn test places a temporary Megascans rock after startup and assigns
a single component tag. It checks that a terrain provider and local wake
appear, then removes the actor and checks that the contact count returns
to its original value.

The [fixed-camera comparison](SCENE_AUTHORING.md#compare-the-two-fall-treatments)
uses the original `RunoffGrade` and `RunoffDetails` frames in
`Saved/ValeWater/Evidence`. Both runs passed the movement and contact
checks. The second showed a 24-pixel gap between streams on every measured
row of the 13 m spill and retained the five local Niagara plunge impulses.

## Aster Vale gameplay and terrain checks

After a Development compile, run a separate review label for each target.
The Preview pass needs the current staged game. Use the same `$python`
defined above.

```powershell
.\RuralAustralia\Tools\Vale\Review.ps1 -Label RiverEditor -Test '-ValeRiverCheck'
& $python -B .\RuralAustralia\Tools\Vale\Water\check_river.py .\RuralAustralia\Saved\Vale\Review\RiverEditor
.\RuralAustralia\Tools\Vale\Review.ps1 -Preview -Label RiverPreview -Test '-ValeRiverCheck' -Bounce
& $python -B .\RuralAustralia\Tools\Vale\Water\check_river.py .\RuralAustralia\Saved\Vale\Review\RiverPreview
& $python -B .\RuralAustralia\Tools\Vale\listen.py RiverPreview
```

The River proof also checks the offline mixer recording `Vale_Swim_01.wav`
from the shallows through the return to shore. The game log records stroke
phase, effort and depth for each swimmer cue. Use the separate Profile
proof for frame timing because screenshot readback stalls rendering.

This opt-in sequence runs only on `L_AsterVale` in Development. Use the
default review weather and time. The test seeks shallow footing by the
Millrace, walks the real player into the channel and measures free drift.
It moves the player between the river, lake, bank, rocks and plunge pool.
W, C and Space go through the viewport. The checks include separate
footstep impulses on WaterAdvanced's collision channel, the bound render
target, the visible ripple mesh, capsule size, dive depth, camera
immersion, shoal geometry and standing recovery. The logs are existing
bodies simulated by Epic buoyancy. The same close camera observes a rock
wake twice, 1.36 seconds apart. The test compares the live wake vertices
between observations. At each active rock it also samples a 6 × 5 grid in
units of the estimated radius, skipping solid or dry points. The resulting
`VALE_RIVER response` reports fractional changes in axial and lateral
speed, verifies faster and slower water, and checks that vertical velocity
and deep current remain unchanged. Check `Eddy_01`, `Eddy_02` and `Plunge` visually
for current, foam, occlusion and breakup. Geometry changes and different
frame hashes alone cannot establish visual quality.

The swim test also holds the stroke almost still for two views. A brief
time dilation lets the temporal history settle. The first hides only the
shoulder and heel trail. The second restores it. The game returns to its
previous clock rate before the dive. The test measures visible vertices
against fresh water queries, records the game-thread cost while swimming,
and requires the trail to have cleared during passive drift and a dive.
`Measure-Stroke.ps1` compares shoulder and heel highlights against a patch
of open water in the 79-degree third-person view. Small lighting and
reflection differences can remain between frames.

```powershell
& .\RuralAustralia\Tools\Vale\Water\Measure-Stroke.ps1 -Frames '.\RuralAustralia\Saved\Vale\Review\RiverPreview'
```

The DovetailWater editor run found 86 active vertices within 2.54 mm
of their design height and a 1.79 m wake. Across 88 frames the median
wake update took 0.098 ms and p95 was 0.138 ms on the game thread. The
two camera positions differed by 0.022 mm. The proportion of sampled
pixels brighter by over 6/255 rose to 7.48% around the shoulders and
11.33% around the heels, versus 0.40% in the open-water control. Neither
region added pixels over 220 in all channels.

Add `-ValeSiltCheck` to `-ValeRiverCheck` on a map containing the two
particle pockets. This records six extra images. Each pair looks through
the same underwater lens for 1.24 seconds. The check compares camera
depth to the native water query at the barrel, the fen and the plunge
pool. It also checks the actor's current elevation against its saved
datum and the catchment gauge. `check_river.py` detects this extension,
compares the camera positions and verifies that the two views of each
feature use the same resolution. `check_suspension.py --session` compares
the inspected meshes to the saved level report and the original particle
layout. The [scene guide](SCENE_AUTHORING.md#5-check-the-result-in-play)
shows both commands.

Check the result in `Saved/ValeWater/<label>.river.json`. The validator
reads the game log, the eight original PNG frames, the wake comparison
if present, and the mapped terrain samples. Use `--samples` and `--frames`
to point to a separate archive. It
rejects stale frames when the review contains a start timestamp. The sample
grid uses X from −600 through 600 cm in 100 cm increments and Y from
−600 through −300 cm in 75 cm increments. The runtime projects each point
to its WaterInfo pixel centre, filters to Landscape collision at least
49 cm below the nearest river, and compares its stage with the GPU
texture. The test requires 24 or more wet observations, 15 or more unique
centimetre heights, and no more than 10 percent masked, stagnant or
misaligned samples in any category. The stage tolerance is 18 cm. The
readback stalls rendering for a frame. Keep these runs out of performance
comparisons.

On Windows, `Measure-Wake.ps1` compares the two original screenshots in
three user-selected areas. It reads the 8-bit RGB pixels at a three-pixel
stride and reports the mean and root-mean-square luma differences between
the shots. Large changes can also come from other motion, such as a
character or moving reeds. Check both images and supply appropriate
rectangles for the active station and resolution. Each is left, top,
right, bottom with the final edges exclusive. The example uses station 2
at 1600 × 900 with a pebble bank, shallow foam at the root and open water
to the left of the player.

```powershell
$frames = '.\RuralAustralia\Saved\Vale\Review\RiverEditor\Saved\Screenshots\WindowsEditor'
.\RuralAustralia\Tools\Vale\Water\Measure-Wake.ps1 -Frames $frames -Stone 560,365,716,437 -Foam 820,500,1180,625 -Water 60,374,223,494
.\RuralAustralia\Tools\Vale\Water\Measure-Foam.ps1 -Frames $frames
.\RuralAustralia\Tools\Vale\Water\Measure-Fall.ps1 -Frame "$frames\Vale_River_Bank.png" -Box 824,328,860,401
```

`Measure-Foam.ps1` follows a diagonal strip at the foreground bank.
It counts the longest run of columns containing at least three contiguous
pale pixels. `Measure-Fall.ps1` looks for gaps between bright streams.
Both use adjustable luma and chroma limits. These are fixed-camera
appearance checks. Glints and pale stones can also meet the thresholds.

The `M_SurfaceTouch` graph uses the river velocity in UV0 to advect
Epic's foam texture over the local pressure arcs. A zero velocity gives
a clear footstep ring. The project single-layer profiles also set
refraction and fluid normal strength. To update those two scalars and
the wake graph, run `refresh_optics.py` without `-ValeWaterRead`. The
script backs up each generated package before replacing its settings.

The initial WaterInfo pass can see a coarse Landscape mip while the full
heightmaps stream in. This produced flat dry rectangles even through a
deep reach of the Millrace. At startup the interaction actor requests the
Landscape heightmaps within its WaterZone. It renews those requests every
eight seconds and invalidates WaterInfo when the textures finish loading.
Water, terrain, and locomotion then use the same local bed profile within
the resolution of the render target and Landscape collision.

For a suspected surface gap, add `-ValeWaterAudit -ValeWaterPixels` to an
isolated non-shipping game run. At 4.5 seconds the test reads the RGBA16f
WaterInfo buffer once. This stalls the render thread, so exclude it from
timings. Pass the resulting `Saved/ValeWater/WaterZone_0.csv` and the matching
survey JSON to `check_waterinfo.py`. The adjacent `.rgba16f` file is required.
Use `--probe 2 -4` for a query in metres, `--step 1` for all pixels, and
`--lift 0.2` when testing a stage 20 cm above datum. For `L_Hydrology`,
use the reloaded `Saved/ValeWater/Headwaters.json` survey and this 20 cm
lift. For the main map, use `Aster.json` from the same world build and
the initial `lift_cm` in the audit log converted to metres. The report separates
missing data, high or low surfaces, and dry patches of terrain. Islands and
partially submerged boulders can give valid dry readings inside a survey.
Use `--local --transect -180 -19 -193 8` to skip the full map scan and
measure the old submerged ridge in the Mere. A transect reports the number
of wet and missing pixels, maximum depth and largest signed bed step between
neighbouring pixels. A rock, ledge or abrupt embankment can produce a large
value, so compare the sampled coordinates with the visible terrain.
Use `--local --channels --bounds -504 -504 504 504` to sample each river
station in Aster Vale. The tool checks 25 points across each channel. A dry
centre can be a valid boulder. Review stations where the full width falls
below `--minimum`, which defaults to 0.08 m. These are candidates for a
blocked reach. WaterInfo records the top surface of registered terrain.
An overhang can hide a passage beneath it. The `wet_paths` section checks
the native texels within each surveyed ribbon. Starting from the central
half of the first section it follows wet pixels that share an edge and
meet the minimum depth. `connected` indicates whether this region reaches
the central half of the last section. The test treats every continuous run
of in-bounds stations separately. Connectivity describes rendered water
at the captured stage. It cannot establish discharge or navigable clearance.

Add `--clearance` to locate the shallowest point on the deepest continuous
route. The search takes the deepest remaining neighbour of the inlet's
connected region until it reaches the outlet. The smallest depth crossed
during that process is the limiting depth of the best path. On a
failed path the `below_minimum` record repeats this calculation across
all texels that encode a surface. Positive depth indicates a thin wet
sheet. Zero or negative depth indicates an exposed sill. A null record
means a route could not be established even when including dry samples.
WaterInfo can clamp elevations at the water's edge, so inspect the
terrain before deciding how deep to cut. Use `--minimum 0` for a
separate count of paths including thin wet sheets.
Run this on a low-stage gameplay capture for an actual dry
season reading. Subtracting a gauge offset from a different capture
only estimates the result, as WaterInfo can change at an exposed bank.
`check_reaches.py` runs this search on the entire reopened region. Its
`--surface-only` mode also works on `-ValeAerial -ValeWaterAudit -ValeWaterPixels`
without expecting a swimming camera sequence.

Add `--lakes` to check the seven expected river mouths against the three
native lake contours. The lake search starts with the deepest in-range
pixel and visits neighbours in descending order of available depth. A
mouth passes when each wet terminal sample used by the river proof can
reach this same basin on water within 12 cm of the expected stage.
The test includes both ends of Snipe Run. For another region, call
`Water.check_lakes.measure(grid, field, lift_m)` directly and supply
the desired (lake name, inlet or outlet, river name) tuples as `expected`.

The `flow` section checks rendered centreline velocities where the water
meets the minimum depth. WaterInfo stores stationary water as (0.5, 0.5)
and a neighbourhood without wet samples as (0, 0). The audit distinguishes
both and counts stationary sites inside a lake or sea. At moving sites
it compares the rendered direction to the downstream tangent and the
speed to the surveyed magnitude. `review` lists unexpected stillness,
absent vectors and directions more than 30° off that tangent. Each
`--probe X Y` also reports decoded world XY in m/s. If you override
`r.Water.MaxFlowVelocity`, supply its value divided by 100 through
`--max-flow`. The engine default is 1024 cm/s or 10.24 m/s.

Additional audit switches `-ValeWaterWidth=2048 -ValeWaterHeight=1024`
and `-ValeWaterMaskOffset=-200` allow separate experiments on the running
zone or material. These test overrides do not change saved assets.

The inventory script opens Epic's fluid, WaterExtras and caustic example
maps read-only and writes `Saved/ValeWater/WaterExamples.json`. The stock
surfaces, transitions, waves and buoyancy example stay unmodified. Use
`refresh=True` on a build only when deliberately regenerating the project
derivatives. Backups are under `Saved/ValeWater/Backups`.

Epic references include the [Water System](https://dev.epicgames.com/documentation/en-us/unreal-engine/water-system-in-unreal-engine),
[Water Body Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/water-body-actors-in-unreal-engine),
[Water Buoyancy Component](https://dev.epicgames.com/documentation/en-us/unreal-engine/water-buoyancy-component-in-unreal-engine)
and [Decal Materials](https://dev.epicgames.com/documentation/en-us/unreal-engine/decal-materials-in-unreal-engine).
The installed UE 5.9 Water and WaterAdvanced source and example packages
define the version-specific metadata, wave-cache notification, overlap
and shallow-water interfaces used here.
