"""Show the market, headland and landing independently of the live map.

Run as ordinary Python for a survey, or via Witness.ps1 for engine checks.
The default engine pass requires existing assets, validates their source
triangles and repeats the whole actor installation on an unsaved map.
"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import basin
from Hamlet import moorings, outwork, survey


def region():
    from landform import Terrain, OUT
    from Water.field import HydroField
    path=OUT/"Aster.json"
    if not path.is_file():
        path=survey.source_file()
    return Terrain(HydroField.load(path))


def report(t):
    check=outwork.inspection(t)
    check["new_source_triangles"]=sum(metrics["triangles"] for key,metrics in check["meshes"].items()
                                      if key in outwork.STOCK)
    check["minimum_path_margin"]=min(item["path_margin_m"] for item in check["actors"].values())
    check["minimum_bed_margin"]=check["actors"]["Mere.Skiff"]["bed_margin_m"]
    survey.OUT.mkdir(exist_ok=True,parents=True)
    (survey.OUT/"WorkSurvey.json").write_text(json.dumps(check,indent=2),encoding="utf-8")
    print(f"Work survey PASS. {len(check['actors'])} placements. "
          f"{check['new_source_triangles']} new source triangles. "
          f"Paths clear by {check['minimum_path_margin']:.3f} metres. "
          f"Keel clear by {check['minimum_bed_margin']:.3f} metres.")
    return check


def readback(assets,source=None):
    from Hamlet import workshop
    from Hamlet.check_api import check_source
    source=outwork.recipe() if source is None else source
    label="Work" if source.kind=="Outwork" else "Fold" if source.kind=="Folds" else None
    if not label or not source.meshes.keys()<=assets.keys():
        raise ValueError("Expected the installed work or pasture library")
    total=dense=0
    records={}
    for name,geometry in source.meshes.items():
        mesh=assets[name]
        count=check_source(mesh,geometry)
        total+=count
        expected=workshop.nanite_recipe(count,geometry.sections)
        settings=mesh.get_editor_property("nanite_settings")
        if settings.get_editor_property("enabled")!=expected:
            raise RuntimeError(f"Incorrect Nanite state {name}")
        if expected and (settings.get_editor_property("fallback_percent_triangles")!=1. or
                         settings.get_editor_property("fallback_relative_error")!=0.):
            raise RuntimeError(f"Expected full collision and fallback triangles on {name}.")
        dense+=int(expected)
        slots=mesh.get_editor_property("static_materials")
        if mesh.get_num_sections(0)!=len(geometry.sections) or len(slots)!=len(geometry.sections):
            raise RuntimeError(f"Unexpected number of material slots on {name}")
        for key,slot in zip(sorted(geometry.sections),slots):
            surface=slot.material_interface
            want="M_PO_"+workshop.BASE[key] if key in workshop.BASE else "M_WF_"+key.capitalize()
            if not surface or surface.get_name()!=want:
                raise RuntimeError(f"Wrong surface for {key} on {name}")
            if expected and not workshop.has_nanite_usage(surface):
                raise RuntimeError(f"Missing Nanite material usage on {name}")
        records[name]=dict(
            package=workshop.mesh_path(name),family=source.kind,triangles=count,
            nanite=expected,collision=geometry.collision,
            bounds_m=[[round(x,5) for x in axis] for axis in outwork.bounds(geometry)],
            materials={key:slot.material_interface.get_path_name().partition(".")[0]
                       for key,slot in zip(sorted(geometry.sections),slots)})
    data=dict(source_triangles=total,meshes=records)
    (workshop.SAVED/(label+"Readback.json")).write_text(json.dumps(data,indent=2),encoding="utf-8")
    workshop.log(f"{label} readback PASS. {len(source.meshes)} new meshes, {total} source triangles, {dense} Nanite.")
    return total


def ground_patch(t,point):
    import unreal as u
    from Hamlet import study
    from Hamlet.workshop import ACTORS,load
    x,y=point
    sites=[dict(x=x,y=y)]
    lanes=[]
    for i,(width,pts,deck) in enumerate(t.paths):
        if deck:
            continue
        for a,b in zip(pts,pts[1:]):
            if abs(a[0]-x)<16 and abs(a[1]-y)<16 and abs(b[0]-x)<16 and abs(b[1]-y)<16:
                lanes.append((str(i),width,[a[:2],b[:2]]))
    surface=None
    for idx,(points,normals,faces,material,tint) in enumerate(study.survey_meshes(t.water,sites,t.ground,lanes)):
        if not faces:
            continue
        actor=ACTORS.spawn_actor_from_class(u.DynamicMeshActor,u.Vector(),u.Rotator())
        component=actor.get_dynamic_mesh_component()
        actor.set_actor_enable_collision(False)
        buffers=u.GeometryScriptSimpleMeshBuffers()
        buffers.vertices=[u.Vector(x*100.,y*100.,z*100.) for x,y,z in points]
        buffers.normals=[u.Vector(*p) for p in normals]
        buffers.triangles=[u.IntVector(*p) for p in faces]
        buffers.uv0=[u.Vector2D(x*.33,y*.33) for x,y,z in points]
        buffers.vertex_colors=[u.LinearColor(*tint,1.)]*len(points)
        component.get_dynamic_mesh().append_buffers_to_mesh(buffers,0)
        component.set_material(0,load(material))
        if idx==1:
            surface=actor
    return surface


def scene(world,t,opts):
    """Use loaded regional building packages, the surveyed fence and the actual pier."""
    import unreal as u
    from Hamlet import study,capture,weirfold
    from Hamlet.workshop import ACTORS,load,mesh_path,MPC,SAVED
    sites=[s for s in basin.SITES if s["kind"] in ("farm","market","mill","well","keeper","shed")]
    weirfold.build(world,sites,existing_only=True)
    weirfold.dress(world,sites,t,existing_only=True)
    def vector(p):
        return u.Vector(*(100.*k for k in p))
    x,y=basin.FIELDS[0][:2]
    for name,p,yaw in (("FarmRails_Field0",(x,y,t.ground(x,y)),0.),
                       ("Crossing_Jetty",(-171.,-49.1,5.51),-2.)):
        actor=ACTORS.spawn_actor_from_class(u.StaticMeshActor,vector(p),u.Rotator(0.,0.,yaw))
        actor.static_mesh_component.set_editor_property("static_mesh",load(mesh_path(name)))
    study.inspection_proxy()
    ground_patch(t,(43.,23.))
    ground_patch(t,(2.,-39.))
    water=ground_patch(t,(-171.,-49.1))
    if not water:
        raise RuntimeError("The surveyed lake is missing")
    capture.illuminate(world)
    def climate(gauge):
        water.set_actor_location(u.Vector(0.,0.,100.*moorings.stage(gauge)),False,True)
        u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.26,.34,1.))
        u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Watershed",u.LinearColor(8.36,9.3,gauge,.31))
    climate(.38)
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    width=next((int(s.split("=")[1]) for s in opts if s.startswith("-hamletwidth=")),1024)
    if not 640<=width<=3840:
        raise ValueError(f"Unreasonable width {width}")
    dest=SAVED/"Work"
    dest.mkdir(exist_ok=True,parents=True)
    for name,eye,where,fov in (
        ("Cart",(-6.43,-34.86,10.68),(-3.52,-37.924,9.796),56.),
        ("Gate",(4.93,-34.38,10.57),(5.99,-39.62,9.901),61.),
        ("Farm",(-12.93,-34.,10.96),(2.643,-37.36,9.84),76.),
        ("Square",(36.246,13.696,11.741),(46.739,20.449,10.559),79.),
        ("Trade",(41.03,20.35,11.597),(46.906,26.688,11.22),64.),
        ("Weights",(44.91,22.07,11.271),(46.39,25.421,11.254),63.),
        ("Sieves",(47.846,9.649,10.239),(50.209,9.234,9.726),58.),
        ("Well",(37.153,26.47,11.756),(40.,27.576,10.607),58.),
        ("Landing",(-159.,-54.704,7.85),(-170.,-48.377,5.883),64.),
        ("Tackle",(-170.859,-49.114,7.165),(-171.888,-47.412,5.751),46.),
        ("Seine",(-168.84,-53.126,6.891),(-171.94,-51.872,6.33),69.),
        ("Berth",(-164.22,-47.97,6.983),(-169.123,-46.06,5.21),63.),
        ("Bow",(-170.86,-44.12,6.799),(-168.88,-45.123,5.339),61.)):
        capture.camera_view(world,name,vector(eye),vector(where),fov,dest,width)
    for name,level in (("Dry",0.),("High",1.)):
        climate(level)
        capture.camera_view(world,name,vector((-164.22,-47.97,6.983)),vector((-169.123,-46.06,5.21)),63.,dest,width)


def sacks(u,width):
    """Preview newly sewn sacks on the installed skid, without writing a package."""
    import exchange
    from Hamlet import capture,joinery,study,wares
    from Hamlet.workshop import ACTORS,BASE,MPC,ROOT,SAVED,SOURCE,load,log,mesh_path
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    dest=SAVED/"Work"
    dest.mkdir(exist_ok=True,parents=True)
    kit=joinery.Design("ExchangeFurniture",617)
    exchange.barrier(kit)
    exchange.ledger(kit)
    exchange.freight(kit)
    samples=[part for name,part in kit.meshes.items() if name.startswith("Sack")]
    if not samples:
        raise RuntimeError("No sack library for the exchange")
    for compact in (True,False):
        part=kit.mesh("Preview"+str(compact))
        wares.sack(part,0.,0.,0.,.93,shade=joinery.CREAM,stitch=exchange.BLUE,compact=compact)
        samples.append(part)
    def vector(v):
        return u.Vector(*(100.*k for k in v))
    base=ACTORS.spawn_actor_from_class(u.StaticMeshActor,u.Vector(),u.Rotator())
    base.static_mesh_component.set_editor_property("static_mesh",load(mesh_path("LoadingSkid")))
    study.inspection_proxy()
    def temporary(part,p=(0.,0.,0.),yaw=0.):
        for label,surface in part.sections.items():
            path=(SOURCE+"/M_PO_"+BASE[label] if label in BASE else ROOT+"/Finishes/M_WF_"+label.capitalize())
            actor=ACTORS.spawn_actor_from_class(u.DynamicMeshActor,vector(p),u.Rotator(0.,0.,yaw))
            component=actor.get_dynamic_mesh_component()
            actor.set_actor_enable_collision(False)
            buffers=u.GeometryScriptSimpleMeshBuffers()
            buffers.vertices=[vector(v) for v in surface.positions]
            buffers.normals=[u.Vector(*v) for v in surface.normals]
            buffers.triangles=[u.IntVector(*v) for v in surface.triangles]
            buffers.uv0=[u.Vector2D(*v) for v in surface.uv]
            buffers.vertex_colors=[u.LinearColor(*c[:3],1.) for c in surface.colours]
            component.get_dynamic_mesh().append_buffers_to_mesh(buffers,0)
            component.set_material(0,load(path))
    for k in range(6):
        temporary(samples[k%len(samples)],(-.025,.51*(k-2.5),.262),13.*k-32.)
    hoist=kit.mesh("PreviewHoist")
    wares.sack(hoist,0.,0.,0.,1.109,suspended=True)
    hoist.rod((0.,0.,.683),(0.,0.,2.69),.019,joinery.IRON,"metal",7)
    temporary(hoist,(.12,2.4,.861))
    pad=kit.mesh("Pad")
    pad.box("rock",0.,0.,-.16,6.,8.,.32,joinery.STONE)
    temporary(pad)
    capture.illuminate(world)
    u.MaterialLibrary.set_vector_parameter_value(world,load(MPC),"Weather",u.LinearColor(0.,.26,.34,1.))
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    for name,eye,target,fov in (
        ("Loads",(-4.22,-1.47,1.89),(0.,0.,.63),52.),
        ("Stripe",(-1.28,-1.72,1.296),(-.035,-.816,.61),48.),
        ("Tie",(-1.01,.385,.924),(-.046,.263,.733),54.),
        ("Hook",(-1.736,3.713,1.638),(.12,2.4,1.331),41.)):
        capture.camera_view(world,name,vector(eye),vector(target),fov,dest,width)
    log("Sack preview PASS. Transient loads on an existing skid. No package changes.")


def editor(u):
    from Hamlet import workshop
    args=u.SystemLibrary.get_command_line().lower().split()
    bake="-hamletworkbake" in args
    refresh="-hamletworkrefresh" in args
    render="-hamletworkrender" in args
    if render and (bake or refresh):
        raise ValueError("Check existing work assets separately from a bake.")
    if refresh and not bake:
        raise ValueError("Refreshing requires the explicit bake flag.")
    if "-hamletsacking" in args:
        if not render:
            raise ValueError("Sack inspection requires -HamletWorkRender")
        return sacks(u,1024)
    t=region()
    check=report(t)
    assets=outwork.stock(outwork.ALL,bake=bake,refresh=refresh)
    if readback(assets)!=check["new_source_triangles"]:
        raise RuntimeError("The source census differs from the reopened library.")
    if "-hamletworklibrary" in args:
        workshop.log("Work library PASS. No map changes.")
        return
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    outwork.place(world,t)
    outwork.verify(world,t)
    outwork.place(world,t)
    if outwork.verify(world,t)!=len(check["actors"]):
        raise RuntimeError("Repeated assembly did not produce the same placements")
    if render:
        scene(world,t,args)
    workshop.log("Work study PASS. No game map was opened or saved.")


if __name__=="__main__":
    try:
        import unreal
    except ModuleNotFoundError:
        report(region())
    else:
        editor(unreal)
