"""Generate all six anchored pieces, verify source transforms, save and reopen."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, vale_biomes as vb
from Biomes.Dreams import author, catalog, palette


LEVEL = "/Game/Vale/Biomes/Dreams/L_Assemblies"
REGION = "AssemblySurvey"


def positions(world, placements):
    stamps = palette._managed(world, REGION)
    assert set(stamps) == {row["name"] for row in placements}
    evidence = {}
    for item in placements:
        name, kind = item["name"], item["kind"]
        asset = author.load(catalog.asset(kind))
        data = {str(t.pin): b for b, t in zip(*asset.data.get_typed_inputs())}["Points"]
        base = u.Transform(u.Vector(*(item[k]*100. for k in ("x", "y", "z"))),
                           u.Rotator(0., 0., item["yaw"]), u.Vector(*(item["scale"],)*3))
        metadata = data.const_metadata()
        loaded = defaultdict(list)
        count = 0
        collision = 0
        for c in stamps[name].get_components_by_class(u.InstancedStaticMeshComponent):
            count += c.get_instance_count()
            collision += int(c.is_collision_enabled())*c.get_instance_count()
            assert 0 < c.instance_start_cull_distance < c.instance_end_cull_distance
            for i in range(c.get_instance_count()):
                loaded[c.static_mesh.get_path_name()].append(c.get_instance_transform(i, True))
        assert count == data.get_num_points()-1
        worst = 0.
        for i in range(1, data.get_num_points()):
            key = data.get_metadata_entry(i)
            path = author.M.get_soft_object_path_attribute_by_metadata_key(key, metadata, "Mesh").export_text()
            expected = u.MathLibrary.compose_transforms(data.get_transform(i), base)
            # Original actor pivots may lie well outside the mesh. Verify a frame,
            # including reflected scales and orientation, rather than only its origin.
            frame = (u.Vector(), u.Vector(50., 0., 0.), u.Vector(0., 50., 0.), u.Vector(0., 0., 50.))

            def error(actual):
                transform = u.MathLibrary.transform_location
                return max((transform(actual, p)-transform(expected, p)).length() for p in frame)

            found = min(loaded[path], key=error)
            worst = max(worst, error(found))
            loaded[path].remove(found)
        assert not any(loaded.values())
        assert worst < .35, (name, worst)
        evidence[name] = dict(count=count, collision=collision, frame_error_cm=worst)
    return evidence


def main():
    maps = u.EditorLoadingAndSavingUtils
    world = check_biomes.blank_fixture(LEVEL)
    records = author.build()
    placements = [dict(name="Sample"+kind, kind=kind, x=61.*(i%3), y=52.*(i//3), z=.3*i,
                       yaw=-16.+21.*i, scale=.68+.12*i)
                  for i, kind in enumerate(palette.pieces())]
    first = palette.place(world, placements, region=REGION)
    before = positions(world, placements)
    again = palette.place(world, placements[:1], region=REGION)
    assert again == first
    assert maps.save_map(world, LEVEL)
    world = maps.load_map(LEVEL)
    reopened = palette.inspect(world, REGION)
    assert reopened == first
    after = positions(world, placements)
    evidence = dict(placements=placements, manifests=records, initial=first, repeat=again, reload=reopened,
                    transforms_before=before, transforms_after=after)
    (vb.SAVED / "AssemblyComparison.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Electric Dreams | {len(placements)} authored stamps | {sum(r['count'] for r in after.values())} instances")


if __name__ == "__main__":
    main()

