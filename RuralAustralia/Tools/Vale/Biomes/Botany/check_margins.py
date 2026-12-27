"""Verify the eaves and marsh margins in an isolated Unreal world.

-BuildPlumes authors only the two new reeds. -RefreshPlumes is for changes
to already generated specimens. -RenderPlumes compares them with the prior
reed stems in a studio. No map save or modification to an existing region.
"""
from collections import defaultdict
import json
from math import hypot
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import support, vale_biomes as vb
from Biomes.Botany import audit_yard, author, plants, plumes, yard


def reeds(world, flags):
    mat = vb._load(plants.MATERIAL)
    if {"-BuildPlumes", "-RefreshPlumes"}.intersection(flags):
        with vb._disabled(world, "Editor.AsyncStaticMeshCompilation"):
            for v in plumes.VARIANTS:
                author.write_specimen(plumes.path(v), lambda lod: plumes.model(v, lod),
                                      mat, u.Vector(7., 6., 1.), plumes.SCREENS, refresh="-RefreshPlumes" in flags)
    editor = author.editor()
    report = {}
    for v in plumes.VARIANTS:
        path = plumes.path(v)
        mesh = vb._load(path)
        assert mesh.get_num_lods() == 3 and editor.has_vertex_colors(mesh)
        assert mesh.get_material(0) == mat and len(mesh.static_materials) == 1
        assert not editor.get_simple_collision_count(mesh)
        assert all(mesh.get_num_sections(i) == 1 for i in range(3))
        sizes = list(editor.get_lod_screen_sizes(mesh))
        assert all(abs(a-b) < .0001 for a, b in zip(sizes, plumes.SCREENS, strict=True))
        triangles = [mesh.get_num_triangles(i) for i in range(3)]
        assert triangles == [len(plumes.model(v, i).triangles) for i in range(3)]
        report[path] = dict(triangles=triangles, screens=sizes, material=plants.MATERIAL)
    return report


def walking(world, sensor, source, data, grids):
    """Reconstruct the live aerial survey at the ValeStory 12 walking camera.

    Only the actual understorey and a local piece of the Landscape are
    needed. Isolate the head profile from water reflection and sky changes.
    """
    from Biomes.Botany.check_aquatic import capture
    x, y, z, yaw, pitch, fov = -88.5, 69.9, 7.35, 81., -5., 73.
    ground = grids["height"]
    eye = z-ground(x, y)
    if not 1.53 <= eye <= 1.79:
        raise ValueError(f"Check the Snipe Fen walking camera at {eye} m")

    terrain = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    cx, cy = -89., 70.
    land = terrain.create_landscape(u.Vector(cx*100., cy*100., 0.), u.Rotator(), u.Vector(100., 100., 200.),
                                    u.IntPoint(2, 2), 1, 31)
    land.set_editor_property("landscape_material", vb._load("/Game/Vale/Materials/MI_AsterGround"))
    heights = [ground(cx+i, cy+j)*100. for j in range(-31, 32) for i in range(-31, 32)]
    terrain.set_heightmap_data(land, "Layer", heights)
    merged = terrain.get_heightmap_data(land, "")
    assert max(abs(v-w) for v, w in zip(heights, merged, strict=True)) < 1.6

    poses = defaultdict(list)
    for batch in source["batches"]:
        if batch["group"] != "biome" or batch["layer"] not in ("grass", "reed", "verge", "flower"):
            continue
        for px, py, pz, a, b, c, d, sx, sy, sz in support.instances(data, batch):
            if hypot(px-x, py-y) > 16.:
                continue
            tf = u.Transform()
            mag = hypot(a, b, c, d)
            tf.translation = u.Vector(px*100., py*100., pz*100.)
            tf.rotation = u.Quat(a/mag, b/mag, c/mag, d/mag)
            tf.scale3d = u.Vector(sx, sy, sz)
            poses[batch["mesh"]].append(tf)
    variant = {path: v for v in plumes.VARIANTS for path in (plants.path("Reed", v), plumes.path(v))}
    reeds = []
    for mesh, points in sorted(poses.items()):
        package = plants.path("Reed", variant[mesh]) if mesh in variant else mesh
        group = u.ValeEditorTasks.make_group(world, vb._load(package), points, 9400, False)
        group.set_cast_shadow(False)
        if mesh in variant:
            reeds.append((group, variant[mesh]))
    assert {v for _, v in reeds} == set(plumes.VARIANTS)
    sensor.set_editor_properties(dict(projection_type=u.CameraProjectionMode.PERSPECTIVE, fov_angle=fov))
    sensor.get_owner().set_actor_location_and_rotation(
        u.Vector(100.*x, 100.*y, 100.*z), u.Rotator(0., pitch, yaw), False, True)
    frames = {}
    for name in ("Original", "Feather"):
        if name == "Feather":
            for c, v in reeds:
                c.set_editor_property("static_mesh", vb._load(plumes.path(v)))
                assert c.static_mesh.get_path_name().partition(".")[0] == plumes.path(v)
        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        # Compare downsampled colour on alternate pixels. Both passes keep
        # the ordinary distance-selected LODs, camera and placement intact.
        image = capture(world, sensor, "Reed_Walk_"+name, 1280, 720)
        assert len(image) == 1280*720
        frames[name] = [(p.r, p.g, p.b) for i, p in enumerate(image) if not i%2]
        del image
    different = sum(max(abs(a-b) for a, b in zip(left, right)) >= 15
                    for left, right in zip(frames["Original"], frames["Feather"], strict=True))
    assert different > 250
    return dict(eye_m=(x, y, z), above_ground_m=eye, yaw=yaw, pitch=pitch, fov=fov,
                instances={k: len(v) for k, v in sorted(poses.items())},
                sampled=len(frames["Original"]), changed=different)


def render(source, data, grids):
    from Biomes.Botany.check_aquatic import camera, capture
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    sensor = camera(world, 316., 126., exposure=.22)
    components, samples = [], {}
    for y, v in zip((-78., 78.), plumes.VARIANTS, strict=True):
        tf = u.Transform(u.Vector(0., y, 0.), u.Rotator(0., 0., 33.), u.Vector(1., 1., 1.))
        group = u.ValeEditorTasks.make_group(world, vb._load(plants.path("Reed", v)), [tf], 9400, False)
        group.set_editor_property("forced_lod_model", 1)
        group.set_cast_shadow(False)
        components.append(group)
    for name in ("Original", "Feather"):
        if name == "Feather":
            for c, v in zip(components, plumes.VARIANTS, strict=True):
                c.set_editor_property("static_mesh", vb._load(plumes.path(v)))
                assert c.static_mesh.get_path_name().partition(".")[0] == plumes.path(v)
        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        frame = capture(world, sensor, "Reed_"+name, 1580, 480)
        samples[name] = {i for i, pixel in enumerate(frame) if pixel.r+pixel.g+pixel.b > 45}
        assert len(samples[name]) > 12000
    changed = len(samples["Feather"] ^ samples["Original"])
    assert changed > 3500
    return dict(pixels={name: len(m) for name, m in samples.items()}, changed=changed,
                walking=walking(world, sensor, source, data, grids))


def main():
    flags = set(u.SystemLibrary.get_command_line().split())
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    assets = reeds(world, flags)
    source, data, grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(source, data)
    region = audit_yard.region(source, grids)
    region.update(asset_scope="Verandah", id="YardStudy")
    result = yard.install(world, region)
    assert len(result["meshes"]) == 4 and result["instances"] > 500
    assert yard.install(world, region) == result == yard.inspect(world, region)
    summary = dict(assets=assets, yard=result, support_sha256=source["sha256"])
    if "-RenderPlumes" in flags:
        summary["render"] = render(source, data, grids)
    (support.SAVED/"YardKit.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Reed detail and {result['instances']} eaves placements in {len(result['counts'])} ISMs verified")


if __name__ == "__main__":
    main()
