"""Reference-pose wardrobe study. No scene or character assets are saved."""
from pathlib import Path
import sys
import unreal as u
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import capture, outfits, tailor, workshop, portrait
from Hamlet.workshop import ACTORS, SAVED, MPC, load, log

V,R = u.Vector,u.Rotator


def model(path,key):
    mesh=load(path)
    a=ACTORS.spawn_actor_from_class(u.SkeletalMeshActor,V(),R())
    c=a.get_component_by_class(u.SkeletalMeshComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_skeletal_mesh_asset(mesh)
    c.set_editor_property("disable_post_process_blueprint",True)
    c.set_forced_lod(1)
    c.set_visibility(True)
    a.set_actor_hidden_in_game(False)
    portrait.tint(c,mesh,key)
    replacements=outfits.LOOKS[key]
    assigned=set()
    for i,slot in enumerate(mesh.get_editor_property("materials")):
        material=slot.get_editor_property("material_interface")
        if material and material.get_name() in replacements:
            finish=replacements[material.get_name()]
            c.set_material(i,load(outfits.ROOT+"/MI_WF_"+finish))
            assigned.add(finish)
    if path!=tailor.HAIR and assigned!=set(replacements.values()):
        raise RuntimeError(f"Incomplete {key} materials: {assigned}")
    return a


def fitting(world,key,directory):
    male=key=="MillCap"
    path=tailor.TWIN if male else tailor.ECHO
    head=outfits.reference(load(path))
    people=[model(path,key)]
    if not male:
        people.append(model(tailor.HAIR,key))
    hat=ACTORS.spawn_actor_from_class(u.StaticMeshActor,head.translation,head.rotation.rotator())
    hat.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    hat.static_mesh_component.set_editor_property("static_mesh",load(workshop.mesh_path(key,"Wardrobe")))
    hat.set_actor_location_and_rotation(head.translation,head.rotation.rotator(),False,True)
    people.append(hat)
    if directory is None:
        ACTORS.destroy_actors(people)
        log("Reference fit OK "+key)
        return
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    h=head.translation.z
    views = [
        ("Face",V(-43.,114.,h+10.),V(0.,0.,h+5.1),40.),
        ("Side",V(116.,24.,h+13.),V(0.,0.,h+6.),41.),
        ("Back",V(-64.,-105.,h+11.),V(0.,0.,h+4.),51.),
        ("Coat",V(48.,218.,h-32.),V(0.,0.,h-34.),53.)]
    for label,eye,focus,fov in views:
        capture.camera_view(world,key+"_"+label,eye,focus,fov,directory,978)
    ACTORS.destroy_actors(people)


def main():
    directory = SAVED/"Wardrobe"
    directory.mkdir(exist_ok=True,parents=True)
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    capture.illuminate(world)
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.04,.21,1.))
    for key in ("MillCap","FieldHat","KeeperBonnet"):
        fitting(world,key,directory)
    log("Outfit study PASS")


if __name__=="__main__":
    main()
