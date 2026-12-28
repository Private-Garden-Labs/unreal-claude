"""Verify pollination on an isolated PCG meadow, then measure rendered motion."""
from math import dist
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, vale_biomes as vb
from Biomes.Botany import plants
from Biomes.Botany.author import CLIMATE
from Biomes.Flight import author, insects


LEVEL = insects.ROOT+"/L_Hosts"
V, R = u.Vector, u.Rotator
MAPS = u.EditorLoadingAndSavingUtils


def hosts(reopen=False):
    region = check_biomes.fixture()
    region.update(id="FlightBench", asset_scope="Pollinators", tile_size=96., perch_layout=2,
                  density=dict(flower=3.8, reed=1.6),
                  meadow=lambda x, y: 1., palette={k: plants.palette()[k] for k in ("flower", "reed")})
    if reopen:
        before = json.loads((vb.SAVED / "Pollinators.json").read_text(encoding="utf-8"))
        replay = json.loads((vb.SAVED / "PollinatorsFlight.json").read_text(encoding="utf-8"))
        first = replay["groups"]
        region["perch_layout"] = replay.get("layout", 1)
    else:
        world = check_biomes.blank_fixture(LEVEL)
        grid = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
        land = grid.create_landscape(V(), R(), V(100., 100., 100.), u.IntPoint(2, 2), 1, 63)
        samples = [100.*region["height"](x-63., y-63.) for y in range(127) for x in range(127)]
        grid.set_heightmap_data(land, "Layer", samples)
        merged = grid.get_heightmap_data(land, "")
        assert len(merged) == len(samples) and max(abs(a-b) for a, b in zip(samples, merged)) < 1.
        before = vb.bake(world, region)
        first = insects.place(world, region)
        assert insects.place(world, region) == first
        assert MAPS.save_map(world, LEVEL)
    assert before["region"] == "FlightBench" and before["asset_scope"] == "Pollinators"
    assert all(r["path"].startswith(vb.ROOT+"/Pollinators/") for r in before["assets"])
    assert (vb.SAVED / "PollinatorsFlight.json").is_file()
    assert set(first["counts"]) == set(insects.SPECIES)
    world = MAPS.load_map(LEVEL)
    loaded = vb.inspect(world, region)
    check_biomes.check_descriptors(loaded)
    assert before["tiles"] == loaded["tiles"]
    assert vb._managed(world, dict(id="FlightBench"))
    assert not vb._managed(world, dict(id="Pollinators"))
    assert first == insects.inspect(world, region)
    perches = insects.select(insects.survey(world, region))
    max_error = 0.
    for species, actor in insects._managed(world, region).items():
        [group] = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        expected = [r["cm"] for r in perches if r["species"] == species]
        assert len(expected) == group.get_instance_count()
        for i, wanted in enumerate(expected):
            point = group.get_instance_transform(i, True).translation.to_tuple()
            max_error = max(max_error, dist(wanted, point))
    assert max_error < .05, max_error
    u.log(f"VALE_BIOME Flight reload {first['counts']}, max perch error {max_error:.6f} cm")
    return dict(level=LEVEL, layers=before["layers"], tiles=before["tiles"], groups=first,
                perch_error_cm=max_error)


def renders():
    """Freeze time on two real ISM specimens. Compare flight and bad weather."""
    world = MAPS.new_blank_map(False)
    spawn = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class
    fields = vb._load(CLIMATE)
    values, render = u.MaterialLibrary, u.RenderingLibrary
    original = {key: values.get_vector_parameter_value(world, fields, key)
                for key in ("Weather", "Watershed", "Harvest")}
    material = values.create_dynamic_material_instance(world, vb._load(insects.MATERIAL))
    material.set_scalar_parameter_value("StudySeconds", 0.)
    groups = []
    for species, y, yaw in (("Copper", -23., 0.), ("Damselfly", 23., 180.)):
        pose = u.Transform(V(0., y, 0.), R(0., 0., yaw), V(1., 1., 1.))
        group = u.ValeEditorTasks.make_group(world, vb._load(insects.MESHES[species]), [pose], 1900, False)
        group.set_editor_property("forced_lod_model", 1)
        group.set_num_custom_data_floats(2)
        assert group.set_custom_data_value(0, 0, .5, False)
        assert group.set_custom_data_value(0, 1, 0., True)
        group.set_material(0, material)
        groups.append(group)
    for yaw, pitch, strength, color in ((-42., -36., 5.4, (1., .945, .84)),
                                        (141., -42., 2.4, (.76, .86, 1.)),
                                        (34., -64., 2.7, (1., .9, .75))):
        light = spawn(u.DirectionalLight, V(), R(0., pitch, yaw)).light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_intensity(strength)
        light.set_light_color(u.LinearColor(*color, 1.))
        light.set_cast_shadows(False)
    camera = spawn(u.SceneCapture2D, V(-188., 0., 16.), R())
    sensor = camera.get_component_by_class(u.SceneCaptureComponent2D)
    sensor.set_editor_properties(dict(
        projection_type=u.CameraProjectionMode.ORTHOGRAPHIC, ortho_width=148.,
        capture_every_frame=False, capture_on_movement=False,
        capture_source=u.SceneCaptureSource.SCS_FINAL_COLOR_LDR))
    pp = sensor.get_editor_property("post_process_settings")
    for key, value in (("auto_exposure_min_brightness", 0.), ("auto_exposure_max_brightness", 0.),
                       ("auto_exposure_bias", .17), ("bloom_intensity", 0.), ("vignette_intensity", 0.)):
        pp.set_editor_property("override_"+key, True)
        pp.set_editor_property(key, value)
    sensor.set_editor_property("post_process_settings", pp)
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    warm, rain, night = (0., .1, .14, 1.), (.9, .8, .42, .67), (0., .1, .15, 0.)
    width, height = 1776, 720
    conditions = (("Warm", warm, 0., 0.), ("Later", warm, 0., .32), ("Rain", rain, 0., 0.),
                  ("Dark", night, 0., 0.), ("Frost", warm, 1., 0.))
    stats = {}

    def frame(name, weather, frost, seconds):
        material.set_scalar_parameter_value("StudySeconds", seconds)
        for key, channels in (("Weather", weather), ("Watershed", (11., 19., .15, .06)),
                              ("Harvest", (.88, .05, frost, 1.))):
            state = u.LinearColor(*channels)
            values.set_vector_parameter_value(world, fields, key, state)
            assert values.get_vector_parameter_value(world, fields, key) == state
        target = render.create_render_target2d(world, width, height, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        sensor.set_editor_property("texture_target", target)
        sensor.capture_scene()
        sensor.capture_scene()
        image = "Flight_"+name+".png"
        render.export_render_target(world, target, str(vb.SAVED), image)
        stats[name] = dict(image=image, weather=weather, frost=frost, seconds=seconds)
        return target

    try:
        for name, weather, frost, seconds in conditions:
            target = frame(name, weather, frost, seconds)
            data = render.read_render_target(world, target, False)
            assert len(data) == width*height
            for species, start in (("Copper", 0), ("Damselfly", width//2)):
                pixels = []
                for row in range(height):
                    for col in range(start, start+width//2):
                        px = data[row*width+col]
                        if px.r+px.g+px.b > 40:
                            pixels.append(((col+.5-width*.5)/12., 16.+(height*.5-row-.5)/12.))
                assert len(pixels) > 8, (name, species, len(pixels))
                stats[name][species] = dict(pixels=len(pixels), yz_cm=[
                    round(sum(axis)/len(axis), 3) for axis in zip(*pixels)])
            del data
            u.log(f"VALE_BIOME Flight motion {name} {stats[name]}")

        # A closer oblique view at a shared zero-launch phase. Leave room for
        # the full paired forewings when open and the abdomen when folded.
        width, height = 1536, 864
        eye = V(-23., 0., 33.)
        camera.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, V(0., 0., .4)),
                                               False, True)
        sensor.set_editor_property("ortho_width", 12.8)
        for group, y, phase in zip(groups, (-3.25, 3.25), (.46, .154370824)):
            pose = u.Transform(V(0., y, 0.), R(0., 0., -32.), V(1., 1., 1.))
            assert group.update_instance_transform(0, pose, True, True, True)
            assert group.set_custom_data_value(0, 0, phase, True)
        top = frame("Settled", warm, 0., 4.693203546)
        frame("Shelter", rain, 0., 4.693203546)
        # A downward-facing normal can still pass a side-on motion check.
        # Verify that both sets of upper wing faces receive direct light.
        data = render.read_render_target(world, top, False)
        visible = dict(Copper=0, Damselfly=0)
        for i, pixel in enumerate(data):
            if pixel.r+pixel.g+pixel.b > 60:
                visible["Copper" if i % width < width//2 else "Damselfly"] += 1
        stats["Settled"]["lit_pixels"] = visible
        u.log(f"VALE_BIOME Flight dorsal lighting {visible}")
        assert visible["Copper"] > 17000 and visible["Damselfly"] > 3200, visible
        # Place the same pair on actual flower and reed geometry. Both use
        # the bend weight of the selected floret or cattail shoulder.
        for i, plant in enumerate(("Oxeye", "Cattail")):
            p, flex, bearing = max(insects.sites(plant, "A", 2), key=lambda item: item[0][2])
            centre = V(0., 157.*(i+1), 0.)
            origin = V(-p[0], centre.y-p[1], -p[2])
            host = u.ValeEditorTasks.make_group(world, vb._load(plants.path(plant, "A")),
                                                 [u.Transform(origin, R(), V(1., 1., 1.))], 1900, False)
            host.set_editor_property("forced_lod_model", 1)
            yaw = -32. if i == 0 else insects.resting_yaw(0., bearing, .75)
            pose = u.Transform(centre, R(0., 0., yaw), V(1., 1., 1.))
            assert groups[i].update_instance_transform(0, pose, True, True, True)
            assert groups[i].set_custom_data_value(0, 1, flex, True)
            eye = V(-23., centre.y, 22. if i == 0 else 13.)
            camera.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, centre),
                                                   False, True)
            sensor.set_editor_property("ortho_width", 10.)
            frame(plant, warm, 0., 4.693203546)
    finally:
        for key, state in original.items():
            values.set_vector_parameter_value(world, fields, key, state)
    for species, perch in (("Copper", -23.), ("Damselfly", 23.)):
        start = stats["Warm"][species]["yz_cm"]
        end = stats["Later"][species]["yz_cm"]
        expected = ((-43.9, 37.35), (-35.03, 29.66)) if species == "Copper" else (
            (54.35, 15.74), (30.94, 12.96))
        # Compare the lit centroid to the predicted body origin. The head,
        # abdomen and far wing tips extend a few centimetres beyond it.
        assert dist(start, expected[0]) < 3.5 and dist(end, expected[1]) < 3.5, (species, start, end)
        for name in ("Rain", "Dark", "Frost"):
            point = stats[name][species]["yz_cm"]
            assert dist(point, (perch, 0.)) < 3.5, (name, species, point)
    return stats


def main():
    author.verify()
    result = {}
    options = u.SystemLibrary.get_command_line().split()
    if "-MotionOnly" not in options:
        result["hosts"] = hosts(reopen="-ExistingFlightHosts" in options)
    result["renders"] = renders()
    path = vb.SAVED / ("FlightComparison.json" if "hosts" in result else "FlightMotion.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("VALE_BIOME Flight comparison passed")


if __name__ == "__main__":
    main()
