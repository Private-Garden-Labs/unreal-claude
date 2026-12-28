"""Verify Aster Vale's standalone fish, underwater sound and spray assets."""

from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, refresh_spray


def verify():
    destinations = {
        "M_SilverBream": u.Material,
        "S_Undercurrent": u.SoundWave,
    }
    registry = u.AssetRegistryHelpers.get_asset_registry()
    # Current droplets carry a UV band distinguishing air from spray.
    # Replacing them with the original vertex-only material loses coverage.
    refresh_spray.build(read=True)
    options = u.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                include_hard_package_references=True)
    for name, expected in destinations.items():
        target = assets.ROOT + "Swim/" + name
        package = assets.load(target)
        references = registry.get_dependencies(target, options) or []
        outside = [str(d) for d in references if str(d).startswith("/Game/") and not str(d).startswith(assets.ROOT)]
        if not isinstance(package, expected) or outside:
            raise RuntimeError(f"{target} still depends on {outside}")
        if isinstance(package, u.SoundWave):
            assert package.get_editor_property("looping")
        u.log(f"VALE_WATER {target} verified, standalone project package")


if __name__ == "__main__":
    verify()
