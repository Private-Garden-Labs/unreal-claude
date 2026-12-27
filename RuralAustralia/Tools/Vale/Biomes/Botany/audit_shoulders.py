"""Replay a trail survey and compare shoulder cover at the walking viewpoints."""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from math import cos, dist, floor, hypot, radians, sin
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes import contacts, pose_replay, support
from Biomes.Botany import audit_turf, audit_yard, shoulders, trail_plants as flora, turf, yard
from Biomes.Botany.survey_sward import geometry
import basin


ROOT = support.SAVED


@lru_cache(maxsize=9)
def model(kind,lod):
    return flora.model(kind,lod)


def cover(source,data,region,plan,rows):
    """Dry 20 cm cells with visible stems at least 3 cm above the ground."""
    stations={key:(x,y,yaw) for key,x,y,yaw,_ in basin.STOPS}
    terrain=region["height"]
    before, after = set(),set()
    zones={}
    probes=set()
    for key,(cx,cy,_) in stations.items():
        inner,outer=set(),set()
        for i in range(-40,40):
            for j in range(-40,40):
                cell=floor(cx*5)+i,floor(cy*5)+j
                x,y=((n+.5)/5. for n in cell)
                gap,plot=plan.routes(x,y)
                if 0.<gap<1.6 and plot>0. and region["water"](x,y)[0]>.0:
                    (inner if gap<.8 else outer).add(cell)
                    probes.add(cell)
        zones[key]=inner,outer
    near={(x//20+i,y//20+j) for x,y in probes for i in (-1,0,1) for j in (-1,0,1)}
    def tips(mesh,tf,cells):
        x,y,z=tf[:3]
        sx,sy,sz=tf[7:]
        _,axes,_=contacts.oriented(tf,mesh.bounds())
        for a,b,c in mesh.positions:
            if c<=1.:
                continue
            px=x+.01*(axes[0][0]*a*sx+axes[1][0]*b*sy+axes[2][0]*c*sz)
            py=y+.01*(axes[0][1]*a*sx+axes[1][1]*b*sy+axes[2][1]*c*sz)
            key=floor(px*5.),floor(py*5.)
            if key not in probes or key in cells:
                continue
            lift=100.*(z-terrain(px,py))+axes[0][2]*a*sx+axes[1][2]*b*sy+axes[2][2]*c*sz
            if lift>=3.:
                cells.add(key)
    for row in source["batches"]:
        if row["group"]!="biome" or row["layer"] not in ("grass","verge"):
            continue
        mesh=geometry(row["mesh"],0)
        for tf in support.instances(data,row):
            if (floor(tf[0]/4.),floor(tf[1]/4.)) in near:
                tips(mesh,tf,before)
    after.update(before)
    for row in rows:
        tips(model(row["kind"],0),(*row["p"],*row["q"],*row["scale"]),after)
    def count(band):
        n=len(band)
        return dict(cells=n,before=round(len(before & band)/max(1,n),4),
                    after=round(len(after & band)/max(1,n),4))
    summary={}
    for name,(cx,cy,yaw) in stations.items():
        # Conservative visibility estimate only, no occlusion or vertical clipping.
        tx,ty=cos(radians(yaw)),sin(radians(yaw))
        camera=cx-2.85*tx,cy-2.85*ty,terrain(cx,cy)+1.62
        seen,tris=0,0
        for row in rows:
            kind=row["kind"]
            x,y,z=row["p"]
            distance=dist(camera,row["p"])
            if distance>flora.DRAW[kind]*.01:
                continue
            dx,dy=x-camera[0],y-camera[1]
            depth=dx*tx+dy*ty
            if abs(dx*ty-dy*tx)>depth*1.35+.63:
                continue
            size=2.*(hypot(*flora.envelope(kind))+.08)*max(row["scale"])/max(.25,distance)
            _,a,b=flora.SCREENS[kind]
            lod=0 if size>=a else 1 if size>=b else 2
            seen+=1
            tris+=len(model(kind,lod).triangles)
        inner,outer=zones[name]
        summary[name]=dict(inner=count(inner),outer=count(outer),projected_instances=seen,projected_triangles=tris)
    return summary


def verify(region,plan,rows):
    terrain=region["height"]
    objects=shoulders._obstacles(plan)
    wheel=(ROOT.parent/"Vale"/"Inputs"/"T_AsterWear.tga").read_bytes()
    if len(wheel)!=18+2048*2048*4:
        raise ValueError("Check the high-resolution wheel mark survey")
    clearance,road,rims,doors=1.e6,1.e6,0.,0.
    pivots=set()
    highest=0.
    for row in rows:
        x,y,z=row["p"]
        kind=row["kind"]
        scale=row["scale"]
        span,across,top=flora.envelope(kind)
        radius=hypot(span*scale[0],across*scale[1])
        gap,plot=plan.routes(x,y)
        if z>terrain(x,y)-.008 or (x,y) in pivots or abs(row["gap_m"]-gap)>.001:
            raise ValueError(f"Unseated or duplicate plant at {x,y}")
        pivots.add((x,y))
        bank,level=region["water"](x,y)
        if (min(objects(x,y),plot,bank-.13)<radius+.08 or bank<.41
                or (bank<3. and terrain(x,y)<level+.34)):
            raise ValueError(f"Plant under a threshold or in open water at {x,y}")
        clearance=min(clearance,row["clearance_m"])
        highest=max(highest,top*scale[2])
        for a,b in ((0.,0.),(.08,0.),(-.08,0.),(0.,-.08),(0.,.08)):
            rut,_,door=audit_turf.plot(wheel,2048,8.*(x+a),8.*(y+b))
            rims=max(rims,rut)
            doors=max(doors,door)
        if gap-radius-.08-top*scale[2]>road:
            continue
        # Test all corners of each actual LOD's local bounds. The station
        # sampler separately guarantees a margin along curved segments.
        tf=(*row["p"],*row["q"],*scale)
        _,axes,_=contacts.oriented(tf,model(kind,0).bounds())
        for sx in (-span*scale[0],0.,span*scale[0]):
            for sy in (-across*scale[1],across*scale[1]):
                for sz in (-.02*scale[2],top*scale[2]):
                    u=x+axes[0][0]*sx+axes[1][0]*sy+axes[2][0]*sz
                    v=y+axes[0][1]*sx+axes[1][1]*sy+axes[2][1]*sz
                    road=min(road,plan.routes(u,v)[0]-.08)
    return dict(minimum_clearance_m=round(clearance,5),worst_corner_after_motion_m=round(road,5),
                max_wheel=round(rims,5),max_threshold=round(doors,5),peak_height_m=round(highest,4),
                wheel_sha256=sha256(wheel).hexdigest())


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--project",action="store_true",help="Forecast from a map before the shoulder pass")
    args=parser.parse_args()
    def read(name):
        return json.loads((ROOT/name).read_text(encoding="utf-8-sig"))
    src,data,grids=support.load(ROOT/"AsterSupport.json")
    support.verify_tiles(src,data)
    site=audit_yard.region(src,grids)
    wear=grids.get("wear")
    if not wear:
        from landform import Terrain
        world=Terrain(site["water"],seed=site["seed"])
        if world.ground.data!=grids["height"].data:
            raise ValueError("The region changed since this terrain survey")
        wear=world.wear
    site.update(bounds=src["bounds"],wear=wear,herb_space=grids["herb_space"],
                clearance=grids["clearance"],pastures=basin.PASTURES)
    site,plan=shoulders.prepare(site)
    roots=turf.stored(src,data,read("AsterPasture.json"),read("AsterYard.json"))
    rows=shoulders.sample(site,roots,plan)
    metrics=verify(site,plan,rows)
    if metrics["minimum_clearance_m"]<.007 or metrics["worst_corner_after_motion_m"]<-.001:
        raise ValueError(f"Track clearance failed {metrics}")
    if metrics["max_wheel"]>.015 or metrics["max_threshold"]>.015:
        raise ValueError(f"Shoulders cover wheel ruts or door approaches {metrics}")
    result=dict(sha256=src["sha256"],readback=not args.project,
                instances=len(rows),groups=len({shoulders.group_name(p) for p in rows}),
                species=dict(Counter(p["kind"] for p in rows)),measurements=metrics,
                coverage=cover(src,data,site,plan,rows))
    if not args.project:
        report=read("AsterShoulders.json")
        result["pose_sha256"]=pose_replay.verify(report,shoulders.fingerprint)
        if sorted(map(shoulders.fingerprint,rows))!=sorted(map(shoulders.fingerprint,report["placements"])):
            raise ValueError("The regenerated sprigs differ from the reopened stamp")
        result["replayed"]=report["groups"]
    name="AsterShoulderPreview" if args.project else "AsterShoulderCheck"
    (ROOT/(name+".json")).write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(name,result["species"],result["groups"],metrics)
    for place,coverage in result["coverage"].items():
        print(place,coverage["inner"],coverage["outer"],coverage["projected_triangles"])


if __name__=="__main__":
    main()
