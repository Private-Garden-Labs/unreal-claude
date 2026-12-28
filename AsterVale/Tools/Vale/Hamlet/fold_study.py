"""Verify the Greenbank and old tarn pastures independently of the level."""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import drystone, folds, survey, work_study


def report(t):
    results=folds.inspection(t)
    shapes=drystone.recipe().meshes
    counts={n:sum(len(s.triangles) for s in m.sections.values()) for n,m in shapes.items()}
    keys=("path","approach","grazing","tree","parcel","bank","freeboard")
    clear={key:min(p[key] for p in results.values()) for key in keys}
    before=t.ground.data[:],t.wear.data[:]
    placed=folds.reserve(t)
    if (t.ground.data,t.wear.data)!=before or placed!=len(results):
        raise RuntimeError("The pasture mask changed the terrain or track")
    after=t.space.data[:],t.herb_space.data[:]
    folds.reserve(t)
    if (t.space.data,t.herb_space.data)!=after:
        raise RuntimeError("A repeated reservation changed the mask")
    checks=dict(actors=results,meshes=counts,minimum_m=clear,source_triangles=sum(counts.values()),
                peak_foot_error_m=max(r.get("base_error",0.) for r in results.values()),
                installed_triangles=sum(counts[item["mesh"]] for item in results.values()))
    survey.OUT.mkdir(exist_ok=True,parents=True)
    (survey.OUT/"FoldSurvey.json").write_text(json.dumps(checks,indent=2),encoding="utf-8")
    print(f"Fold survey PASS {len(results)} mounts, {len(shapes)} meshes, {sum(counts.values())} source triangles")
    print("Minimum margins in metres",", ".join(f"{key} {v:.3f}" for key,v in clear.items()))
    return checks


def traces(u,world,t):
    from Hamlet import workshop
    def cm(p):
        return u.Vector(*(100.*k for k in p))
    def trace(a,b,ignore=()):
        return u.SystemLibrary.capsule_trace_single_by_profile(
            world,cm(a),cm(b),40.,94.,"Pawn",False,list(ignore),u.DrawDebugTrace.NONE,True)
    clear,solid=0,0
    for name,radius,path in folds.WALKS:
        for a,b in zip(path,path[1:]):
            yaw=folds.angle(a,b)
            for s in (0.,radius-.46,.46-radius):
                def lane(p):
                    x,y,_=folds.add((*p,0.),folds.rotate((0.,s,0.),yaw))
                    return x,y,t.ground(x,y)+1.03
                hit=trace(lane(a),lane(b))
                if hit:
                    raise RuntimeError(f"Blocked {name} by {hit.to_tuple()[9].get_actor_label()}")
                clear+=1
    actors=[a for a in workshop.ACTORS.get_all_level_actors() if a.actor_has_tag(folds.TAG)]
    for item in folds.aster(t):
        # An 80 cm capsule can touch the wall end before it hits a jamb
        # only 21 cm wide. Test each solid individually. Every lane sweep
        # above still considers the entire installation simultaneously.
        x=.55 if item.mesh=="Fold_Creep" else 0.
        ignore=[a for a in actors if not a.actor_has_tag(item.tag)]
        hit=trace(item.local(x,-1.23,.972),item.local(x,1.23,.972),ignore)
        if not hit or not hit.to_tuple()[9].actor_has_tag(item.tag):
            raise RuntimeError(f"Missing pawn collision on {item.name}")
        solid+=1
    workshop.log(f"Fold traces PASS. {clear} clear approach sweeps and {solid} solid controls.")
    return clear,solid


SHOTS=(
    ("Greenbank",(-16.64,-35.42,11.081),(-11.489,-30.217,9.956),80.),
    ("Pen",(-.379,-27.641,11.382),(6.441,-26.387,9.955),78.),
    ("Cleft",(-14.862,-28.331,10.483),(-15.245,-31.014,9.816),65.),
    ("Creep",(-6.14,-34.288,10.075),(-6.812,-31.322,9.66),61.),
    ("Spring",(4.22,-30.118,10.747),(5.414,-28.728,9.682),67.),
    ("Tarn",(302.883,-33.145,64.346),(309.132,-28.272,63.231),73.),
    ("Broken",(316.438,-28.682,64.506),(312.452,-29.772,63.016),62.),
    ("Horn",(316.178,-24.97,64.493),(321.032,-24.51,63.072),77.),
)


def render(u,world,t):
    from Hamlet import workshop, capture, study
    def cm(p):
        return u.Vector(*(100.*k for k in p))
    folder=workshop.SAVED/"Folds"
    folder.mkdir(exist_ok=True,parents=True)
    study.inspection_proxy()
    work_study.ground_patch(t,(-7.,-29.))
    work_study.ground_patch(t,(310.,-26.))
    capture.illuminate(world)
    u.MaterialLibrary.set_vector_parameter_value(world,workshop.load(workshop.MPC),
                                                 "Weather",u.LinearColor(0.,.19,.47,1.))
    u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
    for label,eye,where,fov in SHOTS:
        capture.camera_view(world,label,cm(eye),cm(where),fov,folder,1120)
    workshop.log(f"Pasture captures PASS {folder}")


def editor(u):
    from Hamlet import workshop
    args=u.SystemLibrary.get_command_line().lower().split()
    bake="-hamletfoldbake" in args
    refresh="-hamletfoldrefresh" in args
    images="-hamletfoldrender" in args
    if (images and bake) or (refresh and not bake):
        raise ValueError("Bake, refresh and read-only capture switches were mixed")
    t=work_study.region()
    checks=report(t)
    assets=folds.stock(drystone.CATALOG,bake=bake,refresh=refresh)
    if work_study.readback(assets,drystone.recipe())!=checks["source_triangles"]:
        raise RuntimeError("Mismatched installed pasture source")
    world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
    for _ in range(2):
        folds.place(world,t)
        u.SystemLibrary.execute_console_command(world,"Editor.AsyncAssetCompilationFinishAll")
        folds.verify(world,t)
    traces(u,world,t)
    if images:
        render(u,world,t)
    workshop.log("Fold study PASS. No maps saved.")


if __name__=="__main__":
    try:
        import unreal
    except ModuleNotFoundError:
        report(work_study.region())
    else:
        editor(unreal)
