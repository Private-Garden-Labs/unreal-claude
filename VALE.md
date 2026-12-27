# Building Aster Vale

Open `/Game/Vale/Regions/L_AsterVale` in Unreal Engine 5.9. The playable landscape is 1,008 metres across, sampled at one metre on a 1,009 × 1,009 grid. North is +X and east is +Y. The old mill gauge defines the height datum. Coordinates in [basin.py](RuralAustralia/Tools/Vale/basin.py) use metres and degrees. Unreal positions and speeds use centimetres and centimetres per second.

## Follow the water

The high spring fills Glass Tarn. Fell Beck cuts a hanging valley above Seven Veils. The lip sits at 28.1 m and the pool at 11.8 m. Aster runs past the wheel, through the bridges and into the Mere. Low Water leaves to the south. The wetland has its own channel and shallow basin. The two towers and a drowned road show where the valley used to be passable.

The broad trough, small upper basin and abrupt side valleys draw on [glacial landforms](https://www.nps.gov/subjects/geology/glacial-landforms.htm). For changes to the banks, look at [Forest Research on riparian woodland](https://cdn.forestresearch.gov.uk/2024/07/UKFSPG028_Riparian-woodland_web-compressed-2.pdf). The working fields, stone boundaries and isolated outbuildings draw on [the field barns of Nidderdale](https://nidderdale-nl.org.uk/about-us/dry-stone-walls-and-field-barns/). This is fictional terrain. Erosion, settlement and the old water line are authored interpretations.

| Stage | Authoring input | What changes |
| --- | --- | --- |
| [Epic Water](RuralAustralia/Tools/Vale/Water/SCENE_AUTHORING.md) | `basin.hydrology()`, styles, control stations and lake outlines | River and lake actors, Water Zone, plunge, floating wood and sampled field |
| [Landform](RuralAustralia/Tools/Vale/landform.py) | The actual Unreal splines sampled every metre, valley relief, parcel polygons and route grades | Merged Landscape, beds, sediment aprons, pads, clearances and masks |
| [Surface](RuralAustralia/Tools/Vale/surfaces.py) | Survey textures, track wear, material parameters and Electric Dreams scans | Terrain, furrows, ruts, doorstep wear and dampness |
| [Habitat](RuralAustralia/Tools/Vale/Biomes/README.md) | Grade, exposure, canopy, moisture, human clearance and the region seed | Regional samplers, biome definitions, actual PCG output and tagged instance groups |
| [Composition](RuralAustralia/Tools/Vale/Biomes/Dreams/README.md) | Electric Dreams hierarchies, bank stations, measured logs and art-directed groups | Fallen trees, fungal colonies, tangled banks, stone ledges and ground litter |
| [Settlement](RuralAustralia/Tools/Vale/Hamlet/) | `SITES`, door orientation, wheel side, water elevation and delivery routes | Occupied houses, workshops, gardens, moving parts, lighting and witnesses to trade |
| [Play](RuralAustralia/Plugins/RuralExplorer/Source/RuralExplorer/Private/) | Named markers, gameplay components and [local or server history](RuralAustralia/Tools/Vale/Life/README.md) | Walking, travel, swimming, weather, the working day and consequences of earlier visits |

## How the Epic systems connect

**Water owns the survey.** [Epic Water](https://dev.epicgames.com/documentation/en-us/unreal-engine/water-system-in-unreal-engine) generates the spline geometry, surface queries and water mesh. Build the water actors first, then read their splines and carve the bed in the regional height field. A second independent Landscape carving pass would cut the channel twice. Supply the width across both banks, depth and speed at each river station. Split a free fall into two water bodies with a matching lip and pool. The waterfall surface and local contact effects use project materials. The [runtime notes](RuralAustralia/Tools/Vale/Water/README.md) distinguish those effects from the buoyancy, water queries and Niagara interaction solver.

**The biome stamps are editor output.** Aster uses 16 padded tiles in one persistent level. The [PCG Biome Core and Sample](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-pcg-biome-core-and-sample-plugins-quick-start-guide-in-unreal-engine) Trees and Rocks sampler derivatives feed the local and global Epic graphs. `BP_PCGBiomeVolume` and `BP_PCGBiomeSpline` supply biome data. `LocalBiomeCore` evaluates local choices. `BP_PCGBiomeCore` spawns instances. The editor bridge waits for generation before detaching the result with Clear PCG Link and clipping the overlap. This retains the real instances at cook time without starting a generation job when a player arrives. Keep the independent `asset_scope` for experimental copies.

**Electric Dreams supplies rules as well as assets.** [Epic's workflow](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-in-electric-dreams) assembles environmental detail in hierarchies. `/Game/PCG/Graphs/SmallAssembly/SmallAssemblyGraph` and `/Game/PCG/Assets/PCGCustomNodes/SG_CopyPointsWithHierarchy` underpin the converted recipes in `/Game/Vale/Biomes/Dreams`. The conversion reads original local transforms, parents, mesh and material references. The projects use different PCG versions, so derived data assets and typed attributes carry the hierarchy forward. Keep source paths intact. See [the catalogue](CATALOG.md) for provenance and the asset search tool.

A measured nurse log opens a canopy gap and carries bracket fungi. A bank assembly locates itself relative to a station and its tangent. An authored tree or bridge stays under its own owner. Clearing a single owner and keeping these kinds of work separate is essential to bounded edits.

**The horizon is scenery.** The surrounding cirque extends beyond the playable area. The player, swimmer and bicycle stay inside the surveyed boundary. This level uses culling, instances, Nanite and authored mesh fallbacks. World Partition was inspected in the Epic sample. There is no runtime cell streaming here. Reassess streaming, HLODs, cross-cell references, simulation interest and ownership before joining several regions.

## Editing without losing work

Run from the checkout root in PowerShell. Use [the Mac workflow](MAC.md) for Apple Silicon. Keep one editor writer at a time. Close the GUI editor before running the headless editor. Use a hydrated private Content checkout and the matching installed vendor plugins. `-Render` means offscreen commandlet rendering. Landscape merging, PCG textures and graph evaluation require it.

```powershell
$tools = '.\RuralAustralia\Tools\Vale'
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
.\Build.ps1 -Check
.\Build.ps1 -EditorOnly
& "$tools\Run.ps1" -Script verify_preset.py
& "$tools\Run.ps1" -Script assemble.py -Render -Label Readback -Extra '-ValePass=verify'
```

Verify the stored Landscape and inputs **before** editing. `verify` reloads the regional map, checks markers, products and transforms and refreshes the survey and walking test files under `RuralAustralia/Saved/Vale`. It leaves the map untouched. A changed input is expected to fail this test until regenerated. Read the log for the first divergence. The commandlet backs up affected regional maps under `Saved/Vale/Before` before a write. Before editing a kit, also preserve the relevant private assets and their materials. Several kits have their own backup folders. Keep backups until the Windows build has passed.

### River or shoreline

1. If editing by hand, back up the map first. After moving and **saving** the water spline in Unreal, close the editor and export the saved controls.
2. Compare `Plan.json` and `Editor.json` in the new `Saved/Vale/Edits/Survey-*` folder. Transfer the intended stations to `basin.hydrology()`. `Curve.json` records the sampled result. The capture step does not modify the source file. For a numerical edit directly in `basin.py`, skip the capture.
3. Run the water pass, then the readback. Inspect the affected reaches and both ends of a crossing. Water-only changes leave authored structures and travel markers fixed. If a change moves the river past a landing or bridge, redesign the crossing and regenerate the whole region.

```powershell
& "$tools\Run.ps1" -Script assemble.py -Render -Label Capture -Extra '-ValePass=capture'
& "$tools\Run.ps1" -Script assemble.py -Render -Label River -Extra '-ValePass=water'
& "$tools\Run.ps1" -Script assemble.py -Render -Label Reload -Extra '-ValePass=verify'
```

The edit compares current and previous hydrography **and** the actual merged height grid. It includes a margin around changed heights. Only intersecting biome tiles and affected bank assemblies are candidates for replacement. Shared survey textures, surface detail, sound and derived contact groups may still need a regional pass. Compare the saved stamp fingerprints, assembly owners and fixed landmark transforms. A clean no-op skips the save. Store authored objects outside generated groups and give the builder their exclusion footprint. Tag protected objects `Vale.Protect` for the transform audit. A tag alone cannot keep vegetation away.

### Choose a pass

Use `& "$tools\Run.ps1" -Script assemble.py -Render -Label MyEdit -Extra '-ValePass=ecology'` with the pass that fits the edit. Use a new label when keeping evidence. Refresh switches replace project-owned kit assets. An ordinary placement pass can reuse the existing kit.

| Pass | Use it for |
| --- | --- |
| `all` | Coordinated terrain, architecture, surface, vegetation and hydrology changes. Use this after a regional layout edit. |
| `ecology` | Re-evaluate the biome rules on the saved terrain, then reattach pollinators. `-ValeInventory` also writes placement inventories. |
| `geology` / `strata` | Refit directed compositions, or limit work to fitted rock bands and gravel. |
| `sites` | Rebuild village, crossings, signs, stock and route anchors on unchanged terrain. |
| `history` / `signals` | Refit the former crossing and household details, or the tower, markers and market logic. |
| `sound` / `sky` / `ridge` / `flight` | Change one of the atmosphere, horizon or invertebrate layers. |
| `features` | Refresh the ground, built features and composition while iterating. Follow with `ecology` after terrain or clearance changes. |

The `base` pass is for initial construction. Use `all` when producing a player map. Rebuilding the landscape material uses `-RefreshSurface`. For crossing geometry, include `-RefreshCrossings`. For changes to the ridge mesh or its material, include `-RefreshRidge`. Look up the corresponding switches in [assemble.py](RuralAustralia/Tools/Vale/assemble.py) for other kits. Confirm the last line says the selected pass completed and check `Saved/Vale/Region.json`. Validate the settings and cook list again before packaging.

## Repeat the bend experiment

Work from a verified main level. This example deliberately changes the fifth station on Low Water at X = −354 m, moving it east from Y = 46 m to Y = 62 m. The flow, depth, width and seed 41729 remain constant. [bend_study.py](RuralAustralia/Tools/Vale/bend_study.py) saves a separate map and survey material under `/Game/Vale/Studies` with the scoped biome assets in `/Game/Vale/Biomes/LowWaterStudy`. It checks the source hashes again at the end. Keep those study packages out of the cook list.

```powershell
& "$tools\Run.ps1" -Script bend_study.py -Render -Label BendStudy
& "$tools\Review.ps1" -Label OldBend -Test '-ValeReaches'
& "$tools\Review.ps1" -Label NewBend -Study -Test '-ValeReaches'
```

Read `Saved/Vale/LowWaterStudy.json`. The result must show nonempty changes in both PCG output and bank compositions, identical local, reopened and full tile results, and unchanged landmarks. Compare `Vale_Study_02.png` for the shifting bank and `Vale_Study_05.png` for the upstream control. The original measurements and later revisions are recorded in [the progress log](PROGRESS.md). Add further matching pairs to [shots.json](RuralAustralia/Tools/Vale/shots.json), using different review labels to preserve earlier captures. Run `& $python -B "$tools\album.py" --final` after collecting every listed frame.

## Reuse in another valley

Keep shared assets under their existing paths. Start with a new region ID, a different level package and a separate survey file. Use the supported region arguments in the individual modules. The current `assemble.py` orchestrator and several gameplay bindings are specific to Aster.

| First use | Second use | What carries over | What to provide |
| --- | --- | --- | --- |
| Glass Tarn | Snipe Fen | Water bodies, zone, field sampling, grade and contact logic | Another closed outline, shallow depth, `Marsh` style and low elevation |
| Fast water near the mill | Drift on the Mere | Buoyant timber and Water queries | A spawn in a lake and its yaw. Current comes from the body. |
| Aster's main banks | The Low Water study | Source assemblies, fit rules, English ivy, deadwood and herb samplers | A new station, scoped output and verification. The local update reuses unaffected tiles. |
| Weirfold | The second settlement study | Modular building kit, door and stair tests, timber and slate | New site table, mirrored wheel side and race. Recheck slopes and clearances. |
| Mill pool | Fen | Ducks, surface following and instancing | New colony centre, population and obstacles |
| Iona's work at Greenbank | Tom at the mill | Travel graph, calendar, event and memory model | Home, job, work hours, production rules and reachable destinations |

For a new settlement give the renderer a `SITES` plan and let `weirfold.build` place the kit. Grade its pads beforehand. Reuse the road path and clearance functions in the ground material and the PCG rules. Then add graph nodes, resident destinations, sound sources and survey labels. A mesh alone has no work schedule. For new territory, also revisit the playable boundary, map scale, camera stops, Water collision and the explicit cook list.

## Verify the game

```powershell
.\Build.ps1 -Check
.\Build.ps1
& "$tools\Proof.ps1" -Group All -VerifyDefaults
```

Use `-VerifyDefaults` for a 4K Balanced / 60 FPS profile. Omit it for intentionally different saved settings. The suite uses `Builds/Preview/RuralAustralia.exe` and separate test histories. For example, `-Tag LatePass -Group Terrain,Tour,River` runs the capsule sweep, the eight arrivals and the water tests. Use fresh tags when repeating a suite. Never run two instances in the same profile at once. The offscreen camera checks use a controlled time of day. The restart tests use a numbered series. The optional temporary authority in the boot test runs on loopback and needs no external model.

Inspect the images as well as the pass markers. Look at the first-person view, camera changes while paused, near and far water, submerged masonry, bank transitions, tower silhouettes, moving people, route edges and field boundaries. `frames.py` checks the actual NGX source and destination, the live cap, eight seven-second samples and wall-clock outliers. This is a fixed-view workload. The continuous walk, audio mixes, weather and cold startup checks cover different conditions.

Review the actual IoStore list with `& $python -B "$tools\package_audit.py" --preview`. After verifying the build, close the game, use the matching ID in [the publication procedure](AGENTS.md) and run `& $python -B "$tools\package_audit.py" --play`. Leave the prior build, its saves and the test history in the locations managed by `Build.ps1`.
