"""Author the local wetted-edge decal used by AValeWaterInteractions."""

from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets


def build(refresh=False):
    graph = assets.Material("Swim/M_WetMargin", refresh, translucent=False)
    if graph.edit:
        from Water import spill_materials
        spill_materials.margin(graph)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            assets.M.recompile_material(graph.mat)
    result = graph.save()
    assert result.get_editor_property("material_domain") == u.MaterialDomain.MD_DEFERRED_DECAL
    names = {str(n) for n in assets.M.get_vector_parameter_names(result)}
    assert names == {"Slope", "Waterline"}, names
    u.log(f"VALE_WATER verified {result.get_path_name()} parameters={sorted(names)}")
    return result


if __name__ == "__main__":
    build("-valewaterrefresh" in u.SystemLibrary.get_command_line().lower())
