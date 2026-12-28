"""Inspect Smart Assets' real material interfaces before deriving cliff finishes."""
import json
from pathlib import Path
import sys
import unreal as u
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from common import load,SAVED,log,M


def inspect(material):
    record={}
    for category in ("vector","scalar","texture"):
        names=getattr(M,"get_"+category+"_parameter_names")(material)
        read=getattr(M,"get_material_instance_"+category+"_parameter_value")
        entries={}
        for name in names:
            value=read(material,name)
            if category=="vector":
                value=[round(n,6) for n in (value.r,value.g,value.b,value.a)]
            elif category=="texture":
                value=value.get_path_name() if value else None
            entries[str(name)]=value
        record[category]=entries
    record["parent"]=material.get_editor_property("parent").get_path_name()
    return record


def main():
    registry=u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(["/Game/SmartAssets"],True)
    result={}
    for data in registry.get_assets_by_path("/Game/SmartAssets/AssetMaterials",recursive=True):
        if str(data.asset_name).startswith("MI_Cliff_"):
            material=load(str(data.package_name))
            result[material.get_name()]=inspect(material)
    assert result
    (SAVED/"SmartCliffs.json").write_text(json.dumps(result,indent=2,sort_keys=True),encoding="utf-8")
    log(f"Read {len(result)} cliff finishes in SmartAssets")


if __name__=="__main__":
    main()
