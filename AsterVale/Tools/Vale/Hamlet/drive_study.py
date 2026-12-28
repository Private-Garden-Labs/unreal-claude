"""Audit the Threadmill machinery. -RefitMill rebuilds only its separate packages."""
from pathlib import Path
import sys
import unreal as u

sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import millfeed, weirfold, workshop


def inspect(asset,geometry):
    expected=sum(len(s.triangles) for s in geometry.sections.values())
    actual=asset.get_num_triangles(0)
    if actual!=expected:
        raise ValueError(f"{asset.get_name()} has {actual} triangles, expected {expected}")
    slots=asset.get_editor_property("static_materials")
    if len(slots)!=len(geometry.sections) or len(slots)!=asset.get_num_sections(0) or not all(
            slot.material_interface for slot in slots):
        raise ValueError(f"{asset.get_name()} has missing sections or materials")
    if geometry.collision:
        mode=asset.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
        if mode!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
            raise ValueError(f"{asset.get_name()} no longer supports interior collision")
    for name,p in geometry.mounts.items():
        socket=asset.find_socket(name)
        if not socket:
            raise ValueError(f"Missing socket {name} on {asset.get_name()}")
        delta=socket.get_editor_property("relative_location")-u.Vector(*(x*100. for x in p))
        if abs(delta.x)+abs(delta.y)+abs(delta.z)>.03:
            raise ValueError(f"{asset.get_name()} offset at {name} by {delta}")
    return actual,len(geometry.mounts)


def main():
    refresh="-refitmill" in u.SystemLibrary.get_command_line().lower().split()
    room=weirfold.design("mill")
    equipment=millfeed.kit()
    static=workshop.Writer(refresh=refresh,existing_only=not refresh)
    drive=workshop.Writer(refresh=refresh,folder="Millworks",existing_only=not refresh)
    counts=[]
    # These are the only two installed meshes whose geometry changes.
    for name in ("Mill_Interior","Bearings"):
        geometry=room.meshes[name]
        counts.append(inspect(static.bake(name,geometry),geometry))
    path=workshop.mesh_path("Mill_Roof")
    roof=workshop.load(path)
    geometry=room.meshes["Mill_Roof"]
    if refresh:
        workshop.backup(path)
        workshop.sockets(roof,geometry)
        workshop.save(roof)
    counts.append(inspect(roof,geometry))
    for name,piece in equipment.meshes.items():
        counts.append(inspect(drive.bake(name,piece),piece))
    triangles,sockets=map(sum,zip(*counts))
    writes=static.written+drive.written+int(refresh)
    u.log(f"VALE_DRIVE {len(counts)} meshes, {triangles} triangles, {sockets} sockets, {writes} writes")


main()
