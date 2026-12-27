"""Read-only inventory of Epic's installed Water examples and project derivatives.

Run on an empty editor commandlet. No package is written or saved.
"""

from collections import Counter
import json
from pathlib import Path

import unreal as u

SOURCE_MAPS = (
    "/Water/FluidSimulation/Fluidsim_Terrain",
    "/Water/FluidSimulation/WaterFluidSimtestShallow",
    "/WaterExtras/Maps/WaterTestMap",
    "/WaterExtras/Maps/WaterVelocityTest",
    "/WaterExtras/Maps/WaterSplitscreenTestMap",
    "/WaterExtras/Caustics/Maps/CausticsMap",
)


def describe_map(level):
    world = u.EditorLoadingAndSavingUtils.load_map(level)
    if not world:
        raise RuntimeError(f"Unable to load installed example {level}")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    counts = dict(sorted(Counter(a.get_class().get_name() for a in actors).items()))
    bodies = []
    for actor in actors:
        if not isinstance(actor, (u.WaterBodyLake, u.WaterBodyRiver, u.WaterBodyOcean)):
            continue
        c = actor.get_water_body_component()
        material = c.get_water_material()
        bodies.append(dict(
            name=actor.get_actor_label(), kind=actor.get_class().get_name(),
            material=material.get_path_name() if material else None,
            underwater=bool(c.get_editor_property("underwater_post_process_material")),
            landscape=c.get_editor_property("affects_landscape"),
            collision=str(c.get_collision_profile_name()),
            knots=actor.get_water_spline().get_number_of_spline_points()))
    u.log(f"VALE_WATER {level} actors={sum(counts.values())} bodies={len(bodies)}")
    return dict(actors=counts, bodies=bodies)


def describe_surfaces():
    m = u.MaterialEditingLibrary
    names = ("Water_Material_River", "Water_Material_Lake", "Water_Material_Ocean")
    paths = ["/Water/Materials/WaterSurface/" + name for name in names]
    paths.extend("/Game/Vale/Water/MI_" + name for name in ("Lake", "River", "Torrent", "Inlet", "Marsh"))
    surfaces = {}
    for path in paths:
        instance = u.load_asset(path)
        if not instance:
            raise RuntimeError(f"Missing material {path}")
        values = {str(k): m.get_material_instance_scalar_parameter_value(instance, k)
                  for k in m.get_scalar_parameter_names(instance)}
        switches = {str(k): m.get_material_instance_static_switch_parameter_value(instance, k)
                    for k in m.get_static_switch_parameter_names(instance)}
        surfaces[path] = dict(parent=instance.get_editor_property("parent").get_path_name(),
                              scalars=values, switches=switches)
    return surfaces


def main():
    folder = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "ValeWater"
    folder.mkdir(parents=True, exist_ok=True)
    report = dict(engine=u.SystemLibrary.get_engine_version(), maps={}, surfaces=describe_surfaces())
    for level in SOURCE_MAPS:
        report["maps"][level] = describe_map(level)
        (folder / "WaterExamples.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    u.log("VALE_WATER example inventory complete")


if __name__ == "__main__":
    main()
