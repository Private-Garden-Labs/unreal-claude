"""Inspect the actual UE cloud graph without editing engine content."""
from pathlib import Path
import sys
import json
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from common import load,M,SAVED,log
import unreal as u

source=load("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
m=source
while isinstance(m,u.MaterialInstance):
    m=m.get_editor_property("parent")
rows={}
for e in M.get_material_expressions(m):
    name=e.get_name().replace("MaterialExpression","")
    row={}
    if isinstance(e,u.MaterialExpressionScalarParameter):
        parameter=e.get_editor_property("parameter_name")
        row.update(parameter=str(parameter),value=M.get_material_instance_scalar_parameter_value(source,parameter))
    for prop in ("const_a","const_b","r","desc","material_function","input_name","output_name"):
        try:
            v=e.get_editor_property(prop)
            if isinstance(v,u.Object):
                v=v.get_path_name()
            if v is not None and str(v):
                row[prop]=str(v)
        except Exception:
            pass
    row["inputs"]=[(i.get_name().replace("MaterialExpression","") if i else None)
                   for i in M.get_inputs_for_material_expression(m,e)]
    rows[name]=row
(SAVED/"CloudParameters.json").write_text(json.dumps(rows,indent=2))
log(f"Read {m.get_name()} with {len(rows)} expressions")
