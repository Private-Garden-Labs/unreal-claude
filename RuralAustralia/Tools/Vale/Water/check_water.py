"""Rebuild and reopen the editor-only hydrology fixture. Never touches a game map.

Run again with -ValeWaterRead in a separate process to verify serialization.
Use -ValeWaterEditorOnly for spline/terrain checks before the native build.
"""

import json
import math
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import vale_water as W
from Water import survey, assets


MAP = "/Game/Vale/Water/Tests/L_Hydrology"
SAVED = PROJECT / "Saved" / "ValeWater"
REGION = "Headwaters"


def fixture():
    return dict(
        region=REGION,
        rivers=[
            # Epic's dilated lip extends in the direction of flow. Keep its
            # footprint short of the receiving channel, or high boulder tops
            # can replace pool heights during WaterInfoMerge.
            dict(name="Spill", style="Torrent", dilation=.61, points=[
                (-19, -117, 24., 3.8, .86, 1.65), (-14, -94, 21.3, 5., 1.35, 2.26),
                (-5, -82, 20.7, 5.2, 1.3, 2.41), (4, -61, 19.7, 6., 1.52, 1.73),
                (.2, -48, 19.2, 6.8, 1.4, 1.82), (0, -39, 19., 7.6, 1.2, 2.46)]),
            dict(name="Below", points=[
                # The short outer jets land behind the nominal impact point.
                # Continue the pool to the scoured foot of the cliff.
                (0, -37.3, 6., 11.6, 2.75, .96),
                (0, -35, 6., 12., 3.2, 1.16), (0, -28, 6., 13., 3.15, 1.22),
                (0, -17, 5.7, 12., 2.2, 1.37), (.8, -8, 5.5, 11., 2.1, 1.41),
                (-.7, 3, 5.2, 8.6, 1.6, 1.82), (-3., 12, 5., 9., 1.83, .78),
                (-1, 23, 5., 11., 2.7, .53)]),
            dict(name="Outlet", points=[
                (5, 62, 5., 11., 2.7, .61), (4, 79, 5., 9., 1.7, .81),
                (2, 93, 4.8, 7.7, 1.55, .93), (-3, 114, 4., 7., 1.32, 1.16)]),
        ],
        lakes=[dict(name="Pool", level=5., depth=6., points=[
                       (-19, 22), (-1, 14), (26, 13), (39, 29), (43, 53),
                       (21, 64), (3, 73), (-16, 66), (-28, 45)]),
               dict(name="OxBow", level=4.8, depth=1.6, style="Marsh",
                    points=[(23, 86), (31, 77), (48, 76), (63, 85), (59, 97),
                            (52, 89), (40, 85), (30, 94)])],
        falls=[dict(name="Drop", lip=(0., -39., 19.), pool=(0., -35., 6.), width=6.)],
        floats=[dict(name="Limb", location=(-1.5, -25., 5.94), yaw=76.),
                dict(name="Snag", location=(13., 41., 5.), yaw=7., release=.8)],
    )


def slope(field, x, y):
    distance, level = field(x, y)
    # Keep a narrow lip behind the falling water. Ease the drop towards
    # either shoulder to avoid a stair-step extending across the whole map.
    shoulder = min(23., max(0., abs(x) - 5.) * .85)
    if -42 - shoulder < y < -32 + shoulder:
        edge = -37. + shoulder
        upper = max(0., min(1., (edge - y) / (2. + 2. * shoulder)))
        upper *= upper * (3. - 2. * upper)
        level = 6. + 13. * upper
        distance = abs(x) - (6. - 2.2 * upper)
    elif y <= -42 - shoulder:
        level = max(level, 19. + (-y-42.) * .021)
    else:
        level = min(6., level)
    above = min(distance * .41, 2.2) + .018 * max(0., distance)
    bed = -.35 - .34 * min(13., -distance)
    relief = max(bed, above)
    gravel = math.sin(.9 * x + .24 * y) * math.cos(.53 * y - .11 * x) * .075
    return level + relief + gravel


def geology(field):
    es = W.EDITOR
    for i, (x, y, radius, reveal) in enumerate((
        (-4.2, -31, 1.6, .9), (2.1, -24, .69, .23), (.5, -22.5, .61, .14),
        (4., -25, .92, .48), (-2.4, -8, .83, .34), (2., .5, .73, .3),
        (-5.3, -40, 4.8, .52), (5.5, -39.85, 4.6, .38),
        (-6.7, -39.8, 5.2, -4.2), (7.2, -40.2, 5.2, -4.2),
    )):
        # The test uses the same Megascans source packs as the played valley.
        family = "MossyForestBoulder" if i < 7 or i == 9 else "NordicBoulder"
        variant = i % (7 if family == "MossyForestBoulder" else 2) + 1
        stone = assets.load(f"/Game/Megascans/3D_Assets/{family}/SM_{family}_{variant:02d}")
        box = stone.get_bounding_box()
        span = max(box.max.x - box.min.x, box.max.y - box.min.y)
        scale = radius * 200. / span
        z = field(x, y)[1] if i < 6 else 19.
        height = box.max.z - box.min.z
        # Source rocks have different origins and some are flat slabs. Bury
        # each base below the sampled bed, including the shelving outcrop.
        bed = slope(field, x, y) if i < 6 else (12. if i < 8 else 5.)
        vertical = max(scale, (z + reveal - bed + .32) * 100. / height)
        rot = u.Rotator(0., 0., 83. * i)
        center = u.Vector((box.min.x + box.max.x) * .5, (box.min.y + box.max.y) * .5, box.max.z)
        angle = math.radians(83. * i)
        cs, sn = math.cos(angle), math.sin(angle)
        pivot = u.Vector(cs*center.x - sn*center.y, sn*center.x + cs*center.y, center.z)
        place = u.Vector(x*100., y*100., (z+reveal)*100.) - pivot * u.Vector(scale, scale, vertical)
        a = es.spawn_actor_from_class(u.StaticMeshActor, place, rot)
        a.static_mesh_component.set_editor_property("static_mesh", stone)
        a.set_actor_scale3d(u.Vector(scale, scale, vertical))
        a.set_editor_property("tags", ["ValeWaterTerrain"])
        a.set_actor_label(f"WaterInfo stone {i+1}")


def terrain(field):
    land = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    obj = land.create_landscape(u.Vector(), u.Rotator(), u.Vector(100, 100, 100), u.IntPoint(4, 4), 1, 63)
    heights = [slope(field, x, y) * 100. for y in range(-126, 127) for x in range(-126, 127)]
    land.set_heightmap_data(obj, "Layer", heights)
    obj.set_editor_property("landscape_material", assets.load("/Game/Landscape/MI_BGLandscape_Auto_01"))
    if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
        merged = land.get_heightmap_data(obj, "")
        error = max(abs(a - b) for a, b in zip(heights, merged))
        assert len(merged) == len(heights) and error <= 1., f"Landscape merge drift {error} cm"
        u.log(f"VALE_WATER merged {len(merged)} terrain samples with max error {error:.3f} cm")
    geology(field)
    es = W.EDITOR
    actor = es.spawn_actor_from_class(u.PlayerStart, u.Vector(495., -1700., 690.), u.Rotator(0., 0., -106.))
    actor.set_actor_label("Wade test")
    actor.set_editor_property("tags", ["WadeTest"])
    es.spawn_actor_from_class(u.SkyAtmosphere, u.Vector())
    sky = es.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 6000))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", True)
    sun = es.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 8000), u.Rotator(0., -46., 143.))
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    sun.light_component.set_intensity(12.)


def describe(actors, field):
    return dict(body_counts={k: a.get_water_spline().get_number_of_spline_points()
                             for k, a in actors.items() if isinstance(a, (u.WaterBodyLake, u.WaterBodyRiver))},
                signatures=sorted((k, a.get_class().get_name()) for k, a in actors.items()),
                actors=len(actors), geometry=survey.digest(field.stations),
                wet=field(-5., -82.), dry=field(-99., 89.), marsh=field(36., 82.),
                bodies=[a.get_water_body_component().get_water_material().get_name()
                        for k, a in sorted(actors.items()) if k.startswith(("River_", "Lake_"))])


def check_gauge(actors, field):
    # Move the exact baked bodies, collision meshes and waterfall in lockstep.
    # Do not touch point arrays, the post process material or the terrain.
    keys = [k for k in actors if k.startswith(("River_", "Lake_", "Falls_"))]
    original = {k: actors[k].get_actor_location() for k in keys}
    for k in keys:
        assert actors[k].set_actor_location(original[k] + u.Vector(0, 0, 34.), False, True)
    raised = W.read_field(REGION)
    regions = ((-5., -82.), (0., -17.), (7., 43.), (36., 82.), (2., 93.))
    delta = [raised(*p)[1] - field(*p)[1] for p in regions]
    assert all(abs(d - .34) < .001 for d in delta), delta
    for k in keys:
        actors[k].set_actor_location(original[k], False, True)
    assert W.read_field(REGION).changed_bounds(field) is None
    return delta


def edit(actors, field):
    spline = actors["River_Spill"].get_water_spline()
    before = spline.get_location_at_spline_point(2, W.WORLD)
    spline.set_location_at_spline_point(2, before + u.Vector(900, 0, 0), W.WORLD, True)
    W.commit_body(actors["River_Spill"])
    altered = W.read_field(REGION)
    dirty = altered.changed_bounds(field, margin=36.)
    assert dirty and dirty[3] < 0 and altered(-5., -82.)[0] > 0
    assert altered(7., 43.) == field(7., 43.)
    return dict(before=field(-5., -82.), after=altered(-5., -82.), dirty_bounds=dirty)


def main():
    opts = fixture()
    cmd = u.SystemLibrary.get_command_line().lower()
    opts["interactions"] = "-valewatereditoronly" not in cmd
    # The null renderer can read the stored collision. It cannot merge
    # Landscape edit layers, so it must never overwrite a working fixture.
    read_only = "-valewaterread" in cmd or "-nullrhi" in cmd
    SAVED.mkdir(exist_ok=True, parents=True)
    path = SAVED / "Hydrology.json"
    maps = u.EditorLoadingAndSavingUtils
    if not read_only:
        package = PROJECT / "Content" / (MAP.removeprefix("/Game/") + ".umap")
        if package.exists():
            backup = SAVED / "Backups" / str(time.time_ns()) / package.name
            backup.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(package, backup)
        world = maps.new_blank_map(False)
        actors = W.build(**opts)
        field = W.read_field(REGION)
        report = dict(generated=describe(actors, field))
        report["gauge"] = check_gauge(actors, field)
        report["changed"] = edit(actors, field)
        regenerated = W.build(**opts)
        report["restored"] = describe(regenerated, W.read_field(REGION))
        assert report["generated"] == report["restored"]
        if opts["interactions"]:
            regenerated["Touch"].set_editor_properties({"rain_intensity": .24, "wind": .44, "river_gauge": .71})
        terrain(field)
        assert maps.save_map(world, MAP)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert maps.load_map(MAP)
    live = W.verify(**opts)
    reloaded = W.read_field(REGION)
    summary = describe(live, reloaded)
    assert json.loads(json.dumps(summary)) == report["generated"]
    markers = W.EDITOR.get_all_level_actors()
    assert len([a for a in markers if a.actor_has_tag("WadeTest")]) == 1
    assert len([a for a in markers if a.actor_has_tag("ValeWaterTerrain")]) == 10
    assert len([a for a in markers if isinstance(a, u.Landscape)]) == 1
    reloaded.dump(SAVED / "Headwaters.json")
    report["falls"] = opts["falls"]
    report["fresh_reload" if read_only else "reload"] = summary
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_WATER hydrology verification passed native={opts['interactions']} fresh={read_only}")
    if "-valewaterreuse" in cmd:
        from Water import check_reuse
        check_reuse.main()
    if "-valewatercoast" in cmd:
        from Water import check_coast
        check_coast.main()


if __name__ == "__main__":
    main()
