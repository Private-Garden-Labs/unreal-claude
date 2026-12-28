# Weirfold

The hamlet kit builds a small river settlement in the open Unreal editor world. Generated meshes, local finishes, study assets and clothing belong under `/Game/Vale/Hamlet` in the private Content repository. The public source contains deterministic recipes. The game uses cooked assets, so players do not need Python, a network connection or Unreal Editor.

## Place a site

Add the project's `Tools/Vale` directory to the editor Python search path. The regional assembly does this already. The caller owns the terrain, map backup, save and verification. Every coordinate here is in metres. Convert the final actor transform to centimetres only at the Unreal boundary.

```python
from Hamlet import weirfold

sites = [
    dict(name="Threadmill", kind="mill", x=55., y=12.45, z=8.77, yaw=0., water=-.61),
    dict(name="Millers Row", kind="cottage", x=65., y=27., z=10.31, yaw=15.),
]
actors = weirfold.build(world, sites, existing_only=True)
```

The stable identity is the case-insensitive site name. Repeating the call replaces actors with the matching site and kit tags. Passing just one existing site updates that building alone. Omitted sites, authored scenery, unrelated actors and packages remain in place. Retain the old name during a relocation. An intentionally renamed site is a new plot.

`existing_only=True` requires all referenced meshes to be installed. It fails before placement on a missing asset. Omit it for a first generation. The builder caches the assembly schedule, collision flags and lamp coordinates per variant. Cache entries contain no world actors, Unreal asset references or vertex buffers. Multiple sites share one stock of meshes. An explicit refresh rebuilds those recipes.

The pivot is the footprint center at finished grade. The entrance faces local −X. Yaw is in Unreal degrees. A positive 90° turn faces −Y. Casement components use their sill center as the pivot, +Y outward and +X along the facade. The wheel has its own moving pivot. Table dimensions are full lengths along the two local axes, before rotation.

| Kind | X × Y in m | Main ridge in m | Details |
|---|---|---|---|
| mill | 8 × 10.8 | 9.293 | Boarded loft over stone, sack hoist, hopper, wheel, stairs and service platform |
| farm | 7.6 × 10.4 | 6.968 | Limewash, timber bracing, gabled porch, spinning wheel, wash line and loaded root barrow |
| cottage | 6.4 × 8.4 | 6.782 | Door hood, flowering sills, red oxide shutters and hearth |
| keeper | 6.8 × 7.6 | 7.050 | Weatherboards, covered veranda, drying net and ledger |
| cabin | 6.4 × 8.4 | 6.372 | Vertically battened cabin, deck and herb box |
| upland | 6.4 × 8.4 | 6.423 | Steep stone shepherd's house and bare casements |
| well | 3.4 × 3.4 | 2.904 | Mortared curb, crank, wound rope and pails |
| market | 4.2 × 7.6 | 3.842 | Pass-through exchange, scales, loaves, onions and apples |
| shed | 4.8 × 6 | — | Salt store, benches and repair equipment |
| barn | 4.8 × 6 | — | Threshing shed, cart and field tools |

Reserve a clear 2.8 m strip centered on the front approach. Decks reach out 1.398 m, gabled porches 1.256 m and small stoops 0.623 m. Add 0.53 m for the lowest step. Entrances have two 16 cm rises to a 32 cm floor, roughly 1.5 m clear width and 2.46 m clear headroom. Timber leaves are fixed open. Window glass, flowers, smoke, moving cloth and wheel paddles have no collision. The structural shells, glazing frames, furniture and bearing block use static scene collision. Keep 1.1 m around other walls for eaves, rain pipes, the log crib and sill fittings. The farm needs 1.5 m at the rear for the wash line. Leave 1.4 m in front of its +Y bay clear for the barrow and handles. The barrow sits parallel to the façade, 17.7 cm clear of the lane at Greenbank. Foundations extend 1 m below grade, or 1.8 m at the mill.

The mill's riverbank defaults to its −Y side. The axle points along local Y and sits at `(.60, -6.55, water + 1.99)`. Supply the **relative** surveyed stage as `water`, between −1.02 and −0.05 m from the plot datum. The 2.15 m radius wheel has a 1.087 m wide float. Allow the outer support and shaft to reach Y = −8.18 m. Keep the stream clear across local X from −1.6 to +2.8 m. The current Threadmill survey places the axle at world (55.60, 5.90, 10.15) m with 16.9 cm mean immersion and a minimum measured bed clearance of 6.0 cm over the paddle envelope.

### Fit and test the working mill

The working parts are six assets in `/Game/Vale/Hamlet/Millworks`. The two pulleys, stone, pinion and pit wheel turn on the sockets in the room and pier. Two instanced components carry the tin buckets and their loads. The same mill event updates the market ledger and the small slate. Only the life simulation can move stock. The moving parts never take another sack on a restart.

The feed lip is at (0.601, −1.632, 0.986) m. Keep a clear aisle to (0.584, −0.83, 0.32) m. The belt stands to the right of that position. The flour spout serves the separate linen sack to the left. The machinery design takes its cues from the [grain elevators at Mount Vernon](https://www.mountvernon.org/the-estate-gardens/gristmill/historic-milling). It uses the river gauge and fitted gearing for motion. Shaft torque, belt slip and individual grains inside closed chutes are outside the simulation.

Run these checks from the workspace root with UE 5.9 installed. The default commands reopen the installed assets without saving changes.

```powershell
$run = '.\RuralAustralia\Tools\Vale\Run.ps1'
& $run -Script Hamlet/material_usage.py
& $run -Script Hamlet/drive_study.py
& $run -Script Hamlet/roof_study.py
.\Vale.ps1 proof -Group Miller,Market -Editor -StopOnFailure
```

For intentional asset edits, back up the map first. The writer also verifies a copy of the complete kit in `Saved/ValeHamlet/Backups`. Add `-Extra '-FitMillUsage'` to the material check to enable instancing on Metal and Lime. Add `-Extra '-RefitMill'` to the drive check to rebuild the interior, bearing, six moving meshes and roof sockets. Use `-Extra '-FitEaves'` with the roof check to stamp missing or changed weather sockets. This requires agreement with the installed roof triangle counts, bounds and material sections. Repeat the checks in fresh processes, reopen the region, refresh the registry and rebuild the package.

Each roof slope supplies three control points to the rain and sound systems. The mill's four pitches include a rotated hoist, while the two pitches over the open exchange leave the sides exposed. The sockets do not change pawn or camera collision. Run `Hamlet/test_millfeed.py` and `Hamlet/test_grain.py` for clearances and full grain trajectories. Use `Life/ledger.py` to check the lettering. The miller test verifies actual mesh sections on two mornings, with matching views of the small slate. The market test measures local rain in the yard and inside the mill.

### Move to the opposite bank

Use `wheel_side="+Y"` to reflect the entire mill across its long axis, including its sashes, wheel, bearing, lights and service fittings. The mill still faces local −X. To seat it at a different river reach, start with a Water survey. The helper chooses the nearest station on that specific ribbon, derives yaw from the local current and sets grade relative to the stage at the axle. It rejects a still or narrow reach and an overlapping channel. Check the surrounding footprint and wheel clearance even when the station is valid.

```python
from Hamlet import millwright, survey
from Water.field import HydroField

field = HydroField.load(survey.source_file())
mill = millwright.anchored_mill(
    field, "Lint Mill", "River_Low_Water", (-372.42, 34.36),
    wheel_side="+Y", inset=.738, freeboard=.582,
)
# After grading the plot with landform.Parcels, shape the wheel pocket.
millwright.cut_race(ground, mill)
checks = survey.inspect([mill], field, ground)
```

[Lower Weir](lower_weir.py) places eight buildings along two lanes and a croft access in an independent footprint on Low Water. Its temporary grade uses the regional relief, channel and parcel functions, without changing `basin.SITES` or creating another playable region. In the current survey the reflected mill has 16 cm immersion, 17.4 cm minimum clearance to the bed and 73.8 cm to the ribbon's bank. Inspect `Saved/ValeHamlet/LowerWeir.json` for the surveyed turns, grades, paths and fitted objects.

## Vary buildings and occupancy

A cabin at or above 40 m uses the upland form. A shed within 21 m of a farm in the same site list becomes a threshing barn. Use `variant="upland"`, `variant="cabin"`, `variant="shed"` or `variant="barn"` to pin the compatible footprint. An agricultural outbuilding also accepts `use="farm"`. Ground-floor shutters accept `Green`, `Oxide`, `Umber`, `Blue` or `Bare`. The household details can change independently of the shell.

```python
vacant = dict(sites[1], occupied=False, shutters="Bare")
weirfold.build(world, [vacant])
weirfold.build(world, [sites[1]])
```

Vacancy removes the window lights, porch lanterns, smoking flues, hanging wash, drying nets, herb rails and planted boxes. The family furniture stays. Set `garden=True` to retain existing box planting at a vacant home. Set `heating=False` to extinguish the chimney plume at an occupied house. These switches act when the named site is rebuilt in the editor.

`dwellings.HOMES` holds the structural schedules. `frames.py` cuts the actual openings, then fits stock windows, door frames and shutters. `roofs.py` builds overlapping courses, gutters and ridge caps. `millwright.py`, `commons.py`, `hearth.py`, `wares.py` and `kitchen.py` contain the reusable working assemblies. `joinery.Design` can also describe free-standing scenery. Supply an explicit seed, create each mesh once, then place shared pieces in local coordinates. `workshop.Writer` converts those descriptions through UE Geometry Script. The crossing system uses the same builder.

## Household details and public works

The base buildings include split logs, a wind-driven wash line, the keeper's drying net, a farm rain barrel, benches and sacks with ties and contrasting seams. A second layer adds a river staff, hanging mill sign, work apron, climbing beans, herbs, sheaves, hanging baskets, fishing creels, market linen and a well yoke. `gardens.py` and `yard.py` provide ten separately seeded recipes.

```python
from Hamlet import dressing, lightworks

# 't' can be a regional terrain or an (x, y) -> ground height function.
details = weirfold.dress(world, sites, t, existing_only=True)
dressing.verify(world, sites, t)
# Run after the crossing assembly has placed its tagged arch.
lamps = lightworks.place(world)
lightworks.verify(world)
```

`dress=False` clears the selected site's details. `garden` controls the plants and `trade` controls the work objects. Both default to the value of `occupied`. A vacant mill keeps its board and staff unless the entire layer is off. Rebuild and redress a moved plot with the same stable name. Existing `Vale.Generated.Dress` actors are removed only for the supplied sites. The details never replace the house itself. The beans and herb pots have scene collision. Cloth, leaves, suspended items and table objects are nonblocking. Each freestanding object checks nine ground points and skips an unsuitable slope.

`survey.fittings` checks the whole oriented rectangle of each detail against the walking corridors, allowing another 8.3 cm for path sampling. Current minimum clearances are 22.1 cm in Aster Vale, including the projecting overhead sign, and 1.39 m at Lower Weir. These are measurements of the current paths, so rerun the survey after moving any plot or lane.

[lightworks.py](lightworks.py) fits four existing lanterns to the bridge identified by `Vale.Crossing.Crossing_Bell`. The bridge must be level and unscaled. Pass the same `span` and `width` as `crossings.arch` if changing the dimensions. All six actors start dark with collision disabled. The two diagonal points use 38 cd, 4.1 m attenuation and no shadows. At runtime the [village simulation](../Life/README.md) records the request, funds and opening. `ValeExchange` reveals `Vale.Bridge.Lantern` after completion and enables `Vale.Bridge.Light` at dusk. Repeating the placement replaces only this bridge's dormant light assembly.

## Working at the field, exchange and jetty

[outwork.py](outwork.py) places thirteen outdoor assemblies in the Aster Vale plan. A spoked cart at Greenbank has a pair of shafts, harness, tailboard and load. A field gate stands open against the rails. Sheaves, rakes and the sharpened tools rest beside it. In town a weighing bay, stone seat, crates and mill sieves mark the path from the crop to the market. At the Mere a seine hangs beside a moored rowing boat and coiled hawser.

```python
import basin
from Hamlet import outwork

market = next(s for s in basin.SITES if s["kind"] == "market")
mill = next(s for s in basin.SITES if s["kind"] == "mill")
plan = [
    *outwork.headland(t.ground, basin.FIELDS[0], key="Greenbank"),
    *outwork.market(t.ground, market),
    *outwork.mill(t.ground, mill),
    *outwork.wharf((-171., -49.1, 5.51), -2.),
]
report = outwork.inspection(t, plan)
outwork.place(world, t, plan)
# Call after the regional assembly has saved and reopened the map.
outwork.verify(world, t, plan)
```

Omit the plan to use `outwork.aster(t)`. A supplied plan replaces **all** actors tagged `Vale.Generated.Outwork` in the open level. Give each additional group a unique `key`. Its mounts carry `Vale.Work.<key>.<part>`. The new plan, paths and required assets are checked before placement. The old mounts are removed after the last new one spawns. The regional assembly includes this layer in its `all`, `base`, `sites`, `features` and `history` passes. It checks actor counts, mounts, material slots, poses and collision on reopen.

The headland expects `(x, y, half_x, half_y, yaw)` as in `crossings.boundary`. Leave the central stock entrance on the +Y side, use a half-length of at least 11.2 m and a gate bay from 2.45 to 2.81 m. The fitted cart's wheel contacts and supports are checked separately. For the surveyed plan the smallest conservative gap between an assembly's oriented bounds and a full-width path is 45.3 cm.

The jetty is 13.4 × 2.27 m with its deck 71 cm above normal lake stage. The mooring shader pins the shore ends of both lines. Its hull follows the water's rounded gauge in 2 cm steps from −22 to +38 cm, with small wind-driven heave, pitch and roll. The boat has no collision and cannot be boarded. Its bounds cover the whole stage range. The survey checks 33 locations inside a sheltered lake, allowing 16 cm of wave motion and additional hull movement at low water. The shallowest calculated clearance below the keel at the Mere is 91.8 cm.

`wares.sack` uses a floor pivot. A worn linen skin follows the load's sag, gathered neck and folded mouth. Each full mesh has 1,936 triangles. Use `compact=True` for the 708-triangle version behind other loads. With `suspended=True` the weight pulls down from a tie at `0.616 * size` metres above the pivot. To replace the exposed stock regenerate the regional stores with `-RefreshStores`. Regenerate the hoist and indoor loads with `-RefreshHouses`. The current stock uses independently placed meshes so a delivery or grind can visibly change the stack.

## Sheepfolds and boundaries

The Greenbank drive now has a cleft oak gate, a turning pen and a hewn water trough. A few courses survive below Glass Tarn. Splintered posts and a broken trough face the walk from Shepherds Rest. Both pastures have a gate opening and another way in. The gate leaves are fixed open. The small lamb passages stop at the lintel. The water in the drinking trough is a shallow reflective surface with a plug and tether, independent of the river gauge.

[drystone.py](drystone.py) assembles separate stones in courses. Long stones tie the two faces together. The foot is wider than the crown and buried about 32 cm. Upright coping wedges, slipped slabs, damp lower courses and broken ends use the same quarry finish as the buildings. Eleven reusable meshes under `/Game/Vale/Hamlet/Meshes/SM_WF_Fold_*` make up the library. Every piece has static collision.

[folds.py](folds.py) seats each wall bay on its two pins using yaw, pitch and length. Set pins at bends and grade changes. Aim for 2.4 m bays and keep the longitudinal grade below 14 degrees. Long runs subdivide automatically. The 2.56 m gate is measured from the hinge. Its leaf folds toward negative local X and positive local Y. The trough stays horizontal.

The regular assembly calls `folds.reserve(t)` before generating vegetation, `folds.place(world,t)` during the sites pass and `folds.verify(world,t)` after reopening. The mask only narrows tree and herb clearance near the masonry. It leaves ground, paths and pasture centres alone. The assembly checks the full envelopes against `basin.PASTURES`, actual trails and travel lanes, crops, yard pads, standard tree trunks and high water. The landing where the lane meets each gate stays passable. The two sheep anchors come from the regional survey.

To use your own pins, supply the whole layer as one plan. Positions are metres. This example assumes a surveyed flat parcel, with a portal at `x=0` and `x=2.56`. Pass the same plan to each call. Check it before installing anything.

```python
from Hamlet import folds

plan = folds.run(t.ground, "West", [(-5., 0.), (-.19, 0.)])
plan.append(folds.gate(t.ground, "Gate", (0., 0.), 0.))
plan += folds.run(t.ground, "East", [(2.75, 0.), (7.5, 0.), (7.5, 5.)])
plan.append(folds.basin(t.ground, "Pool", (5.7, 3.9), 0.))
folds.inspection(t, plan, pastures=[(-3., 6., 4., 2.)],
                 walks=[("Approach", .73, [(1.28, -3.), (1.28, 4.)])])
folds.reserve(t, plan)
folds.place(world, t, plan)
# The caller owns level backup, saving and reopening.
folds.verify(reopened_world, t, plan)
```

Pass `sequence=folds.BROKEN` to a run, `ruin=True` to a gate or `dry=True` to a basin to make an older boundary. The owner tag is `Vale.Generated.Fold`. Each mount has a unique `Vale.Fold.` name. A replacement retires the previous layer after installing its successor. Neither placement nor verification saves a map.

## Rush beds and a drying rail

[The wetland survey](rush_plan.py) follows the Shore trail from the existing ford path. Two cutting beds flank a nesting strip. Each carries nine instances of the local feather reed. [The seven harvest meshes](rushes.py) add woven covers, green and cured bundles, a nesting peg, cut stems and a freestanding support. They reuse the resident cook directory and existing finishes.

The rack uses the centre of the Greenbank loading skid as its origin. Local +X follows the row of sacks. The six hooks lie at X 2.67 m, starting at Y 0.148 m and spaced by 0.422 m. Bundles pivot between their two bindings, with the seed heads in +X. The rack tips them 81.45° and turns them 180° so the heels meet the ground and the stems rest on both rails. Only the frame has collision. The changing bundles never obstruct the route.

```powershell
& $python -B "$kit\test_rushes.py"
& $python -B "$kit\rush_plan.py"
& "$kit\Witness.ps1" -Script rush_study -Extra '-HamletRushesBake'
& "$kit\Witness.ps1" -Script rush_study
```

Use the current support inventory exported by the regional assembly. The survey checks low and high river stage, the sheltered wave envelope, nearby reed bounds, swift routes and each worker's path. For another settlement, edit the metre coordinates near the start of `rush_plan.py`. Review `--table` against [the native route](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentFenLayout.inl). Compile changes into the game and move the rack origin and sweep fixture together. The game adds two dead ends to the existing path graph. It leaves all original nodes and connections in place.

The first headless command creates missing assets. A deliberate replacement also needs `-HamletRushesRefresh` in the same argument array. The second command reads back the new packages, checks the material slots and measures capsule clearance at each load position. No map changes are required. See [the seasonal proof](../Life/README.md#a-season-at-snipe-fen) for the action and cold restart checks.

## Working rooms

The spinning basket and treadle loom at Greenbank share the wool colours of its half-finished runner. [loom.py](loom.py) uses a cloth beam, two alternating warp paths and an open boat shuttle. The weaver faces local −Y. Its frame fits the blind bay between the farm door and the negative-side window. Keep it against that wall so the central aisle and spinning wheel remain accessible. [handwork.py](handwork.py) sweeps a continuous oval section around each skein and ball of wool. The same sweep makes a strap handle on the milk pitcher and the coiled sounding line at the Toll House.

[Bedside keepsakes](bedside.py) sit across the two head posts of each occupied house. Iona keeps a corn dolly, a shuttle and her knitting. Tom left a folded letter beside his reading glasses. Nell's blue jug stands next to a carved drake. Each ledge shares its room's existing mesh and material slots. The remote cabin and shepherd's hut keep bare headboards.

```powershell
& $python -B "$kit\test_bedside.py"
& "$kit\Witness.ps1" -Script room_study -Extra '-HamletBedsideRefresh'
& "$kit\Witness.ps1" -Script room_study -Extra '-HamletBedsideCheck'
```

This refresh backs up the kit, records hashes and replaces exactly three occupied interiors. The readback includes six pillow sight lines and the same street, bed and loading routes as `resident_study`. The portable test also projects the shelf against each lens and tests the hanging kitchen herbs, which are visible but have collision disabled.

[supper.py](supper.py) lays settings opposite the stools at Greenbank and Millers Row. A carved spoon, willow slip pattern on the inner lip of each dish, stew and draped linen use the existing wood, cloth and lime finishes. [baking.py](baking.py) wraps the grain of the aggregate scan around each loaf. Cuts reveal the crumb, scored grooves and small air pockets. The bakery stall and two kitchens share the method and material slots.

[tollhouse.py](tollhouse.py) hangs a sounding weight, drying line, hand reel and marked staff between the side windows at Nell's house. On the desk a pair of brass dividers measures from the ford to Bell Bridge. The river trace preserves a historical waterline. It points north along the long edge at 1 in 220. The route names and Nell's initials are individual pen strokes. The survey is specific to Aster Vale. Supply another trace and change the route coordinates before building one for another valley.

These objects are part of the existing interior and exchange meshes. The recipes use `Mesh.detail` to isolate the random stream for the small objects and preserve the original cart load, shells and other neighbouring assets. Ordinary homes share the same furniture spacing. Only the larger farm has enough room for both the spinning and the weaving gear.

The regional assembly calls `daylight.place(world, sites)` after setting out the houses. Reopen the level and call `daylight.inspect(world, sites)`. A supplied vacant plot loses its light points. Omitted plots keep theirs. Thirteen movable lights tagged `Vale.DayBounce` compensate for weak indirect daylight from the narrow windows. They peak at 4.1–6.4 cd and have no shadow, fog or indirect lighting pass. Each light reaches at most 3.21 m and stops at least 9 cm inside the outer walls and roof. The 23 m draw distance includes a 6 m fade. The environment controller dims the lights with cloud, rain and sun elevation. The separate `Vale.Lamp` lights illuminate the rooms at night. The first lighting pass put a bright patch on the mill tally and left the yarn basket in darkness. The revised placement tests the distance and falloff at fourteen points around the work surfaces before rendering.

To update **only** the three occupied interiors and market wares in an installed kit, use these commands with `$python` and `$kit` from the rebuild section. The Python command checks the recipes. The first editor command backs up the whole kit, checks the four originals individually and records the before and after SHA-256 digests in `Saved/ValeHamlet/RoomChanges-<stamp>.json`. The second starts from disk and writes `RoomStudy.json` and `Readback.json`. Both runs use a blank, unsaved level. Normal full house regeneration also picks up the changes.

```powershell
& $python -B "$kit\room_study.py"
& "$kit\Witness.ps1" -Script room_study -Extra '-HamletRoomsRefresh'
& "$kit\Witness.ps1" -Script room_study -Extra '-HamletReadback','-HamletDress'
```

The room study checked the four assets at 103,157 source triangles, tested six additional approaches with the standing capsule, repeated the six doorway and loft tests and exercised vacancy and reoccupation. The remaining house placements and surrounding kit packages stayed in place. Add `'-HamletRoomsRender','-HamletFallback','-NoTextureStreaming'` to the read-only run for inspection views under `Saved/ValeHamlet/Rooms`.

## Water, weather and clothing

Pass the live Water survey and terrain sampler used by the regional assembly. Each group uses its own stable name. Search stays within a default 22 m radius. `exclude` contains world-space circles measured to the center of each swim path.

```python
flock = weirfold.birds(world, survey, [
    dict(name="Mill", x=60., y=5., count=3, exclude=[(55.6, 5.9, 3.35)]),
    dict(name="Fen", x=-94., y=95., count=4),
], ground=t.ground)
```

`waterfowl.habitat` rejects dry ground, steep reaches, high flow, the middle of river channels and unsuitable depth. Each candidate gets ten extra checks around the swimming envelope. When no safe space remains, the group can be smaller than requested. The material moves the head, body and broken bow ripples along a small heading-aligned ellipse and follows the rounded river gauge. This is local ambient animation. No navigation, avoidance or individual animal memory runs at runtime.

The common climate input is `/Game/Vale/Climate/MPC_Vale`. Weather RGBA holds rain, wetness, wind and daylight. Watershed RGBA holds hour, temperature, river gauge and cloud cover. The window-box leaves use the botany kit's existing meadow material and its vertex wind weights. Lamps, masonry, clothing, wet slate, laundry and smoke share weather state. Finishes reuse existing CC0 source textures from `/Game/PostOffice`. The gneiss also uses the project's Megascans Icelandic Quarry Rock and Rock Cliff textures if both are installed. Otherwise the generator falls back to the existing concrete scan. The source textures stay untouched. Seven reused project materials also carry the Nanite usage flag described below. The environment controller drives the actor tags `Vale.Wheel` and `Vale.Lamp`.

`patina.py` assigns wear in local coordinates at sill corners, rainwater elbows and the toe of the wall. Base color comes from scanned surfaces sampled at two scales. In these sections the fourth vertex channel is the clean fraction, with one representing shelter. The mill floats retain a dark worn band when the wheel turns. Their localized splash mark follows the same rounded gauge as the water and waterfowl. Small deposits of silt follow individual footsteps across the entry stone and drier deck planks. The hearth has a separate time-varying ember material. Clothes on the line are pinned at the top, with lower corners responding to wind.

`headwear.py` makes the field hat, miller's work cap and keeper's bonnet. `tailor.py` reads each original head transform and fits the new meshes in that bone's coordinates. `outfits.py` creates the shared worsted shader and seven dyed clothing instances using the resident meshes' own UVs and fold maps. The shirt and scarf use the costume's values. A separate tonal check gives Tom's coat a visible weave without importing its original decorative pattern. Each finish controls wear at the folds and muddy hem independently. The simulation dampens the long coat and scarves on the three walking residents. `ValeOutfit::Apply` attaches the piece to the resident's head and selects clothing slots per mesh instance. The original player presets, rig, animations, meshes and source materials are unchanged. Keep `/Game/Vale/Hamlet/Wardrobe` in the cook list. The static study map can stay out of it.

`ValeOutfit.Palette.inl` contains the color and scalar controls shared by the read-only editor fitting and the runtime material instances. The miller's eyewear and shirt share a material, so the lens and rim adjustments use independent controls on that instance. The two residents with facial morph targets have different resting expressions, blinks and speaking movements at conversation distance. The miller's rig has no such shape targets. `-HamletPortrait` writes supported parameters, face bones and morph names to `Saved/ValeHamlet/Portrait.json`. `-HamletPreview` exercises the current shader graphs and outfit assignments in transient objects without writing any packages.

## Rebuild and verify

Run these commands from the workspace root with Unreal closed. Concurrent game or editor processes holding the kit open can block a refresh on Windows. A refresh copies the installed Hamlet kit to a timestamped folder under `Saved/ValeHamlet/Backups` and verifies each copy with SHA-256 before replacing packages. The study also backs up its map before each save. The regional assembly switch `-RefreshHouses` updates both the house meshes and their generated finishes. The regional `-RefreshDress` switch regenerates the separate details. For a first installation on a project without the yard pieces, `-HamletRead -HamletDressBake` creates only the missing details and keeps the existing test map.

```powershell
$kit = '.\RuralAustralia\Tools\Vale\Hamlet'
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& "$kit\Witness.ps1" -Script tailor -Extra '-HamletPortrait'
& $python -B "$kit\test_hamlet.py"
& $python -B "$kit\survey.py"
& $python -B "$kit\lower_weir.py"
& "$kit\Witness.ps1" -Script tailor -Extra '-HamletRefresh'
& "$kit\Witness.ps1" -Script fixture -Extra '-HamletRefresh','-HamletMaterials','-HamletRepeat'
& "$kit\Witness.ps1" -Script fixture -Extra '-HamletRead','-HamletDressBake','-HamletReadback','-HamletFitRead'
& "$kit\Witness.ps1" -Script fixture -Extra '-HamletRead','-HamletReuse','-HamletDress','-HamletLights'
& "$kit\Witness.ps1" -Script check_api -Extra '-HamletPreview'
& "$kit\Witness.ps1" -Script check_api -Extra '-HamletReadback'
& "$kit\Witness.ps1" -Script capture -Extra '-HamletFallback','-HamletPair','-HamletDress','-HamletLights','-HamletLower','-HamletFitting','-NoTextureStreaming','-HamletWidth=1024'
& $python -B "$kit\inventory.py"
```

Use the ordinary fixture command without refresh switches for routine placement. A refresh is needed after changing a mesh recipe. Use `-HamletBirds` for the two bird meshes and their shaders alone. The Windows runner is optional. The Python entry points are project-relative and use the installed UE Python interpreter. On Apple Silicon keep the normal project workflow in `MAC.md` and run `bash Build-Mac.sh --verify`.

The portable tests cover deterministic geometry, finite attributes, triangle orientation, material references, naming, vacancy, pivots, footprints, wardrobe dimensions, measured material controls, barrow clearance, rainwater marks, bridge fits, clearance of each rotated detail and aquatic placement. `survey.py` reads `Saved/Vale/Aster.json` first, falling back to `Saved/ValeWater/Aster.json`. It writes `Saved/ValeHamlet/Survey.json` with approach grades, pad heights, trail margins, the wheel envelope and the seven local birds. `HydroField.channel()` adds the interpolated nominal current and central depth of each river reach. The habitat depth at a bird's position comes from the actual bank elevation. Regenerate the Water export after moving a spline.

The isolated fixture backs up, rebuilds and reopens `/Game/Vale/Hamlet/Tests/L_WeirfoldStudy`. Tests sweep an 80 cm wide, 188 cm tall capsule through three lines at each doorway and on the mill stair. A separate solid-wall trace prevents a missing collision setup from passing. Downward probes verify floor contacts and all 18 loft treads. Results are in `Saved/ValeHamlet/Inspection.json`. `-HamletRepeat` makes one occupancy edit before rebuilding all sites and checking for unexpected duplicates. Add `-HamletReadback` to `fixture` or `check_api` to compare each installed asset directly with the source recipe. This verifies material identity and exact source triangle counts independently of simplified Nanite fallback geometry.

A Win64 UE 5.9 NullRHI readback verified 563,965 source triangles across 67 building, yard, bird and hat meshes plus seven dyed garment finishes. The base study checks 146 actors with a further 14 details. `workshop.nanite_recipe` enables Nanite for opaque static assemblies above 2,000 triangles, retaining the full fallback for collision and other renderers. Glass, deforming materials, the personal wardrobe and small assemblies stay on the standard mesh path.

A mesh's Nanite flag alone does not compile its materials for Nanite. The editor can add usage transiently during preview. A game launch then substitutes the default surface when the cooked material lacks the flag. The writer enables Nanite on the nine relevant Hamlet finishes and checks the actual slot materials before baking dense meshes. Its ordinary rebuild leaves other packages untouched. Update the material allowlist when adding new dense slot types. The portable tests compare that list to all 36 current dense meshes.

Run the audit cold in its own commandlet, before loading any mesh components. `material_usage` checks the nine finishes, seven reused PostOffice project materials and the alpine cirque master. The optional repair verifies backups of all 17 and a copy of the complete kit before the first change. It sets only missing Nanite usage flags through Unreal's material API. Old and new SHA-256 digests and shader graph expression counts go to `Saved/ValeHamlet/MaterialBackups/<stamp>/Manifest.json`. A separate read-only process writes `Saved/ValeHamlet/MaterialReadback.json` for comparison.

```powershell
$kit = '.\RuralAustralia\Tools\Vale\Hamlet'
& "$kit\Witness.ps1" -Script material_usage
# Only if a usage flag is missing
& "$kit\Witness.ps1" -Script material_usage -Extra '-HamletFixUsage'
& "$kit\Witness.ps1" -Script material_usage
```

`-HamletReuse` works entirely in a blank unsaved level. It installs the eight-site core of Weirfold and the alternate eight-site Lower Weir. The first call took 1.593 s, the second 0.053 s and replacement of the second alone took 0.057 s on the test workstation. These times exclude editor startup and the surveys. Both plans had 107 building actors each, with all 43 second-plan building meshes reused. The check verified the first plan stayed unchanged, 36 mill treads passed and both plans had another 12 details each. `-HamletLights` fits, replaces and checks all six bridge actors in memory. See `Saved/ValeHamlet/Reuse.json` for the latest results.

[inventory.py](inventory.py) joins the engine's `Readback.json` with `Survey.json` and `LowerWeir.json`. It writes `Saved/ValeHamlet/Inventory.json` with source triangle counts, bounds, material dependencies, Nanite flags, collision settings and expected world transforms. Regenerate all three inputs after changing a plan. The Aster Vale recipe has 186 placements, comprising 137 building meshes, nine window and hearth lights, thirteen daylight points, fourteen yard pieces, seven birds and six bridge actors. Lower Weir has 119 placements and shares all 53 of its unique meshes with the first plan. Animated resident outfits are listed separately. The inventory describes planned transforms. The assembly's reopen tests check the saved actors.

For the optional work library run the following from the workspace root using the same `$python` and `$kit` as above. The portable survey writes `WorkSurvey.json`. The first editor command installs only missing packages and reads back the ten new meshes. To rebuild an existing library explicitly add `'-HamletWorkRefresh'` to that command or use the regional `-RefreshWork` switch. Both preserve the existing `Yard_Sheaves` source. The second editor command places the layer twice in a temporary blank map, verifies both placements and renders the work views under `Saved/ValeHamlet/Work`. The illustrated bed, deck and lake stage in that study are proxies.

```powershell
& $python -B "$kit\work_study.py"
& "$kit\Witness.ps1" -Script work_study -Extra '-HamletWorkBake','-HamletWorkLibrary'
& "$kit\Witness.ps1" -Script work_study -Extra '-HamletWorkRender','-HamletFallback','-NoTextureStreaming','-HamletWidth=1024'
& $python -B "$kit\inventory.py" --work
```

`InventoryWork.json` includes the outdoor work plan and compares its installed meshes with `WorkReadback.json`. The combined plans use 77 verified meshes with 609,797 source triangles. Of those, 42 use Nanite. Aster Vale has 199 planned placements, including the thirteen outdoor assemblies.

Use the pasture study on its own or add `--folds` to the inventory command. `-HamletFoldBake` creates only missing pieces after a verified kit backup. To replace the existing pasture meshes add `'-HamletFoldRefresh'` or use the regional `-RefreshFolds` flag. Run the separate readback in a fresh process. For isolated views add `'-HamletFoldRender','-HamletFallback','-NoTextureStreaming'` to the readback.

```powershell
& $python -B "$kit\test_folds.py"
& $python -B "$kit\fold_study.py"
& "$kit\Witness.ps1" -Script fold_study -Extra '-HamletFoldBake'
& "$kit\Witness.ps1" -Script fold_study -Extra '-HamletFoldReadback'
& $python -B "$kit\inventory.py" --work --folds
```

The Win64 UE 5.9 study installed and replaced 30 mounts in an unsaved level. An 80 cm wide, 188 cm tall capsule passed 36 approach sweeps across four ways in. All 30 pieces blocked individual control sweeps. The 11 meshes contain 26,630 source triangles and six use Nanite. `FoldSurvey.json` and `FoldReadback.json` feed `InventoryWorkFolds.json`. The combined inventory contains 88 meshes with 636,427 source triangles and 229 planned Aster Vale placements. In the first survey the nearest margin beyond a full lane width was 48.6 cm and the minimum clearance beyond either grazing ellipse was 39.3 cm.

The offscreen views use temporary inspection lighting, stone test pads and a flat water marker beneath the mill. `Images`, `Dusk` and `Wardrobe` under `Saved/ValeHamlet` contain the rendered views. The fitting images use the reference pose. A packaged walkthrough is still required to assess animation, camera movement, final foliage and the real stream. `-HamletLower` renders the alternative layout in an unsaved world with the surveyed grade, a stage marker and walking corridors. Its water marker and paths are inspection aids. The full regional water renderer and procedural foliage run in the main map.

## Tools and overnight use

The [tool](implements.py) and [bedding](bedding.py) recipes make six movable, nonblocking props under the narrow cook root `/Game/Vale/Hamlet/Residents`. They use materials already in the kit. The gauge starts at the contact point of its brass shoe. The two sieve handles are centred 26.6 cm either side of the origin. The oat binding crosses the origin. The woollen throw is placed at the centre of a box bed, 102.5 cm above the house datum. Distances in the mesh recipes use metres.

The throw’s local +X points towards the pillow. The woven stripes on `Resident_Coverlet` belong at Greenbank. Use `Resident_MillersPlaid` at Millers Row and `Resident_TollCheck` at the Toll House. A thick shoulder hem meets the sleeper’s neck. The long edges fall over the rails and the closed end covers the soles. The portable check samples the occupied mattress against the wool surface in 2,400 places. [ValeResidentRest.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentRest.cpp) hides covered clothing only on the sleeping resident and tracks the previously visible sections to restore on rising. The miller removes his spectacles for bed. Only his instance loses the shared shirt and spectacles section.

```powershell
& $python -B "$kit\test_residents.py"
& "$kit\Witness.ps1" -Script resident_study -Extra '-HamletResidentsBake'
& "$kit\Witness.ps1" -Script resident_study
```

The first editor command creates missing tools. Add `'-HamletResidentsRefresh'` to its `-Extra` array only when intentionally replacing them after a recipe change. A refresh protects the full kit first. The second command reopens every tool and checks triangle counts, Nanite flags and material slots. Both commands assemble an unsaved study of the occupied houses, mill and loading skid using existing kit meshes. They sweep a full-size player capsule along the residents' paths and check the beds, pillows and sight lines. For a focused upgrade from the earlier four props, run `& "$kit\Witness.ps1" -Script resident_study -Extra '-HamletResidentsTune'`. This protects the kit and touches only the oat sheaf and three throws. Repeat the command with no `-Extra` to validate the saved meshes.

The game finds each room by the closest matching `SM_WF_*_Interior` actor within 11 m of its home node. A missing room leaves the original outdoor destination intact. The installed mill has the skid along +Y and the approach from -X. Changes to the mill plan require checking the six load positions, the working lane and the receiver beneath the chute in [resident_study.py](resident_study.py) and [ValeResidentFreight.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentFreight.cpp). See the [resident checks](../Life/README.md) for gameplay cameras and exchange verification.

[ValeOccupation.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeOccupation.cpp) samples the ground under Nell’s brass shoe when the staff moves 3 cm. The grip slides on steeper ground. At the square the offer rests 47 cm towards the other trader. The skid is measured from the front of each load. At full reach a resident is 92 cm behind its centre. Place the receiver 84.2 cm beyond the miller’s final stance, along local −Y. The `Market2_Chute` camera looks across the aisle from local (−2.45, −1.96, 1.88) m. See [the capture table](../Life/README.md) for how to distinguish a current review from an older handoff-only or nine-frame review.

[ValeResidentGrain.cpp](../../../Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentGrain.cpp) uses the mouth of the carried blue sack as the start of a one-second gravity-driven pour. The receiver’s uneven hem shifts its opening about four centimetres back towards Tom. The last kernels disappear just below the folded lining. All 104 husks share one transient component. It updates at most 32 times per second while a viewer is within 18.5 m of the pour.

After changing a sack or its placement, run `& $python -B "$kit\test_grain.py"` against the generated cloth. It measures the two openings, then checks the trajectory and the receiver clearance at millisecond intervals through the camera window. Use `check_market.py <Tag> --kernels` for the live observation. This checks how many kernels appear in the rendered component, the visible height and the order relative to the stock and transfer records.

Use `-HamletFallback` for headless scene captures. It sets `disallow_nanite` on the temporary inspection components only. UE 5.9's Nanite streaming manager processes readbacks once per render frame. A synchronous commandlet may issue all captures within one frame and show only a coarse root cluster even when the asset's full Nanite data is valid. The headless view uses the full-resolution saved fallback. Check streaming and in-game appearance separately using a normal gameplay capture.
