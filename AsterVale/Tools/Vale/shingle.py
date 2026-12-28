"""Close-range shingle on the active shore, hollow ways and drip lines.

A compact addition to the PCG scree mask. The same scanned stones settle in
the ruts and bank. This pass needs centimetre placement and sloping surfaces,
so it uses the two landscape triangles in each 1 m cell directly.
"""
from collections import Counter
from math import atan, cos, degrees, floor, hypot, sin
from random import Random
from zlib import crc32
from Headwaters.reservations import free_gravel


def stream(t, name, x, y):
    # Local streams ensure adding a house cannot move gravel at another house.
    seed=crc32(f"{name}:{x:.2f},{y:.2f}".encode(),t.seed)
    return Random(seed)


def plane(h,x,y):
    i,j=floor(x),floor(y)
    u,v=x-i,y-j
    a,b,c,d=h(i,j),h(i+1,j),h(i,j+1),h(i+1,j+1)
    if abs(a+d-c-b)>.105:
        return None
    if u>=v:
        dx,dy=b-a,d-b
    else:
        dx,dy=d-c,c-a
    if dx*dx+dy*dy>.48:
        return None
    # Inset the pivot slightly. The centre of these source meshes is inside
    # each pebble, midway between their highest and lowest protrusions.
    return a+u*dx+v*dy,dx,dy


def cluster(t,rng,x,y,unit,reach,size,count):
    c,s=unit
    for _ in range(count):
        u,v=rng.gauss(0.,reach),rng.gauss(0.,reach*.41)
        px,py=x+u*c-v*s,y+u*s+v*c
        if max(abs(px),abs(py))>t.half-1:
            continue
        hit=plane(t.ground,px,py)
        if not hit:
            continue
        z,dx,dy=hit
        yaw=rng.uniform(-3.14,3.14)
        a,b=cos(yaw),sin(yaw)
        pitch=degrees(atan(dx*a+dy*b))
        roll=degrees(atan(dx*b-dy*a))
        k=rng.choice((2,6,9,11,13))
        scale=size*rng.uniform(.36,1.08)
        sizes=(scale,scale*rng.uniform(.8,1.18),scale*rng.uniform(.65,1.11))
        if free_gravel(t,px,py):
            yield f"SmallStonesPack_{k:02}",(px,py,z-.007*scale),degrees(yaw),pitch,roll,sizes


def shingle(t):
    for name,line in sorted(t.water.stations["rivers"].items()):
        # Glacial tributaries expose a coarser bed. Sort finer stones into
        # the cutback below the normal water level and between root flares.
        for a,b in zip(line,line[1:]):
            x,y,z,r,flow,depth=a
            dx,dy=b[0]-x,b[1]-y
            n=hypot(dx,dy)
            if n<.01 or max(abs(x),abs(y))>t.half-2.:
                continue
            c,s=dx/n,dy/n
            rng=stream(t,name,x,y)
            for sign in (-1,1):
                if rng.random()>.43:
                    continue
                q=sign*(r-rng.uniform(-.29,min(2.56,r)))
                p,w=x-q*s,y+q*c
                h=t.ground(p,w)-z
                if -.96<h<.27:
                    yield from cluster(t,rng,p,w,(c,s),.64,1.45+min(.77,.19*flow),rng.randint(5,16))


def yards(t):
    for x,y,c,s,a,b,z,kind in t.parcels.pads:
        rng=stream(t,kind,x,y)
        for side in (-1,1):
            for i in range(round(1.7*(a+b))):
                u,v=(rng.uniform(-a,a),(b+rng.uniform(-.23,.9))*side) if i%2 else (
                    (a+rng.uniform(-.32,1.26))*side,rng.uniform(-b,b))
                if u<0 and abs(v)<1.17:
                    continue
                px,py=x+c*u-s*v,y+s*u+c*v
                if abs(t.ground(px,py)-z)<.28:
                    yield from cluster(t,rng,px,py,(c,s),.37,1.4,rng.randint(3,10))
    for width,path,deck in t.paths:
        if deck:
            continue
        for a,b in zip(path,path[1:]):
            x,y,z=a
            dx,dy=b[0]-x,b[1]-y
            length=hypot(dx,dy)
            if length<.03:
                continue
            c,s=dx/length,dy/length
            rng=stream(t,"haul",x,y)
            rate=.42 if width>=1.25 else .27
            k=rng.expovariate(rate)
            while k<length:
                q=rng.uniform(.37,1.2)*width*rng.choice((-1,1))
                yield from cluster(t,rng,x+c*k-s*q,y+s*k+c*q,(c,s),.55,rng.uniform(.69,1.36),rng.randint(3,12))
                k+=rng.expovariate(rate)


def placements(t):
    yield from shingle(t)
    yield from yards(t)


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    t=Terrain(HydroField.load(OUT/"Aster.json"))
    bed=list(shingle(t))
    road=list(yards(t))
    current=bed+road
    assert len(set(current))==len(current) and list(placements(t))==current
    assert len(bed)>1000 and len(road)>1000
    print(len(bed),"shore,",len(road),"road and eaves",Counter(k for k,*_ in current))
