# Butterflies and damselflies

The optional kit uses the meadow's surviving oxeye daisies and the fen's cattails. Each copper or damselfly has a permanent perch on one flower or spike. During play, the material moves individual wings, follows the plant's bend and traces short local flights. Copper butterflies close their wings upright in shelter. Damselflies sweep their two wing pairs back along the abdomen. Rain, cold, frost, high wind and fading daylight bring both back to their perches.

The [meadow contact field](../Contact/README.md) displaces a perched
insect by the same amount as its host before applying wing and flight
motion. Refreshing an installed flight material restores this stage
through its editor metadata. The existing wing and flight envelopes
still share the 110 cm displacement allowance.

## Authoring

Build the climate collection with Weather, Watershed and Harvest vectors, then build the [plant meshes](../Botany/README.md). Run from the repository root.

```powershell
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Flight/author.py -Label BuildFlight
.\RuralAustralia\Tools\Vale\Run.ps1 -Script Biomes/Flight/check_flight.py -Render -Extra '-ValeInventory'
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" .\RuralAustralia\Tools\Vale\Biomes\Flight\audit_hosts.py --scope Pollinators
```

The first command verifies existing assets. Use `-Extra '-RefreshFlight'` to refresh the three project-owned packages after a geometry or material edit. The author backs up replaced packages under `Saved/ValeBiome/Backups`. The two Geometry Script meshes share one material and have three LODs, a single section and no collision. The authored wingspans are 3.70 cm and 4.74 cm before individual variation.

Pass the same region and editor world used for PCG. After replacing a host layer, repeat the placement call so the perches follow the current plants.

```python
from Biomes.Flight import insects

# After vale_biomes.bake(world, region) and before saving the map.
placed = insects.place(world, dict(region, perch_layout=2))

# After saving, reopening and obtaining the reopened world.
assert insects.inspect(reopened_world, region) == placed
```

The selector ranks real hosts by their world position and the regional seed. It filters out submerged daisy heads, low spikes, distant marsh plants and protected ground, then applies species-specific spacing across tile edges. A `density` multiplier on `place` controls admission while preserving the spacing rule. The two regional actors carry `ValeFlight.<region>.<species>` ownership tags. Their instance custom data holds the motion phase and the host's bend weight. The count and digest cover the stored placements, orientations, sizes and both custom channels.

`perch_layout=2` uses each cattail's actual cap normal and host rotation. The damselfly grips the higher lip, facing slightly inward with its abdomen and closed wings clear of the central stalk. The size limit follows smaller hosts. Daisy landings keep their original orientations. Omit the option for compatibility with the first survey. The independent host check reads the layout recorded in each survey.

The material reads the region's live climate collection. Runtime flight is local vertex motion with deterministic landings. It has no pathfinding, collision avoidance, population simulation or independent save state. The saved plant and insect transforms remain static. The blue wings use opaque, two-sided geometry with vein shading. The mesh remains renderable on ordinary instanced components.

## Evidence

The second command regenerates the isolated `/Game/Vale/Biomes/Flight/L_Hosts` fixture, repeats placement, saves, reopens and checks the distance from each insect to the chosen host's disc or spike. Its ownership tag uses `FlightBench`, with outputs scoped to `Pollinators`. Keep the fixture out of the game cook list. Use `-Extra '-ExistingFlightHosts'` to reuse the saved fixture and its previous reports.

The visual test runs in a separate transient world. It freezes time on two instanced specimens, compares two sunny frames at a fixed camera and checks that rain, darkness and frost return each to its perch. The close views check upper wing lighting and contact with an oxeye and a cattail. The test restores the world collection values on exit. Use `-Extra '-MotionOnly'` for just the visual check.

The normal material uses game time, with `StudySeconds` at its default of −1. Only the diagnostic material instance changes this value. Look under `Saved/ValeBiome` for `FlightKit.json`, `<scope>Flight.json`, `FlightComparison.json` and the `Flight_*.png` renders. `FlightMotion.json` is the shorter visual-only report.

The optional third command reconstructs each flower or spike in ordinary Python from the reopened level's `-ValeInventory` transforms. It checks each assigned species, growth point, motion phase, size and spacing against the PCG host, then writes `<scope>Perches.json`. The inventory rounds root locations to the nearest millimetre. This offline check allows 2 mm of error. To check a populated regional map, replace `Pollinators` with that region's asset scope.
