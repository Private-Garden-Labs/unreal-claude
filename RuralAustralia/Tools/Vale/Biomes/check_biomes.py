"""Full generation and reload regression for the editor-only Bench fixture."""
import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import vale_biomes as vb
from Biomes import test_habitat


def check_descriptors(report):
    assert report["live_pcg_components"] == 0
    counts = {}
    for layer, records in report["meshes"].items():
        counts[layer] = sum(v["instances"] for v in records.values())
        for path, entry in records.items():
            assert path.startswith("/") and entry["components"] > 0
            assert 0 <= entry["collision_enabled"] <= entry["instances"]
            assert all(0 <= start < end for start, end in entry["cull_cm"]), path
    assert counts == report["layers"]


def fixture(shift=0.):
    # The simple shapes from Epic's sample are for this regression level only.
    items = {
        "rock": "Boulder_01", "scree": "Boulder_01", "canopy": "Tree_01",
        "conifer": "Spruce_01", "sapling": "Sapling_01", "shrub": "Sapling_02",
        "fallen": "Boulder_01", "fern": "Seedling_01", "grass": "Seedling_01",
        "flower": "Seedling_02", "reed": "Seedling_02",
    }
    region = test_habitat.stream_region(shift)
    region.update(id="Bench", tile_size=48.,
                  palette={key: [f"/PCGBiomeSample/Meshes/PCG_{name}"] for key, name in items.items()})
    return region


def blank_fixture(level):
    package = PROJECT / "Content" / (level.removeprefix("/Game/") + ".umap")
    if package.exists():
        target = vb.SAVED / "Backups" / str(time.time_ns()) / package.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(package, target)
    return u.EditorLoadingAndSavingUtils.new_blank_map(False)


def main():
    level = "/Game/Vale/Biomes/Bench/L_BiomeTest"
    maps = u.EditorLoadingAndSavingUtils
    world = blank_fixture(level)
    landscape = u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    land = landscape.create_landscape(vb.V(), u.Rotator(), vb.V(100, 100, 100), u.IntPoint(2, 2), 1, 63)
    marker = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
        u.PlayerStart, vb.V(-1800., -500., 380.))
    marker.set_actor_label("Authored overlook")
    marker.set_editor_property("tags", ["AuthoredOverlook"])

    def sculpt(region):
        height = region["height"]
        heights = [height(x-63, y-63)*100 for y in range(127) for x in range(127)]
        landscape.set_heightmap_data(land, "Layer", heights)
        # This read forces the final heightfield merge for PCG and collision.
        # The commandlet must run with -AllowCommandletRendering.
        merged = landscape.get_heightmap_data(land, "")
        assert len(heights) == len(merged)
        assert max(abs(want-got) for want, got in zip(heights, merged)) < 1.

    first = fixture()
    sculpt(first)
    before = vb.bake(world, first)
    assert before["instances"] > 100 and before["layers"].get("reed", 0) > 0
    again = vb.bake(world, first)
    assert before["tiles"] == again["tiles"], "Same seed changed the PCG output"

    changed = fixture(12.)
    changed["dirty_bounds"] = (-48., 0., 48., 48.)
    sculpt(changed)
    after = vb.bake(world, changed)
    assert len(after["updated"]) == 2
    for tile, record in before["tiles"].items():
        if tile not in after["updated"]:
            assert record == after["tiles"][tile], f"Unrelated tile changed {tile}"
    assert before["tiles"] != after["tiles"], "No response to shifted watercourse"
    assert maps.save_map(world, level)
    world = maps.load_map(level)
    assert world
    reload_result = vb.inspect(world, changed)
    check_descriptors(reload_result)
    assert reload_result["tiles"] == after["tiles"], "Reload changed baked instances"
    full = vb.bake(world, dict(changed, dirty_bounds=None))
    assert full["tiles"] == after["tiles"], "Local edit differs from complete regeneration"
    landmarks = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.PlayerStart)
                 if a.actor_has_tag("AuthoredOverlook")]
    assert len(landmarks) == 1
    assert landmarks[0].get_actor_location() == vb.V(-1800., -500., 380.)
    output = dict(before=before, repeat=again, river_moved=after, reload=reload_result, full=full)
    (vb.SAVED / "BenchComparison.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    u.log("VALE_BIOME Bench generation, regeneration, edit and reload passed")


if __name__ == "__main__":
    main()
