"""Verify opt-in water profiles on one unsaved island, without editing a level."""

import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, check_coast, survey, vale_water as W


def fixture(specialized):
    """A spring from a high tarn feeds a small pond with an outlet to the sea."""
    opts = check_coast.fixture()
    opts["region"] = "Gradients"
    opts["interactions"] = False
    opts["lakes"] = [
        dict(name="Snow", level=12.5, depth=6.,
             points=[(20., 32.), (29., 27.), (40., 29.), (46., 38.), (42., 48.), (28., 47.)]),
        dict(name="Hazel", level=3.1, depth=2.3,
             points=[(-44., 5.), (-32., 1.), (-21., 6.), (-21., 19.), (-36., 21.), (-45., 14.)]),
    ]
    opts["rivers"] = [
        dict(name="Snowmelt", points=[
            (26., 35., 12.5, 2.4, .77, 1.1), (18., 32., 12.5, 2.1, .61, 1.4),
            (1., 31., 8.6, 2.7, .64, 2.2), (-15., 22., 4.8, 2.8, .87, 2.1),
            (-25., 14., 3.1, 3.6, .93, 1.2)]),
        dict(name="Weir", points=[
            (-30., 5., 3.1, 3.2, 1.03, .76), (-31., -7., 2.4, 3., .78, 1.15),
            (-24., -21., 1.6, 3.4, .91, 1.13), (-24., -42., 0., 4.3, 1.04, .88),
            (-24., -64., 0., 6.5, 1.26, .67)]),
    ]
    if specialized:
        opts["lakes"][0]["style"] = "Tarn"
        opts["lakes"][1]["style"] = "Pond"
        opts["rivers"][0]["style"] = "Spring"
        opts["rivers"][1]["style"] = "Creek"
        opts["ocean"]["style"] = "Shelf"
    return opts


def snapshot(opts):
    actors = W.build(**opts)
    field = W.read_field(opts["region"], spacing=.9)
    summary = {"survey": survey.digest(field.stations), "styles": {}, "profiles": {}}
    for key, body in sorted(actors.items()):
        if key == "Zone":
            continue
        component = body.get_water_body_component()
        material = component.get_water_material()
        style = material.get_name().removeprefix("MI_")
        summary["styles"][key] = style
        params = {}
        for param, value in assets.DETAILS.get(style, {}).items():
            actual = assets.M.get_material_instance_scalar_parameter_value(material, param)
            assert abs(actual - value) < .00001, (key, param, actual, value)
            params[param] = round(actual, 6)
        if style in assets.WAVES:
            waves = body.water_waves.get_editor_property("WaterWavesAsset")
            source = waves.get_editor_property("WaterWaves")
            params["spectrum"] = waves.get_name()
            params["wave_count"] = len(source.get_editor_property("GerstnerWaves"))
            params["maximum_height_cm"] = round(source.get_editor_property("MaxWaveHeight"), 4)
        summary["profiles"][style] = params
    return actors, field, summary


def main():
    read_only = "-valewaterread" in u.SystemLibrary.get_command_line().lower()
    if read_only:
        names = ["MI_" + name for name in assets.PROFILES] + list(assets.SPECTRA)
        absent = [name for name in names if not assets.LIB.does_asset_exist(assets.ROOT + name)]
        if absent:
            raise RuntimeError(f"Missing material or wave profiles {absent}")
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    original, old, baseline = snapshot(fixture(False))
    changed, live, profiles = snapshot(fixture(True))
    assert old.changed_bounds(live) is None
    assert original == changed and baseline["survey"] == profiles["survey"]
    assert set(profiles["styles"].values()) == {"Spring", "Creek", "Tarn", "Pond", "Shelf"}
    assert profiles["profiles"]["Pond"]["maximum_height_cm"] < profiles["profiles"]["Tarn"]["maximum_height_cm"]
    assert profiles["profiles"]["Shelf"]["maximum_height_cm"] < baseline["profiles"]["Ocean"]["maximum_height_cm"]
    assert snapshot(fixture(True))[2] == profiles
    assert snapshot(fixture(False))[2] == baseline
    data = {"baseline": baseline, "specialized": profiles}
    path = PROJECT / "Saved" / "ValeWater" / "WaterProfiles.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if read_only:
        assert data == json.loads(path.read_text(encoding="utf-8"))
    else:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    u.log(f"VALE_WATER optics and waves verified fresh={read_only} {profiles['styles']}")


if __name__ == "__main__":
    main()
