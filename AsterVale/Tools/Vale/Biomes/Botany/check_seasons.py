"""Render the generated crops and wildflowers against one fixed skyless backdrop."""
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import vale_biomes as vb
from Biomes.Botany import plants, author


def main(instanced=False):
    report = author.verify()
    maps = u.EditorLoadingAndSavingUtils
    if instanced:
        # Probe the same ISM descriptors as the persisted field. The temporary
        # row sits above the terrain and this in-memory world is never saved.
        from Biomes.Botany import check_plants
        world = maps.load_map(check_plants.LEVEL)
        assert world
        stamps = vb._managed(world, dict(id="BotanyTest"))
        components = {ism.static_mesh.get_path_name().split(".")[0]: ism
                      for actor in stamps.values()
                      for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent)}
        datum = 2000.
    else:
        world = maps.new_blank_map(False)
        datum = 0.
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    spawn = editor.spawn_actor_from_class
    V, R = u.Vector, u.Rotator
    fields = vb._load(author.CLIMATE)
    values = u.MaterialLibrary
    render = u.RenderingLibrary
    original = {key: values.get_vector_parameter_value(world, fields, key) for key in ("Harvest", "Weather")}
    rows = (("Oat", "A", -143.), ("Oat", "B", -92.), ("Grass", "B", -18.),
            ("Lupin", "A", 66.), ("Oxeye", "A", 127.))
    for j, (species, variation, y) in enumerate(rows):
        mesh = plants.path(species, variation)
        assert mesh in report
        origin, rotation = V(0., y, datum), R(0., 0., 17.+j*53.)
        if instanced:
            component = components[mesh]
            component.set_editor_property("forced_lod_model", 1)
            index = component.add_instance(u.Transform(origin, rotation, V(1., 1., 1.)), True)
            assert index >= 0 and component.get_instance_transform(index, True).translation.z == datum
        else:
            actor = spawn(u.StaticMeshActor, origin, rotation)
            actor.static_mesh_component.set_editor_properties(dict(
                static_mesh=vb._load(mesh), forced_lod_model=1, cast_shadow=False))
    for yaw, pitch, strength, color in ((-42., -36., 5.4, (1., .945, .84)),
                                        (141., -42., 2.4, (.76, .86, 1.)),
                                        (34., -64., 2.7, (1., .9, .75))):
        light = spawn(u.DirectionalLight, V(), R(0., pitch, yaw)).light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_intensity(strength)
        light.set_light_color(u.LinearColor(*color, 1.))
        light.set_cast_shadows(False)
    eye = V(-280., 0., datum+51.)
    camera = spawn(u.SceneCapture2D, eye, R())
    sensor = camera.get_component_by_class(u.SceneCaptureComponent2D)
    sensor.set_editor_properties(dict(
        projection_type=u.CameraProjectionMode.ORTHOGRAPHIC, ortho_width=360.,
        capture_every_frame=False, capture_on_movement=False,
        capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR))
    pp = sensor.get_editor_property("post_process_settings")
    for key, value in (("auto_exposure_min_brightness", 0.), ("auto_exposure_max_brightness", 0.),
                       ("auto_exposure_bias", .17), ("bloom_intensity", 0.), ("vignette_intensity", 0.)):
        pp.set_editor_property("override_"+key, True)
        pp.set_editor_property(key, value)
    sensor.set_editor_property("post_process_settings", pp)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    conditions = {"Spring": (0., .05, 0., .99), "Ripe": (1., .52, 0., .07),
                  "Stubble": (0., 1., .36, 0.)}
    stats = {}
    try:
        values.set_vector_parameter_value(world, fields, "Weather", u.LinearColor(.02, .08, .08, 1.))
        for name, channels in conditions.items():
            state = u.LinearColor(*channels)
            values.set_vector_parameter_value(world, fields, "Harvest", state)
            assert values.get_vector_parameter_value(world, fields, "Harvest") == state
            width, height = 1440, 560
            target = render.create_render_target2d(world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            sensor.set_editor_property("texture_target", target)
            sensor.capture_scene()
            sensor.capture_scene()
            image = ("Botany_ISM_" if instanced else "Botany_")+name+".png"
            render.export_render_target(world, target, str(vb.SAVED), image)
            # Use UE's own readback. Measure the uppermost stable band of the
            # two oat patches on the left and compare their rendered colours.
            data = render.read_render_target(world, target, False)
            assert len(data) == width*height
            ceiling, count, red, green = height, 0, 0, 0
            for y in range(0, height, 2):
                previous = count
                for x in range(0, 440, 2):
                    px = data[y*width+x]
                    if px.r+px.g+px.b > 45:
                        red += px.r
                        green += px.g
                        count += 1
                if count-previous >= 4:
                    ceiling = min(ceiling, y)
            assert count > 100
            stats[name] = dict(image=image, harvest=channels, pixels=count,
                               height_cm=51.+(height*.5-ceiling)*360./width,
                               red_over_green=round(red/max(green, 1), 4))
            u.log(f"VALE_BIOME Seasonal field {name} {stats[name]}")
    finally:
        for key, state in original.items():
            values.set_vector_parameter_value(world, fields, key, state)
        if instanced:
            maps.new_blank_map(False)
    assert 37. < stats["Spring"]["height_cm"] < 66., stats
    assert 82. < stats["Ripe"]["height_cm"] < 112., stats
    assert stats["Ripe"]["red_over_green"] > stats["Spring"]["red_over_green"]+.07, stats
    assert abs(stats["Spring"]["height_cm"]-stats["Stubble"]["height_cm"]) < 2., stats
    assert stats["Stubble"]["red_over_green"] > stats["Spring"]["red_over_green"]+.07, stats
    filename = "HarvestInstanced.json" if instanced else "HarvestSeasons.json"
    (vb.SAVED / filename).write_text(json.dumps(stats, indent=2), encoding="utf-8")
    u.log("VALE_BIOME Seasonal growth and crop colour passed")


if __name__ == "__main__":
    main(instanced="-InstancedCrops" in u.SystemLibrary.get_command_line().split())

