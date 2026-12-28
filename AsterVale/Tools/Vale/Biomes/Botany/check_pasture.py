"""Recreate actual clipped meadow hosts in an isolated editor world.

Use -BuildPasture to create the two new specimen meshes, -RefreshPasture
for an explicit refresh, or no flags to reuse them. No map is saved.
"""
from collections import defaultdict
from math import hypot
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import support, vale_biomes as vb
from Biomes.Botany import author, pasture, plants, regrowth
import basin
from landform import Parcels


def verify():
    editor = author.editor()
    mat = vb._load(plants.MATERIAL)
    stats = {}
    for kind in regrowth.SPECIES:
        path = regrowth.path(kind)
        mesh = vb._load(path)
        assert mesh.get_num_lods() == 3 and editor.has_vertex_colors(mesh)
        assert len(mesh.static_materials) == 1 and mesh.get_material(0) == mat
        assert not editor.get_simple_collision_count(mesh)
        assert all(mesh.get_num_sections(i) == 1 for i in range(3))
        sizes = list(editor.get_lod_screen_sizes(mesh))
        assert all(abs(a-b) < .0001 for a, b in zip(sizes, regrowth.SCREENS[kind], strict=True))
        triangles = [mesh.get_num_triangles(i) for i in range(3)]
        assert triangles == [len(regrowth.model(kind, i).triangles) for i in range(3)]
        stats[path] = dict(triangles=triangles, screens=sizes, material=plants.MATERIAL)
    return stats


def populate(world):
    s, data, grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(s, data)
    region = dict(id="Paddock", seed=s["seed"], bounds=s["bounds"], height=grids["height"],
                  water=support.HydroField(**s["water"]), pastures=basin.PASTURES,
                  herb_space=grids["herb_space"], crop=Parcels((), basin.FIELDS).crop)
    grouped = defaultdict(list)
    for row in s["batches"]:
        if row["group"] != "biome" or row["layer"] != "grass":
            continue
        for x, y, z, a, b, c, d, sx, sy, sz in support.instances(data, row):
            if not any(hypot((x-u)/(rx+2.), (y-v)/(ry+2.)) < 1.
                       for _, u, v, rx, ry, _ in basin.PASTURES):
                continue
            scale = hypot(a, b, c, d)
            tf = u.Transform()
            tf.translation = u.Vector(100.*x, 100.*y, 100.*z)
            tf.rotation = u.Quat(a/scale, b/scale, c/scale, d/scale)
            tf.scale3d = u.Vector(sx, sy, sz)
            grouped[row["mesh"]].append(tf)
    for i, (path, poses) in enumerate(sorted(grouped.items())):
        c = u.ValeEditorTasks.make_group(world, vb._load(path), poses, 6500, False)
        c.set_cast_shadow(False)
        c.set_editor_property("component_tags", ["Vale_grass"])
        c.get_owner().set_editor_property("tags", ["ValeBiome.Paddock."+str(i)])
    return region


def main():
    opts = u.SystemLibrary.get_command_line().split()
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    if {"-BuildPasture", "-RefreshPasture"}.intersection(opts):
        mat = vb._load(plants.MATERIAL)
        with vb._disabled(world, "Editor.AsyncStaticMeshCompilation"):
            for kind in regrowth.SPECIES:
                author.write_specimen(regrowth.path(kind), lambda lod: regrowth.model(kind, lod), mat,
                                      u.Vector(3., 3., .6), regrowth.SCREENS[kind],
                                      refresh="-RefreshPasture" in opts)
    assets = verify()
    region = populate(world)
    groups = pasture.install(world, region)
    assert len(groups["counts"]) == 2*len(basin.PASTURES)
    assert groups == pasture.install(world, region) == pasture.inspect(world, region)
    (support.SAVED/"PaddockKit.json").write_text(json.dumps(dict(assets=assets, groups=groups),
                                                          indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Regrowth repeated without duplicates on {groups['instances']} measured poses")


if __name__ == "__main__":
    main()
