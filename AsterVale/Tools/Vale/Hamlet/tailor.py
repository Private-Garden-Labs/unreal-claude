"""Read the supplied resident rigs in place. Never change their source assets."""
from pathlib import Path
import sys
import unreal as u
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet.workshop import log, load, SAVED, M

TWIN = "/Game/Characters/Paragon/Heroes/TwinBlast/Meshes/SKM_TwinBlast_ActionHero"
ECHO = "/Game/Characters/Echo/Meshes/SKM_Echo"
HAIR = "/Game/Characters/Echo/Meshes/SKM_Echo_Hair"


def inspect(path):
    mesh = load(path)
    mod = u.SkeletonModifier()
    assert mod.set_skeletal_mesh(mesh)
    bones = [str(n) for n in mod.get_all_bone_names()]
    log(f"{mesh.get_name()}: {len(bones)} bones")
    for bone in bones:
        if bone.lower() in ("head","neck_01","neck_02","eye_l","eye_r","jaw","ball_l","nose","nose_tip"):
            t = mod.get_bone_transform(bone,True)
            log(f"{bone} world {t.translation} {t.rotation}")
    head = mod.get_bone_transform("head",True).translation
    data,state = u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),
                    u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    assert "SUCCESS" in str(state).upper()
    _,vertices,_ = data.get_all_vertex_positions(True)
    pts = [(v.x-head.x,v.y-head.y,v.z-head.z) for v in vertices.convert_vector_list_to_array()
           if abs(v.x-head.x)<22 and v.z-head.z>3.]
    for start in range(3,29,2):
        band = [p for p in pts if start<=p[2]<start+2]
        if band:
            def bounds(i):
                values=sorted(p[i] for p in band)
                return tuple(round(values[int(a*(len(values)-1))],1) for a in (0.,.03,.97,1.))
            log(f"Fit {mesh.get_name()} +{start} cm: X {bounds(0)} Y {bounds(1)} Z {bounds(2)}")
    for slot in mesh.get_editor_property("materials"):
        mat = slot.get_editor_property("material_interface")
        if not mat:
            continue
        name = mat.get_name()
        log(f"{slot.material_slot_name} -> {name}")
        if name in ("MI_Echo_Pants","MI_Echo_Shirt","MI_Echo_Scarf","MI_Echo_Leather"):
            tex = [v.parameter_value.get_name() for v in mat.get_editor_property("texture_parameter_values")
                   if v.parameter_value]
            log(f"Textures {name}: {tex}")


def main():
    command = u.SystemLibrary.get_command_line().lower()
    if "-hamletportrait" in command:
        from Hamlet import portrait
        portrait.inspect((TWIN,ECHO,HAIR))
        return
    if "-hamletmeasure" not in command:
        from Hamlet import outfits
        outfits.build(TWIN,ECHO,refresh="-hamletrefresh" in command)
        return
    for obj,keys in ((u.DynamicMesh, ("vert", "skelet")),
                     (u.GeometryScript_AssetUtils,("skelet",)),
                     (u,("GeometryScript_MeshQuer","GeometryScriptVectorList")),
                     (u.MaterialUsage,("SKELET",)),
                     (u.Transform,("inverse","location","position","vector","direction")),
                     (u,("GeometryScriptMeshRead","GeometryScriptCopyMeshFrom"))):
        log(f"{obj}: {[x for x in dir(obj) if any(k in x for k in keys)]}")
    if hasattr(u.GeometryScript_AssetUtils,"copy_mesh_from_skeletal_mesh"):
        log(u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh.__doc__.splitlines()[0])
    if hasattr(u.DynamicMesh,"get_all_vertex_positions"):
        log(u.DynamicMesh.get_all_vertex_positions.__doc__.splitlines()[0])
    for path in (TWIN,ECHO,HAIR):
        inspect(path)


if __name__=="__main__":
    main()
