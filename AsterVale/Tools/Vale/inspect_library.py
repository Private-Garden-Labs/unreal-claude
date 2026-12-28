"""Emit package data from the *receiving* registry. Run before catalogue.py.

No loading, modifying or saving asset packages. Unreal maintains the hard and
soft dependencies separately. Preserve that distinction for retirement checks.
"""
from pathlib import Path
import json
import unreal as u


def main():
    project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    library=project/"Saved"/"Vale"/"Library"
    library.mkdir(parents=True,exist_ok=True)
    registry=u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(["/Game"],True)
    registry.wait_for_completion()
    hard,soft=u.AssetRegistryDependencyOptions(),u.AssetRegistryDependencyOptions()
    hard.include_hard_package_references=True
    hard.include_soft_package_references=False
    soft.include_hard_package_references=False
    soft.include_soft_package_references=True
    records={}
    assets=registry.get_assets_by_path("/Game",recursive=True,include_only_on_disk_assets=True)
    for a in assets:
        path=str(a.package_name)
        if path in records:
            continue
        def links(options):
            return {str(d) for d in registry.get_dependencies(path,options) or [] if str(d)!=path}
        refs=links(hard)
        records[path]=dict(kind=str(a.asset_class_path.asset_name),hard=sorted(refs),
                           soft=sorted(links(soft)-refs))
    assert "/Game/Vale/Regions/L_AsterVale" in records
    output=library/"Assets.json"
    output.with_suffix(".tmp").write_text(json.dumps(records,sort_keys=True),encoding="utf-8")
    output.with_suffix(".tmp").replace(output)
    u.log(f"VALE_LIBRARY Indexed {len(records)} receiving project packages")


if __name__=="__main__":
    main()
