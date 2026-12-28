"""Check a site plan in metres against actual Water splines, grading and paths."""
from math import ceil, hypot, sqrt
import json
from pathlib import Path
import sys
if __name__ == "__main__":
    sys.dont_write_bytecode = True
if __package__ in (None,""):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import weirfold, millwright, dwellings, waterfowl
from Hamlet.joinery import rotate

PROJECT = Path(__file__).resolve().parents[3]
OUT = PROJECT/"Saved"/"ValeHamlet"


def entrance(site):
    """The center of the threshold, landing step and first clear approach point."""
    h = dwellings.HOMES[site["variant"]]
    depth = {"deck":1.398,"gable":1.256,"stoop":.623}[h.porch]
    return [weirfold.position(site,p) for p in ((-h.x,0.,.32),(-h.x-depth-.25,0.,.16),
                                                 (-h.x-depth-1.11,0.,0.))]


def wheel_race(site,water,ground):
    x,y,z = millwright.axle(site.get("water",-.61))
    cx,cy,cz = weirfold.position(site,(x,y,z))
    distances=[]
    for i in range(-19,20):
        # Sample the lowest possible paddle envelope through a full revolution.
        u=.103*i
        low=cz-sqrt(millwright.RADIUS**2-u*u)
        for j in range(-3,4):
            px,py,_=weirfold.position(site,(x+u,y+.545*j/3.,0))
            distances.append(low-ground(px,py))
    edge,level=water(cx,cy)
    return dict(centre_m=[cx,cy,cz],water_level_m=level,
                immersion_m=level+millwright.RADIUS-cz,bank_margin_m=-edge,
                bed_clearance_m=min(distances))


def path_samples(paths):
    for name,radius,path in paths:
        for a,b in zip(path,path[1:]):
            n=max(1,ceil(hypot(a[0]-b[0],a[1]-b[1])*6.))
            for j in range(n+1):
                yield name,a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n,radius


def inspect(sites,water,ground,paths=()):
    samples=list(path_samples(paths))
    results={}
    for s in weirfold.validate(sites):
        variant=s["variant"]
        u,v=weirfold.FOOTPRINT[variant]
        points=[weirfold.position(s,(u*i/8,v*j/8,0.)) for i in range(-8,9) for j in range(-8,9)]
        grade=[ground(x,y)-z for x,y,z in points]
        dry=min(z-water(x,y)[1] for x,y,z in points)
        item=dict(kind=variant,grade_m=[min(grade),max(grade)],freeboard_m=dry)
        if variant in dwellings.HOMES:
            lane=entrance(s)
            item["threshold_step_approach_m"]=lane
            item["approach_grade_m"]=ground(*lane[-1][:2])-s["z"]
        if variant=="mill":
            item["wheel"]=wheel_race(s,water,ground)
        if paths:
            margin=float("inf")
            for name,x,y,radius in samples:
                dx,dy,_=rotate((x-s["x"],y-s["y"],0.),-s["yaw"])
                edge=max(abs(dx)-u,abs(dy)-v)-radius
                if edge<margin:
                    margin=edge
                    item.update(nearest_path=name,path_margin_m=edge)
        results[s["name"]]=item
    return results


def fittings(sites,ground,paths):
    """Conservative path clearance for every installed yard detail.

    Measure to the whole oriented rectangle of the mesh, including overhangs.
    Path samples are at most 1/6 m apart. Subtract another 1/12 m so gaps
    between samples cannot hide a clipping edge.
    """
    from Hamlet import dressing
    samples=list(path_samples(paths))
    if not samples:
        return []
    boxes={}
    for key,mesh in dressing.recipe().meshes.items():
        vertices={p for section in mesh.sections.values() for p in section.positions}
        boxes[key]=[(min(axis),max(axis)) for axis in zip(*vertices)]
    checked=[]
    for site,detail,origin in dressing.schedule(sites,ground):
        x,y,z=origin
        hand=millwright.hand(site)
        angle=site["yaw"]+hand*detail.yaw
        (x0,x1),(y0,y1),(z0,z1)=boxes[detail.key]
        margin=float("inf")
        for name,px,py,width in samples:
            u,v,_=rotate((px-x,py-y,0.),-angle)
            v*=hand
            gap=hypot(max(0.,x0-u,u-x1),max(0.,y0-v,v-y1))-width-1./12.
            if gap<margin:
                margin=gap
                nearest=name
        checked.append(dict(site=site["name"],detail=detail.key,base_m=list(origin),
                            height_m=[z+z0-site["z"],z+z1-site["z"]],
                            lane=nearest,minimum_gap_m=margin))
    return checked


def reach(water,x,y):
    # This is the spline current and the authored central depth. The actual
    # clearance at each bank still comes from terrain.ground under that point.
    station=water.channel(x,y)
    if station is None:
        return None
    return dict(name=station.name,stage_m=station.stage,channel_depth_m=station.depth,
                speed_mps=station.speed,velocity_mps=station.velocity)


def source_file():
    source=next((PROJECT/"Saved"/folder/"Aster.json" for folder in ("Vale","ValeWater")
                 if (PROJECT/"Saved"/folder/"Aster.json").is_file()),None)
    if not source:
        raise RuntimeError("Run Vale/Water/export_field.py or the regional assembly first")
    return source


def main():
    import basin
    from Water.field import HydroField
    from landform import Terrain
    from dataclasses import asdict
    paths=[(str(i),r,pts) for i,(r,pts) in enumerate(basin.TRAILS)]
    paths.extend((line,.98,[basin.NODES[k] for k in line.split()]) for line in basin.LINKS)
    source=source_file()
    water=HydroField.load(source)
    terrain=Terrain(water)
    sites=inspect(basin.SITES,water,terrain.ground,paths)
    flock=waterfowl.habitat(water,[dict(name="Mill",x=60,y=5,count=3,exclude=[(55.6,5.9,3.35)]),
                                  dict(name="Fen",x=-94,y=95,count=4)],terrain.ground)
    for s in sites.values():
        if "wheel" in s:
            wheel=s["wheel"]
            wheel["channel"]=reach(water,*wheel["centre_m"][:2])
    birds=[dict(asdict(p),channel=reach(water,p.x,p.y)) for p in flock]
    details=fittings(basin.SITES,terrain.ground,paths)
    data=dict(source=str(source.relative_to(PROJECT)),sites=sites,waterfowl=birds,details=details)
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/"Survey.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    concerns=[item["site"]+" "+item["detail"] for item in details if item["minimum_gap_m"]<0.]
    if details:
        clearance=min(item["minimum_gap_m"] for item in details)
        print(f"Checked {len(details)} household details, conservative clearance {clearance:.3f} m")
    for title,site in sites.items():
        low,high=site["grade_m"]
        path_gap=site.get("path_margin_m",1.)
        approach=site.get("approach_grade_m",0.)
        print(f"{title} grade {low:+.3f} to {high:+.3f}, approach {approach:+.3f}, path margin {path_gap:+.3f}")
        if low<-.44 or high>.14 or abs(approach)>.195 or path_gap<0:
            concerns.append(title)
        if "wheel" in site:
            wheel=site["wheel"]
            print("  wheel race",wheel)
            if wheel["bed_clearance_m"]<.05 or not .07<wheel["immersion_m"]<.5:
                concerns.append("wheel")
    moving=[p["channel"]["speed_mps"] for p in birds if p["channel"]]
    print(f"Found habitat for {len(flock)} of 7 mallards, {len(moving)} within a river "
          f"(maximum nominal channel speed {max(moving,default=0.):.2f} m/s)")
    if any(v>1.55 for v in moving):
        concerns.append("mallards near a fast channel")
    if concerns:
        raise RuntimeError(f"Investigate {concerns}")
    if len(flock)!=7:
        raise RuntimeError("Check recently changed banks before committing wildlife placement")


if __name__=="__main__":
    main()
