"""Rebuild or verify the local ring and splash material without opening a map."""

import sys
from pathlib import Path
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, spill_materials, water_shaders


def build(read=False):
    key = "Swim/M_RainContacts"
    if not read:
        graph = assets.Material(key, True)
        spill_materials.rain(graph)
        graph.save()
    mat = assets.load(assets.ROOT + key)
    nodes = assets.M.get_material_expressions(mat)
    if not any(isinstance(n, u.MaterialExpressionCustom) and
               n.get_editor_property("code").strip() == water_shaders.RAIN.strip() for n in nodes):
        raise ValueError(f"Stale raindrop coverage on {mat}")
    if not (mat.get_editor_property("blend_mode") == u.BlendMode.BLEND_TRANSLUCENT and
            mat.get_editor_property("two_sided") and mat.get_editor_property("enable_responsive_aa") and
            mat.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_DEFAULT_LIT):
        raise ValueError(f"Invalid surface on {mat}")
    for prop in ("BASE_COLOR", "OPACITY", "ROUGHNESS", "SPECULAR", "EMISSIVE_COLOR"):
        source = assets.M.get_material_property_input_node(mat, getattr(u.MaterialProperty, "MP_" + prop))
        if not source:
            raise ValueError(f"{mat} is missing {prop}")
    u.log(f"VALE_WATER verified {mat.get_path_name()} nodes={len(nodes)} read_only={read}")
    return mat


if __name__ == "__main__":
    build("-valewaterread" in u.SystemLibrary.get_command_line().lower().split())
