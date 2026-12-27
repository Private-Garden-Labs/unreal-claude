# Meadow, wetland and arable plants

The kit lives under `/Game/Vale/Biomes/Botany`. Each species has two forms named `SM_Vale_<Species>_A` and `SM_Vale_<Species>_B`. The point of origin is on the soil surface. Dimensions below describe the unscaled geometry above ground. The mesh bounds include an extra margin for wind.

| Species | Height | Near triangles A / B | Far triangles A / B | Silhouette |
|---|---|---|---|---|
| Grass | 31–67 cm | 1,045 / 1,113 | 34 / 51 | Interlocking grazed shoots below taller flowering bunches |
| Lupin | 73–84 cm | 3,366 / 2,244 | 84 / 56 | Blue and violet spirals of pea flowers and palmate leaves |
| Oxeye | 63–69 cm | 2,533 / 1,811 | 143 / 107 | Irregular rays, raised gold disc florets and toothed leaves |
| Reed | 142–162 cm | 896 / 1,120 | 56 / 70 | Alternate blades and loose plumes |
| Cattail | 129–149 cm | 482 / 723 | 26 / 39 | Broad emergent leaves and cylindrical brown spikes |
| Oat | 97–103 cm | 1,860 / 1,860 | 64 / 64 | Twelve culms with pendent grains and awns |
| Bracket | Attached to bark | 1,848 / 1,386 | 144 / 108 | Overlapping zoned shelves with pale edges |
| Verge | 21–23 cm | 802 / 552 | 25 / 14 | Fescue mixed with clover and ribwort plantain |

Use `from Biomes.Botany import plants` and merge `plants.palette()` into the layer palette. The optional `plants.crops()` returns the two oat mesh paths. See [Biome authoring](../README.md) for cultivation masks, instancing and regional regeneration.

The two bracket fungi use a bark attachment pivot and grow along local +Y. Their wind weight is zero. The [Electric Dreams author](../Dreams/README.md) fits them to the surface of an actual fallen spruce.

Grass, flowers and reeds in `plants.palette()` reserve a `clearance_radius` in metres around paths and human exclusions. The radius covers the outer tips, allowed tilt and an 8 cm wind allowance. The author increases this clearance for enlarged instances and checks the geometry at all three LODs in `test_forms.py`.

The [margin survey](../margins.py) adds `plants.roadside()` beside paths and cultivated plots. The clover and ribwort meshes reserve 34 cm, allowing the shortest plants nearer the tread than the 83 cm pasture clumps. Both variants have a 41 m end cull distance.

## Unmown pasture and trail edges

The optional pasture profile replaces just the grass and verge rows. Four broad grass patches distribute loose tillers and grain heads across their whole footprint. Three narrow verge patches follow the surveyed tangent along the trail or a parcel boundary. The shorter plants use the low-herb clearance mask at stops and bicycle parking. Settlement exclusions, the road tread, the field interior and water still constrain growth.

| Mesh suffix | Height | Near / middle / far triangles |
|---|---|---|
| Bent | 64 cm | 850 / 152 / 33 |
| Brome | 57 cm | 874 / 161 / 35 |
| Fescue | 49 cm | 778 / 125 / 31 |
| Cocksfoot | 48 cm | 820 / 146 / 33 |
| WhiteClover | 21 cm | 584 / 133 / 13 |
| Plantain | 30 cm | 569 / 128 / 13 |
| Yarrow | 33 cm | 560 / 113 / 13 |
| FineBent | 13 cm | 192 / 36 / 6 |
| Woodrush | 19 cm | 188 / 36 / 6 |

These are individual packages named `SM_Vale_<suffix>` in the same folder. Build the ordinary plant kit first, then run the profile author. It reuses the meadow material. Use `-Extra '-Frayed -RefreshSward'` after editing this geometry, or `-Extra '-Frayed -VerifySward'` to inspect the saved packages without modifying them.

The tallest shoots have three segments, with a steep basal growth angle and a heavier outer tip. Successive crowns alternate two shorter curves with prostrate growth. The near mesh uses thirteen triangles per crown. The middle and far meshes retain the height of the crest where a tip bends down. Pigments range from cool shaded green to muted dry ochre. To refresh just these seven meshes, add `-TallOnly` to the refresh command. It leaves FineBent and Woodrush untouched.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/author_sward.py -Extra '-Frayed'
```

```python
from Biomes.woodland import greywood
region = greywood(t.region(palette), paths=t.paths, fields=t.parcels.fields, pasture="frayed")
```

In another biome, call `Biomes.margins.verges(region, paths, fields, pasture=True)` directly. Paths use a half width and stations in world metres. Supply `herb_space(x,y)` to grant short plants more space than trees at stops, or omit it to keep the ordinary mask. Verge strips reserve 32 cm on either side plus a slope allowance. A bend can shorten the strip or reject it. Wider grass patches reserve 1.13 m. Complete a full bake after changing profiles.

The `"frayed"` setting adds fine bent and woodrush to the seven-plant `True` profile. The shorter, darker shoots compete according to moisture, aspect, proximity to the tread and a continuous pattern of local openings. Short stems fill gaps between adjacent swaths of taller growth. Both the width and length of a strip vary with wear. Its height varies independently. Each strip checks its ends and centre against the tread, crop edges and bank. On moist ground just above open reeds, a narrow band of low grass follows the actual water contour. The saltwater mask suppresses this inland treatment near exposed shores.

The optional survey uses Aster's saved terrain and water data. `SwardSurvey.json` estimates local cover and candidate cost from the masks. The separate editor check uses a real 126 m Landscape crop, instanced grass and the Aster ground material. It compares two planting passes, saves and reopens `/Game/Vale/Biomes/Study/L_Sward`, then projects actual blade tips near Greenbank and Greywood. `Study_Sward.json` records cover in dry 20 cm cells and nearest surveyed tip positions. The optional final command captures the isolated fixture from walking height in the game renderer.

```powershell
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Botany\survey_sward.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_sward.py -Render
.\RuralAustralia\Tools\Vale\Biomes\Dreams\Views.ps1 -View Sward
```

For the nine-plant check add `-Extra '-Frayed -ValeInventory'` to the editor command and pass `-View Frayed` to the game capture. That variant uses its own `L_Frayed` level and `Study_Frayed.json`. Both game views share a camera. The optional switch `-CaptureLayers` saves diagnostic foliage-only frames in the editor. The Landscape can be missing in those captures, so use the standalone game to judge actual terrain colour.

Run `audit_cover.py --scope Aster` under ordinary Python after reopening the regional level with `-ValeInventory`. The report `Saved/ValeBiome/AsterCover.json` measures physical blade coverage in dry 20 cm cells around four stops, with separate 4 cm and 7 cm height cutoffs. It reports the nearest sampled blade to the road edge, the three height percentiles and the mean linear vertex colour luminance per verge band. These measurements omit wind displacement, shading and distant LOD reduction. The path survey uses its own digest when supplied. For older inventories the script reconstructs roads from the current terrain source and reports any difference from the saved terrain.

### Grazed plots

`terrain.region()` supplies the livestock ellipses in metres as `(name, x, y, half_width, half_depth, animals)`. Reserve these areas in the tree and stone clearance after copying the original herb clearance. The frayed pasture profile keeps low ground cover inside these reservations. It reduces only the vertical scale of the affected grass and verge clumps. The margin includes roots outside the ellipse whose foliage reaches into the plot.

Run `audit_grazing.py --project` against an earlier inventory to estimate the local effect. After a bake and `-ValeInventory` inspection, run `audit_grazing.py` to measure the persisted poses. `AsterGrazing.json` reports the heights of near-detail blade vertices above the ground, including plants rooted outside the ellipse. The measurements omit wind and distant LOD reduction. Use a walking view to judge movement at the edge of each plot.

Short clover and fescue grow alongside the clipped patches. Each colony
starts at a nearby `Vale_grass` instance. Its seed depends on the region seed,
plot name and measured host coordinates. The young grass and clover compete
for space within a plot. Water, crop, steepness and herb clearance checks
apply before placement. An empty plot with zero animals receives no colonies.

| Mesh suffix | Near / middle / far triangles | Draw distance |
|---|---|---|
| SheepFescue | 544 / 64 / 16 | 26.2 m |
| DutchClover | 518 / 90 / 19 | 23.5 m |

Build the two meshes after the meadow material and the first Aster inventory
are available. The fixture restores nearby grass from the inventory in a
transient world and checks two successive installations. Use `-RefreshPasture`
only after changing the generated geometry.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_pasture.py -Extra '-BuildPasture'
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Botany\audit_pasture.py --fixture
```

In the region builder call `pasture.install(world, region)` after the PCG
bake, using `from Biomes.Botany import pasture`. Store the returned summary as
`regrowth` and compare it with `pasture.inspect(world, region)` after reopening.
Each occupied species gets one instanced mesh per plot. The groups have no
collision or shadow casting and stop evaluating wind at 16.6 m.

Run `audit_pasture.py` without `--fixture` for the installed region. Its
`AsterRegrowth.json` report checks the host coordinates, placements, group
counts and clearances against the saved terrain and PCG survey. It includes
median, 90th percentile, 99th percentile and maximum tip heights in cm.
For a measure of local gaps it compares 10 cm cells containing a leaf vertex
at least 4 cm above the terrain before and after adding the two species.

## House and tower margins

The [yard sampler](yard.py) derives its planting areas from the current
building survey. Colonies of Dutch clover, sheep fescue, fine bent and
woodrush extend from the edge of a dry footing into taller turf. Entrances,
paths, crop interiors, market stalls, bicycle parking, mature tree stems,
dressing and the waterline reserve space. Watch keeps a square extending
2.45 m from its centre on both axes and two clear approaches along X.
Crown Bridge keeps the approaches and wet banks clear.

The sampler uses stable seeds for each site and candidate. After the PCG
bake, use `from Biomes.Botany import yard`, store `yard.install(world, region)`
as `yard` in the region report and compare it with `yard.inspect(world, region)`
after reloading. The regional seed, paths, fields, water and terrain determine
the result. The four species reuse the frayed verge and pasture meshes.
They have separate instanced groups per occupied tile and species, no
collision or shadows, a 16.6 m wind cutoff and 23.5–28 m draw distances.

## Reed heads at Snipe Fen

Pass `plumes.palette(outcrops.ecosystem())` into the region builder before
applying the woodland profile. This replaces only the two ordinary reeds
with `SM_Vale_FeatherReed_A` and `SM_Vale_FeatherReed_B`. They keep the old
roots, weights, bent culms, leaf placement, culls and wind material. Each
head has an arched central stalk, lateral branches and paired spikelets.
The cattails still host damselflies. Changing profiles requires a full
PCG bake before local edits can resume.

| Variant | Height | Near / middle / far triangles |
|---|---|---|
| A | 158 cm | 1,044 / 276 / 64 |
| B | 141 cm | 1,305 / 345 / 80 |

Build the base meadow, frayed verge and pasture meshes first. The following
check uses the most recent Aster placement survey. It installs the yard
plants twice in a transient world, verifies the two new reeds and writes
`Saved/ValeBiome/YardKit.json`. To revise the two generated reeds, replace
`-BuildPlumes` with `-RefreshPlumes`. The latter backs up each generated
asset and checks its ownership before replacing the geometry.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_margins.py -Extra '-BuildPlumes'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_margins.py -Render -Extra '-RenderPlumes'
```

The second command captures the isolated silhouette and the Snipe Fen
walking view in `Reed_{Original,Feather}.png` and
`Reed_Walk_{Original,Feather}.png`. The latter restores nearby surveyed
plants and a 62 m Landscape patch at the Story 12 camera. It uses ordinary
LOD selection. The diagnostic sky is black and water is omitted. Check
lighting and reflections in the packaged game.

Run `audit_yard.py --project` in ordinary Python for an estimate,
`audit_yard.py --fixture` for the transient installation or `audit_yard.py`
for the saved region. The audit repeats the placements and checks the
group counts, world transforms, nearest clearances and change in 20 cm
cells with leaf tips at least 4 cm above ground. It writes
`AsterYardStudy.json`, `VerandahYardCheck.json` or `AsterYardCheck.json`
respectively. The [regional audit](../README.md) also supports earlier
surveys that lack these optional groups.

## Upland heath and bracken

The two ling forms have low woody stems with irregular lateral shoots
and a mix of bronze and muted rose tips. Bracken fronds bow from four
rhizomes and spread six pairs of tapering branches along each rachis.
The three meshes use the existing meadow wind and seasonal material,
with one section per LOD. The instanced groups cast no shadows and
have no collision or navigation.

| Mesh suffix | Height | Near / middle / far triangles | Draw distance |
|---|---|---|---|
| Heath_A | 57 cm | 1,154 / 105 / 14 | 485 m |
| Heath_B | 55 cm | 1,214 / 105 / 14 | 485 m |
| Bracken | 66 cm | 1,188 / 108 / 18 | 180 m |

Build the base meadow material and the frayed verge kit before this
comparison. The first command creates and verifies only the three new
meshes under `/Game/Vale/Biomes/Botany`. Use `-RefreshMoor` instead of
`-BuildMoor` only after changing their generated geometry. The second
command requires a current Aster support inventory.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_moor.py -Extra '-BuildMoor'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_moor.py -Render -Extra '-RenderMoor -StampMoor'
```

`-RenderMoor` saves forced detail comparisons in
`Saved/ValeBiome/Moor_LOD0.png`, `Moor_LOD1.png` and `Moor_LOD2.png`.
The low-detail frames magnify simple forms normally visible only at
distance. `-StampMoor` creates a transient 126 m Landscape and writes the
test graph, mask and data assets under `/Game/Vale/Biomes/Grouse`.
It bakes the original seven test layers, adds the two new layers and
checks the prior transforms, mesh names, collision flags and culls.
A third bake checks the same combined result. `MoorKit.json` contains
the measurements and hashes. The corresponding `Moor_Greywood_Before`
and `Moor_Greywood_After` PNGs isolate the change in planting at a
fixed ground material and camera. No level is saved by this test.
See the [moorland profile](../README.md) for regional use.

## Submerged lake and fen beds

The optional [aquatic sampler](aquatic.py) uses the surveyed Water lake contours, local stage, river velocity near a mouth and the Landscape bed. It creates a separate planting after the main PCG pass. The ten original meshes and one material live under `/Game/Vale/Biomes/Botany/Aquatic`. Each has three LODs, one material section and no collision or navigation. All ten groups together use ten static actors, regardless of patch count. They have no WaterInfo terrain tags.

The plants draw on the [JNCC account of clear-water upland lochs](https://sac.jncc.gov.uk/habitat/H3130/) and [Scottish observations of depth zonation](https://research-repository.st-andrews.ac.uk/handle/10023/14209). The shallow shingle carries low quillwort rosettes with tapering, sometimes browsed blades. [Alternate water-milfoil](https://www.rhs.org.uk/plants/315760/myriophyllum-alterniflorum/details) inspired the finely divided leaves on reddish stems. Taller pondweed has staggered lance-shaped leaves with scalloped edges. [NatureScot documents soft-water stoneworts](https://www.nature.scot/plants-animals-and-fungi/algae/freshwater-algae/green-algae), and the [JNCC identification key](https://data.jncc.gov.uk/data/2f169e71-1a1f-45ef-9af6-084bf8f6df5a/red-data-books-of-britain-and-ireland-stoneworts-1992.pdf#page=126) informed their forked branches. The deepest clear shelves taper to scattered moss, inspired by [Light and Lewis-Smith's survey of Scottish lochs](https://doi.org/10.1179/jbr.1976.9.1.55). Open [fen pools](https://www.suffolkbis.org.uk/suffolks-wildlife/suffolks-habitats/lowland-fen/fen) support a separate, denser profile with taller feathered and broad leaves. The depth bands and species weights serve as visual controls for this fictional valley.

| Mesh suffix | Height A / B | Near / middle / far triangles A | Near / middle / far triangles B |
|---|---|---|---|
| Quillwort | 25 / 25 cm | 762 / 142 / 33 | 1,040 / 196 / 46 |
| Milfoil | 55 / 65 cm | 1,028 / 254 / 20 | 1,148 / 298 / 20 |
| Stonewort | 37 / 53 cm | 641 / 252 / 30 | 747 / 294 / 30 |
| Pondweed | 57 / 76 cm | 586 / 139 / 28 | 662 / 157 / 26 |
| LakeMoss | 15 / 16 cm | 1,210 / 110 / 15 | 1,573 / 143 / 21 |

Generate or verify the source packages once. `-Extra '-RefreshAquatic'` deliberately replaces the generated freshwater packages after backing them up. The second command reuses the Aster support inventory, creates both beds twice in a temporary blank world and confirms stable transforms and custom values. The third renders the same five specimen types at two controlled times and two depths.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/author_aquatic.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_aquatic.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_aquatic.py -Render -Extra '-RenderAquatic'
```

In the regional author, use the same metre-space terrain that supplied the Landscape. Pass a signed distance function for the submerged stonework if available. Positive distances allow planting outside the boundary. Protected discs use `(x,y,radius)` and corridors use `(half_width, stations)`. The sampler adds the full moving plant envelope. Points outside either lake, on dry islands and on very steep faces are rejected.

```python
from Biomes.Botany import aquatic

site = terrain.region({})
planted = aquatic.place(world, site, clearance=submerged_clearance,
                        reserves=[(-168., 34., 2.)], lanes=[(2., [(-174., 22.), (-169., 17.)])])
# Save and reopen the region in the caller.
assert aquatic.inspect(reopened_world, site) == planted
```

With the optional arguments omitted, `clearance` falls back to the region's structural reservations. Aster includes both the Mere and Snipe Fen. It reserves a 4 m lane along the old bridge and approaches, cross-lanes through each arch, the tapered pier noses, wayside markers and remnants of the old orchard. The caller's discs and lanes extend those reservations. Set `crossing=False` for a version without the bridge. Another region can supply `beds={"Lake_Name": "loch", "Lake_Pool": "fen"}` using the exact lake names in `water.stations["lakes"]`. A `density` value of 1 uses the ordinary profile. Zero removes previous groups for this region only.

`aquatic.sample(site, **options)` returns the proposed positions, quaternions, scale, water depth, horizontal velocity and moving footprint under ordinary Python. Each point has a fixed world-space random seed, keeping untouched lake sectors stable after a local change. Canopies retain at least 43 cm of water for a 22 cm seasonal drop, 16 cm local trough and a 5 cm margin. The material uses three per-instance values for depth and horizontal velocity, plus the weather, water stage and frost signals from `MPC_Vale`. Root vertices stay still as upper branches bend. The installed Water rendering supplies underwater attenuation. Replant after permanent changes to the bed or water contours.

Set `colonies=True` for the established lake and fen beds. Young quillwort rosettes surround mature plants. Moss spreads in low fans, while pondweed and milfoil trace short curves with the current. Parent groups keep their original transforms. The same wave allowance, protected lanes, structural clearances and bed limits apply to offspring. A local spacing rule keeps a change to one planting area from propagating across the water.

The output files are `Saved/ValeBiome/AquaticKit.json`, `<scope>Aquatic.json`, `AquaticComparison.json` and `AquaticMotion.json`. The latter records a controlled silhouette comparison with a fixed orthographic camera in air. Use a submerged camera in the actual game to assess the combined water, lighting and visibility.

With the level reopened and `-ValeInventory` enabled, run `audit_aquatic.py --scope Aster` under ordinary Python. This compares the planting digest with the reopened groups, recomputes root heights, confirms the water contour and checks the moving canopy against protected discs, the old road, arch lanes and presshouse walls. It also regenerates every cluster from the survey seed and checks the species, location, rotation, scale, depth, flow and canopy clearances. The region audit includes `AsterBedCheck.json` when its terrain and planting digests still match. Use `--fixture` for the transient planting check with its own separate `ShelfStudy` reports.

## Colour beneath the grass

The regional material uses one linear 1024 × 1024 texture at one
metre per texel. [turf.py](turf.py) accumulates the actual final
grass, flowers, verge plants, grazed regrowth and yard herbs after
the editor has placed them. It uses integer accumulation so the
same set of poses in another order produces the same digest.
Standing cover in R and short cover in G have separate smoothing
and saturation. B retains more local contrast around root crowns.
Road and cropped-field masks trim the edges. The ground material
modulates dry soil colour, roughness and reflectance while preserving
tracks, rock, wetness, seasonal tint and frost.

```python
from Biomes.Botany import turf

# After pasture.install and yard.install, before saving the region.
record = turf.bind(world, region, ground_material)
# After reopening, read the texture and its embedded report.
assert turf.inspect(region, reopened_material) == record
```

The `Turf` parameter shares the regional floor UVs. `Turf strength`
defaults to zero until a survey has been bound. The source texture
stores its SHA-256 digest and `ValeTurfSummary` metadata. A fresh
checkout can read that information without anything under `Saved`.
When present the local copies are compared too. For a study, set
`asset_scope` and pass the copied material and `folder="/Game/Vale/Studies/"`.
Use `turf.measure(world, region, folder=...)` for the final in-memory
repeat without writing any files.

With an Aster inventory and the matching readback, run the following
from the workspace root. `--project` previews an inventory preceding
the turf binding. The ordinary pass checks the exact active digest.

```powershell
$python = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $python -B .\RuralAustralia\Tools\Vale\Biomes\Botany\audit_turf.py
& $python -B .\RuralAustralia\Tools\Vale\Biomes\Botany\test_turf.py
```

`Saved/ValeBiome/AsterTurfCheck.html` contains an interactive, offline
survey with a 74 metre plot inspector and three channel views.
The page shows the input to the ground material. The final lit
appearance also depends on the weather, sun and soil. For an isolated
mid- and far-distance comparison run the following command.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_turf.py -Render -Extra '-BuildCrowns -RenderCrowns -ProbeTurf'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_turf.py -Label BellRead -Extra '-VerifyTurfProbe'
```

The study builds four independent assets under `Botany/Crowns`, checks
the original materials and meshes by digest and replays the Bell
flight camera over a temporary Landscape with surveyed grass and
flower poses. It omits trees, rocks, birds and atmospheric effects.
The closest geometry and all path-edge species stay unchanged.
The distant tier groups fine shoots into bowed crowns using the same
number of triangles. `audit_turf.py` compares the largest medium and
far silhouettes, including the full 8 cm displacement allowance,
with the signed distance to the nearest path on each measured pose.
Pass `--bell` to also project every medium and distant vertex near
the Bell camera's road edge and sample the wear channels there.
Use `--project --bell` on an older inventory without a bound texture.

The study stores its render measurements, original package digests
and tested mesh buffer hashes in `Saved/ValeBiome/CrownKit.json`.
Only the separate `author_sward.py -InstallCrowns` step can copy the
tested shapes into the four live field grasses. It backs up all four
before the first write. Verify the saved meshes in a fresh commandlet
with `author_sward.py -VerifySward -Frayed`. Subsequent refreshes
retain the installed profile through the `ValeBowProfile` metadata.
When the revised profile is already installed, `-BuildCrowns` also
generates four reference meshes for the original silhouettes. The
comparison writes `CrownReplay.json` and leaves the original installation
record in place. It still requires a matching Aster inventory.
See [meadow contact](../Contact/README.md) for movement, grazing and
the separate material installation.

## Standard generation and material checks

The standard workflow verifies existing assets. Use `-Extra '-RefreshBotany'` on the `plants.py` command after deliberate changes to the geometry or material. The writer copies existing generated packages to `Saved/ValeBiome/Backups` before a refresh. It refuses to refresh assets without the generator's ownership metadata.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script seasons.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/plants.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_plants.py -Render
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_seasons.py -Render
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_seasons.py -Render -Extra '-InstancedCrops'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Botany/check_verges.py -Render
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Botany\test_forms.py
```

All meshes have a single material slot, three authored levels of detail, no collision hulls and an opaque two-sided surface. Shapes and hues come from deterministic geometry. The shared `M_Vale_Meadow` material uses vertex RGB for reflectance and alpha for wind response. The roots stay fixed. Shorter shoots extend around the tall grass clumps. The geometry test clips each blade against its 1 cm planting depth and checks both leaf area and the proportion on the outside of each clump.

The `Weather` vector in `/Game/Vale/Climate/MPC_Vale` connects the foliage to the regional atmosphere. Rain and retained moisture darken each surface and reduce roughness. The blue channel modulates a directional gust followed by the installed SimpleGrassWind function. The material parameter `Breeze` scales both effects on movement. This foliage is intended for ordinary instanced static meshes.

The `Harvest` vector follows the local growing season. Its red channel controls cereal height. Green controls senescence and alpha controls blossom colour. Blue is reserved for ice. The `MI_Vale_Wildflower` instance enables the Blossom parameter on lupins and oxeyes. The `M_Vale_Oat` material scales the portion of a stem above ground between 52% and 100% in instance space. A separate 72 cm world position offset allowance accommodates growth on oats. Grasses, flowers and reeds keep the smaller 8 cm budget. Crop components keep their offset active until the last cull distance.

The season check renders spring growth, ripe grain and dry stubble with the same camera and lighting. It measures the visible height and red-to-green ratio of the two oat clumps directly from Unreal's render target. It restores the original weather and season parameters afterwards. Inspect `Saved/ValeBiome/HarvestSeasons.json`, `Botany_Spring.png`, `Botany_Ripe.png` and `Botany_Stubble.png`.

Run `check_plants.py` before using `-InstancedCrops`. This second check temporarily adds the test clumps to the reopened field's actual PCG components. The map is discarded without saving. The test writes `HarvestInstanced.json` and three `Botany_ISM_*.png` renders. The oat material forces evaluation of world position offset so an instanced row retains its seasonal height even if the renderer skips optional wind displacement.

`Botany.json` records verified triangles, LOD switches and bounds. `HarvestComparison.json` records the generated field, a same-seed repeat, actual root offsets and the reopened map. `/Game/Vale/Biomes/BotanyTest/L_Harvest` is an isolated authoring test. Exclude it from the playable map list.

This authoring path uses Epic's [Geometry Script static mesh API](https://dev.epicgames.com/documentation/unreal-engine/geometry-scripting-reference-in-unreal-engine), [Two Sided Foliage model](https://dev.epicgames.com/documentation/en-us/unreal-engine/shading-models-in-unreal-engine) and [SimpleGrassWind material function](https://dev.epicgames.com/documentation/unreal-engine/world-position-offset-material-functions-in-unreal-engine).

