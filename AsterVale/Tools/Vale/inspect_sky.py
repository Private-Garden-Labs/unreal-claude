"""Inspect dynamic-layered stone finishes, atmosphere values and render state."""
from pathlib import Path
import sys
import json
import unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from common import load,log,LIB,M,SAVED

def inspect():
    report={}
    for path in LIB.list_assets("/Game/Vale/Materials/Stone",recursive=True,include_folder=False):
        a=load(path)
        key=a.get_name()
        parent=a.get_editor_property("parent")
        params=report[key]=dict(parent=parent.get_path_name())
        for n in M.get_vector_parameter_names(parent):
            if "Tint" in str(n):
                c=M.get_material_instance_vector_parameter_value(parent,n)
                params[str(n)]=[round(v,5) for v in (c.r,c.g,c.b,c.a)]
        for n in M.get_scalar_parameter_names(parent):
            if "Global" in str(n) or "Lichen" in str(n) or str(n) in ("Normal Strength","Max Roughness"):
                params[str(n)]=round(M.get_material_instance_scalar_parameter_value(parent,n),5)
        log(f"{key} {params.get('Albedo Tint')} Moss {params.get('Moss Global Intensity')} Oxide {params.get('Oxidation Global Intensity')}")
    report["colour"]=str(u.Color(164,195,255,255))
    path="/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst"
    cloud=load(path)
    report["cloud"]={str(n):float(M.get_material_instance_scalar_parameter_value(cloud,n))
                     for n in M.get_scalar_parameter_names(cloud)}
    log(f"Moon {report['colour']} cloud {report['cloud']}")
    (SAVED/"Finishes.json").write_text(json.dumps(report,indent=2))

if __name__=="__main__":
    inspect()
