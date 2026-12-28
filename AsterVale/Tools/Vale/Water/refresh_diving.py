"""Update the shared dive-only material and fall geometry, without loading a map."""

from pathlib import Path
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
import basin
from Water import assets, cascades, check_water, light, spill_materials, survey, suspension, water_shaders


def refresh():
    read = "-valewaterread" in u.SystemLibrary.get_command_line().lower().split()
    light.main()
    if not read:
        graph = assets.Material(suspension.MATERIAL, True)
        spill_materials.suspended(graph)
        graph.save()
    mat = assets.load(assets.ROOT + suspension.MATERIAL)
    code = {n.get_editor_property("code").strip() for n in assets.M.get_material_expressions(mat)
            if isinstance(n, u.MaterialExpressionCustom)}
    if not code.issuperset([water_shaders.SEDIMENT.strip(), water_shaders.DRIFT.strip()]):
        raise RuntimeError(f"Stale submerged motion or colour on {mat}")
    surface = assets.load(assets.ROOT + "M_BrokenWater")
    for opts in (basin.hydrology(), check_water.fixture()):
        for raw in opts["falls"]:
            item = survey.normalize("Falls", raw)
            mesh = cascades.cascade(item, refresh=not read, material=surface)
            bounds = mesh.get_bounding_box()
            drop = item["lip"][2] - item["pool"][2]
            count = mesh.get_num_triangles(0)
            if mesh.get_material(0) != surface or bounds.min.z >= -drop * 100. or count < 1000:
                raise RuntimeError(f"Incorrect falling water geometry {mesh}")
            u.log(f"VALE_WATER {item['name']} {mesh.get_name()} triangles={count}")
    u.log(f"VALE_WATER submerged optics verified read_only={read}")


if __name__ == "__main__":
    refresh()
