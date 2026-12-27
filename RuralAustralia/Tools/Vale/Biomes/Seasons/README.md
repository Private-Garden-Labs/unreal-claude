# Broadleaf seasons

The tree and shrub layers share the region's `MPC_Vale`. The two leaf
materials adapt the Electric Dreams hornbeam and elderberry masters. The three
material instances preserve the original texture parameters and wind chain.
Only generated copies under `/Game/Vale/Biomes/Seasons` are writable here.

## Authoring

Run these commands at the repository root with the editor closed. The first
command reads the source material connections for the current Aster inventory.
The second creates missing variants, checks the original package hashes and
exercises a repeat install on a transient world. Use `-RefreshCanopy` in place
of `-BuildCanopy` after changing the pigment shader. Refresh updates that
shader on existing variants and requires the ownership metadata.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Seasons/inspect_canopy.py
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Seasons/author.py -Extra '-BuildCanopy -CanopyFixture'
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Seasons/check_canopy.py -Render
```

In the region builder call `foliage.install(world)` once after replacing PCG
stamps, landmark assemblies and hand-placed standards. Save the returned
summary under `canopy` and compare it with `foliage.inspect(world)` after
reopening. Both functions accept an optional region identifier. The standard
trees belong to Aster. Two Electric Dreams assembly overrides stay in place.
Escarpment's `Sapling_03` keeps `MI_EuropeanHornbeam_TwoSidedBush` on
slot zero, and Coppice's `Forest_09` keeps the PCG
`MI_EuropeanHornbeam_Forest_09_TwoSided_Inst` on that slot when present.
The `retained_variants` counts identify these plants within the family
totals. They retain their original colours throughout the year. Unexpected
leaf substitutions stop the install for inspection.

The summary fingerprints owner, mesh, number of instances, every material
slot and shadow flag. `foliage.expected(survey)` derives independent component,
species and instance totals from the placement survey. This lets
`Dreams/audit_region.py` detect actors missed by the material pass.

## Rendering

The existing transmission channel separates leaves from stems. The
`Harvest` vector supplies growth, senescence, ice and bloom. The `Weather`
vector supplies rain and retained moisture. The shader changes diffuse
colour, backlighting and roughness using per-instance randomness and the
existing variation within each leaf. It adds no texture lookups, geometry,
draw groups or CPU updates. The winter state represents retained dry foliage.
Leaf count, shadows, wind, culling and original Nanite geometry stay intact.

`Saved/ValeBiome/LeafSources.json` and `LeafMaterials.json` document the
source and generated packages. `LeafOverrides.json` records the isolated
install. `LeafComparison.json` and `Canopy_*.png` show the original,
neutral summer, bud break, turning, autumn, winter and rain at fixed
lighting. The render test checks the colour response of each specimen and
restores the original climate values. The orthographic commandlet may show
coarse Nanite triangles on the elderberry while high detail pages stream.
Use a walking-height game view to assess its final silhouette.
