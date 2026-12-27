# Biome authoring in Aster Vale

Run the scripts through UE 5.9's Python commandlet after compiling the RuralAuthoring editor module. The generator needs a loaded Landscape and the PCG, PCG Geometry Script Interop, PCG Biome Core, PCG Biome Sample and Water plugins. Use the existing runner from the repository root.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/audit_biomes.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/check_biomes.py -Render
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/check_watershed.py -Render
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/plants.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_plants.py -Render
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\test_habitat.py
```

The runner's `-Render` switch enables commandlet rendering. UE 5.9 requires this both for merging Landscape edit layers and for initializing PCG texture resources. A NullRHI pass can inventory the example project but cannot bake these graphs. Initial material compilation can take several minutes.

## Using a new region

Back up the map before writing it. Add the absolute `Tools/Vale` directory to the editor's Python search path. Author water using `Water.vale_water.build` before creating the Landscape, then derive the height field and biome masks from the actual water splines. All inputs below use **world metres**. If the terrain was just sculpted, call `landscape.get_heightmap_data(land, "")` before baking to force the merged heightfield. The generator reads that Landscape for placement and the supplied height function for ecology. They must describe the same terrain.

```python
from Biomes import vale_biomes
from Water import vale_water

water = vale_water.read_field(region="Aster")
region = dict(
    id="Aster", seed=582, bounds=(-500., -500., 500., 500.),
    height=terrain_height, water=water, clearance=road_and_landmark_distance,
    datum=0., tree_line=260., palette=palette,
)
report = vale_biomes.bake(world, region)
```

The caller controls map saving and reopening. Run `vale_biomes.inspect(world, region)` after reload and compare its `tiles` to the returned report. The generated definitions, graphs, textures and tables live in `/Game/Vale/Biomes/<id>`. Authoring backups and per-run JSON live under `Saved/ValeBiome`. Use a unique identifier for each region. Do not manually edit generated tables or stamps. Add manually placed work as separate actors and describe its clearance in the region.

On a **copy of a level**, `study = dict(region, asset_scope="AsterReach")` isolates authoring packages, input textures and reports. Pass `study` to both `bake` and `inspect`. The output folder becomes `/Game/Vale/Biomes/AsterReach`, and the main report is `Saved/ValeBiome/AsterReach.json`. This preserves the source region's ownership tags and seeds, allowing selective regeneration of existing stamps in the copy. The override has no effect on which level is open or saved. Choose a unique single name starting with a letter, followed by up to 40 letters, digits or underscores.

`inspect` reads each baked component in the reopened world. `meshes[layer][package]` gives instance count, component count, hierarchical component count and the distinct start/end cull ranges in centimetres. `collision_enabled` counts instances whose component enables collision. Actual collision geometry still depends on the mesh. `live_pcg_components` should be zero on finished stamps.

The [Electric Dreams integration](Dreams/README.md) adds selective, upgraded assemblies to the same palette. Its optional windthrow pass measures real deadwood placements before evaluating the neighbouring forest. A deadwood-enabled tile may contain two stamped actors. The report combines them into one geographic tile fingerprint. Keep the same windthrow, density and palette settings for local updates.

For packaging, `Biomes.runtime_meshes(survey)` takes the reopened region from `Saved/Vale/Region.json` and returns a set of package paths without object suffixes. It adds the occupied pollinator and submerged plant groups and the mesh keys of the curated assembly kinds actually used. Set `catalog=` to the corresponding decoded `Dreams.json` when auditing an archived region. The default is `Saved/ValeBiome/Dreams.json`. Check this set against the cooked IoStore entries. The regional audit records both `distinct_meshes` for generated and curated landscape placements and `distinct_runtime_meshes` including pollinators and submerged plants.

- `bounds` is minimum X, minimum Y, maximum X and maximum Y. The world seed drives all samplers. A fixed `datum` keeps the local climate stable when the lowest point changes.
- `height(x,y)` returns terrain Z. `water(x,y)` returns signed bank distance and water Z, with negative distances inside. `clearance(x,y)` returns signed distance to the nearest protected road, building, crossing or landmark. Negative values exclude the ordinary wild layers. A farm can explicitly allow planted crops there. The optional pasture profile uses a separate herb clearance around low grazing and stopping areas.
- Optional `meadow(x,y)`, `sun(x,y)` and `soil(x,y)` return values from 0 to 1. A meadow value of 1 opens the canopy. Soil controls fertility. Sun defaults to the local terrain orientation. Temperature defaults to 14 °C at the regional datum and the relative rainfall control defaults to 0.62. Set `tree_line` above the datum in metres.
- `focus` is a world XY tuple. `focus_radius` defaults to 225 m. Small plants thin out beyond the core, while banks retain extra detail. `cell` controls raster sampling and defaults to 1 m.
- `palette` maps each layer to a list of static mesh paths. A weighted entry can be a dictionary such as `dict(mesh=oak_path, scale=.93, weight=2., sink=.15, draw=680., collision=True)`. An assembly entry uses `dict(assembly=assembly_path, weight=.04)` with a UE PCG data asset containing static mesh references on the Points pin. All material and mesh references are resolved before authoring. Height limits are optional `min_height` and `max_height` in metres.
- The optional `density` dictionary multiplies each layer's candidate count before environmental filtering. Set a multiplier to zero to disable an inherited layer. If omitted, conifer inherits canopy, fern inherits shrub, reed inherits grass and scree inherits rock. Other missing layers are skipped.

| Definition | Layer keys | Epic source definition |
|---|---|---|
| Talus | rock, scree | Landslide |
| Gallery | canopy, fallen, fern | BroadleafForest |
| Upland | conifer, sapling, shrub | ConiferousForest |
| Fen | reed | MountainForest |
| Glade | grass, flower | BroadleafForest |
| Field | crop | BroadleafForest |
| Littoral | dune, wrack | Landslide |
| Verge | verge | BroadleafForest |
| Hills | thicket, scrub, moss | MountainForest |
| Moor | heath, bracken | MountainForest |

## Botanical palette and farming

The [botanical kit](Botany/README.md) contains original static meshes. Add them before baking.

```python
from Biomes.Botany import plants

region["palette"].update(plants.palette())
region["palette"]["crop"] = plants.crops()
region["crop"] = lambda x, y: float(-28. < x < -13. and -20. < y < 22. and abs(y) > 1.)
region["allow_crop_in_clearance"] = True
```

`crop(x, y)` maps the parcel to 0–1 coverage. It suppresses wild vegetation in cultivated areas, with a value of 1 clearing all wild layers. The optional Fields texture stores crop survival, tillage and fertility. Dry ground, a gentle slope and adequate warmth and sun favour crops. By default, the human clearance mask also excludes crops. Only set `allow_crop_in_clearance` for explicitly marked farmland inside a protected village. Its crop mask must omit buildings, paths and other protected landmarks. Supplying a crop palette without a parcel mask raises an error.

The [pollinator kit](Flight/README.md) can attach copper butterflies and damselflies to the actual surviving oxeyes and cattails. Call it after the PCG stamp has been generated and again after any changes to its hosts.

The [submerged botanical kit](Botany/README.md#submerged-lake-and-fen-beds) reads the same water survey to plant freshwater shelves and fen pools around reserved swim routes and immersed landmarks.

## Contact with meadow plants

The [contact field](Contact/README.md) follows the visitor's footsteps,
walking residents, grazing muzzles and planted hooves. It is local to
each Unreal world and independent of region coordinates. The meadow and
pollinator materials read the same positions, so an insect resting on
a flower follows its movement. This short-lived pressure is separate
from the [grazed pasture](Botany/README.md) survey and the persistent
harvest state. It leaves no permanent tracks.

The live materials reference `/Game/Vale/Biomes/Contact/MPC_Vale_Pressure`.
Keep that collection with the meadow and flight masters. The separate
study materials and the `Botany/Crowns` test folder are used by the
editor fixtures only.

## Tracks and field edges

The [margin survey](margins.py) takes paths as `(half_width, stations, elevated)` rows and field outlines as `(cx, cy, cos_yaw, sin_yaw, half_length, half_width)`. All lengths are in metres. Stations may contain X and Y or X, Y and Z. Elevated bridge decks leave the river bed untouched. The adapter returns a new dictionary and keeps existing exclusions. The Margins texture stores short plants, roadside cover and field headlands in RGB order. Where dry soil and slope permit, low clover and ribwort grow nearest to the tread, backed by denser pasture and flowers. The vegetation still leaves room for wind and enlarged instances.

```python
from Biomes import margins

profile = margins.verges(region, paths=terrain.paths, fields=terrain.parcels.fields)
```

In Aster the `greywood` call below applies the same adapter. Use one approach per region. The [margin tests](test_margins.py) run under ordinary Python. Run the Unreal command below to realign a path, regenerate just the changed tile, check every leaf radius after reload and compare the result with a full generation. Inspect `Saved/ValeBiome/VergeComparison.json`.

The bake report's `updated_verges` describes only tiles regenerated in that call. It counts verge clumps closest to tracks, headlands and moist banks, and measures the minimum clearance beyond each clump's wind envelope. The `below_grass_radius` count uses a fixed 83 cm reference from the original grasses so the results stay comparable across profiles. In Aster the [nine-plant pasture](Botany/README.md) uses a wider 1.13 m grass footprint and narrow strips of varying height closer to the path.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_verges.py -Render
```

## Woods and farm succession

The [woodland adapter](woodland.py) returns a new configuration. Apply each adapter to the original configuration once. An optional grove raises the suitability of sheltered understorey, fallen wood, ferns, grasses and mature trees inside an irregular expanse. It opens a narrow sight line along the specified yaw, with a second diagonal clearing in the trees. The usual hydrology, terrain and crop restrictions remain active.

```python
from Biomes import woodland

forest = woodland.greywood(region, paths=terrain.paths, fields=terrain.parcels.fields,
                           pasture="frayed", hills=True)
alternative = woodland.grove(region, centre=(14., -130.), yaw=139.,
                             radii=(105., 72.), density=dict(fern=2., shrub=1.4))
eight_years_later = woodland.fallow(forest, years=8.)
```

Coordinates and radii use metres. Each density factor changes that layer's candidate budget across the region. The grove itself changes habitat locally. Leave `density` out to keep the current candidates outside the grove. The Greywood preset raises the budget for broadleaf, seedlings, shrubs, fern, grass and deadwood. It retains explicit zero densities.

`fallow` uses the original crop mask and either a number of years or a function `years(x,y)` for partially farmed sites. Zero retains cultivation. The parcel loses its crop during the first year. Grass and flowers occupy the opening, then saplings and shrubs fill in. Soil and moisture vary recovery speed. At the configured `maturity` the local native ecosystem returns, subject to existing roads, permanent meadow and other controls. Remove retired parcels from the headland survey and any underlying permanent clearance mask to allow recolonisation. The default 30 years is an art setting. This runs on a PCG authoring bake. In-game cereal growth and colour use the [seasonal plant materials](Botany/README.md).

Run the dedicated checks to compare the four stages and the unmanaged region. The saved map contains the mature state. The proof file `Saved/ValeBiome/FallowComparison.json` reports the number of plants on the parcel at each stage.

```powershell
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\test_woodland.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_fallow.py -Render
```

The [broadleaf season pass](Seasons/README.md) applies region-specific
hornbeam and elderberry materials to the placed components. Run it after
regenerating or replacing their PCG stamps. The [grazing profile](Botany/README.md#grazed-plots)
uses the measured grass layer to recruit short clover and fescue near flocks.

## Sheltered slopes

The optional `hills=True` profile fits the near valley's Elderberry and hornbeam thickets, lower scrub and fern-covered seams. It samples heights every 3 m and routes four pulses of rain to lower neighbours. Converging slopes and leeward pockets can retain soil. Convex noses, active chutes, trails, fields, wetlands and high ridges keep their existing cover. The same profile adjusts the stone and litter weights in `survey_maps.materials`, so the slope texture follows the plant patches. The separate `T_Vale_Hills` mask leaves the original PCG channels intact. Apply identical options for a full region and any selective regeneration.

Run `survey_hills.py` with ordinary Python after a regional inspection. It compares all original habitat masks, exports two isolated material surveys to `Saved/ValeBiome/HillsTest`, and projects the three new layers into the terrain around five ValeScenery views. The estimates integrate suitability and distance limits before final PCG competition. They omit occlusion.

With a saved and reopened hillside pass, run `survey_hills.py --readback` to validate actual instance counts, collision, culls, water and route clearances. It also reproduces the first Ground texture, applies the measured fallen trunks and verifies every final texture's SHA-256 digest and channel order against the bake. Use the same landscape, paths and plot settings as the bake. The resulting `AsterHills.json` includes the source survey digest. Then run `Dreams/audit_region.py` to collect the verified measurements.

### Heath and bracken

The optional [moorland profile](moor.py) adds wind-pruned ling and
bracken fans to the existing hillside survey. It compares the slope
across 3 m and 12 m baselines. Thin heath survives on irregular
shoulders beside rock steps. Bracken favours lower, sheltered pockets.
Sharp crests, deeply cut chutes, wet banks, crops and paths keep their
clearances. Both the initial bake and later local edits must use the
same profile.

```python
from Biomes import moor
from Biomes.Botany import plumes
from Biomes.woodland import greywood
region = greywood(t.region(plumes.palette(outcrops.ecosystem())), paths=t.paths,
                  fields=t.parcels.fields, pasture="frayed", hills=True)
region = moor.apply(region)
```

The PCG pass adds one `Moor` volume, a definition and an asset table based
on the Epic PCG Biome Sample. The red and green channels of `T_Vale_Moor`
drive `heath` and `bracken` independently. Blue records a soil weight.
In `survey_maps.materials`, construct `moor.Moorland(hills)` once from
the same `Hillside`. Call its `surface` method after `hills.surface`
with the same arguments to vary stone and litter. The survey leaves
tread and wetness unchanged.

See the [botanical guide](Botany/README.md) for asset creation and the
isolated Greywood comparison. After a saved regional inventory, run
`survey_moor.py` with ordinary Python to estimate candidate counts
against the actual Landscape. Pass `--step 1` for one-metre cells.
The default two-metre study writes `Saved/ValeBiome/AsterMoorStudy.json`.
With the new layers installed, `survey_moor.py --readback` adds actual
placements to `AsterMoor.json`. Both reports include camera projections
for four hillslope views, Greywood and Bell Crag plus two valley views.
The geometric estimates assume the upper size limit of each species
and omit occlusion. They serve to plan a render check. Use the packaged
game to measure frame cost.

The two slope studies use the 16:9 ValeCheck survey lens. A 4:3 view
preserving vertical field of view gives a horizontal focal multiplier
of 0.75. An 80° setting therefore spans 96.42° horizontally. Each
camera report records that effective angle. For a camera whose specified
field of view is already horizontal at 16:9, pass `--focal-scale 1` to
both studies. The slope probes follow the Landscape behind intervening
scenery. The moorland study reports both the number of rays and how
many met the Landscape within the survey.

## Ocean margins and brackish inlets

The optional Littoral biome uses the signed distances, stages and ocean contours in an [Epic Water survey](../Water/README.md). These controls are for vegetation and deposition, with no change to physical water movement.

```python
from Biomes import coast
from Biomes.Botany import plants

region.update(coast.survey(region["water"], swell_from=(.17, -1.), penetration=32.))
region["palette"].update(
    dune=[plants.path("Grass", "B")],
    wrack=[dict(mesh="/Game/Megascans/3D_Assets/OakBranch/SM_OakBranch_01", scale=.29)],
)
```

`swell_from` points toward the incoming swell. The survey samples open ocean along that direction. Headlands shelter the beaches behind them. `penetration` is the horizontal reach in metres over which salt can affect low tributaries. Higher spring channels stay fresh. The survey returns two callables, `salinity(x, y)` and `sea_exposure(x, y)`, both in the range 0–1. A custom field can supply either a painted salinity function alone or both functions.

The optional Tide texture stores landward dune grass, washed-up branches and spray intensity. The same values reduce woodland, freshwater reeds and crops near saltwater and increase exposed beach gravel. A zero salinity survey reproduces the inland habitat rasters byte for byte. Repeat the survey after repositioning the shoreline and include a margin covering the 52 m fetch probes in addition to the normal tile halo when editing locally.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/check_littoral.py -Render
```

The coastal check uses a separate authoring level, `/Game/Vale/Biomes/LittoralTest/L_SaltMarsh`. It reuses the Water example's island and inlet splines, compares the freshwater and saline distributions, then checks the saved map and a repeated bake against the original. The report goes to `Saved/ValeBiome/LittoralComparison.json`. Add `-Extra '-CoastCapture'` to render the estuary mouth and the beach.

## What actually generates the world

The [Epic quick start](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-pcg-biome-core-and-sample-plugins-quick-start-guide-in-unreal-engine) and [reference guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-pcg-biome-core-and-sample-plugins-reference-guide-in-unreal-engine) describe the global and local graphs. The audit loads the installed World Partition example, including external actors, and checks its definitions, child transforms, generators, runtime hierarchy, assembly metadata and filters. See `Saved/ValeBiome/EpicSample.json` for the installed version.

`habitat.py` computes four linear RGB suitability textures. It never scatters points. The Overstory texture stores canopy, conifer and sapling suitability. Ground stores shrub, fern and fallen wood. Grassland stores grass, flower and reed. Geology stores rock, scree and soil moisture. Continuous stand cover, slope, aspect, light, soil, climate, flood frequency estimates and signed bank distance shape the transitions.

The tool extends region-local copies of the sample's Trees and Rocks sampler graphs. Each retains the Epic surface sampler and transforms. Added Get Texture Data, Sample Texture, Attribute Noise and Density Filter nodes turn habitat into seeded point survival. Copies of Shared_Trees, Shared_Rocks, the sample asset tables and biome definitions bind these graphs to local meshes and optional PCG assemblies.

Each padded tile uses Epic's BP_PCGBiomeVolume and a BP_PCGBiomeSpline enclosing the wet margin. LocalBiomeCore builds candidate data, resolves mesh choices and applies generator rules. A BP_PCGBiomeCore consumes the local outputs and spawns the instances. The editor bridge runs independent graphs in batches and waits for completion. The tool calls Clear PCG Link, clips the halo, enforces precise human and shoreline exclusions and removes temporary generator actors. The resulting tagged static mesh components can cook with the ordinary level. Experimental runtime generation is disabled for these stamps.

## Regenerating a river reach

Capture the previous survey before editing a knot. Update the water geometry, resculpt the terrain and force its layer merge. Then read the new survey.

```python
next_water = vale_water.read_field(region=region["id"])
changed = next_water.changed_bounds(region["water"])
if changed:
    update = dict(region, water=next_water, height=updated_height, dirty_bounds=changed)
    local = vale_biomes.bake(world, update)
```

The default survey includes 56 m of influence. Include the old and new physical extents, ecological falloff and 10 m competition halo when setting a custom dirty rectangle. Increase that margin if the terrain edit extends farther. Keep bounds, tile size, seed and global controls fixed for local edits. Perform a full bake after changing these. Habitat rasters are recomputed for the region, while PCG reruns only for intersecting tiles. Other actors and stamps remain untouched. Reimporting a texture at an existing path can leave cached graph output stale, so baking temporarily disables editor result caching and forces synchronous texture import. Both settings are restored.

The two check scripts create isolated test levels using Epic's sample meshes. Neither level belongs in the shipped map list. `BenchComparison.json` and `WatershedComparison.json` include per-tile hashes, exact graph paths, generation counts and mask hashes. Watershed also records surveyed knots and actual positions on the changing bank. Its checks compare a local edit to a complete rebuild after reload, reject duplicate transforms, verify that reeds appear on the new bank and retain an unrelated authored overlook. These checks cover baked static placements. They do not measure packaged performance or prove an ecosystem simulation over time.

After reopening the saved level, check the exact grass packages and their draw ranges.

```python
observed = vale_biomes.inspect(world, region)
assert observed["tiles"] == report["tiles"]
assert observed["live_pcg_components"] == 0
for package, row in observed["meshes"].get("grass", {}).items():
    print(package, row["instances"], row["cull_cm"])
```

### Verifying the Low Water study

After `bend_study.py` has saved and reopened the study copy, compare its
readback and the full regional repeat against the corresponding Aster
inventory. Keep the Aster inventory from the original terrain. Omit
`-ValeInventory` when running the study itself.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $python -B .\RuralAustralia\Tools\Vale\Biomes\audit_bend.py
```

`Saved/ValeBiome/LowWaterAudit.json` identifies the changed banks,
changed tiles, unchanged tile count and the two sampled shore crossings.
The check also verifies every recorded pollinator transform. It checks
individual host placement on unchanged tiles against the Aster inventory.
Where present, yard plants and grazed plots are regenerated using the
edited water field and compared to their saved transforms. This study
leaves the paddock host tiles unchanged. A future study that moves those
hosts would require a survey of its new grass poses.

## Replaying a full scene survey

Run this in ordinary Python after the Aster author has finished saving and
reopening a full `-ValeInventory` build. Keep the corresponding terrain,
water, assembly catalog and plant reports in `Saved` for the duration of
the check. The script runs the independent checks below, including slope
texture replay, each optional plant group present in the region and the
final Electric Dreams inventory.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $python -B .\RuralAustralia\Tools\Vale\Biomes\verify_region.py
```

`Saved/ValeBiome/AsterInventory.json` includes matching evidence from the
current survey. The command fails if the region, support or PCG inputs
change while verification is running. It works with and without the new
yard margins and reed profile. To include a previous triangle test for
unchanged pairs, supply `--prior` and the archived 12-character digest
described below. The checks use the saved world readback. Packaging,
collision traces, final lighting and walking views need separate tests.

To test a moorland addition against an otherwise stable planting, archive
the earlier `AsterSupport.json` and `AsterSupport.bin` as described below.
Pass that digest to `verify_region.py --moor-baseline`. This comparison
checks the exact stored transforms grouped by tile or owner, layer and
mesh. Order within the group can change. The only permitted new groups
are heath and bracken. The two reed variants may switch to their matching
feathered meshes at the same poses. Curated assemblies and landmark trees
must remain in place. The separately authored geology in `strata.py`
is outside this comparison. The placement baseline and the triangle
contact baseline can come from different surveys.

## Water current and marginal vegetation

The optional [river profile](rapids.py) reads the river station array
exported by Epic Water and samples the same Landscape function as PCG.
Call `region = rapids.apply(region)` before `vb.bake`. Use the same
profile for the full and local survey. Omit the call to restore the
ordinary wetland distribution.

The profile measures the longitudinal water-surface gradient, current
speed, bank distance and height of the two facing rock walls. A rapid
can exclude reeds in the bed and immediate bank, with a graded transition
into sheltered ground. The nearest local reach determines exposure.
Level pools retain the prior suitability even on an otherwise steep
stream. The thresholds are habitat controls for this terrain. They do
not calculate fluid forces. A future floating-pad layer can sample
`region["rapids"].weight(x, y, "lily")` for its stricter surface limits.
The existing submerged lake species retain their own depth and speed
filters in [aquatic.py](Botany/aquatic.py).

Only the blue reed lane of `T_Vale_Grassland` changes. The original
wetland envelope still defines Epic Biome's sampling spline so the
edit cannot reseed a neighbouring calm reach by moving the source
volume. Final trim excludes washout sites where bilinear filtering
can interpolate a nearby positive sample. The region stores the
number of affected and fully excluded texels by stream, with the
integrated suitability loss at 8-bit precision. The independent
`survey_hills.py --readback` pass regenerates and checks the masks
and verifies the surviving reed roots on the reopened level.

## Terrain support and visual repetition

The host, grazing and underwater command-line audits also verify each
instanced pose and its material data against the editor's group fingerprint.
The [offline calculation](pose_replay.py) accounts for UE 5.9's float input
quaternion and the rotation extracted from each instance's scaled axes.
Its `pose_sha256` should match the corresponding group hash after reopening.
The digest covers positions to 1 mm for plants and 0.1 mm for insects, plus
the recorded rotation, scale and per-instance data at 0.0001 precision.

Include `-ValeInventory` in the author's `-Extra` switches to export instance data when inspecting the reopened map. This optional step records the exact quantized transforms, local mesh bounds, authored assemblies, height and clearance rasters and water stations. A failure during this export produces a warning and leaves the ordinary inspect result intact. The survey needs a one-metre grid centred on the world origin, as supplied by the Aster region. Run the offline analysis from the repository root.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $python .\RuralAustralia\Tools\Vale\Biomes\support.py --scope Aster
& $python .\RuralAustralia\Tools\Vale\Biomes\Dreams\audit_region.py
```

`Saved/ValeBiome/AsterSupportAudit.json` contains world coordinates in metres and the owner of each priority example. The script rehashes each tile from the instance data and compares it to the saved level's readback and the last bake. For copied levels pass the study's asset scope instead. The regional audit includes the support summary only when the current binary inventory, PCG tile fingerprints and every curated assembly placement hash agree. This catches a moved landmark even if it leaves all the ecological layers untouched.

- A floating candidate has more than 8 cm of clear air between its transformed bounding box and the highest surrounding Landscape vertex, with no likely supporting rock or assembly below. Attached brackets have a separate bark check. The audit reports possible mesh support and positions beyond the terrain grid separately.
- Overhangs may touch the slope away from their pivots. A protected pivot intersects a human clearance zone at pedestrian height. Both cases warrant a camera check. The survey uses conservative bounds and cannot establish triangle contact or walkability.
- Neighbour checks flag a nearby repeat of the same substantial mesh within 11 degrees of yaw and 5.6% scale. Review their silhouettes from a path before changing placement. Small blades and litter are excluded.
- The trunk check reports trees with pivots closer than 43 cm and less than 75 cm of vertical separation. The two selected hornbeam assemblies provide matching tree and ivy pivots. A separate check flags a climber without a matching host within 2 cm.

The young hornbeam also supports two fern mounts above its root. The audit reconstructs their source attachment frames in each tree's actual pose, including signed scale, and records the maximum residual. These mounts appear in `registered_mounts`. For the optional [pasture profile](Botany/README.md), the inventory keeps the separate low-herb clearance mask used at trail stops.

Use the optional contact pass for the highest-priority gaps. Ordinary Python prints the proposed workload. The editor runs Geometry Script intersection tests on the original mesh triangles and does not open or save a level. Run one phase at a time with room for two large editable meshes.

```powershell
& $python .\RuralAustralia\Tools\Vale\Biomes\contacts.py -ContactScope=Aster -ContactPass=Plants
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/contacts.py -Label PlantContacts -Extra '-ContactPass=Plants'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/contacts.py -Label StoneContacts -Extra '-ContactPass=Stone'
```

The pass checks the short list in `floating_candidates.examples`, capped at 24 per layer. It rejects non-overlapping oriented boxes, then checks triangle pairs in world space. A connected group of questionable objects is supported only if a member touches geometry outside the group. A closed cluster with no external contact remains under review. Small grasses, flowers and similar soft leaves do not provide structural support. This test covers meshes in the inventory, so a separate actor omitted from that export could still contact a suspect. Inspect priority frames before editing anything.

`<scope>ContactsPlants.json` and `<scope>ContactsStone.json` contain the tested counts, asset versions, priority coordinates and package paths. Interruption after a completed batch is resumable if the support digest and asset timestamps match. Reopen the map and renew its support inventory after changing a pose. The regional audit incorporates a phase only when its input digest and package versions still match.

### Rechecking unchanged pairs after an edit

Before replacing a known inventory with an edited region, save the original measurements and both completed contact passes together. Use a fresh directory named for the first 12 digits of the original support digest.

```powershell
$folder = ".\RuralAustralia\Saved\ValeBiome"
$prior = (Get-Content "$folder\AsterSupport.json" -Raw | ConvertFrom-Json).sha256.Substring(0,12)
$directory = New-Item -ItemType Directory -Path "$folder\Prior\$prior" -ErrorAction Stop
foreach ($suffix in 'Support.json', 'Support.bin', 'ContactsPlants.json', 'ContactsStone.json') {
    Copy-Item -LiteralPath "$folder\Aster$suffix" -Destination $directory
}
```

After the next level inspection and `support.py` run, recheck those pairs under ordinary Python.

```powershell
& $python .\RuralAustralia\Tools\Vale\Biomes\contacts.py "-ContactReplay=$prior"
& $python .\RuralAustralia\Tools\Vale\Biomes\Dreams\audit_region.py
```

The replay verifies the archived inventory and both phase digests. It keeps only positive triangle intersections whose two package paths, timestamps, owners and entire measured transforms match. It rebuilds connectivity against today's candidates, so two touching plants that have lost their only grounded neighbour still appear under `unresolved`. The output is `AsterContactsReplay.json`. Renew the affected editor passes if any are unresolved, if the mesh files changed while keeping their timestamps, or if the intersection method changed.

### Cliff projections above open water

A thin rock can touch the cliff inland while projecting an unnatural shelf over a waterfall. The `river_ledges` check samples an inset seven-by-seven grid on the lower face of each wide, shallow oriented bound. It flags at least five samples suspended over 80 cm above the higher of terrain or water. `overwater_trunks` records greenery belonging to a landmark above the channel. The water mask alone can include a dry island rising above lake level.

```powershell
& $python .\RuralAustralia\Tools\Vale\Biomes\ledges.py --scope Aster
& $python .\RuralAustralia\Tools\Vale\Biomes\ledges.py --scope Aster --move Stack 1.5 1.0 0.1
```

The second check tests continuous rock support under each suspended sample along vertical rays through oriented bounds. The optional `--move` arguments are owner and XYZ offsets in metres, relative to the exported pose. Repeat the argument to test several translations. These trials write a separate `<scope>LedgeTrial.json` and leave the level unchanged. Open space beneath a projection is useful evidence of a cantilever. Overlapping bounds can overestimate contact, so confirm the silhouette from water level.

The same check records each assembly tree whose trunk pivot falls at least 25 cm inside the water footprint. It compares root height with local terrain first, then checks the vertical interval of neighbouring rock bounds at the pivot. The `continuous_to_bed` flag tests the entire column below the root. A root can intersect an overhanging shelf with an air or water gap underneath. Use the recorded owner, mesh and instance number to locate it. The separate `underwater` list includes shelf undersides within 80 cm of stage or deeper, where at least 40 cm of water covers the terrain. A submerged projection triggers this list with five or more suspended samples over 23 cm above the bed. These cutoffs identify camera locations worth inspecting on a dive.

For the stacked stones beside Millrace, `balance.py` reads the Aster inventory and uses Geometry Script on the original mesh to test direct triangle intersection. A separate 2 cm vertical ray grid estimates the XY area where the top of the lower stone reaches the underside of the upper one. This estimate assumes solid pieces without internal hollows. `MillraceBoulder.json` records both measurements.

