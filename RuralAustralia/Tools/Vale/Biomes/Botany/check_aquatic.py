"""Verify plant groups on the actual regional bed, isolated from the game map."""
from collections import Counter
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, support
from Biomes.Botany import aquatic, author, author_aquatic, plants, sward


LEVEL = aquatic.ROOT+"/L_ShelfStudy"


def groups(save=False):
    src, data, grids = support.load(support.SAVED / "AsterSupport.json")
    support.verify_tiles(src, data)
    region = dict(id="Aster", bounds=src["bounds"], height=grids["height"],
                  water=support.HydroField(**src["water"]), clearance=grids["clearance"],
                  seed=src["seed"], asset_scope="ShelfStudy")
    maps = u.EditorLoadingAndSavingUtils
    world = check_biomes.blank_fixture(LEVEL) if save else maps.new_blank_map(False)
    before = aquatic.place(world, region)
    assert before["instances"] > 0 and len(before["counts"]) == 10
    assert aquatic.place(world, region) == before
    assert not aquatic.inspect(world, dict(region, id="ShelfStudy"))["instances"]
    if save:
        assert maps.save_map(world, LEVEL)
        world = maps.load_map(LEVEL)
    assert aquatic.inspect(world, region) == before
    return dict(sha256=src["sha256"], level=LEVEL if save else None, groups=before)


def camera(world, width_cm, centre, exposure=.14):
    V, R = u.Vector, u.Rotator
    spawn = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class
    for yaw, pitch, strength, color in ((-42., -36., 4.2, (1., .945, .84)),
                                        (141., -42., 2.4, (.76, .86, 1.)),
                                        (34., -64., 2.7, (1., .9, .75))):
        light = spawn(u.DirectionalLight, V(), R(0., pitch, yaw)).light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_intensity(strength)
        light.set_light_color(u.LinearColor(*color, 1.))
        light.set_cast_shadows(False)
    eye = V(-360., 0., centre)
    rig = spawn(u.SceneCapture2D, eye, R())
    sensor = rig.get_component_by_class(u.SceneCaptureComponent2D)
    sensor.set_editor_properties(dict(projection_type=u.CameraProjectionMode.ORTHOGRAPHIC, ortho_width=width_cm,
                                      capture_every_frame=False, capture_on_movement=False,
                                      capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR))
    pp = sensor.get_editor_property("post_process_settings")
    for key, value in (("auto_exposure_min_brightness", 0.), ("auto_exposure_max_brightness", 0.),
                       ("auto_exposure_bias", exposure), ("bloom_intensity", 0.), ("vignette_intensity", 0.)):
        pp.set_editor_property("override_"+key, True)
        pp.set_editor_property(key, value)
    sensor.set_editor_property("post_process_settings", pp)
    return sensor


def capture(world, sensor, name, width, height):
    render = u.RenderingLibrary
    target = render.create_render_target2d(world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    sensor.set_editor_property("texture_target", target)
    sensor.capture_scene()
    sensor.capture_scene()
    render.export_render_target(world, target, str(support.SAVED), name+".png")
    return render.read_render_target(world, target, False)


def render_flow():
    """Same ISMs and exposure, changing only water depth and motion time."""
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    width, height = 1500, 480
    sensor = camera(world, 300., 34.)
    climate = u.load_asset(author.CLIMATE)
    lib = u.MaterialLibrary
    material = lib.create_dynamic_material_instance(world, u.load_asset(aquatic.MATERIAL))
    previous = {key: lib.get_vector_parameter_value(world, climate, key)
                for key in ("Weather", "Watershed", "Harvest")}
    material.set_scalar_parameter_value("StudySeconds", 0.)
    flora = []
    for index, kind in enumerate(aquatic.KINDS):
        point = u.Transform(u.Vector(0., (index-2.)*60., 0.), u.Rotator(0., 0., 69.),
                            u.Vector(1., 1., 1.))
        group = u.ValeEditorTasks.make_group(world, u.load_asset(aquatic.path(kind, "B")), [point], 2250, False)
        group.set_editor_property("forced_lod_model", 1)
        group.set_num_custom_data_floats(3)
        assert group.set_custom_data_value(0, 1, .018, False)
        assert group.set_custom_data_value(0, 2, .081, True)
        group.set_material(0, material)
        group.set_cast_shadow(False)
        flora.append(group)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    stats = {}
    try:
        for key, channels in (("Weather", (.12, .68, .69, 1.)), ("Watershed", (11., 16., .38, .36)),
                              ("Harvest", (.93, .12, 0., .84))):
            lib.set_vector_parameter_value(world, climate, key, u.LinearColor(*channels))
        for key, depth in (("Shallow", 1.25), ("Deep", 9.25)):
            for group in flora:
                assert group.set_custom_data_value(0, 0, depth, True)
            before = None
            for i, t in enumerate((.77, 2.58)):
                material.set_scalar_parameter_value("StudySeconds", t)
                frame = "Aquatic_"+key+str(i)
                pixels = capture(world, sensor, frame, width, height)
                mask = {k for k, p in enumerate(pixels) if p.r+p.g+p.b > 45}
                del pixels
                area = Counter((k%width)//300 for k in mask)
                observed = {item: area[j] for j, item in enumerate(aquatic.KINDS)}
                stats[frame] = dict(pixels=observed, seconds=t, depth_m=depth)
                assert min(observed.values()) > 100, stats[frame]
                if before is not None:
                    stats[key] = dict(changed=len(mask ^ before), total=len(mask | before))
                before = mask
    finally:
        for key, value in previous.items():
            lib.set_vector_parameter_value(world, climate, key, value)
    u.log(f"VALE_BIOME Underwater sway {stats}")
    assert stats["Shallow"]["changed"] > max(350, stats["Deep"]["changed"]*1.1), stats
    return stats


def render_arch():
    """Compare two sets of transient buffers without touching saved assets."""
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    sensor = camera(world, 440., 25., -.2)
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    mat = u.load_asset(plants.MATERIAL)
    stats = {}
    for arched in (False, True):
        owners = []
        for i, name in enumerate((*sward.FIELD, *sward.EDGE)):
            k = i if i < 4 else i-4
            loc = u.Vector(0. if i < 4 else -82., (k-1.5)*105. if i < 4 else (k-1.)*129., 0.)
            yaw = (-44., 11., -7., 33.)[k] if i < 4 else 87.
            actor = editor.spawn_actor_from_class(u.DynamicMeshActor, loc, u.Rotator(0., 0., yaw))
            c = actor.get_dynamic_mesh_component()
            c.set_dynamic_mesh(author.dynamic_mesh(sward.model(name, 0, arched=arched)))
            c.set_material(0, mat)
            c.set_cast_shadow(False)
            owners.append(actor)
        u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        key = "Pasture_Arched" if arched else "Pasture_Upright"
        pixels = capture(world, sensor, key, 1760, 352)
        light = [(p.r, p.g, p.b) for p in pixels if p.r+p.g+p.b > 45]
        del pixels
        assert len(light) > 5000
        stats[key] = dict(pixels=len(light), mean_rgb=[round(sum(channel)/len(light), 2) for channel in zip(*light)])
        for actor in owners:
            assert editor.destroy_actor(actor)
    u.log(f"VALE_BIOME Arch comparison {stats}")
    return stats


def main():
    switches = u.SystemLibrary.get_command_line().split()
    if "-AuthorAquatic" in switches:
        author_aquatic.build(refresh="-RefreshAquatic" in switches)
    else:
        author_aquatic.verify()
    if "-RenderAquatic" in switches:
        report = dict(flow=render_flow())
        output = "AquaticMotion.json"
        if "-CompareArch" in switches:
            report["pasture"] = render_arch()
    else:
        report = groups("-SaveStudy" in switches)
        output = "AquaticComparison.json"
    (support.SAVED / output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Aquatic comparison passed {report}")
    if "-CheckMillrace" in switches:
        from Biomes import balance
        balance.main()


if __name__ == "__main__":
    main()
