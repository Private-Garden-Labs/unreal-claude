"""Generate and reopen a compact field test containing the original plant kit."""
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, vale_biomes as vb
from Biomes.Botany import plants, author


LEVEL = "/Game/Vale/Biomes/BotanyTest/L_Harvest"


def field(x, y):
    return float(-28. < x < -13. and -20. < y < 22. and abs(y) > 1.)


def main():
    report = {path: rec for path, rec in author.verify().items()
              if "_Bracket_" not in path and "_Verge_" not in path}
    world = check_biomes.blank_fixture(LEVEL)
    maps = u.EditorLoadingAndSavingUtils
    region = check_biomes.fixture()
    region.update(id="BotanyTest", seed=927, bounds=(-32., -32., 32., 32.), tile_size=64.,
                  palette=dict(plants.palette(), crop=plants.crops()), crop=field,
                  clearance=lambda x, y: x+11., allow_crop_in_clearance=True,
                  meadow=lambda x, y: 1., density=dict(grass=2.8, flower=3.))
    landscape = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = landscape.create_landscape(vb.V(), u.Rotator(), vb.V(100, 100, 100),
                                      u.IntPoint(2, 2), 1, 63)
    heights = [region["height"](x-63, y-63)*100 for y in range(127) for x in range(127)]
    landscape.set_heightmap_data(land, "Layer", heights)
    merged = landscape.get_heightmap_data(land, "")
    assert len(heights) == len(merged) and max(abs(x-y) for x, y in zip(heights, merged)) < 1.
    first = vb.bake(world, region)
    assert set(first["layers"]) == {"crop", "flower", "grass", "reed"}
    second = vb.bake(world, region)
    assert first["tiles"] == second["tiles"]
    assert maps.save_map(world, LEVEL)
    world = maps.load_map(LEVEL)
    inspected = vb.inspect(world, region)
    check_biomes.check_descriptors(inspected)
    assert inspected["tiles"] == first["tiles"]
    counts = {}
    deltas = {}
    margins = {entry["mesh"]: entry["clearance_radius"]
               for layer in plants.palette().values() for entry in layer}
    minimum_edge = float("inf")
    for actor in vb._managed(world, region).values():
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            path = ism.static_mesh.get_path_name().split(".")[0]
            key = vb._layer(ism)
            assert path in report
            assert not ism.is_collision_enabled()
            assert 0 < ism.instance_start_cull_distance < ism.instance_end_cull_distance
            active_until = ism.get_editor_property("world_position_offset_disable_distance")
            if key == "crop":
                assert active_until == ism.instance_end_cull_distance
            else:
                assert 0 < active_until <= 6800
            counts[path] = counts.get(path, 0) + ism.get_instance_count()
            for i in range(ism.get_instance_count()):
                frame = ism.get_instance_transform(i, True)
                p = frame.translation*.01
                if key == "crop":
                    assert field(p.x, p.y) and region["clearance"](p.x, p.y) <= 0.
                else:
                    radius = margins[path]*max(1., *(abs(v) for v in frame.scale3d.to_tuple()))
                    edge = region["clearance"](p.x, p.y)-radius
                    assert edge > 0., (path, edge)
                    minimum_edge = min(minimum_edge, edge)
                dz = abs(region["height"](p.x, p.y)-p.z)
                deltas[key] = max(deltas.get(key, 0.), dz)
    assert set(counts) == set(report), f"Missing kit placements {set(report)-set(counts)}"
    assert max(deltas.values()) < .25, deltas
    evidence = dict(by_mesh=counts, max_root_to_terrain_m=deltas, minimum_leaf_clearance_m=minimum_edge,
                    generated=first, repeat=second, reload=inspected)
    (vb.SAVED / "HarvestComparison.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Harvest passed {first['instances']} instances, {len(counts)} meshes, roots {deltas}")


if __name__ == "__main__":
    main()

