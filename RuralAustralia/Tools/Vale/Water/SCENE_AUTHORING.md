# Author a reach in Aster Vale

Use this guide to change a river, inspect its water depth, place a rock,
or reuse a cascade. The [module reference](README.md) lists all styles,
assets, engine dependencies and test commands. The native water actors in
`L_AsterVale` define what the game queries. The source survey in
[basin.py](../basin.py) defines what the next regional rebuild writes.

## 1. Locate a reach

The survey uses metres. Positive X points north and positive Y points east.
A river station has six numbers in downstream order.

```python
# Near the ford on River_Aster
x, y, stage, full_width, nominal_depth, speed = (-27., -4., 6.81, 10.1, .65, 1.55)
```

Stage is the water plane above the world datum. Speed is in m/s.
Keep stage level or descending along each reach. The water mask reports
negative distance inside the surveyed ribbon and positive outside. Near
a bridge or boulder a wet XY footprint can still have exposed ground.

To inspect the survey from the workspace root on Windows, run the commands
below after compiling the editor target. The first command creates a new
unsaved world and samples the actual Water splines at one-metre spacing.
The second command queries that export with ordinary Python.

```powershell
$python = Join-Path $env:USERPROFILE 'Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe'
$water = '.\RuralAustralia\Tools\Vale\Water'
$saved = '.\RuralAustralia\Saved\ValeWater'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\export_field.py
& $python -B "$water\field.py" "$saved\Aster.json" --point 0 -4 --point -27 -4 --point -177 -23
```

Use `Saved/Vale/Aster.json` instead for the snapshot that
[assemble.py](../assemble.py) writes from the loaded region. To query it
in a habitat or placement script with `Tools/Vale` on `sys.path`, use
the following pattern.

```python
from Water.field import HydroField

field = HydroField.load("RuralAustralia/Saved/Vale/Aster.json")
distance, level = field(-27., -4.)
flow = field.channel(-27., -4.)
if flow is not None:
    print(flow.name, flow.width, flow.depth, flow.speed, flow.velocity)
```

At the ford this returns `River_Aster`, 10.1 m width, 0.65 m nominal depth,
1.55 m/s speed and velocity approximately (−1.549, −0.057, −0.026) m/s.
Use `level - terrain.ground(x, y)` for terrain depth in a placement rule.
The channel lookup returns `None` away from river flow, including on lakes.
Use the callable field for the lake's bank and stage. Beyond its 56 m
default band the field deliberately returns a saturated distance.

### Measured locations

The following readings came from the Aster export with 2,495 sampled
segments and the `RiverLive` editor game WaterInfo capture at gauge 0.38.
The table rounds to centimetres. The rendered column uses the nearest
27.34 cm GPU texel. It includes the registered bed and stone surfaces.

| Location | X, Y (m) | Signed bank (m) | Survey stage (m) | Speed (m/s) | Rendered depth (m) |
|---|---|---:|---:|---:|---:|
| Millrace | 0, −4 | −3.04 | 7.21 | 1.16 | 1.27 |
| Ford | −27, −4 | −5.05 | 6.81 | 1.55 | 0.50 |
| Threadmill | 54, 4 | −2.62 | 8.14 | 1.40 | 0.89 |
| Seven Veils pool | 141, −17 | −7.98 | 11.79 | 1.51 | 3.15 |
| Mere | −177, −23 | −29.50 | 4.80 | — | 7.68 |
| Snipe Fen | −94, 98 | −13.78 | 5.15 | — | 1.40 |
| Glass Tarn | 334, −83 | −24.28 | 61.20 | — | 7.30 |

The ford's nominal depth and rendered depth differ by 15 cm here.
The Landscape determines footing. Always check actual play after a
crossing moves.

## 2. Change a native spline and retain the edit

The following editor Python exercise works on an unsaved Headwaters copy
in a separate commandlet. `check_controls.py` contains the complete test.
Run it with `.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_controls.py`.

```python
import unreal as u
from Water import check_water, vale_water as water

u.EditorLoadingAndSavingUtils.new_blank_map(False)
spec = check_water.fixture()
actors = water.build(**spec)
before = water.read_field(spec["region"], spacing=1.)
reach = actors["River_Spill"]
spline = reach.get_water_spline()
component = reach.get_water_body_component()
p = spline.get_location_at_spline_point(2, water.WORLD)
spline.set_location_at_spline_point(2, p + u.Vector(900., 0., 0.), water.WORLD, True)
component.set_river_width_at_spline_input_key(2, 595.)
component.set_river_depth_at_spline_input_key(2, 160.)
component.set_water_velocity_at_spline_input_key(2, 281.)
water.commit_body(reach)
edited = water.capture_controls(spec)
water.build(**edited)
after = water.read_field(spec["region"], spacing=1.)
print(after.changed_bounds(before, margin=36.))
```

Unreal setters take centimetres and cm/s. The returned `edited` dictionary
uses metres and m/s. `capture_controls` reads the named bodies' control
points, metadata and known surface styles without modifying the original
specification. It preserves the supplied fall and float records. Reposition
those explicitly if an endpoint or pool moves. The normal builder derives
tangents. Use `read_field` to snapshot exact native curve samples before
rebuilding a hand-tuned spline.

In the two-world test, station 2 moved 9 m along X. Width increased by
0.75 m, nominal depth by 0.30 m and speed by 0.40 m/s. The test serialized
the edited controls to JSON, rebuilt through the same actors, then
reinstated the original survey. Both final snapshots had no changed bounds.

| Editor fixture | Actors reused | Old station | Signed bank before → after |
|---|---:|---|---:|
| Headwaters, Spill | 10 | (−5, −82) m | −2.60 → +2.72 m |
| Shelf, Sound | 4 | (8, −3) m | −2.35 → +3.41 m |

For a lasting change, replace the corresponding input in `basin.hydrology()`
with the reviewed metre-space records. A transient editor edit is overwritten
by a subsequent source-driven rebuild. Keep the region and feature names
stable so that the generator updates the same actors. For the main region,
run the following once the input and any dependent placements agree.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script assemble.py -Render -Extra '-ValePass=water'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script assemble.py -Render -Extra '-ValePass=verify'
```

The water pass backs up the active level, updates the Water actors, carves
and merges the Landscape, regenerates dependent crossings and placements,
and supplies the union of old and new reaches to the biome bake. It saves
and reopens the level. The verify pass checks the serialized scene. For
a new region, use the complete assembly pass to populate every biome tile.

## 3. Place a rock or fallen tree

Use a static mesh whose bounds intersect the waterline. The whole-actor tag
`ValeWaterTerrain` opts all of its primitives into the WaterInfo depth pass.
For a mixed actor, add a component tag instead. Use `Vale_rock`,
`Vale_scree` or `Vale_fallen` only on the relevant geometry. A separate
forest canopy must stay out of the depth pass.

```python
# In an editor authoring script, keep any unrelated tags already on the mesh.
tags = [str(name) for name in part.get_editor_property("component_tags")]
part.set_editor_property("component_tags", list(dict.fromkeys([*tags, "Vale_rock"])))
```

The water interaction actor discovers tagged primitives on startup and
queues newly spawned actors and streamed levels for a deferred scan.
When adding a tagged mesh to an actor already in play, call **Refresh Bank
Actor** on the catchment's interaction actor after registering the component.
The local search uses a 17 m radius and caps itself at nine wakes and
twelve wet marks. Particle impulses stop beyond 6.9 m. The flow correction
uses the estimated waterline radius. See the [runtime model](README.md#landscape-and-runtime)
for its bounds. Epic's Water, Niagara and Chaos provide the water plane,
local fluid target and rigid-body motion. The foam ribbons, analytic eddies,
drying marks and airborne spray are visual or local approximations.

## 4. Add a fall, inlet or loose timber

Use one upper river ending at the lip and a separate lower river beginning
beneath the landing area. Carve enough room behind the pool for the entire
width of the falling water. Aster's `Seven Veils` falls from (149, −18, 28.1)
to (144, −17.5, 11.8) m over a 6.15 m width. The test drop spans 13 m
vertically and 6 m across. Both use `M_BrokenWater`, with a different
geometry cache for each cross section. A river flowing into a lake should
meet the lake's stage before extending into its interior. Use `check_coast.py`
for the equivalent ocean and estuary setup.

Supply `floats` records for freely drifting logs. Use the surface as the
nominal start height and set `release` for a small initial drop. The default
release is 12 cm. On the fixed-duration `RunoffGrade` fixture, the river limb
travelled 43.726 m horizontally and the sheltered log travelled 0.002 m.
During a 44 cm recession the local damp margin fell from +34 cm to +33.58 cm,
then +33.16 cm, while the actual water had already fallen to −10 cm.

The same test spawned an existing Megascans stone, then tagged its mesh.
Registered bank components rose from 10 to 11 and a new wake appeared at
the stone. Removing it restored the count to 10 and cleared that wake.
The test measured 94, 230 and 233 active foam vertices at high water,
after recession and while the marks dried. All 557 lay within 0.011 cm of
their target 2.8 cm above the local water. This comparison uses geometry
and native water queries. The material also breaks up the crest with moving
foam, so only part of each strip is visible at a time.

### Compare the two fall treatments

The fixed-duration `RunoffDetails` test reused the same camera, lighting,
channel and boulders after changing the sheets, moving mist and stray
spray. It passed the ten-frame check and reproduced both drift distances.
All 557 active wake vertices were within 0.010 cm of target across the
three observations. The gauge fell by 44 cm. The two independent readings
of the damp margin were unchanged.

In the original 1280 × 720 `Hydrology_Spill.png` frames a dark rock face
backs the middle of the fall. On a scan of 108 rows the number containing
a clear gap at least 24 pixels across rose from 72 to 108. The longest
continuous pale run per row averaged 38.93 pixels before and 20.99 after.
All 108 rows still contained illuminated water. This comparison checks
the view at the pool. Check the distant silhouette separately from the bank.

```powershell
foreach ($run in 'RunoffGrade','RunoffDetails') {
    & "$water\Measure-Fall.ps1" -Frame "$saved\Evidence\$run\Hydrology_Spill.png" -Box 473,280,778,388 -MinGap 24 -MinLuma 115 -MaxChroma 28
}
```

### The wake beyond the impact

The `M_BrokenWater` graph animates two spreading pressure fronts on the
existing 61 × 36 impact grid. Local coordinates in UV0 retain metre scale
when the waterfall moves or rotates. The same phase drives both vertex
height and broken highlights. The two crests have wavelengths of 1.82 and
1.25 m and travel downstream at 2.91 and 2.52 m/s, including the local
current. This visual disturbance leaves collision and swimming unchanged.
The treatment uses the existing material draw and sampled foam.

To edit it, change `PRESSURE_FRONT` in `water_shaders.py`. The across-stream
centre, half-width and downstream limits in `spill.PRESSURE` feed both
shader stages and the survey. `-ValePressureOnly` backs up and replaces
only the generated material. Existing cascade meshes must be present.

```powershell
$run = '.\RuralAustralia\Tools\Vale\Run.ps1'
& $run -Script Water\refresh_cascades.py -Label Impact -Extra '-ValePressureOnly'
& $run -Script Water\refresh_cascades.py -Label ReadImpact -Extra '-ValeWaterRead'
$review = '.\RuralAustralia\Saved\Vale\Review'
$csv = Get-ChildItem "$review\Underwater\Saved\ValeWater" -Filter 'WaterZone*.csv' | Select-Object -First 1
& $python -B "$water\check_suspension.py" --pressure --capture $csv.FullName --session "$review\Underwater"
& "$water\Measure-Rain.ps1" -Pressure -Frames "$review\Underwater\Saved\Screenshots\WindowsEditor"
```

For this check use a regional `-ValeRiverCheck -ValeWaterPixels -ValeSiltCheck`
run. Supply `--lift` in metres away from nominal stage. The survey
checks the complete horizontal bounds of every potentially affected
quad, including a 1 cm texture-coordinate allowance. Projected onto
the DovetailWater capture, all 564 quads cleared the bed across 292
WaterInfo pixels. The shallowest projected depth at the minimum gauge
was 1.53 m. The greatest difference between pool and local level was
3.14 cm. The pressure image mask samples 6,642 pixels flanking the
swimmer in Plunge at 1600 × 900. Existing spray and reflected light
contribute to its brightness. Inspect motion separately at the pool
and from the bank at Land 04.

The matched editor game frames `DovetailWater` and `SpindriftWater`
showed local contrast rising from 21.12 to 22.47, with lateral glints
covering 35.37% then 36.90% of the mask. Near-white pixels stayed below
0.45%. The new capture also passed the 564-quad wetness check. The
minimum measured dive-lane depth was 2.21 m. No elevated or submerged
WaterInfo dilation appeared among the 357 texels around the launch shelf.

### Sheltered pockets and rising air

The optional editor pass takes the same terrain object as the regional
assembly. It plans local coordinates in metres and verifies the actor
transforms, materials, collision, shadow settings and draw distances.

```python
from Water import suspension

report = suspension.place(world, t)
# The caller backs up and saves the map and reloads it before this check.
assert suspension.inspect(reopened_world, t) == report
```

For another lake, pass the same `region` and `pockets` arguments to both
calls. Anchor each pocket at the actual lake stage. This example for
the fen uses the reeds' sheltered side, with the camera looking along X.

```python
from Water.suspension import Pocket
fen = Pocket("Snipe", (-93.5, 91.25, 5.15), -24., (5., 3.64), (.39, .79), 112, 863)
```

The radii describe a horizontal ellipse. Depth is the positive distance
below the water plane. The final two integers are count and seed.
The pack bridge adds `arch=(spring_z, radius, barrel_width)` using the
dimensions from `oldspan.py`. Local X follows the road. The stationary
water test rejects a live channel, wrong stage or nearby shore. The
terrain test covers the swept footprint and a 2 cm height tolerance.
A change to the default 60 cm gauge span or to the sheltered wave asset
requires revisiting the envelope in `suspension.py`.

The isolated `Tests/L_Suspension` install produced the same 352 and
224 triangles on both calls. A fresh commandlet reopened the level and
verified both links to `M_Suspended`. The table gives conservative swept
clearances against the `RiverGrade` GPU readback, covering all phases,
the default −22 to +38 cm gauge and the lake's 16 cm wave allowance.
The fall has no Gerstner displacement. Its values use the local river
plane at the landing.

| Site | Flecks or bubbles | Wet texels | Above bed | Below surface |
|---|---:|---:|---:|---:|
| Pack bridge | 176 | 597 | 2.98 m | 2.67 m |
| Snipe Fen | 112 | 520 | 0.31 m | 0.15 m |
| Seven Veils | 159 | 106 | 0.55 m | 0.07 m |

Fifty flecks are beneath the barrel. The minimum separation from the
5,424 triangle bounds on that vault and both piers was 11 cm. Both
sheltered pockets had zero current on WaterInfo. The first air placement
put 50 of 159 bubble centres under registered rock or ground at birth.
Concentrating them just downstream of the standing wave cleared the
entire sweep. The smaller Headwaters fixture also cleared its low-stage
bed by 28 cm and its surface by 8 cm. Recheck after moving a ledge,
shifting a channel or changing the terrain.

### Short standing waves on a shoal

Run this pass after sampling the live spline at one-metre spacing and
computing the channel bed. The terrain object supplies `water`, `half`
and `ground(x, y)`, the same interface used for the regional bake.

```python
from Water import riffles

# Install a region or reconcile the whole region against a new survey.
installed = riffles.place(world, t)
print(installed["updates"], installed["max_visible_triangles"])

# Alternatively, after changing a spline, recompute t and local bounds.
changed = t.water.changed_bounds(before, margin=2.)
if changed is not None:
    updates = riffles.place(world, t, bounds=changed)

# The map owner saves and reopens the scene. The optional JSON is for
# comparison with an independent rendered gameplay capture.
report = riffles.inspect(reopened_world, t, samples=SAVED/"Riffles.samples.json")
```

Site selection uses the ratio of local speed to shallow gravity-wave
speed, favours contracting channels and keeps peaks at least 22 m
apart. A candidate needs at least 3.6% downhill grade and 1.52 m/s
flow by default. Change these thresholds with `riffles.Profile`. For
example `Profile(grade=.022, speed=1.44, separation=14.)` suits the
smaller Headwaters test. Use the same profile when verifying a map.
An optional `streams=("River_Aster",)` restricts the entire profile
to one stream. Keep this consistent across selective passes.

Registered river rocks sometimes fill a channel that looks open on the
bare Landscape. Add optional `rock_chutes` to the terrain survey as a
sequence of (X, Y, radius) triples in metres. The selector leaves the
current and the rock wakes active in those pockets, while placing the
standing crests on nearby exposed water. The regional survey derives its
chutes from the fitted scours in `basin.SCOURS`. Include the changed
scour in the selective edit bounds whenever you change this list.

For example, the first incision at Fell Beck shifted a crest onto an
outcrop near (236.32, −46.71) m. The registered bed was 93 cm above
the Landscape at the selected point. A dry-stage capture found that
408 of that crest's 440 tested vertices lay over exposed rock. Reserving
the 4.2 m chute returned the crest to (226.36, −41.99) m on the next
open shelf. Replaying all 727 vertices of this candidate against the
same capture gave a minimum nominal depth of 39.83 cm.

The initial call installs the whole region. A bounded pass includes the
neighbouring peaks that might now win or lose a site. Every unchanged
mesh and actor can be reused. A moved or obsolete generated actor is
updated or retired within this area. Unexpected changes outside fail
before the map is modified. Old mesh packages may still be referenced
by other levels and are left in place. Use a full pass for changes to
the selection profile or the shared material.

Each crest uses one unshadowed mesh section, with a different windward
edge, flow speed, breakup and taper on each strand. The planner uses
the adaptive vertices of the real Water spline to reproduce the
triangulated WaterInfo surface. A simple nearest-station offset can
miss this surface by several centimetres on a tight bend. Use the
GPU audit to check alignment after placing rocks, particularly if
changing the WaterZone range, gauge amplitude or texture precision.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_riffle_fixture.py -Render -Extra '-ValeRifflePair'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Water\check_riffle_fixture.py -Extra '-ValeRifflePair -ValeWaterRead'
& "$water\RiffleViews.ps1" -Label Shoals
& "$water\Measure-Riffles.ps1" -Label Shoals
```

The paired test backs up and rebuilds two private maps. It places
the same camera over the same sculpted reach with and without the
detail meshes. It also moves one knot 9 m east and restores it while
tracking the same downstream actor. The view script takes a screenshot,
then allows time to run for six seconds to capture WaterInfo and frame
timings. WaterInfo readback briefly stalls the renderer, so use a separate
game profile to evaluate performance. The control image can reveal
features already present in the base Water material.

In the `Shoal` reference run, the paired build produced three sites
and 3,994 triangles. A repeat left all three unchanged. Moving the knot
replaced one patch near (−5.57, −82.98) m with a new one at (4.87, −79.53) m.
The original mesh was reused when the knot returned. Both saved levels
passed inspection again in a separate process. Their 1,024 × 2,048
WaterInfo buffers were byte-identical. All 1,389 checked vertices were
over flowing water, with 1.15 cm p95 and 1.46 cm maximum error against
bilinear stage. The shallowest reading was 35.71 cm above the bed.

The 1,536 × 864 view projected 591 samples from its nearest patch.
Of those, 39.6% brightened by more than 6/255. No sample exceeded 224
in all three colour channels. GPU medians were 3.317 ms for the bare
reach and 3.464 ms with crests. The respective p95 readings were 3.822
and 3.854 ms. These are separate short runs of the whole fixture.

When checking a gameplay region, use the matching `Riffles.samples.json`
and `Region.json` saved by the level verification. Pass an optional
`--lift` in metres if the gauge was away from datum when the game
captured the water texture.

```powershell
$region = '.\RuralAustralia\Saved\Vale'
& $python -B "$water\check_riffles.py" --samples "$region\Riffles.samples.json" --region "$region\Region.json" --capture $zone --report "$saved\RiverStudy.Riffles.json"
```

### Springs at a channel head

Use the first two measured Water stations to orient both the rock and its
flow. The origin is the centre of station zero. Positive `u` follows the
river, `v` points right and `h` measures height above the nominal water level
at the origin. Lengths and positions are in metres. The level at a point
farther downstream changes with the local grade.

```python
from Water import springs

# These calls also work outside the editor with a saved HydroField.
s = springs.socket(t, "Greywash")
print(s.origin, s.axis, s.right, s.yaw, s.lip, s.impact)
right_jamb = s.xyz(s.lip_u, s.half_open, s.head)
station, cross = s.uv(*right_jamb[:2])
print(station, cross, s.level(s.impact_u))
heads = springs.sockets(t)

# In the editor, after installing the native rivers and carving the bed.
springs.install(world, t)
# A later local edit can restrict updates to the affected river.
springs.install(world, t, names=("Greywash",))

# Save and reopen the region through its owner. Include this report with
# the scene and keep the sample file alongside the rest of the survey.
report["springs"] = springs.inspect(reopened_world, t, samples=SAVED/"Springs.samples.json")
```

Keep a solid rock backing for the first 55 cm upstream of the lip. The
water fades into this backing. Along the first 55 cm downstream allow at
least `s.half_open` on each side and headroom for the full gauge shift
from −22 to +38 cm. Place the lower support under the bent stream, with
increasing clearance downstream. Keep the receiving channel open. Include
the bed and contact rocks in the WaterInfo terrain pass. A roof or overhead
arch must stay out of that pass or it can erase the water beneath.

| Spring | Station zero in metres | Lip upstream | Height above datum | Nominal impact downstream | Aperture half-width |
|---|---|---:|---:|---:|---:|
| Greywash | (159, −325, 74) | 0.64 m | 0.80 m | 0.71 m | 0.57 m |
| Snowmelt | (469, −136, 105) | 0.91 m | 1.26 m | 0.89 m | 0.89 m |

Each source uses a single movable, non-colliding section with the existing
`M_BrokenWater` material. At this scale the two contain 6,860 triangles
in total and cull beyond 132 m. Three broader streams and four thin
threads each follow a gravity arc. Their endpoints intersect the native
river triangles. Flight time sets the texture speed. The animated foam
and short returning beads share the draw. The material depicts the falling
water. The underlying Epic river provides the playable depth, current and
buoyancy. No additional fluid solver runs at the sources.

To retarget the treatment, supply the same dictionary of short river
names to `profiles=` in `sockets`, `install` and `inspect`. Each
`springs.Profile(lip_u, head, impact_u, width, half_open)` requires a
negative lip position, positive fall and positive landing distance.
Plan the geology from these new sockets. A selective update fails if
an unselected jet also needs rebaking. The meshes use content-derived
names so older saved maps can retain the previous geometry.

The reach audit checks the reopened plan against `Springs.samples.json`
when the region declares springs. For each of the 56 trajectory columns
per source it checks the static landing and projects 24 phases of material
displacement onto the local receiving plane. It also checks the active
foam vertices. All must land on wet texels with downstream current,
stay wet after the full projected recession and match the bilinear surface
within 8 cm. The time samples reconstruct material motion on the CPU.
Inspect the matching Gorge views 02 and 10 for clipping or an exposed lip.
To check only the contacts on a capture at nominal stage, run the following
command. Supply `--lift` in metres for a different gauge.

```powershell
& $python -B "$water\check_springs.py" --samples "$region\Springs.samples.json" --region "$region\Region.json" --capture $zone
```

Keep the `WaterZone_*.springs.csv` exported by `-ValeWaterPixels` beside
the WaterInfo CSV and binary texture. The development capture validates
the material shader map, translucent blend, vertex displacement, single
section and LOD before exporting positions, UVs and vertex colours.
Only the two private source meshes keep those small CPU buffers. Replay
matches the rendered vertex ordering back to the authored recipe and
checks the actual component transforms at the captured gauge. The 31
gauges in the report project that static bed in 2 cm steps from −22 to
+38 cm. A single capture observes one gauge directly.

Use `--runtime` for a separately archived spring CSV. To forecast against
a previous WaterInfo surface before launching a game, supply
`--baked-only` instead. Keep this distinction in the evidence. A forecast
cannot establish that the game loaded the material or LOD data.

When the saved survey also declares `cleft`, the reach check projects
each upstream root row against the triangles in the headwall recipe.
The geometry must match the verified instance transforms and the rear
face limits. Each jet begins 55 cm inside the socket and the first row
has no opacity or displacement. A gap or a covered outlet fails the test.
The two sources add 3,472 probes across 56 columns and 31 gauges. Look for
`least_overlap` and `least_opening` in the `throats` report to find the
limiting column, lift and world coordinates. Use the same rock recipe
and Water survey revision when auditing an archived capture.

### Looking into entrained air at an overfall

The optional aeration pass fills a portion of the plunge below the
landing jets. The existing falling ribbons, spray and individual rising
bubbles stay in place. The additional section has no collision, light
occlusion, shadow, CPU animation or influence on current. It follows
the same gauge as the cascade. Enable it only on a fall configured with
`entrainment=True` and a deep, open pool.

```python
from Water import plume

falls = basin.hydrology()["falls"]
plume.install(world, t, falls)
# Run after the caller has saved and reopened the map.
report["aeration"] = plume.inspect(reopened_world, t, falls)
```

In the regional assembly use `-WithAeration` during the full pass or
`-ValePass=plume` for an existing map. The site key follows the fitted
geometry. Keep an older mesh when a different map still references it.
Use `-RefreshPlume` to rewrite the project material after a shader change.
To test the same placement without the game map, run the following two
NullRHI commandlets with the current `AsterSupport.json` and its matching
binary survey.

```powershell
$run = '.\RuralAustralia\Tools\Vale\Run.ps1'
& $run -Script Water\refresh_plume.py -Label WriteAir -Extra '-ValeAirGeometry -RefreshPlume'
& $run -Script Water\refresh_plume.py -Label ReadAir -Extra '-ValeAirGeometry -ValeWaterRead'
```

The planning pass offsets a soft volume from each selected stream in
the direction of travel. At Seven Veils, nine volumes share 1,512
triangles in one mesh section and reach a maximum depth of 1.46 m.
The low polygon shells bound pixel coverage. A material ray integral
clips to the visible bed or swimmer and blends downward turbulence into
a slower upward return. The volume fades out above water and at distance.
The existing rising bubbles remain visible independently.

The depth check in `check_reaches.py` intersects each covered WaterInfo
texel rectangle with the complete underwater volume. It requires a
minimum 8 cm of bed clearance at the lowest gauge and 2.5 cm of cover.
The prior Spindrift and DaleDry captures projected 90/90 submerged
chords with at least 50 cm of bed clearance and 10 cm of cover. Repeat
the check when moving a boulder, a jet or a bank.

When the first plunge has a matching gauged volume,
`-ValeRiverCheck -ValeSunBudget` appends four close exposures at 2.55 m
from impact, with the camera 86 cm below the measured surface. The
sequence turns the volume off, on, on and off while leaving sunlight
refraction active. `check_river.py` verifies the toggles, positions and
whole-frame GPU medians. `Measure-Sun.ps1` compares the cloud to a
second region near the bottom of the same view. Inspect both pairs for
detached shapes, opaque white patches and changing overall exposure.

### Fitting the submerged shelf

The last metre of the receiving channel at Seven Veils climbs to the
upper stream. Ending its spline too early can leave a low WaterInfo
sample beneath the lowest edge of the scarp. The water mesh can then
descend vertically beside a rock. Check the cap normal as well as the
position of its centre. At (147.988, −19.301) m, the inlet at
(148.10, −17.91) m still missed a wet sample, though its centre lay
in the lower pool. The two missed texels projected onto a visible
strip near horizontal pixels 615 and 650 in a 1,600 × 900
`River_Silt_Air` frame.

The adjacent rock is a separate issue. The bed rises by 19 m over a
single Landscape quad. Use the same rock pass as the other valley
strata to seat the submerged debris and register its actual relief.

```python
from Water import talus
import strata

# Run after retiring the previous Strata groups.
groups.update(strata.groups(world, talus.placements(t), name="Scarp",
                            visible=420., water=True))
# After the shared stone finish, save and reopen the region.
report["talus"] = talus.inspect(reopened_world, t)
```

The inspector checks the source package paths, mesh bounds, collision,
tags and all eight transformed corners per instance. A second survey
samples the cut bases against the lower of the two possible Landscape
triangulations. The lowest design stage is 22 cm below datum. The
horizontal clearance tests use enclosing boxes, covering 820 landing
points and a 2.64 m-wide central swim lane. The original pocket had
159 bubble envelopes. The current Seven Veils survey adds eight trains
of fine bubbles beneath the inner jets. Set `entrainment=True` on a fall
only after checking its plunge pool. At Seven Veils this also fits two
waterline shoulders and an embedded toe. Rebuild both the water and
geology. The two treatments generate separate cached cascade meshes.
Earlier survey reports retain their original placements in the audit.
Allow enough draw distance to cover the WaterInfo depth capture as
well as the player's camera. Its origin lies at the zone centre over
200 m away in this region. A 420 m cutoff allows for distance scaling.
The gameplay report checks for submerged relief at least 10 cm above
both Landscape triangulations and more than 138 cm of water over
the lane. In the unmodified `RillWater` control, none of the new scan
boxes held such relief and all 220 lane samples were at least 2.22 m deep.
Check the rendered `Silt_Air` camera again after any changes. Bounding
boxes cannot determine the visible silhouette of a scan.

### Treat the submerged masonry

The late-summer crossing and the abandoned mill share two stone finishes
with Weirfold. After both `oldspan.install` and `presshouse.install`,
`deposits.install` overrides just the stone slots on designated components.
Run it again when rebuilding either group on a map containing both. The
placements, collision geometry, arch clearances and dry toll markers remain
unchanged. Use the same `t` as the structural placement pass.

```python
from Water import deposits

coating = deposits.install(world, t)
# After saving and reopening the region
assert deposits.inspect(world, t) == coating
```

The mud boundary follows the surveyed bed. Green diatom patches and pale
mineral deposits share a 256 × 256 linear texture with a 16-bit bed height
field. The bed spans 128 m around the crossing. It is read at mip zero.
Two smaller, oblique projections of the pigment channels use ordinary mip
filtering. Wet gloss responds to the same stepped gauge as the lake.
The historical deposit line stays on the stone when water falls.
The texture costs about 341 KiB including all mips. The treatment adds
three texture reads to each affected finish and no extra mesh passes.

The derivative material names include a hash of the source finish, the
survey and the treatment code. An edit produces a new package. Existing
meshes and material packages stay untouched. Unexpected overrides or
changed structural mounts stop the pass before any materials are applied.

#### Compare the six studio views

Use the isolated `L_Deposits` level to inspect subtle pigment changes
without water fog or moving caustics. The build backs up any previous
copy of the study, saves it and reopens it. The next command verifies it
in a fresh process. The render uses full-detail fallback geometry on
transient components because a one-frame commandlet capture can miss
streamed Nanite clusters. The production components retain Nanite.

```powershell
$run = '.\RuralAustralia\Tools\Vale\Run.ps1'
& $run -Script Water\check_deposits.py -Label BuildStone -Extra '-ValeDepositsBuild'
& $run -Script Water\check_deposits.py -Label ReadStone
& $run -Script Water\check_deposits.py -Render -Label StudyStone -Extra '-ValeDepositsStudy -ValeDepositsFallback'
& "$water\Measure-Deposits.ps1" -Verify
```

The fixture reads the terrain from the Aster support inventory, falling
back to the current spline export if no inventory exists. Use a matching
inventory after terrain changes. The image pairs in
`Saved/ValeWater/Deposits/Raw` and `Film` use the Deep camera locations
and aim for 02, 04, 06, 08, 09 and 15 at 1280 × 720. SceneCapture2D
frames a narrower horizontal field than the 16:9 gameplay survey camera.
Check the full underwater result with the regional gameplay views as well.

The initial study inspected 43 kit actors and preserved the geometry and
collision signature after reload. It treated 35 rock and 23 gneiss slots
on 35 actors, leaving 38 slots untouched. Mean absolute brightness
change across 11 stone regions ranged from 4.48 to 12.66 out of 255.
The untouched bed and copper plaque measured 0.20 and 0.30 respectively.

For a gameplay comparison, point `Measure-Deposits.ps1` at two folders
of unedited Deep captures with `-OriginalFrames` and `-TreatedFrames`.
The tool maps the six sets of rectangles to the wider 16:9 player view.
In DaleBed and DovetailBed the trough changed by 5.29/255, the lintel
by 2.79 and the control bed by 1.31. Water, plant motion and sunlight
also vary. Only the fixed-light study accepts `-Verify`.

### Gravel at the Mere and Glass Tarn

`wrack.py` places short fans of pebbles, larger beach stones and an
occasional stranded branch on the two lake approaches. Install it once
in the existing Gravel pass, after retiring the old Gravel actors. The
pass uses six existing scanned meshes. They have no collision or shadows
and cull at 54 m. They do not enter the Water terrain capture.

```python
from Water import wrack

groups.update(wrack.install(world, t))

# After saving and reopening
report["wrack"] = wrack.inspect(world, t)
```

In `wrack.SHORES`, each origin and landing identifies the nearest station
on the named lake contour. For each run, give its offset along that
contour, half length, relative stone size and branch orientation (0 skips
the branch). The first two values are metres. The recipe follows each
new shoreline and finds the nominal stage on the actual terrain. Refit a
survey point after moving a lake more than 6 m from it. The landing, roads,
actual moored skiff, ropes and deck have protected areas. The support
check uses the lower of both possible triangles at each sample. The depth
check covers the complete projected bounds of each rotated scan.

Run `wrack.survey(t)` before authoring to see the margins. The Dovetail
terrain inventory projected 253 instances at the Mere and 141 at Glass
Tarn. Of those, 176 had centres within 5 cm of nominal stage. The greatest
bed depth across their footprints was 24.74 cm. The nearest projected
bounds stayed at least 1.64 m from the deck and 4.03 m from the skiff
envelope. The keel retained 0.918 m of low-water clearance. Use the
reopened inspection result for the active build. It verifies all source
bounds and every saved corner to 3 mm. Inspect Land 08 and 13 at eye level.

The `SpindriftHills` reload confirmed those counts and margins. To compare
the shore with an earlier editor game frame, use the matching terrain
inventory and reopened Region.json. The script projects the current
placements into the two 1600 × 900 cameras and compares 7 × 7 pixel
windows at their centres and 24 pixels above and below. Some centres
are hidden by foreground vegetation or stones. The samples can overlap.

```powershell
$review = '.\RuralAustralia\Saved\Vale\Review'
& "$water\Measure-Wrack.ps1" -OriginalFrames "$review\DovetailHills\Saved\Screenshots\WindowsEditor" -TreatedFrames "$review\SpindriftHills\Saved\Screenshots\WindowsEditor"
```

| Site | Projected centres | Luma change above / at / below |
|---|---:|---:|
| Mere | 234 | 4.06 / 15.71 / 2.98 |
| Glass Tarn | 141 | 3.62 / 6.94 / 1.97 |

## 5. Check the result in play

The single-command audit combines swimming, camera evidence, suspended
details, fall coverage, wet paths, flow and any authored crests. From the
workspace root, capture a Development preview and inspect it immediately.
Add `-Editor` to the first line for an editor game. Choose a new tag
if repeating the session.

```powershell
.\RuralAustralia\Tools\Vale\Proof.ps1 -Group Riverbed -Tag Valley
& $python -B "$water\check_reaches.py" '.\RuralAustralia\Saved\Vale\Review\ValleyWater' --lakes
```

The report appears in `Saved/ValeWater/ValleyWater.reaches.json`.
It rejects WaterInfo files from another run, derives the captured stage
from the game log and checks the actual sample dimensions. Packaged
captures can be replaced by a later session, so retain the CSV and
matching RGBA16F file with their timestamps. To check a previous build,
pass `--capture` for the CSV and `--survey` for its saved Aster, Region
and any Riffles.samples and Springs.samples JSON files with the corresponding tool revision.
Review flags identify dry outlets or vertical faces at a plunge pool.
Look at the image as well as the counts. A narrow thread diverted by a
rock may be intentional.

The `RillWater` reference run at datum covered 1,490 sections in six
rivers. All six had edge-connected paths at the 8 cm minimum. All
3,938 tested crest vertices were wet, with 4.50 cm p95 and 6.01 cm
maximum displacement from the sampled surface. Day two at 16:00
in `RillDry` lowered the surface by 6 cm. All 1,490 sections still
had an 8 cm opening at one or more points. The continuous search,
however, found just 5.46 cm at (234.121, −48.012) m in Fell Beck.
An opening in each section can occur on opposite sides of a bar.

The four incisions in the streambed and the matching crest exclusions
were checked together on Windows Preview `20261217-084501-833`. At
datum in `DaleWater` and at −12 cm in `DaleDry`, all six reaches had a
continuous wet path. All 377 terminal pixels remained connected to the
lakes, and all 3,938 crest samples were wet. At low water the limiting
paths in Fell Beck and Greywash were 13.73 cm and 9.78 cm deep. The
Seven Veils inlet showed zero elevated and zero submerged dilation.
The scarp registered 76 submerged relief pixels. The shallowest of 220
samples in its central lane was 2.09 m deep. These measurements predate
the extra shoulders, bubble trains and swimmer's trail.

The lake search uses the same terminal pixels as the river search.
In both runs, all 377 wet terminal pixels reached their respective
lake interiors. Depths below are the most restrictive route from any
of those pixels to the deepest part of that lake at datum. These are
static measurements of the rendered water and bed. The catchment
model supplies runoff and stage.

| Lake | River | Direction | Wet terminal pixels | Minimum route depth |
|---|---|---|---:|---:|
| Glass Tarn | Snowmelt | Into lake | 23 | 2.04 m |
| Glass Tarn | Fell Beck | From lake | 25 | 5.69 m |
| Snipe Fen | Snipe Run | From lake | 22 | 1.33 m |
| Mere | Snipe Run | Into lake | 34 | 3.54 m |
| Mere | Greywash | Into lake | 36 | 4.98 m |
| Mere | Aster | Into lake | 128 | 5.31 m |
| Mere | Low Water | From lake | 109 | 5.32 m |

For a dry-stage check after grading, choose day ten at 16:00 with
the default seed. The native simulation gives a gauge of 0.189 and
a 12 cm fall from datum. Verify the actual `lift_cm` in the session
log. The first audit requires an unbroken 8 cm route. The second
allows any positive depth and writes a separate file.

```powershell
.\RuralAustralia\Tools\Vale\Review.ps1 -Label LowStudy -Hour 16 -Test '-ValeDay=10 -ValeAerial -ValeWaterAudit -ValeWaterPixels'
$low = '.\RuralAustralia\Saved\Vale\Review\LowStudy'
& $python -B "$water\check_reaches.py" $low --surface-only --lakes
& $python -B "$water\check_reaches.py" $low --surface-only --lakes --minimum 0 --output "$saved\LowStudy.thin.json"
```

Run the following on a Development build. The optional pixel capture
requires a rendered game and briefly stalls the render thread.

```powershell
.\RuralAustralia\Tools\Vale\Review.ps1 -Label RiverStudy -Test '-ValeRiverCheck -ValeWaterPixels -ValeSiltCheck'
$session = '.\RuralAustralia\Saved\Vale\Review\RiverStudy'
& $python -B "$water\check_river.py" $session
$zone = (Get-ChildItem "$session\Saved\ValeWater" -Filter 'WaterZone*.csv' | Select-Object -First 1).FullName
& $python -B "$water\check_waterinfo.py" $zone "$saved\Aster.json" --local --probe 0 -4 --transect -180 -19 -193 8 --channels --bounds -504 -504 504 504
& $python -B "$water\check_suspension.py" --session $session --capture $zone --report "$saved\RiverStudy.Suspension.json"
```

The final command compares the simulated motion envelope with the
registered bed and water surface. It also checks the two mesh identifiers
against the placements in `Saved/Vale/Region.json` and the three mesh
identifiers in the camera log. Pass `--region` and `--stations` for another
matching snapshot. For the editor placement check alone, omit `--session`
and `--capture` and pass `--region` with the reopened scene report.

`RiverLive` passed all 17 gameplay checks. The four streamed Landscape
heightmaps reached full resolution at 1.25 game seconds. At the Millrace,
62 wet samples had 56 distinct ground heights. None was masked, stagnant
or outside the 18 cm stage tolerance. The median absolute GPU-to-collision
bed difference was 0.35 cm. The player produced three separate footstep
impulses and drifted 2.71 m hands-free. The underwater lens reached 2.13 m,
the shoal contained 12,204 vertices, and standing recovery restored the
94 cm half-height capsule. The plunge pool produced 15 Niagara impulses.

The same capture covered 1,489 stations on six rivers. At least 8 cm of
water covered 1,452 centre samples. All 1,317 moving vectors pointed
downstream. The remaining 135 wet centres sat in lake polygons. Each
reach's median direction error was under 0.44° and median speed error
under 0.011 m/s. Five of six reaches had an edge-connected path at this
depth. The exception was Fell Beck near (219.63, −40.90) m, where the bank
cluster left three consecutive shallow sections. A full-width depth check
and a connected-path check can catch different issues. Inspect both
`review` and `wet_paths` after editing a bank.

### After the bank and height corrections

The `RiverGrade` editor game passed all 17 checks after the next regional
bake. Scaling the scanned bank cluster at Fell Beck raised its shallowest
open section from 0.007 to 0.208 m. All six reaches had an edge-connected
wet path and all 1,489 sections had an opening of at least 8 cm. All 1,324
moving wet centre samples pointed downstream and 135 others were still
within lakes. On the Mere dive transect the largest step between successive
GPU samples decreased from 1.801 to 0.275 m. All 125 samples were wet.

The steepest centreline test used a 50.77% grade. A flat 62 cm ring missed
the water by up to 31.43 cm. Projection reduced this to 0.21 cm. Across
3,136 bank samples, accounting for the changing run at a bend reduced
root mean square vertical error from 0.554 to 0.107 cm. The 95th percentile
was 0.221 cm and the largest error was 1.298 cm. Forty-nine timed batches
of 64 game-thread water queries took 0.215 ms at the 95th percentile.

At the Millrace all 340 visible wake vertices were within 0.12 cm of
their intended offset. On 52 local current probes, changes parallel to
the flow ranged from −26% to +26%. The largest lateral correction was
11.25% of the original speed. A fixed camera pair measured mean absolute
luminance changes of 1.94 on the stone, 20.68 around the root wake and
15.86 in the open water on a 0–255 scale. Reflections, shadows, upscaling
and temporal filtering contribute to this visual difference.

### Packaged reference run

The first Win64 Development Preview, `20261217-031648-722`, passed the
17 checks in `BrookWater` before the new falls and suspended matter.
The same 62 bed probes passed, with a 1.63 cm maximum stage error. Four
wading impulses preceded 2.76 m of unassisted drift. The two river limbs
moved 3.74 and 3.42 m, the sheltered one 1.9 mm. The lens submerged 2.14 m.
At the Millrace nine obstacles drove 12 wet marks, and all 361 active
vertices were within 0.032 cm of target. The 95th percentile for each
batch of 64 water queries was 0.295 ms. The plunge produced 15 impulses.

Terrain, materials and placements can change under later bakes. Repeat the check
on a freshly staged Windows Preview using `-Preview`, a separate review
label and `-Test '-ValeRiverCheck -ValeSiltCheck'`. Inspect the eight
gameplay PNGs and three pairs of underwater frames as well as the validator
findings. Omit `-ValeSiltCheck` on regions without the three sites. Times
and trajectories can vary with frame rate.

### Packaged storm and underwater lighting

Win64 Development Preview `20261217-045111-815` was checked before the
new standing crests and directional rain treatment. The `ReedWater` run
passed all 62 wet bed probes, measured 2.80 m of free drift, 2.14 m of
lens immersion, a 94 cm standing capsule on recovery and 15 impulses from
the plunge pool. The pack bridge, fen and rising-air camera pairs used
the expected mesh and followed the gauge. The 288 suspended details and
159 bubbles all cleared the registered bed and waterline.

The sun comparison keeps the camera fixed. It takes two frames each
with the directional light pattern on and off, in off–on–on–off order.
The measurements below are from 96 sampled GPU frames per setting,
at a 1600 × 900 output. The image comparison samples 29,250 pixels per
site. Values show mean absolute brightness change on a scale of 0–255.
The base material, swimming, plant motion, lighting and temporal filters
still run. Differences of a few hundredths of a millisecond are within
normal frame variation.

| Site | GPU median off/on (ms) | GPU p95 off/on (ms) | Luma change off/on |
|---|---:|---:|---:|
| Mere | 5.050 / 5.082 | 5.879 / 5.824 | 1.835 / 7.695 |
| Seven Veils | 5.087 / 5.101 | 5.788 / 5.962 | 0.640 / 1.635 |

In `ReedRain`, all 32 storm windows recorded wet impacts. The system
placed 13,346 contacts, rejected 413 sheltered candidates and reached
a median of 243 live ripples. Peak counts were 271 rings and 105 crowns.
All contacts drained as rain stopped. The median of the per-window CPU
medians was 0.220 ms, with a maximum per-window p95 of 0.383 ms. The
timing covers the rain contact update, excluding GPU work.

```powershell
.\RuralAustralia\Tools\Vale\Review.ps1 -Label Underwater -Test '-ValeRiverCheck -ValeWaterPixels -ValeSiltCheck -ValeSunBudget'
.\RuralAustralia\Tools\Vale\Review.ps1 -Label Rain -Test '-ValeWeather -ValeWaterAudit'
$review = '.\RuralAustralia\Saved\Vale\Review'
& $python -B "$water\check_river.py" "$review\Underwater"
& $python -B "$water\check_rain.py" "$review\Rain\Game.log" --silt
& "$water\Measure-Sun.ps1" -Frames "$review\Underwater\Saved\Screenshots\WindowsEditor"
& "$water\Measure-Rain.ps1" -Frames "$review\Rain\Saved\Screenshots\WindowsEditor"
```

For `-Preview` runs, supply each review directory itself as `-Frames`.
The five fixed image regions in `Measure-Rain.ps1` compare colour,
glints and local contrast. Compare only reports with the same mask.
The current `ford_v2` mask clears the open and closed gate. A weather
change also alters sky brightness and reflections. Use the contact
counts, material readbacks and rendered frames together. Older storm
logs predate the material readback, so omit `--silt` when revisiting them.

The editor game comparison below uses the same 1600 × 900 ford camera
and `ford_v2` mask before and after the runoff adjustment. Green excess
is the green channel minus the mean of red and blue. Contrast is the
root mean square difference between each pixel and the mean of its
neighbours three pixels above and below it. Both use a scale of 0–255.

| Frame | DovetailRain RGB | SpindriftRain RGB | Green excess before / after | Contrast before / after |
|---|---|---|---:|---:|
| 01, dry | 89, 120, 96 | 89, 120, 96 | 27.46 / 27.51 | 6.63 / 6.55 |
| 02, first rain | 102, 147, 140 | 102, 147, 140 | 26.50 / 26.19 | 5.46 / 6.88 |
| 03, ford closed | 146, 173, 157 | 139, 140, 128 | 21.74 / 6.23 | 5.55 / 7.69 |
| 04, high water | 153, 177, 160 | 144, 139, 127 | 21.05 / 3.62 | 5.01 / 7.31 |
| 05, crest | 154, 179, 161 | 146, 141, 129 | 20.97 / 3.49 | 5.68 / 7.52 |

In `SpindriftRain`, all 32 storm windows recorded contacts. Rain placed
13,346 impacts and rejected 414 sheltered positions. The last ring
drained after the storm. Median contact update time was 0.249 ms across
the windows, with a worst window p95 of 0.501 ms. The River material's
measured red, green and blue extinction lengths went from 175, 321 and
287 cm to 129, 122 and 113 cm at the crest and recovered to within
0.3 cm of the initial values. These figures describe a rendered material
profile. The water carries no simulated mass of sediment.

The `WetArc` test replaced bright circular rings with dimmer broken
arcs. Compare the same camera at the same instant in the 1280 × 720
`Hydrology_Peak.png` frames. With 103,086 samples below the rock tips,
the fraction brighter than 220 in all channels fell from 0.644% to
zero. The same 1,193 contacts were placed in three storm windows.
The fixture also exercised 132 simultaneous wave-following contacts,
57 sheltered rejections, and removal of the final rings after rain.

```powershell
foreach ($run in 'RainTest','WetArc') {
    & "$water\Measure-Rain.ps1" -Frames "$saved\Session$run\Saved\Screenshots\WindowsEditor" -Headwaters -Stride 2
}
```
