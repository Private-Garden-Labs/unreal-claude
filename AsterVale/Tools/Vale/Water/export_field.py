"""Export the Aster Water splines to portable JSON. Never open or save the game map."""

from pathlib import Path
import sys
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
import basin
from Water import vale_water as W
from Water.field import HydroField


def main():
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    spec = basin.hydrology()
    W.build(spec["rivers"], spec["lakes"], region=spec["region"], interactions=False)
    field = W.read_field(spec["region"], spacing=1.)
    path = field.dump(PROJECT / "Saved" / "ValeWater" / "Aster.json")
    loaded = HydroField.load(path)
    assert loaded.changed_bounds(field) is None
    for channel in spec["rivers"]:
        for x, y, z, width, depth, speed in channel["points"]:
            assert loaded(x, y) == field(x, y)
    u.log(f"VALE_WATER {len(field.segments)} segments exported to {path}")


if __name__ == "__main__":
    main()
