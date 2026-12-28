"""Exercise editor control extraction on two unsaved worlds. Never save a game map."""

from pathlib import Path
import json
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import check_coast, check_water, survey, vale_water as W


def normalized(options):
    return survey.prepare(options["rivers"], options["lakes"], options.get("falls", ()),
                          options.get("floats", ()), options.get("ocean"))


def probe(options):
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    region = options["region"]
    source_hash = survey.digest(options)
    actors = W.build(**options)
    before = W.capture_controls(options)
    assert normalized(before) == normalized(options), before
    assert survey.digest(options) == source_hash
    original = W.read_field(region, spacing=1.)
    first = before["rivers"][0]
    key = "River_" + survey.key(first["name"])
    body = actors[key]
    spline = body.get_water_spline()
    component = body.get_water_body_component()
    index = 2
    point = spline.get_location_at_spline_point(index, W.WORLD)
    x, y, z, width, depth, speed = first["points"][index]
    spline.set_location_at_spline_point(index, point + u.Vector(900., 0., 0.), W.WORLD, True)
    component.set_river_width_at_spline_input_key(index, (width + .75) * 100.)
    component.set_river_depth_at_spline_input_key(index, (depth + .3) * 100.)
    component.set_water_velocity_at_spline_input_key(index, (speed + .4) * 100.)
    W.commit_body(body)
    edited = W.capture_controls(options)
    moved = edited["rivers"][0]["points"][index]
    expected = (x + 9., y, z, width + .75, depth + .3, speed + .4)
    assert all(abs(a - b) < .0001 for a, b in zip(moved, expected)), (moved, expected)
    assert survey.digest(options) == source_hash
    assert normalized(edited) != normalized(before)
    # Serialize through ordinary JSON rather than relying on UE object identity.
    restored = json.loads(json.dumps(edited, allow_nan=False))
    again = W.build(**restored)
    assert actors == again
    assert normalized(W.capture_controls(options)) == normalized(edited)
    field = W.read_field(region, spacing=1.)
    bounds = field.changed_bounds(original, margin=36.)
    assert bounds and original(x, y)[0] < 0. < field(x, y)[0]
    assert field.channel(x + 9., y).name == key
    assert W.build(**options) == actors
    assert W.read_field(region, spacing=1.).changed_bounds(original) is None
    return dict(region=region, actor_count=len(actors), feature=key, index=index,
                original=first["points"][index], moved=moved, bounds=bounds,
                bank_before=original(x, y)[0], bank_after=field(x, y)[0],
                control_digest=survey.digest(normalized(edited)))


def main():
    report = [probe(check_water.fixture()), probe(check_coast.fixture())]
    folder = PROJECT / "Saved" / "ValeWater"
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "WaterControls.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_WATER live edit, control export, JSON restore and clean rebuild verified {report}")


if __name__ == "__main__":
    main()
