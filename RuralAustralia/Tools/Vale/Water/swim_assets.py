"""Migrate the project's fish and sound assets and verify its current spray.

Run this editor-only step while the old project assets are available. Later
runs verify the new packages directly and don't depend on the old libraries.
"""

from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water import assets, refresh_spray


def migrate():
    destinations = {
        "M_SilverBream": ("M_Bream", u.Material),
        "S_Undercurrent": ("S_WattleSurf", u.SoundWave),
    }
    registry = u.AssetRegistryHelpers.get_asset_registry()
    # Current droplets carry a UV band distinguishing air from spray.
    # Replacing them with the original vertex-only material loses coverage.
    refresh_spray.build(read=assets.LIB.does_asset_exist(assets.ROOT + "Swim/M_WaterDroplets"))
    options = u.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                include_hard_package_references=True)
    for name, (old, expected) in destinations.items():
        target = assets.ROOT + "Swim/" + name
        if assets.LIB.does_asset_exist(target):
            package = assets.load(target)
        else:
            origin = assets.load("/Game/PostOffice/" + old)
            package = assets.LIB.duplicate_loaded_asset(origin, target)
            if not isinstance(package, expected):
                raise RuntimeError(f"Migration failed for {target}")
            if isinstance(package, u.SoundWave):
                package.set_editor_property("looping", True)
            assets.save(package)
        references = registry.get_dependencies(target, options) or []
        outside = [str(d) for d in references if str(d).startswith("/Game/") and not str(d).startswith(assets.ROOT)]
        if not isinstance(package, expected) or outside:
            raise RuntimeError(f"{target} still depends on {outside}")
        if isinstance(package, u.SoundWave):
            assert package.get_editor_property("looping")
        u.log(f"VALE_WATER {target} verified, standalone project package")


if __name__ == "__main__":
    migrate()
