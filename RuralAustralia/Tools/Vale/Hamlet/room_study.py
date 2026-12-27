"""Read back the working interiors in a temporary world. No map packages."""
from hashlib import sha256
from pathlib import Path
import json
import sys
if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import weirfold, daylight


TARGETS={"farm":"Farm_Interior","cottage":"Cottage_Interior",
         "keeper":"Keeper_Interior","market":"Exchange_Wares"}


def recipes():
    result={}
    for kind,key in TARGETS.items():
        d=weirfold.design(kind)
        result[key]=d.meshes[key]
    return result


def census(meshes):
    return {name:sum(len(s.triangles) for s in m.sections.values()) for name,m in meshes.items()}


def install(meshes,*,bedside=False):
    """Replace an exact set of installed meshes after a verified kit backup."""
    from Hamlet import workshop
    names=set(TARGETS.values())
    if bedside:
        names.remove(TARGETS["market"])
    if set(meshes)!=names:
        raise RuntimeError("Unexpected room replacement")
    for name,m in meshes.items():
        expected={workshop.mesh_path(name)}
        for label in m.sections:
            expected.add(workshop.SOURCE+"/M_PO_"+workshop.BASE[label] if label in workshop.BASE
                         else workshop.ROOT+"/Finishes/M_WF_"+label.capitalize())
        for package in sorted(expected):
            if not workshop.LIB.does_asset_exist(package):
                raise RuntimeError("Missing installed room dependency "+package)
    writer=workshop.Writer(refresh=True)
    records,packages={},{}
    manifest=workshop.SAVED/f"RoomChanges-{workshop.STAMP}.json"

    def digest(p):
        return sha256(p.read_bytes()).hexdigest()

    # Preflight the complete group before writing anything. A stale copy
    # of the last room should leave the first three exactly as they were.
    for name in meshes:
        path=workshop.mesh_path(name)
        rel=Path(path.removeprefix("/Game/Vale/Hamlet/")+".uasset")
        old=workshop.SAVED/"Backups"/workshop.STAMP/rel
        src=workshop.PROJECT/"Content/Vale/Hamlet"/rel
        before=digest(old)
        if digest(src)!=before:
            raise RuntimeError("Room backup differs from "+name)
        packages[name]=src
        records[name]=dict(package=path,backup=str(old),before=before)
    manifest.write_text(json.dumps(records,indent=2))
    for name,m in meshes.items():
        src=packages[name]
        if digest(src)!=records[name]["before"]:
            raise RuntimeError("Room changed during the refresh "+name)
        writer.bake(name,m)
        records[name]["after"]=digest(src)
        manifest.write_text(json.dumps(records,indent=2))
    if writer.written!=len(meshes):
        raise RuntimeError("Incomplete room refresh")


def setup(world):
    from Hamlet import fixture
    sites=fixture.SITES
    daylight.place(world,sites)
    n=daylight.inspect(world,sites)
    if n!=13:
        raise RuntimeError("The study requires thirteen daylight points")
    farm=next(s for s in sites if s["kind"]=="farm")
    daylight.place(world,[dict(farm,occupied=False)])
    check=[dict(s,occupied=False) if s is farm else s for s in sites]
    if daylight.inspect(world,check)!=11:
        raise RuntimeError("Vacating the farm should remove only its own fills")
    daylight.place(world,[farm])
    if daylight.inspect(world,sites)!=13:
        raise RuntimeError("Daylight replacement changed a neighbouring plot")


def verify(world,meshes):
    import unreal as u
    from Hamlet import workshop, fixture, check_api
    counts={}
    for name,m in meshes.items():
        obj=workshop.load(workshop.mesh_path(name))
        counts[name]=check_api.check_source(obj,m)
        if not obj.get_editor_property("nanite_settings").get_editor_property("enabled"):
            raise RuntimeError("Expected a Nanite room mesh "+name)
        labels=sorted(m.sections)
        slots=obj.get_editor_property("static_materials")
        if len(slots)!=len(labels):
            raise RuntimeError("Unexpected room material count on "+name)
        for label,slot in zip(labels,slots):
            material=slot.material_interface
            expected="M_PO_"+workshop.BASE[label] if label in workshop.BASE else "M_WF_"+label.capitalize()
            if not material or material.get_name()!=expected or not workshop.has_nanite_usage(material):
                raise RuntimeError("Unexpected room finish "+name+" "+label)
    sites=fixture.SITES
    weirfold.build(world,sites,existing_only=True)
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    tested=fixture.verify(world,sites)
    # A full standing capsule can walk from the centre to each new piece.
    routes=(("farm","Loom",(-1.824,-1.906)),("farm","Table",(-.617,2.117)),
            ("keeper","Desk",(-.597,.846)),("keeper","Rod",(0.,-2.541)),
            ("cottage","Supper",(-.617,1.197)),("market","Counter",(-1.774,.041)))
    for kind,label,p in routes:
        site=next(s for s in sites if s["kind"]==kind)
        a,b=fixture.anchor(site,(0.,0.,1.35)),fixture.anchor(site,(*p,1.35))
        hit=u.SystemLibrary.capsule_trace_single_by_profile(
            world,a,b,40.,94.,"Pawn",False,[],u.DrawDebugTrace.NONE,True)
        if hit:
            raise RuntimeError(f"Room access blocked at {label} by {hit.to_tuple()[9].get_actor_label()}")
    report=dict(meshes=counts,actors=tested["actor_count"],daylight=daylight.inspect(world,sites),
                access=[r[1] for r in routes],surfaces=tested["sites"])
    (workshop.SAVED/"RoomStudy.json").write_text(json.dumps(report,indent=2))
    workshop.log(f"Room readback PASS {sum(counts.values())} source triangles. Six approaches, six entrances and all 18 loft treads clear.")


SHOTS=(
    ("Threshold","farm",(.4,1.3,1.89),(-3.2,-2.3,1.348),89),
    ("Thread","farm",(-1.473,-1.231,1.769),(-3.014,-1.824,1.383),64),
    ("Yarn","farm",(-.34,-2.02,1.59),(-2.688,-3.937,.923),59),
    ("Family","farm",(-2.08,.974,1.846),(-.477,3.349,1.228),62),
    ("Supper","cottage",(.185,1.744,1.904),(-.597,2.504,1.192),69),
    ("Desk","keeper",(-1.511,.692,1.856),(-.667,2.089,1.117),58),
    ("Survey","keeper",(-.364,1.526,1.942),(-.622,2.092,1.149),59),
    ("Staff","keeper",(-.845,-1.431,1.765),(-.04,-3.462,1.291),59),
    ("Bread","market",(-3.126,-2.033,1.426),(-1.158,-2.143,1.022),55),
    ("Race","mill",(-2.105,.319,1.882),(.73,-2.592,1.489),72),
)


def render(world):
    import unreal as u
    from Hamlet import workshop, fixture, capture, study
    folder=workshop.SAVED/"Rooms"
    folder.mkdir(exist_ok=True,parents=True)
    study.inspection_proxy()
    lights=capture.illuminate(world)
    # Remove the inspection rig's ordinary shadowless front and rim lights.
    lights[1].set_intensity(0.)
    lights[2].set_intensity(0.)
    u.MaterialLibrary.set_vector_parameter_value(world,workshop.load(workshop.MPC),
                                                 "Weather",u.LinearColor(0.,.17,.29,1.))
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    fills=[a.get_component_by_class(u.PointLightComponent) for a in workshop.ACTORS.get_all_level_actors()
           if a.actor_has_tag(daylight.TAG)]
    for c in fills:
        c.set_visibility(False)
    capture.render(world,("Before",*SHOTS[0][1:]),folder,1024)
    for c in fills:
        c.set_visibility(True)
    for shot in SHOTS:
        capture.render(world,shot,folder,1024)
    workshop.log("Room captures PASS. "+str(folder))


def main():
    import unreal as u
    from Hamlet import workshop
    args=u.SystemLibrary.get_command_line().lower().split()
    refresh="-hamletroomsrefresh" in args
    bedside="-hamletbedsiderefresh" in args
    if bedside and refresh:
        raise RuntimeError("Choose only one room refresh")
    captures="-hamletroomsrender" in args
    if (refresh or bedside) and captures:
        raise RuntimeError("Render separately from a room replacement")
    if "-hamletthread" in args:
        from Hamlet import outfits
        for key in ("Twinblast_ActionMovie_Coat_RGBA","Twinblast_ActionMovie_Coat_Mask_01",
                    "Twinblast_ActionMovie_Coat_Pattern","TwinBlast_Coat_Head_RGB"):
            cloth=workshop.load(outfits.MILL+key)
            workshop.log(f"Cloth {key} sRGB {cloth.get_editor_property('srgb')} {cloth.get_editor_property('compression_settings')}")
    meshes=recipes()
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    setup(world)
    if refresh:
        install(meshes)
    elif bedside:
        install({name:mesh for name,mesh in meshes.items() if name!=TARGETS["market"]},bedside=True)
    verify(world,meshes)
    if captures:
        render(world)
    if "-hamletreadback" in args:
        from Hamlet import check_api
        check_api.main()
    if bedside or "-hamletbedsidecheck" in args:
        from Hamlet import resident_study
        counts=resident_study.routes()
        workshop.log(f"Bedside readback PASS. Six camera views, {sum(counts.values())} clear sweeps.")
    workshop.log("Room study PASS. No maps saved.")


if __name__=="__main__":
    try:
        import unreal
    except ModuleNotFoundError:
        print(census(recipes()))
    else:
        main()
