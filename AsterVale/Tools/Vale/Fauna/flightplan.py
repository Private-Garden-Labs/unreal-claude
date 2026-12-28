"""Feeding beats for small insectivores. X north, dimensions in metres.

Each circuit runs past sheltered water carrying winged insects. Marks are the
centre of the shared airspace. Cruise speed, spread, wind, wingbeat, response
to nearby birds and flock availability are handled by the game. The editor
bakes a single real UE spline per route, never individual bird positions.
"""
import json
from collections import defaultdict
from math import ceil,dist,floor,hypot,sqrt
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import basin
from landform import OUT


ROUTES={
    # A run upstream over the shallows, clear of the arch, climbing out
    # towards the gable of Threadmill. The southern turn is above the ford.
    "Bell":(4,10.8,[
        (8,-6.8,9.37),(18,-4.32,10.14),(26,-1.13,13.07),(39,-1.16,15.92),
        (50,-1.6,17.1),(60,.04,19.5),(65,8.48,20.23),(61,18.42,19.97),
        (52,21.53,18.51),(41,22.94,17.37),(30,19.62,20.85),
        (18,16.3,25.17),(4,15.46,25.38),(-8,12.41,21.51),
        (-17,6.41,16.79),(-19.1,-3.08,13.16),(-13.61,-9.41,11.44),(-4,-9.22,10.01)]),
    # Between the old road and the jetty, on the western half of the Mere.
    "Mere":(3,10.1,[
        (-173,-37,8.62),(-186,-39,8.02),(-199,-37,6.46),(-211,-31,5.94),
        (-224,-31,7.44),(-235,-34,9.37),(-244,-30,11.43),(-248,-20,12.08),
        (-242,-9,10.63),(-223,-5,9.26),(-210,-9,9.64),(-190,-11,11.42),
        (-178,-8,13.76),(-162,-7,15.17),(-154,-19,13.56),(-159,-31,10.45)]),
    # A close turn over the reedbed, rising while the wings bank.
    "Snipe":(3,8.9,[
        (-92,84,7.58),(-104,82,8.44),(-113,90,10.55),(-109,101,11.56),
        (-100,109,9.74),(-91,108,8.65),(-86.9,102,7.31),(-86.1,93,6.98)])}


def samples(knots):
    """Catmull-Rom samples with UE's default automatic tangents."""
    for i,b in enumerate(knots):
        a,c,d=knots[i-1],knots[(i+1)%len(knots)],knots[(i+2)%len(knots)]
        count=ceil(4.5*dist(b,c))
        for j in range(count):
            u=j/count
            yield tuple(.5*(2*q+u*((r-p)+u*((2*p-5*q+4*r-s)+u*(-p+3*q-3*r+s))))
                        for p,q,r,s in zip(a,b,c,d))


def measure(points,speed):
    curve=list(points)
    peak=0.
    for i,p in enumerate(curve):
        a,b=curve[i-4],curve[(i+4)%len(curve)]
        ab,ap,bp=dist(a,b),dist(a,p),dist(b,p)
        half=.5*(ab+ap+bp)
        area=sqrt(max(0.,half*(half-ab)*(half-ap)*(half-bp)))
        peak=max(peak,4.*area/(ab*ap*bp))
    return dict(length=round(sum(dist(p,q) for p,q in zip(curve,curve[1:]+curve[:1])),3),
                max_g=round(peak*speed*speed/9.81,3),samples=len(curve))


def test_airspace(report=False):
    """Check air space against the actual saved transforms and scan extents."""
    from Biomes import support
    from Water.field import HydroField
    meta,buf,grids=support.load(support.SAVED/"AsterSupport.json")
    water=HydroField(**meta["water"])
    habitat=json.loads((support.SAVED/"AsterFlight.json").read_text())["placements"]
    nearby=defaultdict(list)
    paths={key:list(samples(route)) for key,(_,_,route) in ROUTES.items()}
    for key,pts in paths.items():
        for x,y,z in pts:
            nearby[(floor(x/5.),floor(y/5.))].append((key,(x,y,z)))
    occlusion={key:{} for key in ROUTES}
    for batch in meta["batches"]:
        if batch["layer"] not in ("conifer","canopy","sapling","shrub","flower","fallen",
                                  "rock","scrub","thicket","reed"):
            continue
        mesh=meta["meshes_cm"][batch["mesh"]]
        for tf in support.instances(buf,batch):
            if tf[0]<-300 or tf[0]>108 or tf[1]<-86 or tf[1]>148 or tf[2]>35:
                continue
            b=support.bounds(tf,mesh)
            for cell in support.cells(b,1.42):
                for key,pt in nearby.get(cell,()):
                    if b[2]>pt[2]+2.1 or b[5]<pt[2]-1.:
                        continue
                    delta=hypot(*(max(0.,b[j]-coord,coord-b[j+3]) for j,coord in enumerate(pt)))
                    if delta>1.3:
                        continue
                    ident=batch["mesh"].rsplit("/",1)[1]+"@"+str(tuple(round(f,1) for f in tf[:2]))
                    last=occlusion[key].get(ident)
                    if last is None or delta<last[0]:
                        occlusion[key][ident]=[round(delta,3),tuple(round(f,2) for f in pt),
                                              tuple(round(f,1) for f in b)]
    result={}
    for key,pts in paths.items():
        _,speed,_=ROUTES[key]
        ground=min((z-grids["height"](x,y),(x,y,z)) for x,y,z in pts)
        wet=min((z-water(x,y)[1],(x,y,z)) for x,y,z in pts if water(x,y)[0]<0)
        hosts=[(float(row["cm"][0])*.01,float(row["cm"][1])*.01) for row in habitat]
        insects=sum(any(dist(h,p[:2])<=14. for p in pts[::8]) for h in hosts)
        result[key]=dict(**measure(pts,speed),min_bed=round(ground[0],3),min_stage=round(wet[0],3),
                         insect_hosts=insects,bounds=occlusion[key])
        print(key,result[key])
    if report:
        (OUT/"Forage.json").write_text(json.dumps(result,indent=2))
    return result


def install(world,t,routes=ROUTES):
    import unreal as u
    from common import place,metres
    for name,(count,speed,points) in routes.items():
        a=place(u.ValeFlyway,points[0],"Foraging at "+name,
                tags=["Vale.Flyway."+name],folder="Flyways")
        a.set_editor_properties(dict(habitat=name,birds=count,cruise=speed*100.))
        guide=a.get_editor_property("guide")
        guide.modify()
        guide.set_spline_points([metres(p) for p in points],u.SplineCoordinateSpace.WORLD,False)
        guide.set_closed_loop(True,True)
        guide.update_spline()
    return inspect(world,t,routes)


def inspect(world,t,routes=ROUTES):
    import unreal as u
    result={}
    space=u.SplineCoordinateSpace.WORLD
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.ValeFlyway):
        if not a.actor_has_tag("Vale.Generated.Flyways"):
            continue
        name=str(a.get_editor_property("habitat"))
        assert name in routes and name not in result and a.actor_has_tag("Vale.Flyway."+name)
        count,speed,points=routes[name]
        assert a.get_editor_property("birds")==count
        assert abs(a.get_editor_property("cruise")-speed*100.)<.003
        guide=a.get_editor_property("guide")
        assert guide.is_closed_loop() and guide.get_number_of_spline_points()==len(points)
        def metres(v):
            return (v*.01).to_tuple()
        assert max(dist(metres(guide.get_location_at_spline_point(i,space)),p)
                   for i,p in enumerate(points))<.001
        actual=guide.get_spline_length()*.01
        survey=measure(samples(points),speed)
        assert abs(actual-survey["length"])<.18,(name,survey,actual)
        n=ceil(actual*3.)
        arc=[metres(guide.get_location_at_distance_along_spline(actual*100.*i/n,space)) for i in range(n)]
        gap=min(z-t.ground(x,y) for x,y,z in arc)
        wet=min(z-t.water(x,y)[1] for x,y,z in arc if t.water(x,y)[0]<0)
        assert gap>1.82 and wet>.91,(name,gap,wet)
        result[name]=dict(survey,birds=count,speed=speed,measured=round(actual,3),
                          min_bed=round(gap,3),min_stage=round(wet,3))
    assert set(result)==set(routes)
    return result


if __name__=="__main__":
    audit=test_airspace(True)
    for name,row in audit.items():
        assert not row["bounds"] and row["min_bed"]>1.82 and row["min_stage"]>.91, name
        assert row["insect_hosts"]>0 and row["max_g"]<2.1, name
