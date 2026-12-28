"""Persist the instancing shader usage before a regional level can infer it in memory."""
from pathlib import Path
import sys
import unreal as u
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from common import load,log
from treeline import material

args=u.SystemLibrary.get_command_line().lower().split()
if "-nullrhi" not in args:
    raise RuntimeError("Run as a standalone NullRHI commandlet.")
mat=load("/Game/Vale/Materials/M_ShelterBelt")
before=u.MaterialEditingLibrary.get_num_material_expressions(mat)
enabled=mat.get_editor_property("used_with_instanced_static_meshes")
if "-fixfoliage" in args:
    mat=material(False)
assert mat.get_editor_property("used_with_instanced_static_meshes")
assert u.MaterialEditingLibrary.get_num_material_expressions(mat)==before and before>0
log(f"Fringe instancing PASS. Already saved {enabled}, {before} material expressions")
