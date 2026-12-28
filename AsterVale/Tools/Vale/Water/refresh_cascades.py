"""Refresh the shared fall material and survey-specific meshes without opening any level."""

import sys
from pathlib import Path
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
import basin
from Water import assets, cascades, check_water, spill, survey, water_shaders


def main():
    flags = u.SystemLibrary.get_command_line().lower().split()
    read = "-valewaterread" in flags
    use_saved = read or "-valepressureonly" in flags
    material = assets.load(assets.ROOT + "M_BrokenWater") if read else cascades._material(True)
    graph = u.MaterialEditingLibrary.get_material_expressions(material)
    assert any(isinstance(node, u.MaterialExpressionVertexNormalWS) for node in graph)
    custom = {node.get_editor_property("code").strip() for node in graph
              if isinstance(node, u.MaterialExpressionCustom)}
    for code in (water_shaders.FALL, water_shaders.MOTION, water_shaders.GLOW):
        if code.strip() not in custom:
            raise RuntimeError("The impact material differs from its source")
    for name in ("BASE_COLOR","OPACITY","EMISSIVE_COLOR","WORLD_POSITION_OFFSET"):
        if not assets.M.get_material_property_input_node(material, getattr(u.MaterialProperty,"MP_"+name)):
            raise RuntimeError(f"Missing spill output {name}")
    unique = set()
    for opts in (basin.hydrology(), check_water.fixture()):
        for raw in opts["falls"]:
            item = survey.normalize("Falls", raw)
            if use_saved:
                # Readback must never repair an absent mesh.
                stamp = survey.digest(spill.Fall.from_site(item).parameters())
                mesh = assets.load(assets.ROOT + "SM_Cascade_" + stamp)
            else:
                mesh = cascades.cascade(item, refresh=True, material=material)
            assert mesh.get_material(0) == material
            bounds = mesh.get_bounding_box()
            drop = item["lip"][2] - item["pool"][2]
            assert bounds.max.z > -.1 and bounds.min.z < -drop * 100.
            unique.add(mesh.get_path_name())
            u.log(f"VALE_WATER cascade fresh={read} mesh={mesh.get_name()} "
                  f"fall={drop:.2f}m min={bounds.min} max={bounds.max}")
    u.log(f"VALE_WATER checked {len(unique)} cascades and pressure motion read={read} kept_meshes={use_saved}")


if __name__ == "__main__":
    main()
