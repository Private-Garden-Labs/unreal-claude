# Aster Vale field library

The searchable index lives under `RuralAustralia/Saved/Vale/Library`. **Open `Library.html` in a browser**. It works offline and reads no account or credential data. Search for a mesh name, a partial Unreal path or words from a system guide. Narrow the results by type, source, dependency or package status. Each entry has a URL fragment you can bookmark.

Try `River`, `RootBank`, `spruce`, `weather`, `hamlet`, `lamp` or `footing`. Open a project asset to follow its shortest path from a runtime entry point. Follow **Referenced by** in the other direction to see who could be affected by an edit. For a placed biome mesh, check the layer and component counts too.

## Rebuild the local index

From the repository root in PowerShell, with hydrated private content and the project editor modules built, run

```powershell
$tools = '.\RuralAustralia\Tools\Vale'
$py = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
& $py -B "$tools\Dreams\provenance.py"
& "$tools\Run.ps1" -Script inspect_library.py
& "$tools\Run.ps1" -Script assemble.py -Render -Extra '-ValePass=verify -ValeInventory'
& $py -B "$tools\catalogue.py"
& $py -B "$tools\catalogue.py" --find valley
```

The first command verifies the original Electric Dreams selection against a fixed SHA-256 fingerprint. It can restore the private migration record from the submodule on a fresh machine. It reads roughly 38 GiB. Repeat it after changing reference content. The registry scan and level verification do not resave the map.

After creating a Win64 preview, run the following to include an actual IoStore inventory

```powershell
& $py -B "$tools\package_audit.py" --preview
& $py -B "$tools\catalogue.py"
```

Use `--play` immediately after publication, before the next game launch can change player settings. The audit compares the published containers to the tested preview and the installed player data to PreviousPlay. It also checks the player map, shader target, required runtime roots, instanced mesh set, Electric Dreams content and absence of obsolete packages. A failed audit does not become evidence of inclusion. The index uses the most recent passing audit associated with the current Play or Preview build ID.

| Output | How to use it |
| --- | --- |
| `Assets.json` | On-disk package names and classes, hard and soft dependencies from the receiving editor |
| `Review.json` | Live roots, missing references, retained legacy references and candidates for archival |
| `Catalogue.json`, `Index.csv` | Machine-readable catalogue and a spreadsheet-friendly index |
| `Library.html` | Searchable guide and dependency viewer |
| `../Packages/<build>/<stage>/Audit.json` | Container hashes, counts and Win64 package sizes for that build |
| `../Region.json` | Latest verified actor, cluster, mesh, layer and placement counts |

The reference walk reads configuration and C++ paths and follows registry edges. Dynamic names can escape a static search. An entry classified **Library only** can still be essential to an editor graph or to another map. The **Packaged** filter uses exported container names. Archive bytes exclude shared shader libraries and padding. Use the actual frame and memory captures for runtime cost.

## Ownership and reuse

| Location | Role | Start here |
| --- | --- | --- |
| `/PCGBiomeCore`, `/PCGBiomeSample`, `/PCG` | Installed Epic ecosystem framework and reference inputs | [Biome rules, filters and bake](RuralAustralia/Tools/Vale/Biomes/README.md) |
| `/Water`, `/WaterAdvanced` | Epic water surfaces, buoyancy, waves and near-field interaction | [Water scene authoring](RuralAustralia/Tools/Vale/Water/SCENE_AUTHORING.md) |
| `/Game/PCG`, `/Game/Asmbly`, `/Game/SmartAssets`, `/Game/Megascans`, selected original audio and material packages | Private dependency closure copied at original mount paths | [Electric Dreams adaptation](RuralAustralia/Tools/Vale/Biomes/Dreams/README.md) |
| `/Game/Vale/Biomes/Dreams` | Project graphs, typed assembly points and measured root frames | [Assembly recipes](RuralAustralia/Tools/Vale/Biomes/Dreams/palette.py) |
| `/Game/Vale/Biomes/Botany`, `Flight` | Plant meshes, seasonal response, insect hosts | [Botany](RuralAustralia/Tools/Vale/Biomes/Botany/README.md) and [flight](RuralAustralia/Tools/Vale/Biomes/Flight/README.md) |
| `/Game/Vale/Biomes/<scope>` | Generated definitions, tables, masks and regional graph copies | [Regional study](RuralAustralia/Tools/Vale/bend_study.py) |
| `/Game/Vale/Uplands`, `Materials`, `Climate` | PVE conifer, glaciated rim, scan finishes, shared material state, terrain and wetness | [Authoring guide](VALE.md) |
| `/Game/Vale/Water`, `Sound` | Profiles, effects, swim support, mixer layers and CPU terrain data | [Water](RuralAustralia/Tools/Vale/Water/README.md), [audio](RuralAustralia/Tools/Vale/acoustics.py) |
| `/Game/Vale/Hamlet` | Mesh and finish kit, buildings, fittings, wheel and resident clothing | [Construction rules](RuralAustralia/Tools/Vale/Hamlet/README.md) |
| `/Game/PostOffice` | Retained project materials and their texture dependencies used by Weirfold | Preserve these when updating the construction kit |
| `/Game/Blueprints`, `/Game/Characters`, `/Game/Input` | Game Animation Sample and playable presets | [Preset verification](RuralAustralia/Tools/Vale/verify_preset.py) |
| `/Game/Vale/People`, `Travel` | Resident clips, bicycles and the survey | [Residents and persistence](RuralAustralia/Tools/Vale/Life/README.md) |
| `/Game/Vale/Regions`, `Studies` | Player geography and separate editor experiments | [Canonical region](RuralAustralia/Tools/Vale/basin.py) |

Add new guides to [systems.json](RuralAustralia/Tools/Vale/systems.json) with a real source path, relevant package prefixes, purpose, controls, second use and limits. `catalogue.py` rejects missing or duplicate guide paths. The index uses project-relative paths and can be rebuilt without a database service.

## Reference projects

The separate [Electric Dreams sample](https://www.fab.com/listings/d79688f5-29be-4fb2-a650-2d4a813f5306) remains the reference for original content. Open it separately from the receiving game. Its [PCG walkthrough](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-in-electric-dreams) describes the source assemblies. Keep these assets, adapted binaries and the original reports private. Review the applicable sample, scan, plugin and engine terms before redistribution. Do not copy the private `Content` tree into public source.

To repeat source inspection, set `$ed` to the separate sample project. The scripts use the receiving project's Saved tree for reports.

```powershell
$ed = "$env:USERPROFILE\Documents\Unreal Projects\ElectricDreamsEnv\ElectricDreamsEnv.uproject"
& "$tools\Run.ps1" -ProjectPath $ed -Script Dreams/inventory.py -Extra '-WithRegions -WithBreakdowns'
& $py -B "$tools\Dreams\migrate.py" $ed
```

The migration command above is a dry run. For an intentional fresh import, review the candidate set and free space, then repeat with `--apply`. It checks collisions and content hashes. Use `Run.ps1 -Script Dreams/validate.py` on the receiving project. Load only relevant mesh sets for visual checks. Compiling all unused scan assets into a cold cache can take hours.

The source inventory includes ElectricDreams_Env, ElectricDreams_PCG, ElectricDreams_PCGCloseRange, ElectricDreams_PCGLargeAssembly, ElectricDreams_PCGDitchAssembly, ElectricDreams_PCGForest and ElectricDreams_PCGSplineExample. The top-level demo maps stay in the reference project. The original graphs remain available for study while the game consumes the baked placement results and their resolved assets.
