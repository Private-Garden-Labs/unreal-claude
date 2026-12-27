"""Private cooked-style camera fixtures for real-time Water and foliage comparisons."""
import json
import math
from pathlib import Path
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, check_watershed as river, vale_biomes as vb
from Biomes.Dreams import reach


ROOT = "/Game/Vale/Biomes/Study"


def camera(region, name):
    """Fixed river tripod and paired walking and knee-height pasture views."""
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)

    def point(dx, dy, z, relative=False):
        x, y = river.CX+dx, river.CY+dy
        if relative:
            z += region["height"](x, y)
        return u.Vector(x*100., y*100., z*100.)

    if name == "Walk":
        eye, target, fov = point(31., -27., 1.64, True), point(38., -18., .16, True), 74.
    elif name.startswith("Pasture"):
        eye, target, fov = point(31., -27., .53, True), point(38., -18., .16, True), 67.
    elif "-BankView" in u.SystemLibrary.get_command_line().split():
        eye, target, fov = point(6., 61., 15.2), point(6., 80., 9.24), 79.
    else:
        # Frame the affected banks without looking beyond the test landscape.
        eye, target, fov = point(7., 68., 33.2), point(7., 77.5, 9.24), 71.
    rotation = u.MathLibrary.find_look_at_rotation(eye, target)
    actor = editor.spawn_actor_from_class(u.CameraActor, eye, rotation)
    actor.set_actor_label("Survey camera")
    actor.set_editor_property("auto_activate_for_player", u.AutoReceiveInput.PLAYER0)
    lens = actor.get_component_by_class(u.CameraComponent)
    lens.set_editor_properties(dict(field_of_view=fov, constrain_aspect_ratio=False))
    marker = editor.spawn_actor_from_class(u.PlayerStart, point(22., -16., 1.7, True))
    marker.set_actor_label("Overlook")
    return dict(eye_cm=eye.to_tuple(), target_cm=target.to_tuple(), fov=fov)


def build(name, movement, grass=None):
    level = ROOT+"/L_"+name
    maps = u.EditorLoadingAndSavingUtils
    world = check_biomes.blank_fixture(level)
    region = river.site(movement)
    reach.profile(region)
    region["id"] = "Study"
    if grass:
        for entry, mesh in zip(region["palette"]["grass"], grass, strict=True):
            entry["mesh"] = mesh
    lens = camera(region, name)
    landscape = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = landscape.create_landscape(vb.V(100*river.CX, 100*river.CY, 0.), u.Rotator(),
                                      vb.V(100, 100, 100), u.IntPoint(4, 4), 1, 63)
    reach.light()
    reach.paint(world, land, region, "Moved" if movement else "Old")
    river.sculpt(landscape, land, region)
    generated = vb.bake(world, region)
    assert maps.save_map(world, level)
    world = maps.load_map(level)
    assert world
    river.water.verify(river.stream(movement), [], region=river.NAME, interactions=False)
    actual = vb.inspect(world, region)
    check_biomes.check_descriptors(actual)
    assert generated["tiles"] == actual["tiles"]
    [tripod] = u.GameplayStatics.get_all_actors_of_class(world, u.CameraActor)
    assert math.dist(tripod.get_actor_location().to_tuple(), lens["eye_cm"]) < .05
    record = dict(level=level, camera=lens, moved_m=movement, baked=actual,
                  windthrow=generated["windthrow"], assemblies=reach.readback(world, region))
    (vb.SAVED / f"Study_{name}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Studied {name} with {actual['instances']} persisted instances")
    return record


def main():
    before = build("Reach", 0.)
    shifted = build("Bend", 16.)
    pasture = build("Pasture", 16.)
    walk = build("Walk", 16.)
    assert shifted["baked"]["tiles"] == pasture["baked"]["tiles"] == walk["baked"]["tiles"]
    assert before["camera"] == shifted["camera"]


if __name__ == "__main__":
    main()

