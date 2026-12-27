# Mt Tallow and Glasshouse Bay

The district map, water, terrain materials, bridge, sound loops and relief texture live in the private Content checkout. They are already authored. A normal build cooks them directly.

## Authoring

Back up `RuralAustralia_Example_01`, its built data, the existing atlas tile and any local changes to the generated PostOffice assets before editing. The source coordinate system uses metres north and east of the centre of the district. Unreal transforms and landscape heights use centimetres. The water mesh, terrain and atlas share `catchment_plan.py`.

To author a fresh district after the villages, run the following scripts in order from this directory. Use the project's Unreal 5.9 Python commandlet with PythonScriptPlugin, GeometryScripting and RuralAuthoring enabled. Pass `-AllowCommandletRendering -RenderOffscreen` for the merged landscape survey.

1. `current.py` creates the shared Single Layer Water material.
2. `catchment.py` sculpts the base landscape, creates the additive cut above the stock-road spline and bakes the water, timber, distant hills, spray, vegetation and travel markers. It refuses to sculpt an existing catchment twice. Use `-Redress` on an existing catchment to rebuild its scenery and markers while keeping the earthworks. Changing the river profile itself requires the original pre-earthworks landscape.
3. `foreshore.py` assigns the district's weathered rock and wet sand material. `river_sound.py` generates three mono loops and places their emitters. Both can run independently.
4. Run `swim_materials.py` and then `swimming.py`. This replaces the Swimming landscape layer, dresses the four islands, deepens the channel and exports the metre survey to `WaterSurvey.inl` for the runtime water field. It calls `water_collision.py` to exclude the water sheet, mist and soft grasses from physical contact and animation traces. Rebuild the native plugin after a survey change.
5. In a separate editor process, `check_catchment.py -CatchmentOnly` reopens the saved level, checks continuity and unique labels, and exports the merged relief survey. The headless trace at stop 6 can miss the static mesh deck. Verify the deck in the packaged game.
6. Run `node atlas.mjs --catchment` in this directory, then run `atlas_import.py -CatchmentOnly` with Unreal. This updates only the district tile.

## Packaged checks

Launch the Development preview with `-CoastCheck -UseFixedTimeStep -fps=30 -benchmark` and an isolated `-UserDir`. It clicks the five atlas targets, checks grounded arrivals, crosses the length of the deck with collision traces, checks clearance underneath, toggles the mini map, exercises the number shortcuts and returns to the Exchange. Search the log for `CoastCheck completed with 0 errors`.

For the five camera passes add `-CoastFilm` and use `-fps=24`. This capture mode replaces the checks with 420 rendered frames. Use a fresh screenshot directory.

Run `-SwimCheck -UseFixedTimeStep -fps=30 -benchmark` with a separate clean user directory. The test walks into the bay, dives, changes camera, pauses, surfaces and checks foot placement on the first island. It then measures downstream displacement without input, dives in the river, travels from the water, tests fast swimming and drifts over the falls. Search for `SwimCheck completed with 0 errors`.

Add `-SwimFilm` and use `-fps=24` to capture a sequence without the HUD.
