"""Closed, reusable blocks of jointed stone for a talus cave.

Generate radial samples on a welded cube, clipped against intersecting joints.
Each boulder has real facets on every side, even when viewed from the stream
under it. The material uses the cleavages, stains and macro detail baked here.
"""
from functools import lru_cache
from math import sin, tau
from random import Random

from Hamlet.joinery import Design, add, sub, mul, unit, dot, cross
from landform import Noise, ramp

ROOT="/Game/Vale/Headwaters/"
STONE="M_BandedGneiss"
KEYS=("Mullion","Spall","Hew","Crow","Keel","Platter","Wedge","Spur")
FINISH="banded"
RESOLUTION=(48,44,40,44,46,48,38,38)


def path(name):
    if name not in KEYS:
        raise KeyError(name)
    return ROOT+"SM_Cleft_"+name


def fractures(rng,tag):
    """Pairs of cross joints, oblique end breaks and truncated corners."""
    planes=[]
    for a in range(3):
        for sign in (-1,1):
            # Centre the pieces about the origin. A nominal unit of scale
            # represents one metre of half extent along the chosen axis.
            n=[rng.uniform(-.135,.135) for _ in range(3)]
            n[a]=sign
            planes.append(mul(n,1./rng.uniform(.91,1.04)))
    for i in range(3):
        for j in range(i+1,3):
            for a,b in ((1,1),(-1,1),(1,-1),(-1,-1)):
                n=[rng.uniform(-.2,.2) for _ in range(3)]
                n[i],n[j]=a,b*rng.uniform(.64,1.26)
                planes.append(mul(unit(n),1./rng.uniform(1.055,1.35)))
    for _ in range(7):
        n=unit(tuple(rng.choice((1,-1))*rng.uniform(.61,1.32) for _ in range(3)))
        planes.append(mul(n,1./rng.uniform(1.19,1.41)))
    # Larger fractures give each stone its particular hand and lean.
    normal,d=(((1.,-.51,-.82),.866),((.63,1.,.51),.83),
                     ((.46,.11,1.),.826),((-1.,.61,.46),.90),
                     ((.74,-.08,-1.),.867),((-.85,-.56,.81),.913),
                     ((.37,1.,-.94),.766),((-.44,-1.,-.32),.866))[tag]
    planes.append(mul(unit(normal),1./d))
    return planes


def cleat(f,r,planes):
    # Radial scale factor means exactly coincident positions along seams
    # and no self-intersections, even where an end is badly weathered.
    x,y,z=r
    frac=1./max(x*u+y*v+z*w for u,v,w in planes)
    x,y,z=x*frac,y*frac,z*frac
    schist=.11*x+.037*y+z
    broad=f(1.31*x+.59*z,1.08*y-.21*z+5.)
    flake=f(4.5*x-2.61*y+11.7,8.4*schist+.36*broad)
    grain=f(13.71*x+2.42*y+13.*z+1.,17.9*y-8.28*z-5.)
    bed=schist+.047*broad+.009*grain
    bands=f(bed*12.-.12*flake,bed*21.+5.)
    s=abs(f(x*3.1+y*.64+.24*flake,y*2.7-z*.58+.035*grain))
    rift=ramp(.105,.012,s)*ramp(-.64,.27,broad)
    fissure=ramp(.24,-.56,bands)*(.48+.52*abs(flake))
    edge=ramp(.07,.41,abs(x*y*z))
    inset=.949+.053*broad+.024*flake+.009*grain-.057*rift-.041*fissure-.018*edge
    seam=ramp(.06,.0,abs(sin(tau*(2.27*bed+.019*flake))))*ramp(-.31,.28,grain)
    colour=(.51+.24*broad+.21*flake,.16+.52*fissure+.27*rift,
            .095+.73*seam, .48+.26*grain-.13*edge+.08*bands)
    return (x*inset,y*inset,z*inset),colour


@lru_cache(maxsize=10)
def block(key,res=0):
    tag=KEYS.index(key)
    steps=res or RESOLUTION[tag]
    rng=Random(3119281+tag*883)
    f=Noise(1731+tag*2673)
    planes=fractures(rng,tag)
    model=Design("Fault",901).mesh(key,True)
    surface=model.sections[FINISH]
    # The per-face UVs need distinct indices. Accumulate normal contributions
    # using the shared integer lattice key and split sharp changes afterward.
    nodes={}
    indices=[]
    sums={}
    for axis in range(3):
        for sign in (-1,1):
            i=(axis+1)%3
            j=(axis+2)%3
            first=len(indices)
            for b in range(steps+1):
                for a in range(steps+1):
                    q=[0,0,0]
                    q[axis],q[i],q[j]=sign*steps,2*a-steps,sign*(2*b-steps)
                    k=tuple(q)
                    if k not in nodes:
                        nodes[k]=cleat(f,mul(k,1./steps),planes)
                        sums[k]=(0.,0.,0.)
                    point,pigment=nodes[k]
                    indices.append(k)
                    surface.positions.append(point)
                    surface.uv.append((a/steps,1.-b/steps))
                    surface.colours.append(pigment)
                    if a==0 or b==0:
                        continue
                    d=first+b*(steps+1)+a
                    c,v,u=d-1,d-steps-1,d-steps-2
                    tris=((u,d,v),(u,c,d)) if (a+b)&1 else ((u,c,v),(v,c,d))
                    for tri in tris:
                        l,m,n=(surface.positions[idx] for idx in tri)
                        normal=cross(sub(n,l),sub(m,l))
                        if dot(normal,l)<=0.:
                            raise ValueError(f"Inverted facet on {key}")
                        for idx in tri:
                            sums[indices[idx]]=add(sums[indices[idx]],normal)
                        surface.triangles.append(tri)
    surface.normals=[unit(sums[k]) for k in indices]
    # Make the largest positive / negative projection one metre per axis.
    span=tuple(max(abs(v[k]) for v in surface.positions) for k in range(3))
    surface.positions=[tuple(q[i]/span[i] for i in range(3)) for q in surface.positions]
    surface.normals=[unit(tuple(q[i]*span[i] for i in range(3))) for q in surface.normals]
    return model


def survey(key):
    """Verify all 12 edge seams, positive volume and triangle orientation."""
    from collections import Counter
    surface=block(key).sections[FINISH]
    edges=Counter()
    volume=0.
    for t in surface.triangles:
        a,b,c=(surface.positions[k] for k in t)
        n=cross(sub(c,a),sub(b,a))
        assert dot(n,a)>1.e-6
        volume+=dot(n,a)/6.
        for start,end in ((a,b),(b,c),(c,a)):
            edges[start,end]+=1
    assert all(t==1 and edges[b,a]==1 for (a,b),t in edges.items())
    assert len(set(surface.positions))==6*RESOLUTION[KEYS.index(key)]**2+2
    assert all(0<=v<=1 for colour in surface.colours for v in colour)
    assert 2.<volume<8.
    return dict(shape=key,triangles=len(surface.triangles),
                bounds=[(min(q[i] for q in surface.positions),max(q[i] for q in surface.positions)) for i in range(3)],
                unit_m3=round(volume,4))
