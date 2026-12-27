# Electric Dreams in the Vale

The migration keeps Epic's original `/Game/PCG` packages intact. Authoring produces project-owned graphs and assemblies in `/Game/Vale/Biomes/Dreams`. The [Electric Dreams overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/electric-dreams-environment-in-unreal-engine) and [PCG walkthrough](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-in-electric-dreams) explain the sample's composition approach.

## Region integration

Use the [biome workflow](../README.md) with a real Landscape and the current Water survey. The palette helpers leave the caller's dictionary unchanged. Call the manual placement function separately from vegetation regeneration so an edit to a stream does not discard an approved landmark.

```python
from Biomes import vale_biomes
from Biomes.Dreams import palette as ed

region["palette"] = ed.blend(local_meshes)
region["windthrow"] = ed.windthrow()
stamps = vale_biomes.bake(world, region)

catalog = ed.pieces()
features = ed.place(world, [
    dict(name="LowerRapid", kind="Rapids", x=44., y=-31., z=8.24, yaw=12., scale=.6),
], region=region["id"])
```

All input coordinates and returned bounds use world metres. Yaw uses Unreal degrees around +Z. Positive 90 degrees rotates local +Y toward world −X. Each name identifies one persistent placement. Reusing the name replaces only that stamp. Pass `replace_all=True` with a complete nonempty list to retire other manual features in the same region. The caller backs up and saves the map. After reopening, compare `ed.inspect(world, region["id"])` with `features` and compare the `tiles` from `vale_biomes.inspect` with `stamps["tiles"]`.

### Manual landmarks

Dimensions are unscaled XY bounds of the retained meshes. The Z column gives the highest point above the anchor. Large rocks and roots can extend well below ground. Inspect the foot of the cliff and the player route after placing a feature.

| Kind | Footprint | Z | Anchor and orientation |
|---|---|---|---|
| RootBank | 12.6 × 17.3 | 5.6 | Shoreline toe, +Y toward the channel, tall bank on −Y |
| IvyBank | 20.8 × 20.9 | 5.7 | Waterline outcrop with a rooted, fern-covered bank |
| Boulder | 11.6 × 9.7 | 4.5 | Embedded at ground level, elderberry and roots on +Y |
| Rapids | 9.5 × 12.0 | 2.0 | Slightly below the water surface, flow along local Y |
| Tor | 16.1 × 10.1 | 12.6 | At the base of an isolated rock outcrop |
| Escarpment | 23.2 × 20.3 | 37.6 | Rear embedded into steep terrain, +Y downhill |

The placement graphs retain the two Copy Points branches, actor query and attribute-selected static mesh spawner from `SmallAssemblyGraph`. A UE 5.9 Load PCG Data Asset node replaces the legacy data source. The tool stamps the generated components using Clear PCG Link and sets draw ranges and collision by mesh family. Pass `collision=False` for distant scenery. Collision depends on the source mesh's available geometry.

The optional `trim_ivy=True` argument to `ed.place` removes one unsupported leaf only at each of five verified root-bank positions in Aster. Epic's `EmbankmentRoots_01_PCG` contributes the original source point 149, actor 151, with no children. The derived `Recipes/PCG_RootBank`, `PA_RootBank` and `Placements/PCG_SetRootBank` retain the complete 198-piece arrangement. After clearing the PCG link, the placement checks the actual ivy mesh and pivot within 2 mm. The affected stamps have 197 instances and a `ValeDetachedIvy.Source149` audit tag. A changed bank pose or different region keeps the full composition. New candidate positions need their own [surface check](../README.md).

Run `audit_ivy.py` under ordinary Python with the pre-trim inventory and completed plant contact report to reconstruct all six matching ivy frames per root bank. The report `Saved/ValeBiome/AsterIvy.json` records which measured sites qualified and the largest discrepancy between the original and placed point distances. After trimming, rerun with the new level readback and inventory. `AsterIvyReadback.json` verifies every remaining ivy pivot against its original source point and checks that the five omitted points are absent.

### Distributed communities

`ed.blend` adds assembly choices to the supplied layers. It preserves the relative weights of existing rows. The optional `factor` from 0 to 2 scales the requested shares before pruning and competition.

| Community | Layer | Default share | Electric Dreams source |
|---|---|---|---|
| OldHornbeam | canopy | 9.5% | Ditch / ASM_HornBeamJungle_02 |
| YoungHornbeam | sapling | 7.5% | Ditch / ASM_HornBeamJungle_04 |
| Coppice | sapling | 0.8% | LargeAssembly / HornbeamJungleV1 |
| NurseLog | fallen | 28% | LargeAssembly / FallenTree |
| Shingle | scree | 1.4% | Ground / Asmbl_RiverbedRocks_00 |
| Sandstone | rock | 9.4% | LargeAssembly / RockLayer2 |

Each `Recipes/PCG_<kind>` graph derives from Electric Dreams' SmallAssemblyGraph. It reads a legacy PCGBlueprintSettings asset, applies the actor transform and evaluates Epic's SG_CopyPointsWithHierarchy. The author filters mesh families for this climate and preserves the selected world-space transforms, parent relationships, materials and source point indices. Removed ancestors are bypassed. The exporter rebuilds the Root and Points metadata with typed mesh and material references for PCG Biome Core. The resulting `PA_<kind>` assets are consumed by the ordinary Biome Core assembly instancer.

The optional windthrow pass first scatters deadwood with the same PCG Biome system. The terrain screen adapts the forest sample's DiscardPointsInBumpyAreas projection branch to broad logs on gentle slopes. `ed.windthrow(screen_ground=False)` disables that screen. The tool measures both endpoints of each actual spruce trunk, opens the canopy above it and favours ferns, seedlings and damp soil around the log. Intersections use the strongest influence once. Remaining water and settlement exclusions still apply. The secondary patch is baked at authoring time. Character actions during play do not trigger this pass.

The screen projects probes two metres either side of the trunk candidate. It uses the original forest graph's SampleDistance and NormalThreshold constants, with a 38 cm HeightThreshold. Its legacy output accepts any type, so a spatial filter and a conversion to point data precede the Biome sampler's tilt and scale.

Four shelf fungus colonies grow on the NurseLog. The author uses Geometry Script ray queries against the source spruce to locate supported bark, then records each colony as a child of that log in the assembly. Positive source indices identify Electric Dreams points. Negative indices identify the added fungal colonies. After tile clipping the tool checks every surviving colony against the parent transform, including trunks in adjoining tiles. It removes newly generated colonies that have lost their support. If an edit would leave an existing colony unsupported in another tile, extend the update bounds.

## Rebuild and verification

Run after migration, creating the climate collection and surface material, and compiling the editor module. Ordinary runs verify existing generated packages. Use `-Extra '-RefreshDreams'` to refresh all point sets after changing the selection. To regenerate one, use `-Extra '-RefreshDreams -Assemblies=NurseLog'`. Source recipes remain independent assets so reruns preserve edits to the project-owned graph.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/plants.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Dreams/author.py -Label BuildAssemblies
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Dreams/check_assemblies.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/check_watershed.py -Render -Extra '-Dreams'
```

The check levels belong to the authoring kit. Keep them out of the game's cook list. Allow time for first-use Nanite, virtual texture and shader compilation. The evidence files live in `Saved/ValeBiome`.

* `Dreams.json` lists each source and its upgraded graph, bounds and retained meshes.
* `BarkContacts.json` records actual wood thickness, attachment points and support variation.
* `AssemblyComparison.json` checks all six manual pieces, including a rotated and scaled frame for every mesh before and after reload.
* `RiverProofComparison.json` checks a live river knot edit, local regeneration, repeatability, reload and a complete rebuild. `RiverProof_*.png` shows the original and changed channel through fixed cameras. Pass `-SkipRiverCapture` to skip those exports.

### Real-time camera studies

The editor exports are useful for geometry checks. They can miss Water's mesh, virtual texture detail and settled lighting. For the actual renderer, create four isolated study maps and launch each in Unreal game mode.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Dreams/check_views.py -Render
.\RuralAustralia\Tools\Vale\Biomes\Dreams\Views.ps1
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Dreams\audit_views.py
```

`Reach` and `Bend` use the same camera. Their source river knot moves 16 m in X. Each map retains its own Landscape, wetness and ground texture, Water actors and PCG stamp. `Pasture` and `Walk` have identical vegetation and look at the same target from 53 cm and 164 cm above the terrain. Use `-View Pasture` on the second command to run one camera. Pass `-Extra '-BankView'` on the first command for a lower, downstream viewpoint that also shows the far limit of the fixture.

The camera script runs the engine's AgentCapture after 65 settled frames. It checks the saved camera position, rotation, map and requested dimensions against the new PNG's sidecar. Inspect the files under `Saved/ValeBiome/GameSession/Saved/Agent`. The rendering defaults to 1536 × 864 with isolated user settings. Each map's authoring readback lives in `Saved/ValeBiome/Study_<name>.json`. Keep these small test levels out of the game cook list. Standalone editor game mode does not exercise a packaged executable.

The final command compares the two game captures to the `-Dreams` watershed proof, verifies the same camera and rendering settings, rechecks actual reed distances from the spline and compares unchanged tile hashes. `Saved/ValeBiome/RiverViewComparison.json` records the knot displacement, cross-section reed positions, changed mask texels and image digests.

### Regional audit

After the Aster ecology pass and map reload, compare the persisted placements to their source recipes and check that all mesh packages are present.

```powershell
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Dreams\audit_region.py
```

`Saved/ValeBiome/AsterInventory.json` reports tile and layer counts, distinct mesh packages, cull checks, deadwood and fungi, and the number of curated landmarks. The `exclusive_instances` field counts individual meshes that can be attributed to exactly one Electric Dreams community within a layer. Meshes available as individual choices or shared by multiple communities are excluded from this attribution. Each community can contribute several meshes per placement.

### Underwater footing check

The optional `footings.placements(terrain, patches)` generator seats existing stone scans under the thin ledges in `Rapids`, `IvyBank` and `RootBank`. It accepts the same attachment dictionaries as `ed.place`. Omitting `patches` selects Aster's active river sites. Feed the resulting tuples into the regional rock instancer with the other solid strata, once per level. Regenerate after editing the channel or its bed. Each centre uses the nominal water level, leaving the upper tips of stones free to emerge at low water.

Run `audit_footings.py` against the `-ValeInventory` survey before placement for an estimate. After reopening the saved level, run it again with `--readback` to require every planned transform. The report in `Saved/ValeBiome/AsterFootings.json` compares the same vertical samples with and without the fitted rocks. It includes gaps greater than 52 cm at least 68 cm deep, with a second count for gaps exceeding 1 m. These tests use oriented mesh bounds. Inspect the nearest swimmer view to judge the actual stone silhouettes and clearance.

