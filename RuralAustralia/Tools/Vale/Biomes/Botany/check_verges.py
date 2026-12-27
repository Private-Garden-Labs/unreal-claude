"""Regrade a footpath, then inspect the saved headlands and leaf clearances."""
from collections import Counter
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, margins, test_margins, vale_biomes as vb
from Biomes.Botany import plants


LEVEL = "/Game/Vale/Biomes/Headlands/L_Verge"


def profile(shift):
    sites = test_margins.meadow()
    sites.update(id="Headlands", palette=plants.palette(), tile_size=48.,
                 density=dict(grass=2.85, flower=2.6))
    path = (1.35, [(-42., -21.), (15., -21.), (37., -21.+shift)], False)
    return margins.verges(sites, [path], [test_margins.PLOT])


def check_leaves(world, region):
    counts = Counter()
    minimum = float("inf")
    radii = {v["mesh"]: v["clearance_radius"] for rows in region["palette"].values() for v in rows}
    for actor in vb._managed(world, region).values():
        for component in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            layer = vb._layer(component)
            path = component.static_mesh.get_path_name().split(".")[0]
            assert not component.is_collision_enabled()
            for i in range(component.get_instance_count()):
                tf = component.get_instance_transform(i, True)
                point = tf.translation*.01
                gap = region["clearance"](point.x, point.y)
                free = gap-radii[path]*max(1., *(abs(s) for s in tf.scale3d.to_tuple()))
                assert free > 0., (path, free)
                minimum = min(minimum, free)
                if layer == "verge":
                    road, field = region["margins"](point.x, point.y)
                    counts["track" if road < field else "headland"] += 1
                    if gap < .83:
                        counts["below_grass_radius"] += 1
    assert min(counts[k] for k in ("track", "headland", "below_grass_radius")) > 25, counts
    return dict(patches=counts, minimum_leaf_clearance_m=minimum)


def main():
    maps = u.EditorLoadingAndSavingUtils
    base = profile(0.)
    world = check_biomes.blank_fixture(LEVEL)
    grid = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = grid.create_landscape(vb.V(), u.Rotator(), vb.V(100, 100, 100), u.IntPoint(2, 2), 1, 63)
    heights = [100.*base["height"](x-63., y-63.) for y in range(127) for x in range(127)]
    grid.set_heightmap_data(land, "Layer", heights)
    merged = grid.get_heightmap_data(land, "")
    assert len(heights) == len(merged)
    assert max(abs(want-got) for want, got in zip(heights, merged)) < 1.
    before = vb.bake(world, base)
    prior = check_leaves(world, base)
    for band, count in prior["patches"].items():
        assert count == before["updated_verges"][band]
    shifted = profile(-12.)
    edited = vb.bake(world, dict(shifted, dirty_bounds=(6., -48., 48., -10.)))
    assert edited["updated"] == ["01_00"]
    assert [k for k in before["tiles"] if edited["tiles"][k] != before["tiles"][k]] == ["01_00"]
    assert maps.save_map(world, LEVEL)
    world = maps.load_map(LEVEL)
    reopened = vb.inspect(world, shifted)
    check_biomes.check_descriptors(reopened)
    assert reopened["tiles"] == edited["tiles"]
    actual = check_leaves(world, shifted)
    full = vb.bake(world, shifted)
    assert full["tiles"] == edited["tiles"]
    for band, count in actual["patches"].items():
        assert count == full["updated_verges"][band]
    report = dict(before=before, initial=prior, moved=edited, reload=reopened, measured=actual, full=full)
    (vb.SAVED / "VergeComparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Track and field margins passed {actual}")


if __name__ == "__main__":
    main()
