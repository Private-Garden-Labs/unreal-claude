"""Write collision probes and a continuous walking itinerary for Development builds.

Each row describes a passage through a survey point in centimetres. The test
client uses normal player input and control rotation, with no route teleport.
"""
from collections import defaultdict
from heapq import heappop, heappush
from math import ceil,dist
from landform import OUT,Terrain
from Water.field import HydroField
import basin

ITINERARY=(1,4,2,8,4,5,3,6,3,7,1)


def probes(t):
    """Sample both endpoints, retaining the real footbridge rather than its bed."""
    for n,(width,points,deck) in enumerate(t.paths,1):
        for j,(a,b) in enumerate(zip(points,points[1:])):
            steps=max(1,ceil(dist(a[:2],b[:2])/.42))
            for i in range(0 if not j else 1,steps+1):
                x,y,z=(u+(v-u)*i/steps for u,v in zip(a,b))
                if not deck:
                    z=t.ground(x,y)
                elif x==38.:
                    z=9.58+.46*(1-((y+.6)/9.1)**2)
                yield n,x,y,z,width


def graph():
    # Include the stop locations between two controls and branch crossings.
    roads=[list(points) for width,points in basin.roads()]
    pins={tuple(p) for road in roads for p in road}
    pins.update((x,y) for _,x,y,*_ in basin.STOPS)
    edges=defaultdict(dict)
    for road in roads:
        for a,b in zip(road,road[1:]):
            d=dist(a,b)
            cut=sorted((dist(a,p),p) for p in pins if abs(dist(a,p)+dist(p,b)-d)<1e-5)
            for (_,p),(_,q) in zip(cut,cut[1:]):
                edges[p][q]=edges[q][p]=dist(p,q)
    return edges


def trace(edges,start,end):
    todo=[(0,start,[])]
    visited=set()
    while todo:
        cost,vertex,previous=heappop(todo)
        if vertex in visited:
            continue
        visited.add(vertex)
        if vertex==end:
            return [*previous,vertex]
        for target,weight in sorted(edges[vertex].items()):
            heappush(todo,(cost+weight,target,[*previous,vertex]))
    raise ValueError(f"No footpath between {start} and {end}")


def itinerary(order=ITINERARY, *, ford_closed=False):
    edges=graph()
    if ford_closed:
        # A submerged causeway is closed in both directions. Keep the two
        # approaches and let the existing footpath graph find the detour.
        ford=basin.NODES["Ford"]
        for neighbour in edges.pop(ford):
            del edges[neighbour][ford]
    stops={n:(x,y) for n,(_,x,y,_,_) in enumerate(basin.STOPS,1)}
    for a,b in zip(order,order[1:]):
        chain=trace(edges,stops[a],stops[b])
        for start,end in zip(chain,chain[1:]):
            steps=max(1,ceil(dist(start,end)/1.4))
            for i in range(1,steps+1):
                x,y=(u+(v-u)*i/steps for u,v in zip(start,end))
                yield b if end==stops[b] and i==steps else 0,x,y


def pilgrim(t):
    """From the real spawn, over Greywood, across the log and up to the spring."""
    from Headwaters import pilgrim as walk
    visits=list(itinerary((1,5)))
    route=walk.approaches(t)
    ledge=[route[1][-1],*walk.ledge(t)]
    for line,labels in ((route[0],{4:2,len(route[0])-1:3}),(route[1],{1:4}),
                       (ledge,{len(ledge)//2:6,len(ledge)-32:7,len(ledge)-10:8,len(ledge)-1:1})):
        for j,(a,b) in enumerate(zip(line,line[1:]),1):
            n=max(1,ceil(dist(a,b)/1.1))
            for i in range(1,n+1):
                x,y,z=(u+(v-u)*i/n for u,v in zip(a,b))
                visits.append((labels.get(j,0) if i==n else 0,x,y))
    assert tuple(stop for stop,_,_ in visits if stop)==(5,2,3,4,6,7,8,1)
    return visits,ledge


def high_water(brook):
    """Keep the original spring walk from Greywood onwards, including all eight stops."""
    detour=list(itinerary((1,5),ford_closed=True))
    if not any(dist((x,y),basin.NODES["Crown"])<.01 for _,x,y in detour):
        raise ValueError("The flood route must cross Bell Bridge")
    first=next(i for i,v in enumerate(brook) if v[0]==5)
    if detour[-1]!=brook[first]:
        raise ValueError("The flood detour must rejoin the regular walk at Greywood")
    return detour[:-1]+brook[first:]


def export(path,checks,visits):
    total=sum(dist(a[1:],b[1:]) for a,b in zip(visits,visits[1:]))
    with path.with_suffix(".tmp").open("w",encoding="ascii") as f:
        f.write("group,x,y,z,width\n")
        for group,x,y,z,width in checks:
            f.write(f"{group},{100*x:.2f},{100*y:.2f},{100*z:.2f},{100*width:.0f}\n")
        for stop,x,y in visits:
            f.write(f"{-1-stop},{100*x:.2f},{100*y:.2f},0,0\n")
    path.with_suffix(".tmp").replace(path)
    return f"{path.stem}, {len(checks)} floor checks, {len(set(c[0] for c in checks))} routes, {total:.1f} m field walk"


def write(t):
    from types import SimpleNamespace
    checks=list(probes(t))
    visits=list(itinerary())
    assert tuple(stop for stop,_,_ in visits if stop)==ITINERARY[1:]
    brook,ledge=pilgrim(t)
    high=high_water(brook)
    extra=list(probes(SimpleNamespace(paths=[(.54,ledge,False)],ground=t.ground)))
    first=len(t.paths)-1
    survey=[row for row in checks if row[0]>=first]
    survey.extend((len(t.paths)+1,*r[1:]) for r in extra)
    return "\n".join((export(OUT/"Walks.csv",checks,visits),
                      export(OUT/"Greywash.csv",survey,brook),
                      export(OUT/"GreywashHigh.csv",survey,high)))


if __name__=="__main__":
    print(write(Terrain(HydroField.load(OUT/"Aster.json"))))
