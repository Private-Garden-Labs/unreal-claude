"""Verify a self-contained island shoreline and river mouth with Epic Water."""

import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import survey, vale_water as W

LEVEL = "/Game/Vale/Water/Tests/L_Shelf"
SAVED = PROJECT / "Saved" / "ValeWater"


def fixture():
    return dict(region="Shelf", lakes=[],
        rivers=[dict(name="Sound", points=[
            (34., 30., 5., 3., 1.1, 1.8), (28., 12., 3.2, 4., 1.3, 1.5),
            (8., -3., .78, 4.7, 1.2, .92), (-4., -24., .05, 7., 1.5, .82),
            (-6., -42., 0., 10., 1.8, .54), (-8., -71., 0., 16., 3., .32)])],
        ocean=dict(name="Haven", level=0., depth=24., offshore=120.,
            points=[(-81., -31.), (-56., -44.), (-17., -55.), (28., -45.),
                    (72., -18.), (82., 28.), (44., 72.), (-29., 69.), (-67., 50.)]))


def snapshot(opts):
    actors = W.verify(**opts)
    sea = actors["Ocean_Haven"].get_water_body_component()
    stream = actors["River_Sound"].get_water_body_component()
    assert stream.get_editor_property("ocean_transition_material").get_name() == "MI_Estuary"
    field = W.read_field(opts["region"], spacing=1.)
    assert field(36., -105.)[0] < -40. and field(36., -105.)[1] == 0.
    assert field(-45., 14.)[0] > 14. and field(-6., -42.)[0] < -4.
    assert field(600., 120.)[0] > 40.
    return dict(actors=len(actors), digest=survey.digest(field.stations),
                collision=len(sea.get_collision_components(True)),
                shore=field(36., -105.)[0], inland=field(-45., 14.)[0],
                river=field(-6., -42.)[0])


def main():
    cmd = u.SystemLibrary.get_command_line().lower()
    read_only = "-valewaterread" in cmd
    scratch = "-nullrhi" in cmd and not read_only
    maps = u.EditorLoadingAndSavingUtils
    opts = fixture()
    report = SAVED / "WaterShelf.json"
    if not read_only:
        world = maps.new_blank_map(False)
        W.build(**opts)
        result = snapshot(opts)
        W.build(**opts)
        assert result == snapshot(opts)
        if not scratch:
            package = PROJECT / "Content" / (LEVEL.removeprefix("/Game/") + ".umap")
            if package.exists():
                backup = SAVED / "Backups" / str(time.time_ns()) / package.name
                backup.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(package, backup)
            assert maps.save_map(world, LEVEL)
            report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if not scratch:
        assert maps.load_map(LEVEL)
        result = snapshot(opts)
        assert result == json.loads(report.read_text(encoding="utf-8"))
    u.log(f"VALE_WATER ocean verified scratch={scratch} fresh={read_only} {result}")


if __name__ == "__main__":
    main()
