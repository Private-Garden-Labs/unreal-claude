"""Sample a proposed managed edge against the reopened PCG placement survey.

This is a portable check. It never writes to the map, the original reed
palette, or the inventory being checked. Distances are world metres.
"""
from pathlib import Path
from math import cos,sin,pi,dist,hypot,floor,ceil
from random import Random
from collections import defaultdict
from heapq import heappush,heappop
import sys
import argparse

if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import basin
from Biomes import support
from Biomes.Botany import plumes
from Water.field import HydroField
from Fauna import flightplan


SHORE=((-58.,4.),(-67.,9.),(-78.,23.),(-86.,36.),(-83.,51.),(-79.,63.))
PLOTS=((-83.11,67.82),(-81.79,67.88),(-80.46,68.14))
# Same order as the plot roots. The warden watches the central strip.
WORK=((-83.11,67.04),(-81.79,66.38),(-80.46,67.31))
PEG=(-81.91,67.34)
# Set the loom back from the diagonal home path. Keep the weaver's reach fixed.
STACK=(-13.10,-39.15)
WEAVER=(STACK[0]+1.99,STACK[1]+1.28)
RACK=(STACK[0]+2.68,STACK[1]+1.21)
GROWTH=9


def roots(index):
    rng=Random(341+index*175)
    x,y=PLOTS[index]
    for plant in range(GROWTH):
        a,b=divmod(plant,3)
        p=x+.306*(a-1)+rng.uniform(-.041,.041)
        q=y+.197*(b-1)+rng.uniform(-.036,.036)
        yield p,q,rng.uniform(-180.,180.),rng.uniform(.801,.966)


def bounds(boxes):
    return tuple(op(b[i] for b in boxes) for op,k in ((min,0),(max,3)) for i in range(k,k+3))


def gap(a,b):
    return sum(max(0.,a[i]-b[i+3],b[i]-a[i+3])**2 for i in range(3))**.5


def line(a,b):
    n=max(1,ceil(dist(a,b)*12.))
    for j in range(n+1):
        t=j/n
        yield tuple(x+(y-x)*t for x,y in zip(a,b))


def layout(g):
    def point(p):
        return *p,g(*p)
    return dict(shore=list(map(point,SHORE)),plots=list(map(point,PLOTS)),people=list(map(point,WORK)),
                peg=point(PEG),stack=point(STACK),weaver=point(WEAVER),
                plants=[[(x,y,g(x,y)-.015,yaw,scale) for x,y,yaw,scale in roots(i)] for i in range(3)])


def footprints(plan,meta):
    plots=[]
    for i,plants in enumerate(plan["plants"]):
        mesh=meta["meshes_cm"][plumes.path("B" if i==1 else "A")]
        points=[]
        for x,y,z,yaw,scale in plants:
            a=yaw*pi/360.
            points.append(support.bounds((x,y,z,0.,0.,sin(a),cos(a),scale,scale,scale),mesh))
        plots.append(bounds(points))
    x,y,z=plan["stack"]
    rack=(x+2.49,y-.311,z,x+2.91,y+2.76,z+1.50)
    frame=(x-1.94,y-.95,z,x+1.94,y+.81,z+2.46)
    peg=plan["peg"]
    mark=(*[a-v for a,v in zip(peg,(.16,.077,0.))],*[a+v for a,v in zip(peg,(.61,.54,1.55))])
    return plots+[mark,frame,rack]


def timing(g,plan):
    """Measure the existing graph and both spurs with the normal walk rates."""
    points={key:(x,y,basin.DECK.get(key,g(x,y))) for key,(x,y) in basin.NODES.items()}
    links=defaultdict(list)
    def arc(a,b):
        links[a].append(b)
        links[b].append(a)
    for a,b in basin.links(): arc(a,b)

    def distances(start):
        seen={}
        queue=[(0.,start)]
        while queue:
            cost,at=heappop(queue)
            if at in seen: continue
            seen[at]=cost
            for other in links[at]:
                if other not in seen:
                    heappush(queue,(cost+dist(points[at],points[other]),other))
        return seen

    original={key:distances(key) for key in points}
    previous="Shore"
    for i,here in enumerate(plan["shore"]):
        name=f"ToRushes{i}"
        points[name]=here
        arc(previous,name)
        previous=name
    for name,here in zip(("RushA","RushNest","RushB","RushFrame"),(*plan["people"],plan["weaver"])):
        points[name]=here
        arc("Fork" if name=="RushFrame" else previous,name)
    for node,values in original.items():
        updated=distances(node)
        if any(updated.get(target)!=n for target,n in values.items()):
            raise ValueError(f"Wetland path changed original travel from {node}")

    arrival=retreat=0.
    speeds={"RushA":1.32,"RushB":1.32,"RushNest":1.42}
    for name,speed in speeds.items():
        path=distances(name)
        # Allow either bank, and even an immediate start from the market.
        far=max(path[key] for key in ("Market","Field","Mill","Home0","Home2","Bank","Crossing","East"))
        arrival=max(arrival,far/speed)
        if name!="RushNest": retreat=max(retreat,path["RushFrame"]/speed)
    # Both slots are 180 seconds long. Leave time for turns around the bends.
    if max(arrival,retreat)>165.:
        raise ValueError(f"Crew may miss the cut or delivery. {arrival:.2f} out, {retreat:.2f} home.")
    return arrival,retreat


def inspect(index=None):
    meta,buf,grids=support.load(index or support.SAVED/"AsterSupport.json")
    g=grids["height"]
    water=HydroField(**meta["water"])
    plan=layout(g)
    plots=footprints(plan,meta)
    walk=timing(g,plan)
    route=(basin.NODES["Shore"],*SHORE)
    if not any(tuple(trail[1:8])==route for _,trail in basin.TRAILS):
        raise ValueError("The pedestrian trail from Shore has been relocated")
    segments=[*zip(route,route[1:]),*((route[-1],p) for p in WORK),(basin.NODES["Fork"],WEAVER)]
    paths=[(x,y,g(x,y)) for pair in segments for x,y in line(*pair)]
    # The complete range of the 2 cm river stage adjustment, plus the
    # published absolute sheltered-wave envelope nearest the planting.
    for stage in (0.,1.):
        rise=.02*floor((stage-.38)*30.+.5)+.16
        walkway=min(z-water(x,y)[1]-rise for x,y,z in paths)
        if walkway<.06:
            raise ValueError(f"Wet path at gauge {stage}, gap {walkway:.3f}m")
    stem=min(z-water(x,y)[1]-.38 for bed in plan["plants"] for x,y,z,_,_ in bed)
    if stem<.08:
        raise ValueError("A root would wash out")
    bins=defaultdict(list)
    for x,y,z in paths:
        bins[floor(x/5.),floor(y/5.)].append((x,y,z+.155,x,y,z+1.905))
    trail=[]
    crowns=[]
    bounds_m={}
    intrusion=[]
    density=0
    for row in meta["batches"]:
        layer=row["layer"]
        if layer not in ("canopy","conifer","sapling","shrub","fallen","scrub","thicket","reed","rock","scree"):
            continue
        model=meta["meshes_cm"][row["mesh"]]
        for tf in support.instances(buf,row):
            x,y,z=tf[:3]
            if x < -123. or x > 17. or y < -67. or y > 114.:
                continue
            if layer=="reed" and hypot(x+79.,y-73.)<18.:
                density+=1
            near=hypot(x+81.,y-68.)<12. or hypot(x+13.,y+40.)<12.
            box=support.bounds(tf,model)
            if box[5]-box[2]>.155:
                d=min((gap(box,visitor) for cell in support.cells(box,.41) for visitor in bins.get(cell,())),default=1.e6)
                if d<.405:
                    # Crown bounds can cover an entire county road. Treat an
                    # overhanging canopy separately from a trunk in the lane.
                    centre=min(hypot(x-p,y-q) for p,q,_ in paths)
                    if layer in ("canopy","conifer") and centre>3.1:
                        crowns.append((row["mesh"],round(centre,3)))
                    else:
                        trail.append((layer,round(d,3),[round(v,2) for v in box]))
            if near:
                for i,point in enumerate(plots):
                    d=gap(box,point)
                    if d<bounds_m.get((i,layer),1.e6): bounds_m[(i,layer)]=d
                    if d<.035:
                        intrusion.append((i,layer,[round(v,2) for v in box]))
    air=min(gap(box,(*pt,*pt)) for _,_,knots in flightplan.ROUTES.values()
            for pt in flightplan.samples(knots) for box in plots)
    return dict(covered=plots,closest=bounds_m,intrusion=intrusion,path=walkway,trail=trail,walk=walk,
                air=air,stem=stem,plants=density,layout=plan,overhanging=crowns)


def native(plan):
    """Emit the small, engine-independent table used by the game and QA."""
    def xyz(point):
        return "FVector("+",".join(f"{n*100.:.2f}" for n in point)+")"
    rows=["#pragma once","","// Generated by Hamlet/rush_plan.py from the saved terrain survey.",
          "// Units are Unreal centimetres. X is north. Keep the centre plot for marking.",
          "namespace ValeFen","{"]
    for key in ("shore","plots","people"):
        rows += [f"inline const FVector {key.capitalize()}[]={{"]
        rows += ["    "+xyz(p)+"," for p in plan[key]]
        rows += ["};"]
    for key in ("peg","stack","weaver"):
        rows += [f"inline const FVector {key.capitalize()}="+xyz(plan[key])+";"]
    rows += ["","struct FStem { FVector Foot; double Heading, Scale; };",
             f"inline const FStem Roots[3][{GROWTH}]={{"]
    for row in plan["plants"]:
        rows += ["    {"]
        for x,y,z,yaw,scale in row:
            rows += ["        {"+xyz((x,y,z))+f",{yaw:.3f},{scale:.4f}"+"},"]
        rows += ["    },"]
    rows += ["};","}",""]
    return "\n".join(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table",action="store_true",help="Print a C++ table after all checks pass")
    args=parser.parse_args()
    survey=inspect()
    if survey["intrusion"] or survey["trail"] or survey["air"]<3. or survey["plants"]<25:
        raise ValueError(f"Revise the route or plots. {survey['intrusion']} {survey['trail']}")
    if args.table:
        print(native(survey["layout"]),end="")
        return
    checked=Path(__file__).resolve().parents[3]/"Plugins/RuralExplorer/Source/RuralExplorer/Private/ValeResidentFenLayout.inl"
    if native(survey["layout"]).strip()!=checked.read_text(encoding="utf-8-sig").strip():
        raise ValueError("The installed route differs from the terrain inventory. Compare --table with "+str(checked))
    print(f"PASS. {survey['plants']} existing reeds in 18 m. "
          f"Worst trail and bed freeboard {survey['path']:.3f} m and {survey['stem']:.3f} m. "
          f"Swift centreline clearance {survey['air']:.2f} m.")
    print(f"Longest walk to the beds {survey['walk'][0]:.1f} s. Return to the rack {survey['walk'][1]:.1f} s.")
    for mesh,distance in survey["overhanging"]:
        print(f"Overhanging crown of {mesh.rsplit('/',1)[1]}, trunk {distance:.2f} m from path.")


if __name__=="__main__":
    main()
