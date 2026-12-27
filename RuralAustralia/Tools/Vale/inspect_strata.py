"""Read the actual bounds, slot names and tint controls for the geology palette."""
from pathlib import Path
import json
import re
import sys
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import load,log,SAVED,M


def vector(v):
    return [round(c*.01,3) for c in (v.x,v.y,v.z)]


def main():
    directory="/Game/Megascans/3D_Assets"
    registry=u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([directory],True)
    registry.wait_for_completion()
    report={}
    materials={}
    args=u.SystemLibrary.get_command_line().split()
    if "-nullrhi" not in args:
        raise ValueError("Use null RHI to inspect the scan library without rendering.")
    for asset in sorted(registry.get_assets_by_path(directory,recursive=True),key=lambda a:str(a.asset_name)):
        name=str(asset.asset_name)
        path=str(asset.package_name)
        if not name.startswith("SM_") or not re.search("Rock|Cliff|Boulder|Stones|Embank|Mesa|Grass|Gravel|Stump|DeadTree|Root|Branch|Log|Trunk|FallenTree",name):
            continue
        if not path.endswith("/"+name):
            continue
        mesh=load(path)
        bounds=mesh.get_bounding_box()
        lo,hi=vector(bounds.min),vector(bounds.max)
        mats=[]
        for slot in mesh.get_editor_property("static_materials"):
            mi=slot.material_interface
            if not mi:
                continue
            label=mi.get_path_name().partition(".")[0]
            mats.append(label)
            if isinstance(mi,u.MaterialInstanceConstant):
                parent=mi.get_base_material()
                key=parent.get_path_name()
                if key not in materials:
                    materials[key]=dict(scalar=list(map(str,M.get_scalar_parameter_names(parent))),
                                         vector=list(map(str,M.get_vector_parameter_names(parent))))
        report[name]=dict(path=path,mi=mats,low=lo,high=hi,dimensions=vector(bounds.max-bounds.min),
                          nanite=mesh.get_editor_property("nanite_settings").enabled)
        if len(report)%12==0:
            log(f"Measured {len(report)} static meshes")
            u.SystemLibrary.collect_garbage()
    (SAVED/"Strata.json").write_text(json.dumps(dict(meshes=report,materials=materials),indent=1))
    log(f"Measured {len(report)} meshes and {len(materials)} master materials")


if __name__=="__main__":
    main()
