"""Verify seasonal leaf material overrides and render a fixed lighting study.

The test uses an in-memory world with two hornbeam saplings, an elder and a
standard. No actor, map or collection change is persisted. A dry midsummer
pass checks the original graph and its derivative under identical lighting.
"""
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany.check_aquatic import camera, capture
from Biomes.Seasons import author, foliage, sources as S
from Biomes.Seasons.measure import SITES, check

W, H = 1360, 420
DRY = (0., 0., .18, 1.)
PHASES = {
    "Summer": ((1., 0., 0., 0.), DRY),
    "Budbreak": ((.57, 0., 0., .71), DRY),
    "Turning": ((.92, .48, 0., 0.), DRY),
    "Autumn": ((.57, .92, 0., 0.), DRY),
    "Winter": ((0., .92, .28, 0.), DRY),
    "Rain": ((1., 0., 0., 0.), (.81, .94, .18, 1.)),
}


def fixture(world):
    V, R, T = u.Vector, u.Rotator, u.Transform
    result = []
    for label, mesh, coords in (
            ("ValeBiome.Aster.00_00", S.TIMBER+"Sapling_02", (-420., -140.)),
            ("ValeDreams.Aster.Forest", S.ELDER+"SM_Elderberry_08", (140.,))):
        transforms = [T(V(0., y, 0.), R(), V(1., 1., 1.)) for y in coords]
        c = u.ValeEditorTasks.make_group(world, author.load(mesh), transforms, 8500, False)
        if not c or len(coords) != c.get_instance_count():
            raise RuntimeError(f"Unable to create {mesh}")
        c.get_owner().set_editor_property("tags", [label])
        result.append(c)
    spawn = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class
    tree = spawn(u.StaticMeshActor, V(0., 420., 0.), R())
    tree.set_editor_property("tags", ["Vale.Standard.Forest"])
    tree.static_mesh_component.set_editor_property("static_mesh", author.load(S.TIMBER+"Forest_10"))
    tree.set_actor_scale3d(V(.53, .53, .53))
    result.append(tree.static_mesh_component)
    return result


def controls(components):
    result = []
    for c in components:
        detail = c.static_mesh.get_editor_property("nanite_settings")
        slots = [author.package(c.get_material(i)) for i in range(c.get_num_materials())
                 if author.package(c.static_mesh.get_material(i)) not in foliage.OVERRIDES]
        row = dict(mesh=author.package(c.static_mesh), shadow=bool(c.get_editor_property("cast_shadow")),
                   nanite=bool(detail.enabled), fallback_lod_triangles=c.static_mesh.get_num_triangles(0),
                   other_materials=slots, collision=str(c.get_collision_enabled()))
        if isinstance(c, u.InstancedStaticMeshComponent):
            row.update(positions=[c.get_instance_transform(i, True).translation.to_tuple()
                                  for i in range(c.get_instance_count())],
                       culls=(c.instance_start_cull_distance, c.instance_end_cull_distance))
        result.append(row)
    return result


def warm(world, sensor, components):
    """Request foliage pages at the real sensor resolution before measuring."""
    for component in components:
        component.prestream_textures(30., True, 0)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    sensor.set_editor_property("texture_target", target)
    stats = {}
    for i in range(24):
        sensor.capture_scene()
        if not u.ValeEditorTasks.advance(world, False):
            raise RuntimeError("Commandlet preview could not advance its asset and rendering queues")
        if i in (0, 7, 23):
            u.RenderingLibrary.export_render_target(world, target, str(author.SAVED), f"Canopy_Warm{i:02}.png")
            stats[i] = measure(u.RenderingLibrary.read_render_target(world, target, False))
    return stats


def measure(data):
    # Compute channel sums on a regular 2px grid. The fixed, black background
    # falls outside the threshold. Compare only the same part of each frame.
    if len(data) != W*H:
        raise RuntimeError("The canopy sensor did not return a complete frame")
    breakdown = {}
    for j, site in enumerate(SITES):
        count = r = g = b = 0
        for y in range(0, H, 2):
            for x in range(j*W//4, (j+1)*W//4, 2):
                pix = data[y*W+x]
                if pix.r+pix.g+pix.b < 48:
                    continue
                count += 1
                r += pix.r
                g += pix.g
                b += pix.b
        if count < 320 or g < 30:
            raise RuntimeError(f"{site} has too little illuminated leaf area")
        breakdown[site] = dict(pixels=count, red_green=round(r/g, 5), blue_green=round(b/g, 5),
                               mean_luminance=round((.2126*r+.7152*g+.0722*b)/count, 4))
    return breakdown


def main():
    author.verify()
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    components = fixture(world)
    baseline = controls(components)
    rendering = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
    climate, lib = author.load(S.CLIMATE), u.MaterialLibrary
    states = {}
    streaming = {}
    originals = {k: lib.get_vector_parameter_value(world, climate, k) for k in ("Harvest", "Weather")}
    if rendering:
        sensor = camera(world, 1120., 127., exposure=.22)

    def frame(name, harvest, weather):
        for key, vec in (("Harvest", harvest), ("Weather", weather)):
            lib.set_vector_parameter_value(world, climate, key, u.LinearColor(*vec))
            assert lib.get_vector_parameter_value(world, climate, key) == u.LinearColor(*vec)
        data = capture(world, sensor, "Canopy_"+name, W, H)
        states[name] = measure(data)
        u.log(f"VALE_BIOME Canopy {name}: {states[name]}")

    try:
        if rendering:
            u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            streaming = warm(world, sensor, components)
            frame("Reference", *PHASES["Summer"])
        report = foliage.install(world)
        assert report["counts"] == {"standard": 1, "assembly": 1, "biome": 2}
        assert report["families"] == {"Hornbeam": 3, "Elderberry": 1}
        assert foliage.install(world) == foliage.inspect(world) == report
        assert controls(components) == baseline
        if rendering:
            u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for name, phase in PHASES.items():
                frame(name, *phase)
        output = "LeafComparison.json" if rendering else "LeafOverrides.json"
        (author.SAVED/output).write_text(json.dumps(dict(overrides=report, controls=baseline,
                                          states=states, settings=PHASES, streaming=streaming), indent=2), encoding="utf-8")
        if rendering:
            check(states)
    finally:
        for key, value in originals.items():
            lib.set_vector_parameter_value(world, climate, key, value)
    u.log(f"VALE_BIOME Canopy repeated install and {len(states)} views passed")


if __name__ == "__main__":
    main()
