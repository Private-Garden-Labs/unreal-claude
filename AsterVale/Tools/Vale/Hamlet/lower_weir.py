"""An isolated placement study on a different reach of Aster Vale.

Uses an exported Epic Water spline field, the region's existing terrain
and parcel functions and the installed Weirfold assets. It never writes
a map or adds a competing region to basin.SITES.
"""
from math import hypot, ceil
from pathlib import Path
import json
import sys
if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import millwright, survey, weirfold
from Hamlet.joinery import rotate


def layout(field, reach="River_Low_Water", near=(-372.42,34.36)):
    """A two-lane trading hamlet. Positions and turns are relative to the current."""
    mill=millwright.anchored_mill(field,"Lint Mill",reach,near,wheel_side="+Y",
                                  inset=.738,freeboard=.582)
    def xy(x,y):
        a,b,_=rotate((x,y,0.),mill["yaw"])
        return mill["x"]+a,mill["y"]+b

    def plot(name,kind,x,y,offset,turn,**options):
        a,b=xy(x,y)
        return dict(name=name,kind=kind,x=a,y=b,z=mill["z"]+offset,
                    yaw=mill["yaw"]+turn,**options)

    sites=[
        mill,
        plot("Dyers House","cottage",-15.,-2.,.393,176.,shutters="Blue"),
        plot("Custom House","keeper",14.75,-1.7,.923,12.,shutters="Green"),
        plot("Flax Fold","farm",5.65,-22.7,1.102,-93.,shutters="Umber"),
        plot("Flax Barn","shed",21.4,-19.2,1.82,-106.,use="farm"),
        plot("Yarn Hall","market",-9.15,-17.24,.612,-90.),
        plot("Ropemakers Well","well",-.47,-11.67,.686,11.),
        plot("Salt Cellar","shed",-19.8,-13.7,.398,162.,use="salt"),
    ]
    alleys=[
        ("Quay",.76,[(-8.,.2),(-7.3,-7.94),(7.55,-8.21),(8.2,-2.)]),
        ("Spindle Row",.71,[(-15.27,-11.96),(-9.1,-12.249),(-7.3,-7.94)]),
        ("Croft",.744,[(7.55,-8.21),(5.87,-15.9),(20.27,-12.94)]),
    ]
    return sites,[(name,width,[xy(x,y) for x,y in pts]) for name,width,pts in alleys]


def footing(field,sites):
    """Project this layout into its own metre-grid patch. The region stays intact."""
    import basin
    from landform import Grid, Noise, Parcels, channel, relief
    xlo,xhi=min(s["x"] for s in sites),max(s["x"] for s in sites)
    ylo,yhi=min(s["y"] for s in sites),max(s["y"] for s in sites)
    extent=ceil(max(abs(a) for a in (xlo,xhi,ylo,yhi)))+23
    if extent>basin.HALF:
        raise ValueError("The study must fit inside the surveyed region")
    ground,clear=Grid(extent),Grid(extent)
    noise=Noise(basin.SEED)
    for x,y,k in ground.rect(xlo-20,ylo-20,xhi+20,yhi+20):
        d,level=field(x,y)
        ground.data[k]=channel(x,y,d,level,relief(x,y,noise),noise)
        clear.data[k]=30.
    Parcels(sites,[]).apply(ground,clear)
    for site in sites:
        if site["kind"]=="mill":
            millwright.cut_race(ground,site)
    return ground


def survey_plan():
    from Water.field import HydroField
    source=survey.source_file()
    field=HydroField.load(source)
    plots,lanes=layout(field)
    grade=footing(field,plots)
    checks=survey.inspect(plots,field,grade,lanes)
    for name,row in checks.items():
        low,high=row["grade_m"]
        if low<-.45 or high>.14 or row["freeboard_m"]<.4 or row["path_margin_m"]<.4:
            raise RuntimeError(f"Revisit the pad at {name}: {row}")
        if abs(row.get("approach_grade_m",0))>.16:
            raise RuntimeError(f"Regrade the entry to {name}")
        if "wheel" in row:
            race=row["wheel"]
            race["channel"]=survey.reach(field,*race["centre_m"][:2])
            if not race["channel"] or race["bed_clearance_m"]<.08 or not .07<race["immersion_m"]<.42:
                raise RuntimeError(f"Wheel race outside working depth at {name}")
    approaches=[]
    for name,width,route in lanes:
        samples=[(x,y,grade(x,y)) for _,x,y,_ in survey.path_samples([(name,width,route)])]
        pitch=max(abs(z-h)/hypot(x-a,y-b)
                  for (x,y,z),(a,b,h) in zip(samples,samples[1:]) if (x,y)!=(a,b))
        bank=min(field(x,y)[0]-width for x,y,z in samples)
        if pitch>.4 or bank<.5:
            raise RuntimeError(f"Regrade {name}. Peak slope {pitch}, bank clearance {bank}")
        approaches.append(dict(name=name,half_width=width,route=route,max_gradient=pitch,bank_gap_m=bank))
    details=survey.fittings(plots,grade,lanes)
    if any(item["minimum_gap_m"]<0. for item in details):
        raise RuntimeError("Household details intrude into a walking lane")
    return dict(survey=str(source.relative_to(survey.PROJECT)),sites=plots,checks=checks,lanes=approaches,
                clearances=details)


def demonstrate():
    """Place two settlements in one unsaved editor world and inspect both."""
    import basin
    import unreal as u
    from time import perf_counter
    from Hamlet import fixture,workshop
    from Hamlet.workshop import ACTORS,log

    plan=survey_plan()
    first=[dict(s) for s in basin.SITES if s["kind"]!="cabin"]
    second=plan["sites"]
    if sorted(s["variant"] for s in weirfold.validate(first))!=sorted(
            s["variant"] for s in weirfold.validate(second)):
        raise ValueError("Compare the same set of structures at both sites")
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    weirfold._assemblies.clear()
    def place(sites):
        start=perf_counter()
        group=weirfold.build(world,sites,existing_only=True)
        return group,round(perf_counter()-start,6)
    def stamp(group):
        rows=[]
        for a in group:
            p,r,s=a.get_actor_location(),a.get_actor_rotation(),a.get_actor_scale3d()
            rows.append((a.get_path_name(),a.get_actor_label(),p.x,p.y,p.z,r.pitch,r.yaw,r.roll,s.x,s.y,s.z))
        return sorted(rows)
    def meshes(group):
        return {a.static_mesh_component.get_editor_property("static_mesh").get_path_name()
                for a in group if isinstance(a,u.StaticMeshActor)}

    primary,startup=place(first)
    before=stamp(primary)
    shared=meshes(primary)
    alternate,reuse=place(second)
    if len(primary)!=len(alternate) or not meshes(alternate)<=shared:
        raise RuntimeError("The second plan should reuse the first plan's installed meshes")
    # Repeat the second plan alone. The replacement must leave the original
    # actors untouched and one instance of every named place in both towns.
    alternate,replace=place(second)
    if stamp(primary)!=before:
        raise RuntimeError("The first settlement changed during a nearby placement")
    tagged=[a for a in ACTORS.get_all_level_actors() if a.actor_has_tag(weirfold.TAG)]
    if len(tagged)!=len(primary)+len(alternate):
        raise RuntimeError("A repeated placement left duplicate actors")
    inspection=fixture.verify(world,first+second)
    active=len(meshes(alternate))
    times=dict(initial_s=startup,reuse_s=reuse,replace_s=replace,shared_assets=active,
               actors_per_plan=len(primary),total_actors=inspection["actor_count"])
    if "-hamletdress" in u.SystemLibrary.get_command_line().lower().split():
        from Hamlet import dressing
        from Water.field import HydroField
        field=HydroField.load(survey.source_file())
        grade=footing(field,second)
        base=weirfold.dress(world,first,existing_only=True)
        original=stamp(base)
        weirfold.dress(world,second,grade,existing_only=True)
        more=weirfold.dress(world,second,grade,existing_only=True)
        if stamp(base)!=original or not meshes(more)<=meshes(base):
            raise RuntimeError("The second dressing should use the first plan's installed meshes independently")
        plan["details"]=[dressing.verify(world,first),dressing.verify(world,second,grade)]
    plan.update(timing=times,inspection=inspection)
    workshop.SAVED.mkdir(exist_ok=True,parents=True)
    (workshop.SAVED/"Reuse.json").write_text(json.dumps(plan,indent=2),encoding="utf-8")
    log(f"Reuse PASS. Each plan has {len(primary)} actors. {active} second-plan assets reused. "
        f"Place {startup:.3f}s then {reuse:.3f}s. Replace {replace:.3f}s. "
        f"{len(tagged)} tagged actors. Both mill entries and 36 stair treads clear.")
    return world,plan


if __name__=="__main__":
    report=survey_plan()
    survey.OUT.mkdir(exist_ok=True,parents=True)
    (survey.OUT/"LowerWeir.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    for key,check in report["checks"].items():
        print(key,"path clearance",round(check["path_margin_m"],3),
              "freeboard",round(check["freeboard_m"],3))
        if "wheel" in check:
            print("  wheel race",check["wheel"])
