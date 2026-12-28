"""Compare active, grassy, scrubby and mature versions of the same parcel."""
from collections import Counter
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, vale_biomes as vb, woodland
from Biomes.Botany import plants


LEVEL = "/Game/Vale/Biomes/Recovery/L_OldField"


def parcel(x, y):
    return float(7. < x < 44. and abs(y) < 44.)


def reserve(x, y):
    return abs(.93*y+.14*x)-1.8


def profile():
    species = "/Game/Megascans/3D_Plants/"
    hornbeam = species + "EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_"
    palette = dict(plants.palette(), crop=plants.crops(), canopy=[hornbeam+"Forest_04"],
                   sapling=[hornbeam+"Sapling_01"], shrub=[species+"Elderberry/SM_Elderberry_06"],
                   fern=[species+"BeechFern/SM_BeechFern_09"],
                   fallen=["/Game/Megascans/3D_Assets/OakBranch/SM_OakBranch_01"])
    region = check_biomes.fixture()
    region.update(id="Recovery", tile_size=96., palette=palette, crop=parcel,
                  clearance=reserve, density=dict(conifer=0., grass=1.92, shrub=1.45, sapling=1.48))
    return woodland.grove(region, (18., -1.), 91., (65., 40.))


def inventory(world, region):
    count = Counter()
    for actor in vb._managed(world, region).values():
        for component in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            key = vb._layer(component)
            for i in range(component.get_instance_count()):
                point = component.get_instance_transform(i, True).translation*.01
                assert reserve(point.x, point.y) > 0.
                if parcel(point.x, point.y):
                    count[key] += 1
    return count


def main():
    maps = u.EditorLoadingAndSavingUtils
    region = profile()
    world = check_biomes.blank_fixture(LEVEL)
    grid = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = grid.create_landscape(vb.V(), u.Rotator(), vb.V(100, 100, 100), u.IntPoint(2, 2), 1, 63)
    heights = [100.*region["height"](x-63., y-63.) for y in range(127) for x in range(127)]
    grid.set_heightmap_data(land, "Layer", heights)
    merged = grid.get_heightmap_data(land, "")
    assert len(heights) == len(merged)
    assert max(abs(want-got) for want, got in zip(heights, merged)) < 1.
    evidence = {}
    counts = {}
    for year in (0, 1, 8, 30):
        stage = woodland.fallow(region, year)
        generated = vb.bake(world, stage)
        actual = inventory(world, stage)
        counts[year] = actual
        evidence[year] = dict(plot=actual, generated=generated)
        u.log(f"VALE_BIOME Old field, year {year} {dict(actual)}")
    assert set(counts[0]) == {"crop"} and counts[0]["crop"] > 100
    assert all(not counts[year]["crop"] for year in (1, 8, 30))
    assert counts[1]["grass"] > counts[30]["grass"]
    assert counts[8]["shrub"] > counts[1]["shrub"]
    assert counts[8]["sapling"] > counts[1]["sapling"]
    assert counts[30]["canopy"] > counts[8]["canopy"]
    assert maps.save_map(world, LEVEL)
    world = maps.load_map(LEVEL)
    assert world and inventory(world, region) == counts[30]
    inspected = vb.inspect(world, region)
    check_biomes.check_descriptors(inspected)
    assert inspected["tiles"] == evidence[30]["generated"]["tiles"]
    native = vb.bake(world, dict(region, crop=lambda x, y: 0.))
    assert native["tiles"] == inspected["tiles"]
    result = dict(stages=evidence, reload=inspected, unmanaged=native["tiles"])
    (vb.SAVED / "FallowComparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("VALE_BIOME Parcel and native woodland comparison passed")


if __name__ == "__main__":
    main()

