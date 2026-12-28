"""Editor commandlet proof of live Water → landscape → Epic PCG Biome adaptation."""
import json
from math import hypot, sin
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, habitat, vale_biomes as vb
from Water import vale_water as water

NAME = "Watershed"
CX, CY = 360., -220.
LEVEL = "/Game/Vale/Biomes/Watershed/L_StreamTest"


def stream(offset):
    points = [(CX+x, CY+y, .015*y+8., 6., 1.4, 1.1) for x, y in (
        (0., 117), (offset, 81), (0., 65), (-3., 40), (-4., 19),
        (6., 2), (-4., -25), (-8., -51), (1., -82), (3., -114))]
    return [dict(name="Spring", points=points, smooth=False)]


def site(offset, previous=None):
    rivers = stream(offset)
    water.build(rivers, [], region=NAME, interactions=False)
    survey = water.read_field(region=NAME)
    if previous:
        assert previous(CX, CY+81)[0] < -2.9
        assert survey(CX, CY+81)[0] > 4.
        assert survey(CX+offset, CY+81)[0] < -2.9

    def height(x, y):
        bank, level = survey(x, y)
        dx, dy = x-CX, y-CY
        streambed = level + bank*.28 if bank < 3. else level + .84 + (bank-3.)*.076
        hill = 10.2 + dy*.015 + .35*sin(dx*.12+dy*.04) + max(0., -dx-34)*.73
        return streambed + (hill-streambed)*habitat.ramp(8., 31., bank)

    region = check_biomes.fixture()
    region.update(id=NAME, seed=582, bounds=(CX-96., CY-96., CX+96., CY+96.), tile_size=96.,
                  height=height, water=survey, datum=8.,
                  clearance=lambda x, y: hypot(x-CX-22., y-CY+16.)-6.,
                  meadow=lambda x, y: habitat.ramp(36., 13., hypot(x-CX-25., y-CY+15.)))
    if previous:
        # changed_bounds covers old and new segments with the full survey band.
        # The lower two tiles have unchanged terrain, habitat and PCG stamps.
        region["dirty_bounds"] = survey.changed_bounds(previous)
        assert region["dirty_bounds"][1] > CY
    return region


def sculpt(landscape, land, region):
    height = region["height"]
    data = [height(CX+x-126., CY+y-126.)*100. for y in range(253) for x in range(253)]
    landscape.set_heightmap_data(land, "Layer", data)
    actual = landscape.get_heightmap_data(land, "")
    assert len(data) == len(actual)
    assert max(abs(want-got) for want, got in zip(data, actual)) < 1.


def capture(world, region, tag):
    report = vb.bake(world, region)
    assert report["layers"].get("reed", 0) > 20
    # Capture the actual transformed points on the changed bank. Keeping the
    # independent coordinates makes this test inspectable without screenshots.
    sites = {}
    for tile, actor in vb._managed(world, region).items():
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            layer = vb._layer(ism)
            for i in range(ism.get_instance_count()):
                point = ism.get_instance_transform(i, True).translation*.01
                x, y = point.x, point.y
                assert region["clearance"](x, y) > 0.
                if x < CX-12. or x > CX+30. or y < CY+62.:
                    continue
                bank, stage = region["water"](x, y)
                if layer == "reed":
                    assert -.62 <= region["height"](x, y)-stage <= .9 and bank <= 9.
                elif layer not in ("rock", "scree"):
                    assert bank >= 0.
                entry = [round(v, 3) for v in (x, y, point.z, bank)]
                sites.setdefault(layer, []).append(entry)
    assert sites.get("reed")
    for layer in sites:
        sites[layer].sort()
    report.update(bank_points=sites, water_stations=region["water"].stations,
                  dirty_bounds=region.get("dirty_bounds"))
    for name, lanes in habitat.CHANNELS.items():
        if not any(key in region["palette"] for key in lanes):
            continue
        key = region["id"]
        path = vb.SAVED / "Inputs" / key / f"T_Vale_{name}.tga"
        (vb.SAVED / f"{key}_{tag}_{name}.tga").write_bytes(path.read_bytes())
    return report


def main(dreams=False):
    if dreams:
        from Biomes.Dreams import reach
    level = reach.LEVEL if dreams else LEVEL
    maps = u.EditorLoadingAndSavingUtils
    world = check_biomes.blank_fixture(level)
    first = site(0.)
    if dreams:
        reach.profile(first)
    landscape = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = landscape.create_landscape(vb.V(100*CX, 100*CY, 0.), u.Rotator(),
                                      vb.V(100, 100, 100), u.IntPoint(4, 4), 1, 63)
    landmark = vb.V(100*(CX+22), 100*(CY-16), 1320.)
    marker = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.PlayerStart, landmark)
    marker.set_actor_label("Authored overlook")
    marker.set_editor_property("tags", ["AuthoredOverlook"])
    if dreams:
        reach.light()
        reach.paint(world, land, first)

    sculpt(landscape, land, first)
    before = capture(world, first, "before")
    if dreams:
        assert before["windthrow"]["segments"] and before["windthrow"]["affected_texels"] > 0
        before["assemblies"] = reach.readback(world, first)
        reach.capture(world, first, "original")
    shifted = site(16., first["water"])
    if dreams:
        reach.profile(shifted)
        reach.paint(world, land, shifted)
    sculpt(landscape, land, shifted)
    after = capture(world, shifted, "after")
    if dreams:
        assert after["windthrow"]["segments"] and after["windthrow"]["affected_texels"] > 0
        after["assemblies"] = reach.readback(world, shifted)
        reach.capture(world, shifted, "moved")
    assert set(after["updated"]) == {"00_01", "01_01"}
    for tile, old in before["tiles"].items():
        new = after["tiles"][tile]
        if tile not in after["updated"]:
            assert old == new, f"Unrelated tile changed {tile}"
        else:
            assert old != new, f"River change missed {tile}"
    assert before["bank_points"]["reed"] != after["bank_points"]["reed"]
    assert before["bank_points"].get("scree") != after["bank_points"].get("scree")
    assert not any(p[0] > CX+10. for p in before["bank_points"]["reed"])
    assert sum(p[0] > CX+10. for p in after["bank_points"]["reed"]) > 20, "Stale bank mask"

    again = vb.bake(world, shifted)
    assert after["tiles"] == again["tiles"], "Repeating the local edit changed the result"
    assert maps.save_map(world, level)
    world = maps.load_map(level)
    assert world
    water.verify(stream(16.), [], region=NAME, interactions=False)
    assert water.read_field(region=NAME).changed_bounds(shifted["water"]) is None
    reopened = vb.inspect(world, shifted)
    check_biomes.check_descriptors(reopened)
    assert reopened["tiles"] == after["tiles"], "Reload changed baked instances"
    if dreams:
        reopened["assemblies"] = reach.readback(world, shifted)
        assert reopened["assemblies"] == after["assemblies"]
    # Rebuild all four tiles with the edited spline in the reopened world.
    # This catches stale mask or terrain cache results hidden by repeat bakes.
    full = vb.bake(world, dict(shifted, dirty_bounds=None))
    assert full["tiles"] == after["tiles"], "Local edit differs from complete regeneration"
    landmarks = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.PlayerStart)
                 if a.actor_has_tag("AuthoredOverlook")]
    assert len(landmarks) == 1 and landmarks[0].get_actor_location() == landmark
    report = dict(before=before, moved=after, repeat=again, reload=reopened, full=full)
    (vb.SAVED / f"{shifted['id']}Comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log("VALE_BIOME real Water spline, local regeneration and reload passed")


if __name__ == "__main__":
    main("-Dreams" in u.SystemLibrary.get_command_line().split())

