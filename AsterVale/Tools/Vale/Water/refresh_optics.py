"""Refresh only the generated wake and single-layer water optics, then verify."""

from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets


def main():
    read = "-valewaterread" in u.SystemLibrary.get_command_line().lower()
    material = assets.load(assets.ROOT + "M_SurfaceTouch") if read else assets.ripple_material(refresh=True)
    graph = assets.M.get_material_expressions(material)
    assert any(isinstance(node, u.MaterialExpressionWorldPosition) for node in graph)
    assert any(isinstance(node, u.MaterialExpressionTextureCoordinate) for node in graph)
    assert any(isinstance(node, u.MaterialExpressionCustom) and "Texture2DSample" in node.get_editor_property("code")
               for node in graph)
    for name in assets.PROFILES:
        asset_name = "MI_" + name
        mi = assets.load(assets.ROOT + asset_name)
        if not read:
            assets.backup(asset_name)
            mi.modify()
            for key, value in assets.OPTICS.items():
                if not assets.M.set_material_instance_scalar_parameter_value(mi, key, value):
                    raise RuntimeError(f"Missing scalar {key} on {name}")
            assets.M.update_material_instance(mi)
            assets.save(mi)
        for key, value in assets.OPTICS.items():
            actual = assets.M.get_material_instance_scalar_parameter_value(mi, key)
            assert abs(actual - value) < .00001, (name, key, value, actual)
    u.log(f"VALE_WATER surface={material.get_name()} profiles={len(assets.PROFILES)} "
          f"optics={assets.OPTICS} fresh={read}")


if __name__ == "__main__":
    main()
