"""Generate and reopen a small saline island from the real Epic Water coastal fixture."""
import json
from math import sin
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import check_biomes, coast, habitat, vale_biomes as vb
from Biomes.Botany import plants
from Water import check_coast, vale_water
from Water.field import HydroField


LEVEL = "/Game/Vale/Biomes/LittoralTest/L_SaltMarsh"


def shoreline(field):
    """Sculpt a tidal inlet and gradually lift the ground around its tributary."""
    sea = HydroField({}, {}, oceans=field.stations["oceans"])
    stream = HydroField(field.stations["rivers"], {})

    def height(x, y):
        shore, datum = sea(x, y)
        distance, stage = stream(x, y)
        bank = datum + shore*.185
        tributary = stage + distance*.212
        land = min(bank, tributary)
        return land + .24*sin(.14*x+.34*y) * habitat.ramp(2., 9., min(shore, distance))

    return height


def main():
    maps = u.EditorLoadingAndSavingUtils
    world = check_biomes.blank_fixture(LEVEL)
    spec = dict(check_coast.fixture(), region="LittoralTest", interactions=False)
    vale_water.build(**spec)
    field = vale_water.read_field(spec["region"], spacing=1.)
    height = shoreline(field)
    land = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    island = land.create_landscape(vb.V(), u.Rotator(), vb.V(100, 100, 100), u.IntPoint(4, 4), 1, 63)
    heights = [height(x-126., y-126.)*100. for y in range(253) for x in range(253)]
    land.set_heightmap_data(island, "Layer", heights)
    merged = land.get_heightmap_data(island, "")
    assert len(heights) == len(merged)
    assert max(abs(want-got) for want, got in zip(heights, merged)) < 1.
    palette = dict(grass=[plants.path("Grass", "A")], reed=plants.palette()["reed"],
                   dune=[plants.path("Grass", "B")],
                   wrack=[dict(mesh="/Game/Megascans/3D_Assets/OakBranch/SM_OakBranch_01", scale=.29)])
    region = dict(id=spec["region"], seed=724, bounds=(-96., -96., 96., 96.), tile_size=96.,
                  height=height, water=field, palette=palette,
                  **coast.survey(field, swell_from=(.17, -1.)))
    from Biomes.Dreams import reach
    reach.light()
    reach.paint(world, island, region)
    fresh = vb.bake(world, dict(region, salinity=lambda x, y: 0.))
    assert not ({"dune", "wrack"} & set(fresh["layers"]))
    saline = vb.bake(world, region)
    assert 20 < saline["layers"]["reed"] < fresh["layers"]["reed"]
    assert saline["layers"]["dune"] > 100 and saline["layers"]["wrack"] > 10
    assert maps.save_map(world, LEVEL)
    world = maps.load_map(LEVEL)
    assert world
    vale_water.verify(**spec)
    reloaded = vale_water.read_field(spec["region"], spacing=1.)
    assert reloaded.changed_bounds(field) is None
    facts = vb.inspect(world, region)
    check_biomes.check_descriptors(facts)
    assert facts["tiles"] == saline["tiles"]
    counts = dict(sheltered=0, exposed=0)
    for actor in vb._managed(world, region).values():
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            key = vb._layer(ism)
            if key not in ("wrack", "dune"):
                continue
            for i in range(ism.get_instance_count()):
                p = ism.get_instance_transform(i, True).translation*.01
                distance, _ = reloaded(p.x, p.y)
                assert 0. <= distance <= (8. if key == "wrack" else 37.)
                counts["exposed" if region["sea_exposure"](p.x, p.y) >= .5 else "sheltered"] += 1
    assert all(counts.values()), counts
    again = vb.bake(world, region)
    assert again["tiles"] == saline["tiles"]
    if "-CoastCapture" in u.SystemLibrary.get_command_line().split():
        reach.photograph(world, spec["region"], "saline", (
            ("mouth", (35., -61., 18.), (-5., -44., .5), 71.),
            ("strand", (29., -42., 1.9), (-16., -45., .8), 72.)))
    evidence = dict(fresh=fresh, saline=saline, reopen=facts, repeat=again, shore=counts)
    (vb.SAVED / "LittoralComparison.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Ocean shore and freshwater comparison passed {counts}")


if __name__ == "__main__":
    main()

