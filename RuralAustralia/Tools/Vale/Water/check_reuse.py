"""Verify independent catchments in the isolated editor-only L_WaterBasic.

These are geometry and serialization checks. L_Hydrology remains the runtime
fixture with Landscape, lighting, the playable character and the camera route.
"""

import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import survey, vale_water as W

LEVEL = "/Game/Vale/Water/Tests/L_WaterBasic"
SAVED = PROJECT / "Saved" / "ValeWater"


def fixture(name, x, y, z, turn):
    def pt(east, north, *rest):
        return (x - north, y + east, *rest) if turn else (x + east, y + north, *rest)

    return dict(
        region=name,
        rivers=[
            dict(name="Run", style="Torrent", points=[
                pt(-3., -36., z + 15.1, 4.2, 1.6, 1.3),
                pt(2., -16., z + 13.6, 5., 1.4, 1.85),
                pt(0., 0., z + 13., 6., 1.2, 2.45)]),
            dict(name="Tail", points=[
                pt(0., 4., z, 10., 3., 1.2),
                pt(2., 16., z, 9.1, 2., .82),
                pt(-3., 31., z, 8., 2.4, .71),
                pt(-2., 47., z, 10.1, 3., .46)])
        ],
        lakes=[dict(name="Pool", level=z, depth=6., points=[
            pt(-19., 43.), pt(1., 36.), pt(21., 45.), pt(23., 59.),
            pt(6., 83.), pt(-14., 75.), pt(-21., 56.)])],
        falls=[dict(name="Drop", lip=pt(0., 0., z+13.), pool=pt(0., 4., z), width=6.)],
        floats=[dict(name="Limb", location=pt(2., 16., z), yaw=0. if turn else 90.)])


def snapshot(opts):
    actors = W.verify(**opts)
    field = W.read_field(opts["region"])
    sample = opts["rivers"][1]["points"][1]
    distance, level = field(*sample[:2])
    assert distance < -4. and abs(level - sample[2]) < .02
    fall = actors["Falls_Drop"]
    origin = fall.get_actor_location()
    return dict(
        zone=actors["Zone"].get_path_name(), count=len(actors),
        digest=survey.digest(field.stations), stage=level, bank=distance,
        origin=[round(c, 2) for c in (origin.x, origin.y, origin.z)],
        yaw=round(fall.get_actor_rotation().yaw, 2),
        mesh=fall.static_mesh_component.get_editor_property("static_mesh").get_path_name(),
        river=actors["River_Tail"].get_water_body_component().get_water_material().get_path_name(),
        log=actors["Float_Limb"].get_class().get_path_name(),
    )


def main():
    cmd = u.SystemLibrary.get_command_line().lower()
    read_only = "-valewaterread" in cmd or "-nullrhi" in cmd
    SAVED.mkdir(exist_ok=True, parents=True)
    report_file = SAVED / "WaterReuse.json"
    maps = u.EditorLoadingAndSavingUtils
    a = fixture("West", 410., -120., 73., False)
    b = fixture("East", 1300., 1060., 46., True)
    if not read_only:
        package = PROJECT / "Content" / (LEVEL.removeprefix("/Game/") + ".umap")
        if package.exists():
            backup = SAVED / "Backups" / str(time.time_ns()) / package.name
            backup.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(package, backup)
        world = maps.new_blank_map(False)
        W.build(**a)
        W.build(**b)
        west, east = snapshot(a), snapshot(b)
        W.build(**a)
        assert snapshot(a) == west and snapshot(b) == east
        assert west["zone"] != east["zone"] and west["digest"] != east["digest"]
        assert abs(west["yaw"] - east["yaw"]) == 90.
        assert all(west[k] == east[k] for k in ("river", "mesh", "log"))
        assert maps.save_map(world, LEVEL)
        # A newly named world changes persistent package paths. Capture the
        # serialized zone name after saving, and test again after reopening.
        report_file.write_text(json.dumps([snapshot(a), snapshot(b)], indent=2), encoding="utf-8")
    assert maps.load_map(LEVEL)
    current = [snapshot(a), snapshot(b)]
    assert current == json.loads(report_file.read_text(encoding="utf-8"))
    assert sum(isinstance(actor, u.WaterZone) for actor in W.EDITOR.get_all_level_actors()) == 2
    u.log(f"VALE_WATER independent catchments verified fresh={read_only} {current}")


if __name__ == "__main__":
    main()
