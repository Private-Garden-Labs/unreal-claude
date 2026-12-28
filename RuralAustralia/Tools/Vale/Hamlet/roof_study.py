"""Audit existing slate roofs. -FitEaves stamps only missing or moved weather sockets."""
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import weirfold, workshop
from basin import SITES


def aligned(roof,mesh):
    for name,p in mesh.mounts.items():
        anchor=roof.find_socket(name)
        if not anchor:
            return False
        delta=anchor.get_editor_property("relative_location")-u.Vector(*(x*100. for x in p))
        if abs(delta.x)+abs(delta.y)+abs(delta.z)>.03:
            return False
    return not roof.find_socket(f"Vale_Eave{mesh.pitches:02}A")


def main():
    refresh="-fiteaves" in u.SystemLibrary.get_command_line().lower().split()
    variants=sorted({weirfold.variant(site) for site in weirfold.validate(SITES)})
    roofs=[]
    for kind in variants:
        plan=weirfold.design(kind)
        sections=[(name,m) for name,m in plan.meshes.items() if m.pitches]
        if not sections:
            raise ValueError(f"{kind} has no authored weather cover")
        for name,mesh in sections:
            path=workshop.mesh_path(name)
            roof=workshop.load(path)
            triangles=sum(len(s.triangles) for s in mesh.sections.values())
            bounds=roof.get_bounds()
            # Do not assign new socket positions if the stock mesh has diverged.
            if (mesh.collision or not name.endswith("_Roof") or
                    triangles!=roof.get_num_triangles(0) or roof.get_num_sections(0)!=len(mesh.sections)):
                raise ValueError(f"Different or colliding mesh at {path}")
            for axis,key in enumerate("xyz"):
                values=[100.*p[axis] for s in mesh.sections.values() for p in s.positions]
                centre,half=getattr(bounds.origin,key),getattr(bounds.box_extent,key)
                if abs(min(values)-centre+half)>.2 or abs(max(values)-centre-half)>.2:
                    raise ValueError(f"{path} extent differs on {key}")
            roofs.append((path,roof,mesh))

    writes=0
    for path,roof,mesh in roofs:
        if refresh and not aligned(roof,mesh):
            workshop.backup(path)
            workshop.sockets(roof,mesh)
            workshop.save(roof)
            writes+=1
        if not aligned(roof,mesh):
            raise ValueError(f"Missing or misplaced weather sockets on {path}")
    pitches=sum(m.pitches for _,_,m in roofs)
    u.log(f"VALE_EAVES {len(roofs)} stock roofs, {pitches} pitches, {3*pitches} sockets, {writes} writes")


main()
