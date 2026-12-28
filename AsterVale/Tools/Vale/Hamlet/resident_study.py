"""Resident tools and the unobstructed route from street to bedside.

Headless editor only. No level is saved. Omit the Bake switch for readback.
"""
from pathlib import Path
import hashlib
import json
import sys
import unreal as u
sys.dont_write_bytecode=True
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(PROJECT/"Tools"/"Vale"))

import basin
from Hamlet import weirfold,workshop,fixture,check_api,dwellings,implements


FOLDER="Residents"


def relocate():
    """Only for the four unreferenced trial packages under the older mesh root."""
    lib=workshop.LIB
    source=implements.library()
    planned={}
    report={}
    u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
    for key,m in source.meshes.items():
        if key in ("Resident_TollCheck","Resident_MillersPlaid"):
            continue # newer articles only exist in the final folder
        old,new=(workshop.mesh_path(key,f) for f in ("Meshes",FOLDER))
        if not lib.does_asset_exist(old):
            if not lib.does_asset_exist(new):
                raise RuntimeError("Missing trial package "+key)
            continue
        if lib.does_asset_exist(new):
            raise RuntimeError("Refusing to overwrite "+new)
        references=lib.find_package_referencers_for_asset(old,False)
        if references:
            raise RuntimeError(f"Trial package {old} still in use: {references}")
        mesh=workshop.load(old)
        if mesh.get_path_name()!=old+"."+old.split("/")[-1]:
            raise RuntimeError("Unexpected redirect at "+old)
        check_api.check_source(mesh,m)
        planned[old]=new
    if not planned:
        return
    workshop.protect_kit()
    def digest(package):
        path=PROJECT/"Content"/(package.removeprefix("/Game/")+".uasset")
        return hashlib.sha256(path.read_bytes()).hexdigest()
    for old,new in planned.items():
        workshop.backup(old)
        report[old]=dict(destination=new,before=digest(old))
    ledger=workshop.SAVED/f"ResidentMove-{workshop.STAMP}.json"
    ledger.write_text(json.dumps(report,indent=2))
    if not lib.does_directory_exist(workshop.ROOT+"/"+FOLDER):
        if not lib.make_directory(workshop.ROOT+"/"+FOLDER):
            raise RuntimeError("Could not create the resident folder")
    for old,new in planned.items():
        if digest(old)!=report[old]["before"] or not lib.rename_asset(old,new):
            raise RuntimeError("Could not relocate "+old)
        mesh=workshop.load(new)
        if mesh.get_path_name()!=new+"."+new.split("/")[-1]:
            raise RuntimeError("Asset move did not reach "+new)
        workshop.save(mesh)
        report[old]["after"]=digest(new)
        ledger.write_text(json.dumps(report,indent=2))
    redirects=[old for old in planned if lib.does_asset_exist(old)]
    if redirects and lib.fixup_redirectors(redirects,True):
        raise RuntimeError("Unresolved resident redirects")
    for old in planned:
        path=PROJECT/"Content"/(old.removeprefix("/Game/")+".uasset")
        if path.exists():
            raise RuntimeError("The previous package still exists at "+str(path))
    workshop.log(f"Moved {len(planned)} private meshes. Backup hashes in {ledger}.")


def tool_assets(bake=False,refresh=False,tune=False):
    if tune and (bake or refresh):
        raise ValueError("The four-piece fitting must run independently")
    if refresh and not bake:
        raise ValueError("A refresh also requires -HamletResidentsBake")
    source=implements.library()
    names={"Resident_"+n for n in ("SoundingStaff","Oats","Riddle","Coverlet","MillersPlaid","TollCheck")}
    if source.meshes.keys()!=names or any(m.collision for m in source.meshes.values()):
        raise RuntimeError("Unexpected resident geometry")
    # Read-only material dependencies. A stale kit cannot create or change them.
    for key in set(k for m in source.meshes.values() for k in m.sections):
        expected=(workshop.SOURCE+"/M_PO_"+workshop.BASE[key] if key in workshop.BASE else
                  workshop.ROOT+"/Finishes/M_WF_"+key.capitalize())
        if not workshop.LIB.does_asset_exist(expected):
            raise RuntimeError("Missing installed material "+expected)
    writer=workshop.Writer(refresh=refresh or tune,existing_only=not (bake or tune),folder=FOLDER)
    if tune:
        keep=workshop.Writer(existing_only=True,folder=FOLDER)
        # Read both retained pieces first, abort before writing if unavailable.
        for key in ("Resident_SoundingStaff","Resident_Riddle"):
            writer.assets[key]=keep.bake(key,source.meshes[key])
            check_api.check_source(writer.assets[key],source.meshes[key])
        for key in ("Resident_Oats","Resident_Coverlet","Resident_MillersPlaid","Resident_TollCheck"):
            writer.bake(key,source.meshes[key])
        if writer.written!=4:
            raise RuntimeError(f"Expected a four-piece fitting. Rebuilt {writer.written}")
    else:
        writer.bake_all(source)
    counts={}
    for name,m in source.meshes.items():
        mesh=writer.assets[name]
        if mesh.get_path_name().split(".")[0]!=workshop.mesh_path(name,FOLDER):
            raise RuntimeError("Unexpected resident mesh path "+name)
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
    workshop.log(f"Resident mesh readback PASS. {counts} ({writer.written} written)")
    return counts


def routes():
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    sites=weirfold.validate([s for s in basin.SITES if s["kind"] in ("farm","cottage","keeper","mill")])
    weirfold.build(world,sites,existing_only=True)
    mill=next(s for s in sites if s["kind"]=="mill")
    deck=workshop.ACTORS.spawn_actor_from_class(u.StaticMeshActor,u.Vector(4952.,1600.,mill["z"]*100),u.Rotator())
    deck.static_mesh_component.set_editor_property("static_mesh",workshop.load(workshop.mesh_path("LoadingSkid")))
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")

    def sweep(first,second,radius=40.):
        return u.SystemLibrary.capsule_trace_single_by_profile(
            world,first,second,radius,94.,"Pawn",False,[],u.DrawDebugTrace.NONE,True)
    result={}
    for site in sites:
        name,kind=site["name"],site["kind"]
        def p(x,y,z=1.35):
            return fixture.anchor(site,(x,y,z))
        h=dwellings.HOMES[kind]
        if kind=="mill":
            # 92 cm working distance, space for both carriers and the standing miller.
            paths=[]
            for x,y in ((47.66,12.71),(48.40,11.95)):
                for slot in range(6):
                    by=16.+(slot-2.5)*.51
                    paths.append([p(a-site["x"],b-site["y"],1.02)
                                  for a,b in ((x,y),(48.12,by),(48.575,by))])
            # The outgoing miller follows the centreline through the raised
            # threshold. Stay 84 cm in front of the receiver beneath the chute.
            paths.append([p(-6.6,0.),p(.584,0.),p(.584,-.83)])
            # Side lens and listening position in the market grinding route.
            for eye in ((-2.45,-1.96,1.88),(-2.87,-.72,1.86)):
                for target in ((.584,-.83,1.94),(.584,-1.67,1.17),(.57,-1.345,1.42)):
                    hit=u.SystemLibrary.line_trace_single_by_profile(
                        world,p(*eye),p(*target),"Pawn",False,[],u.DrawDebugTrace.NONE,True)
                    if hit:
                        raise RuntimeError(f"Blocked chute sight line from {eye} to {target}")
            if sweep(p(-2.87,-.72,1.51),p(-2.87,-.72,1.54)):
                raise RuntimeError("The visitor cannot stand by the mill doorway")
            if not sweep(p(-6.86,3.55,1.02),p(-5.41,3.55,1.02)):
                raise RuntimeError("Skid collision negative control missed")
        else:
            i={"farm":0,"cottage":1,"keeper":2}[kind]
            x,y=basin.NODES[f"Home{i}"]
            door=u.Vector(x*100,y*100,(site["z"]+1.35)*100)
            paths=[[door,p(-h.x-1.82,0),p(.08,0),p(.08,-h.y+2.176),p(h.x-1.64,-h.y+2.176)]]
            if not sweep(p(h.x-1.64,-h.y+2.176),p(h.x-1.64,-h.y+1.066)):
                raise RuntimeError("Bed collision negative control missed in "+name)
            # Verify the same lens and pillow contact used by -ValeWorkers.
            bx,by=h.x-1.64,-h.y+1.066
            def sight(a,b):
                return u.SystemLibrary.line_trace_single_by_profile(
                    world,p(*a),p(*b),"Pawn",False,[],u.DrawDebugTrace.NONE,True)
            toe=(bx-2.25,by+.65,2.045) if kind=="farm" else (bx-2.33,by-.57,1.895)
            for eye in ((bx-.96,by+1.97,1.785),toe):
                for target in ((bx+.65,by,1.199),(bx-.21,by,1.2),(bx-.93,by+.218,1.172)):
                    if sight(eye,target):
                        raise RuntimeError(f"Blocked sleep view in {name}, {eye} to {target}")
            pillow=sight((bx+.64,by,1.56),(bx+.64,by,.75))
            if not pillow or abs(pillow.to_tuple()[5].z*.01-site["z"]-1.085)>.018:
                raise RuntimeError("Missing or displaced pillow in "+name)
            for where in paths[0][2:]:
                floor=sweep(where+u.Vector(0,0,20.),where-u.Vector(0,0,25.))
                if not floor or abs(floor.to_tuple()[5].z-(site["z"]*100+32.))>4.:
                    raise RuntimeError(f"Missing floor in {name} at {where}")
        count=0
        for path in paths:
            for a,b in zip(path,path[1:]):
                hit=sweep(a,b)
                if hit:
                    v=hit.to_tuple()
                    raise RuntimeError(f"{name}, sweep {count} from {a} to {b} blocked by {v[9].get_actor_label()} at {v[5]}")
                count+=1
        result[name]=count
        workshop.log(f"Resident route PASS. {name} {count} clear sweeps, solid control.")
    return result


def main():
    args=u.SystemLibrary.get_command_line().lower().split()
    if "-hamletresidentsmigrate" in args:
        if any(f in args for f in ("-hamletresidentsbake","-hamletresidentsrefresh","-hamletresidentstune")):
            raise ValueError("Move the existing tools separately from regeneration")
        relocate()
    counts=tool_assets("-hamletresidentsbake" in args,"-hamletresidentsrefresh" in args,
                       "-hamletresidentstune" in args)
    checks=routes()
    (workshop.SAVED/"Residents.json").write_text(json.dumps({"meshes":counts,"clear":checks},indent=2))
    workshop.log("Resident study PASS. No maps saved.")


if __name__=="__main__":
    main()
