# Wattle Creek

Launch `Play/RuralAustralia.exe` from the workspace. The game starts on the road facing the Exchange. Only the shared district ships in the game. **M** opens the map and the current story clue. **Esc** opens the map and settings. Click a numbered label, a travel button or a building to fast travel. The arrow shows the direction of your view. Distances are straight lines to arrival points in metres. Zoom with the wheel, drag to pan, or use + and −. Press **N** to cycle characters and **V** to change camera.

**4–8** follow the water from Mt Tallow to Glasshouse Bay. Use **H** or D-pad right in play to toggle the mini map. The [catchment guide](Catchment.md) covers the terrain, shader, sound and map authoring steps, plus the packaged checks.

## The Exchange

Press **1** for the ground floor. Inside the Exchange, press **E** or the left controller face button to open the roster. Click **Claude Code** or press **1** for Twinblast, or choose **Codex** with **2** for Echo. Every hire creates a separate session and takes you to its station. A new project's first desk belongs to Ada, a Codex developer.

Choose **Visit** to reach a specific agent. **Dismiss** requires confirmation and only ends that session. Use the mouse wheel, page buttons or Page Up and Page Down to browse. On a controller use the D-pad to select, the bottom face button to confirm, the right face button to cancel and the shoulder buttons for other pages.

Choose **Control center** in the roster with **R** or the top gamepad button. The first ten sessions work together on B1, including the two you can also visit in the lobby. Additional floors have ten stations each. New sessions fill free stations before opening another floor. There is no fixed roster limit. To keep graphics memory bounded, the game loads the current floor into a shared interior and keeps the remaining sessions as independent records. Each has an ID, provider, work clock and separate transcript and preview scroll positions. These last until dismissal or a level reload. Press **1** to return upstairs from any floor.

Aim the centre of your view at the glass and **left-click once** to lock the camera. Scroll up to read older transcript lines or down to read more of the browser. The browser stays open while locked. Click again or press **Esc** to release. On a controller use the left trigger and D-pad up or down.

Sending a task uses a real provider CLI and can change files. See the [project guide](../../../README.md) for permissions and persistence. The scripted glass presentation is available with `-OfficePreview`. It keeps its roster separate from saved game data.

## Bikes

Press **E** or **X** near a bike to mount or dismount. Bikes are outside headquarters and on the right at both region gates. Use **W** to pedal, **A/D** to steer, **Space** to brake, or **S** to brake and then back up. Use **V** to switch first and third person and move the mouse to look around.

On a controller, ride with the left stick or use **RT** for power and **LT** to brake. Look with the right stick. **Y** changes view. Bikes remain where you park them. Fast travel to a bike's home location returns it to its original spot.

`district_bike.py` bakes the moving parts. `DistrictBikes.cpp` handles Enhanced Input, contact with the ground, steering, the drivetrain and both cameras. `BikeRider.cpp` keeps the avatar's normal animation running beneath the riding pose. The free leg uses the avatar's own thigh and shin lengths. Its knee and shoe turn with the hip as the heel passes over the saddle. Press **E** or **X** on the approach to cancel. A request to dismount while rolling applies the brakes first.

## Redgum Yard and Bell Street

Press **1** for Wattle Creek Exchange, **2** for Redgum Yard or **3** for Bell Street. Travel within the level preserves the simulation. The original US and EU identifiers remain in asset paths and service routing.

The railway truss and twin rails mark Redgum Yard. Bell Street has sandstone balconies, a bell tower and a circular seat under a gum tree. The following table describes the simulated services attached to the buildings.

| Tier | Services | Request path |
| --- | --- | --- |
| 1 · Ingress | Load balancer | Routes to web or API |
| 2 · Application | Web server, API | Web calls the API. The API checks the cache, reads the database or queues work. |
| 3 · Background jobs | Queue, worker | The queue dispatches work. The worker writes objects and database records. |
| 4 · Data | Cache, object store, database | Responds to connected application and worker requests. |

Shop names come from `WattleCreek.h`. The architecture follows the corresponding role in `RegionServices.h`.

| Service | Landmark | What to look for |
| --- | --- | --- |
| Load balancer | Signal cabin | Two semaphore arms and a bank of route selectors |
| Web server | Print shop | Broadsheets, rollers and a flywheel press |
| API | Telegraph exchange | Paired aerials and brass patch boards |
| Queue | Station parcels office | Clock, waiting line and sorting bays |
| Worker | Machine shop | Brick flue, engine and workbench |
| Cache | Market | Ready-to-collect produce under striped awnings |
| Object store | Freight depot | Hoist, sling and stacked cargo |
| Database | Library | Catalogue drawers, reading lamps and book stacks |

Selecting a building places you in the street facing its entrance. Open the map near the buildings for the local view or choose **Overview** to see the entire map.

The routes are initial assignments. A courier's next trip can take them to another shop. The simulation runs locally and is separate from requests to a coding provider.

`town_mesh.py` contains the common geometry and material helpers. `villages.py` builds the houses, streets, lighting, landscape dressing and markers. `VillageDemo.cpp` uses each marker for signs, paths, diagnostics and the map. The two walks are separate retargeted copies of the relaxed walk from the Game Animation Sample. `village_walk.py` checks the join between the last and first poses and estimates speed from the planted feet. The runtime plays each walk continuously at the ratio of route speed to measured foot speed. Keep the sample retargeters unchanged.

## Files

* `AgentHeadquarters.cpp` owns the roster and floor layout. `AgentMenu.cpp` builds the provider picker. `RegionServices.h` defines the regional services and request edges shared by the map and couriers. Run `agent_workspaces.py` in the headless editor to generate the modular interior, routing office, signage and separate Twinblast idle clip. Runtime components mount these at the original markers.

* `Content/RuralAustralia/Maps/RuralAustralia_Example_01.umap` is the playable district. `Content/PostOffice/WattleCreek.umap` is retained as a workshop for rebuilding the original assemblies. It has no separate menu card or travel binding.
* `district_plan.py` describes the surveyed positions and roads. `district.py` copies the assemblies, remakes Agents Headquarters timber section with open approaches, and places the windpump, paddocks, telegraph line, benches and signs. The editor-only RuralAuthoring module updates the foliage actor and fences. No authoring code runs in the standalone game.
* The four `T_Atlas` textures use the merged landscape height data, tree positions and selected features. The bushland tile also uses the original roadside paint and new road geometry. The overview in `ExplorerAtlas.cpp` uses the actual travel markers, pawn and camera heading.
* `post_office.py` generates ten static mesh sections with collision, the scene lighting, vegetation and a tagged marker. Local coordinates in centimetres run right, into the building and up. Before running it, back up the source and destination maps and the generated asset directory. Running it reconstructs the level from the country road and overwrites custom edits in the generated level.
* `Plugins/RuralExplorer/Source/RuralExplorer/Private/PostOfficeDemo.cpp` uses that marker as the origin of the performance, signage and world-space Slate panels. The timing constants live in the Wattle namespace.
* `menu_photo.py` imports a gameplay screenshot from `Saved/PostOffice/WattleCreek.png` into `/Game/RuralMenu/T_PostOffice`.

## Authoring

The packaged game and editor project already include the baked meshes, animation and materials. No network downloads are needed to play or to package. For a fresh import, place the 2K JPG diffuse, DirectX normal and roughness maps from [Poly Haven](https://polyhaven.com/license) in `Saved/PostOffice/Source` using the original filenames. The seven CC0 sets are [sandstone](https://polyhaven.com/a/large_sandstone_blocks), [iron](https://polyhaven.com/a/corrugated_iron), [brick](https://polyhaven.com/a/red_brick), [timber](https://polyhaven.com/a/rough_wood), [floorboards](https://polyhaven.com/a/wood_floor_worn), [concrete](https://polyhaven.com/a/concrete_floor) and [siding](https://polyhaven.com/a/weathered_plank_siding).

Run UnrealEditor-Cmd for UE 5.9 with the project and `-run=pythonscript -script=<absolute-script-path> -EnablePlugins=PythonScriptPlugin,GeometryScripting,SkeletalMeshModelingTools -unattended -nullrhi -NoShaderCompile -nosplash`. Use `finish_materials.py` only for a fresh import or material changes. Use `post_office.py` for geometry changes. Reopen the result in a new editor process with `verify.py`. Confirm the actual walk in the packaged game.

For static mesh capsule sweeps in this editor build, replace `-nullrhi -NoShaderCompile` with `-AllowCommandletRendering -RenderOffscreen` for the verification run. Without the renderer, the commandlet can see the terrain underneath the floor.

For village authoring use the additional Poly Haven sets [Cobblestone Square](https://polyhaven.com/a/cobblestone_square), [Clay Roof Tiles](https://polyhaven.com/a/clay_roof_tiles) and [White Rough Plaster](https://polyhaven.com/a/white_rough_plaster). Use `-VillageMaterials` with `finish_materials.py` to import just these. Run `village_walk.py` to create the walk clips. After rebuilding the base map, run `villages.py` and then `verify_villages.py` with rendering enabled in a fresh process. Back up the level and its generated meshes before rebuilding.

### Rebuilding the streets without changing maps

Back up the 29 existing mesh sections in `Content/PostOffice` with prefixes `SM_US_`, `SM_EU_`, `SM_RoutingUS_` and `SM_RoutingEU_`. In separate commandlets, run `agent_workspaces.py` with `-RoutingOnly` for the two gatehouses and `villages.py` with `-ServicesOnly` for the streets and buildings. Both maps reference the same sections.

`high_street.py` builds the new facades, street furniture, shade sails and flood memorial. Its planter centres must match `StreetTrees.h`, which places the bushland's own wind-animated trees at runtime. `service_houses.py` contains the role-specific furnishings, shopfronts and library architecture. Local X runs along the frontage and +Y points into the room. Keep the centre aisle, the resident at 436 cm depth and the rear board clear.

Reopen with `verify_district.py` and rendering enabled. The script checks clearance for the player and diagnostic agents in the main street buildings. In a packaged development build run `-VillageCheck -ServiceTour -UseFixedTimeStep -fps=30 -benchmark` for 19 views per region and clearance checks for all 16 agents including the runtime gate cabins. Add `-ServiceFilm` and set `-fps=24` to capture a 14-shot fly-through. Use `-VillageCheck` on its own for the walk-in check.

## Rebuilding the district

Back up the first map, built data, `SM_District_*` meshes and atlas textures before editing. Run `district.py` with rendering enabled. The first run on a pristine copy of the bushland level grades the land, opens the fences and clears vegetation. Further runs refresh only the WC actors and meshes. To change road grading, start from the preserved original bushland map. In case of a grass map compilation timeout, run `save_district.py` with rendering and `-NoAsyncShaderCompile` before verifying. Reopen with `verify_district.py` with rendering enabled. It checks actor uniqueness, player start, collision along all three roads, Agents Headquarters and fourteen ground floors.

To refresh map tiles run `atlas_survey.py` with rendering enabled, `node RuralAustralia/Tools/PostOffice/atlas.mjs` from the workspace root, then `atlas_import.py`. These steps use the project's Saved/PostOffice directory for intermediate survey data. The game uses only cooked assets.

## Packaged regression walk

Use a fresh `-UserDir` for `-TownCheck`, then repeat with `-TownCheck -RecallCheck` and the same user directory. The first run introduces a courier, opens and cancels a real prompt, tests route parsing and completes all six handoffs. The second checks the roster and story after restart. Run `-ExchangeCheck` separately to verify a worker turning to a visitor, locking focus and looking away again. These checks do not submit provider prompts.

Run `-BikeCheck -UseFixedTimeStep -fps=30 -benchmark` and repeat at 60 fps to check the free knee and heel during both directions of travel across the seat. Add `-BikeEyes` to view the transfer in first person or `-BikeFilm` to record the full mount and dismount at the US entrance.

Run `-CourierCheck` to measure the rendered foot stride and ground slip in each region and `-BikeCheck` for the three avatars, pedal and grip positions, steering, braking, cameras, dismount and fast travel mid-ride. Run `-AgentCheck` to exercise the provider picker, repeated spawns, multiple floors, session switches, dismissal, slot reuse, and both routing offices. Run `-WorkspaceCheck` to click all sixteen buildings, test the two agents, lock the glass panes, scroll their contents and test release by click, Esc and map travel. Check the log and the resulting screenshots.

Run `-DistrictWalk` to follow the three road centrelines with character movement. Run `-DistrictCheck` on the default map for the startup camera, Esc preview, M map, regional markers, aerial views and fast travel checks. Use separate user directories when running multiple checks.

Launch a staged package with `-VillageCheck` to exercise direct travel, the two village entrances, the local diagnostics toggle and the return to Echo. To record the regional tour instead, use `-VillageCheck -VillageFilm -benchmark -fps=24 -UseFixedTimeStep -UserDir=<absolute-capture-directory>`. This captures 528 frames using the in-game simulation.

Build and stage with the root build script. Run `-ExplorerCheck` on its own for walking speeds, camera, pause and travel, then `-PostOfficeCheck -PostOfficeLongCheck` to capture Agents Headquarters and two preview cycles. For the shorter tour launch the staged executable with `-PostOfficeCheck`. These checks exit the test game automatically. Inspect the screenshots and the LogExplorer and LogPostOffice lines in the staged Saved directory before publishing. The publication script moves these results to TestSaved and restores the player's data.

For a silent gameplay clip use `-PostOfficeCheck -PostOfficeFilm -benchmark -fps=24 -UseFixedTimeStep -UserDir=<absolute-capture-directory>` without the other checks. This writes PNG frames at a fixed 24 frames per second from 3.5 seconds before the browser opens to 3.5 seconds after it closes. Keep the benchmark flags so PNG write times do not affect playback speed.
