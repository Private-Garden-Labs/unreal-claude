"""Private Snipe harvest meshes and Greenbank clearance. No map is persisted."""
import sys
import json
from pathlib import Path
import unreal as u
sys.dont_write_bytecode=True
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(PROJECT/"Tools"/"Vale"))
import basin
from Hamlet import weirfold,workshop,check_api,rushes
from Biomes.Botany import plumes

FOLDER="Residents"


def materials(bake=False,refresh=False):
    if refresh and not bake:
        raise ValueError("A refresh also requires -HamletRushesBake")
    source=rushes.library()
    names={"Rush_"+n for n in ("Binding","Seasoned","Stubble","Marker","Frame","Plain","Madder")}
    if source.meshes.keys()!=names or any(m.collision!=(k=="Rush_Frame") for k,m in source.meshes.items()):
        raise RuntimeError("Unexpected harvest mesh or collision")
    for kind in ("A","B"):
        workshop.load(plumes.path(kind))
    # Read-only material dependencies. A stale kit cannot create or change them.
    for key in set(k for m in source.meshes.values() for k in m.sections):
        expected=(workshop.SOURCE+"/M_PO_"+workshop.BASE[key] if key in workshop.BASE else
                  workshop.ROOT+"/Finishes/M_WF_"+key.capitalize())
        if not workshop.LIB.does_asset_exist(expected):
            raise RuntimeError("Missing installed material "+expected)
    writer=workshop.Writer(refresh=refresh,existing_only=not bake,folder=FOLDER)
    writer.bake_all(source)
    counts={}
    for name,m in source.meshes.items():
        mesh=writer.assets[name]
        if mesh.get_path_name().split(".")[0]!=workshop.mesh_path(name,FOLDER):
            raise RuntimeError("Unexpected rush mesh path "+name)
        count=check_api.check_source(mesh,m)
        slots=mesh.get_editor_property("static_materials")
        if mesh.get_num_sections(0)!=len(m.sections) or len(slots)!=len(m.sections):
            raise RuntimeError("Incorrect sections on "+name)
        dense=workshop.nanite_recipe(count,m.sections)
        if mesh.get_editor_property("nanite_settings").get_editor_property("enabled")!=dense:
            raise RuntimeError("Incorrect Nanite state on "+name)
        for k,slot in zip(sorted(m.sections),slots):
            surface=slot.material_interface
            expected="M_PO_"+workshop.BASE[k] if k in workshop.BASE else "M_WF_"+k.capitalize()
            if not surface or surface.get_name()!=expected:
                raise RuntimeError(f"Incorrect {k} on {name}")
        counts[name]=count
    workshop.log(f"Rush mesh readback PASS. {counts} ({writer.written} written)")
    return counts


def check():
    # Greenbank skid and farm are the only solid neighbours in reach of the rack.
    # The reed beds, marker and woven cover have no collision on the resident.
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    sites=weirfold.validate([s for s in basin.SITES if s["kind"]=="farm"])
    weirfold.build(world,sites,existing_only=True)
    origin=u.Vector(-1310.,-4065.,918.73)
    def prop(name,yaw=0.,folder="Meshes"):
        actor=workshop.ACTORS.spawn_actor_from_class(
            u.StaticMeshActor,origin,u.Rotator(yaw=yaw))
        actor.static_mesh_component.set_editor_property("static_mesh",workshop.load(workshop.mesh_path(name,folder)))
        return actor
    deck=prop("LoadingSkid",-90.)
    rail=prop("Rush_Frame",folder=FOLDER)
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    def sweep(first,second,radius=40.):
        def p(a,b): return origin+u.Vector(a*100.,b*100.,102.)
        return u.SystemLibrary.capsule_trace_single_by_profile(
            world,p(*first),p(*second),radius,94.,"Pawn",False,[],u.DrawDebugTrace.NONE,True)
    from Hamlet.rush_plan import STACK, WEAVER
    lane=tuple(a-b for a,b in zip(basin.NODES["Fork"],STACK))
    weave=tuple(a-b for a,b in zip(WEAVER,STACK))
    strokes=[(lane,weave),(weave,(1.99,2.77))]
    for i in range(6):
        x=(i-2.5)*.51
        strokes.extend([(lane,(x,1.277)),((x,1.277),(x,1.001))])
    for a,b in strokes:
        hit=sweep(a,b)
        if hit:
            v=hit.to_tuple()
            raise RuntimeError(f"Blocked path {a} to {b} by {v[9].get_actor_label()} at {v[5]}")
    for obj,b in ((deck,(0.,0.)),(rail,(2.772,1.281))):
        hit=sweep((0.,1.45) if obj==deck else weave,b)
        if not hit or hit.to_tuple()[9]!=obj:
            raise RuntimeError("Missing intended collision negative control at "+str(b))
    workshop.log(f"Rack clearance PASS. {len(strokes)} open paths, 2 solid controls")
    return len(strokes)


def main():
    args=u.SystemLibrary.get_command_line().lower().split()
    counts=materials("-hamletrushesbake" in args,"-hamletrushesrefresh" in args)
    sweeps=check()
    workshop.SAVED.mkdir(parents=True,exist_ok=True)
    (workshop.SAVED/"Rushes.json").write_text(json.dumps({"meshes":counts,"clear":sweeps},indent=2))
    workshop.log("Rush study PASS. No maps saved.")
    if "-hamletbedsiderefresh" in args or "-hamletbedsidecheck" in args:
        # Keep the optional room pass separate from the seven-piece allowlist.
        # Each fixture creates its own transient world and never saves a level.
        from Hamlet import room_study
        room_study.main()


if __name__=="__main__":
    main()
