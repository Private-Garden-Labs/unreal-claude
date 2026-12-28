"""Build the shared detail pack and prove authored particles in an isolated map.

Run as a headless Python commandlet. No production maps are loaded or saved.
Use -ValeWaterRead for a separate, read-only re-open, -ValeOnlySuspension
for a placement pass, or -ValeOnlySurface for the three common material graphs.
"""

import json
from pathlib import Path
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, refresh_cascades, suspension, water_shaders, wet_margin
from Water.field import HydroField
from landform import Terrain


LEVEL = assets.ROOT + "Tests/L_Suspension"
SAVED = PROJECT / "Saved" / "ValeWater"


def _shader(name, *expected):
    material = assets.load(assets.ROOT + name)
    graph = assets.M.get_material_expressions(material)
    expressions = {n.get_editor_property("code").strip() for n in graph
                   if isinstance(n, u.MaterialExpressionCustom)}
    if not expressions.issuperset(text.strip() for text in expected):
        raise RuntimeError(f"Stale custom expressions on {name}")
    u.log(f"VALE_WATER {name} has {len(graph)} nodes, {len(expressions)} custom expressions")
    return material


def _surface(read):
    refresh_cascades.main()
    if not read:
        assets.ripple_material(refresh=True)
    wet_margin.build(refresh=not read)
    _shader("M_SurfaceTouch", water_shaders.WAKE)
    _shader("M_BrokenWater", water_shaders.FALL, water_shaders.GLOW, water_shaders.MOTION)
    _shader("Swim/M_WetMargin", water_shaders.WET, water_shaders.WET_UV)


def _pockets(read):
    levels = u.EditorLoadingAndSavingUtils
    terrain = Terrain(HydroField.load(PROJECT / "Saved" / "Vale" / "Aster.json"))
    report = SAVED / "SuspensionActors.json"
    if not read:
        assets.backup("Tests/L_Suspension")
        world = levels.new_blank_map(False)
        a = suspension.place(world, terrain, refresh=True)
        b = suspension.place(world, terrain)
        if a != b:
            raise RuntimeError("Two installs changed pocket count or geometry")
        if not levels.save_map(world, LEVEL):
            raise RuntimeError(f"Could not save {LEVEL}")
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(a, indent=2), encoding="utf-8")
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Could not open {LEVEL}")
    actual = suspension.inspect(world, terrain)
    if actual != json.loads(report.read_text(encoding="utf-8")):
        raise RuntimeError(f"Unexpected pocket data after reload {actual}")
    _shader(suspension.MATERIAL, water_shaders.SEDIMENT, water_shaders.DRIFT)
    u.log(f"VALE_WATER reopened {LEVEL} {actual}")


def main():
    args = set(u.SystemLibrary.get_command_line().lower().split())
    read = "-valewaterread" in args
    if "-valeonlysuspension" in args and "-valeonlysurface" in args:
        raise ValueError("Select just one subset or omit both switches for a full check")
    if "-valeonlysuspension" not in args:
        _surface(read)
    if "-valeonlysurface" not in args:
        _pockets(read)
    u.log(f"VALE_WATER detail pass verified, read_only={read}")


if __name__ == "__main__":
    main()
