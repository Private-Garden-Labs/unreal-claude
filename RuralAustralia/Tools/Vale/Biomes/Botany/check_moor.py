"""Verify three hillside meshes and an optional isolated Epic PCG comparison.

-BuildMoor creates new specimens. -RefreshMoor only changes existing
owner-tagged derivatives. -RenderMoor compares forced detail levels.
-StampMoor checks the complete prior and extended planting in a transient
126 m Landscape centred above the Greywood path. No region map is saved.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import hillside, inventory, moor, support, vale_biomes as vb
from Biomes.Botany import author, heath, plants, sward
from Biomes.Botany.check_aquatic import camera, capture


def assets(world, flags):
    material = vb._load(plants.MATERIAL)
    if {"-BuildMoor", "-RefreshMoor"} & flags:
        with vb._disabled(world, "Editor.AsyncStaticMeshCompilation"):
            for name in heath.SPECIES:
                author.write_specimen(moor.ROOT+name, lambda lod: heath.model(name, lod),
                                      material, u.Vector(7., 6., 1.), heath.SCREENS[name],
                                      refresh="-RefreshMoor" in flags)
    editor = author.editor()
    result = {}
    for name in heath.SPECIES:
        mesh = vb._load(moor.ROOT+name)
        assert mesh.get_num_lods() == 3 and editor.has_vertex_colors(mesh)
        assert mesh.get_material(0) == material and len(mesh.static_materials) == 1
        assert not editor.get_simple_collision_count(mesh)
        assert all(mesh.get_num_sections(i) == 1 for i in range(3))
        sizes = list(editor.get_lod_screen_sizes(mesh))
        assert all(abs(a-b) < .0001 for a, b in zip(sizes, heath.SCREENS[name], strict=True))
        tris = [mesh.get_num_triangles(i) for i in range(3)]
        assert tris == [len(heath.model(name, i).triangles) for i in range(3)]
        result[moor.ROOT+name] = dict(triangles=tris, screens=sizes, material=plants.MATERIAL)
    return result


def render(world):
    sensor = camera(world, 625., 24.)
    groups = []
    for i, key in enumerate(heath.SPECIES):
        tf = u.Transform(u.Vector(0., 201.*(i-1), 0.), u.Rotator(0., 0., 35.), u.Vector(1., 1., 1.))
        group = u.ValeEditorTasks.make_group(world, vb._load(moor.ROOT+key), [tf], 9600, False)
        group.set_cast_shadow(False)
        groups.append(group)
    result = {}
    for lod in range(3):
        for g in groups:
            g.set_editor_property("forced_lod_model", lod+1)
        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        frame = capture(world, sensor, f"Moor_LOD{lod}", 1800, 380)
        counts = [0]*3
        for i, pixel in enumerate(frame):
            if pixel.r+pixel.g+pixel.b > 37:
                counts[i%1800//600] += 1
        assert min(counts) > 2500, counts
        result[str(lod)] = counts
    return result


def profile():
    source, data, grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(source, data)
    ground, water = grids["height"], support.HydroField(**source["water"])
    plants = dict(grass=sward.palette()["grass"][:2],
                  rock=["/Game/Megascans/3D_Assets/MossyForestBoulder/SM_MossyForestBoulder_03"])
    return hillside.apply(dict(id="Grouse", seed=source["seed"], bounds=(-71., -186., 41., -74.),
                               tile_size=112., height=ground, water=water, clearance=grids["clearance"],
                               datum=4.8, temperature=13.7, rainfall=.71, tree_line=186.,
                               focus=(5., -12.), focus_radius=243., palette=plants))


def signatures(world, region):
    """Include collision, culls, species, position, orientation and scale."""
    groups = {}
    for stamp in vb._managed(world, region).values():
        for c in stamp.get_components_by_class(u.InstancedStaticMeshComponent):
            key = vb._layer(c)
            if key in moor.NAMES:
                assert not c.is_collision_enabled() and not c.get_editor_property("cast_shadow")
                assert c.instance_end_cull_distance == 100*moor.DRAW[key]
            points = [inventory.pack(c.get_instance_transform(i, True)) for i in range(c.get_instance_count())]
            name = c.static_mesh.get_path_name()
            groups.setdefault(key, []).append((name, bool(c.is_collision_enabled()), c.instance_end_cull_distance,
                                               len(points), sha256(b"".join(sorted(points))).hexdigest()))
    return {k: sha256(json.dumps(sorted(rows)).encode()).hexdigest() for k, rows in groups.items()}


def stamp():
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    original = profile()
    terrain = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = terrain.create_landscape(vb.V(-1500., -13000., 0.), u.Rotator(), vb.V(100., 100., 200.),
                                    u.IntPoint(2, 2), 1, 63)
    land.set_editor_property("landscape_material", vb._load("/Game/Vale/Materials/MI_AsterGround"))
    heights = [100.*original["height"](-15.+x, -130.+y) for y in range(-63,64) for x in range(-63,64)]
    terrain.set_heightmap_data(land, "Layer", heights)
    merged = terrain.get_heightmap_data(land, "")
    assert max(abs(a-b) for a, b in zip(heights, merged, strict=True)) < 1.6
    sensor = camera(world, 630., 30., -.39)
    sensor.set_editor_properties(dict(projection_type=u.CameraProjectionMode.PERSPECTIVE, fov_angle=82.))
    sensor.get_owner().set_actor_location_and_rotation(vb.V(1400., -13000., 2245.),
                                                        u.Rotator(0., -4., 141.), False, True)
    first = vb.bake(world, original)
    baseline = signatures(world, original)
    capture(world, sensor, "Moor_Greywood_Before", 1280, 720)
    regional = moor.apply(original)
    second = vb.bake(world, regional)
    after = signatures(world, regional)
    assert set(after)-set(baseline) == set(moor.NAMES), after
    assert all(after[k] == v for k, v in baseline.items()), "An existing species or pose changed"
    capture(world, sensor, "Moor_Greywood_After", 1280, 720)
    repeated = vb.bake(world, regional)
    observed = vb.inspect(world, regional)
    assert second["tiles"] == repeated["tiles"] == observed["tiles"]
    assert signatures(world, regional) == after and not observed["live_pcg_components"]
    return dict(previous=first["layers"], current=second["layers"], preserved=baseline, verified=after,
                tiles=second["tiles"], meshes={k: observed["meshes"][k] for k in moor.NAMES})


def main():
    args = set(u.SystemLibrary.get_command_line().split())
    if {"-RenderMoor", "-StampMoor"} & args and "-nullrhi" in {s.lower() for s in args}:
        raise ValueError("Moor rendering and PCG checks require -Render")
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    result = dict(assets=assets(world, args))
    if "-RenderMoor" in args:
        result["pixels"] = render(world)
    if "-StampMoor" in args:
        result["pcg"] = stamp()
    (support.SAVED/"MoorKit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Upland plants verified {list(result)}")


if __name__ == "__main__":
    main()
