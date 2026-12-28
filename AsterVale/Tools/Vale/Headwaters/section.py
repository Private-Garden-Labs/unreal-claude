"""Audit physical support and clear apertures in a source composition.

All checks use the same metre-scale vertices as the editor's Nanite writer.
Repeat the clearance check against collision after cooking.
"""
from collections import Counter
from functools import lru_cache
from math import dist, sqrt
from . import gneiss,jumble


@lru_cache(maxsize=12)
def radius(key):
    """Lower bound on the centre-to-surface distance, before scaling.

    Project each triangle onto the unit vector through its centroid. All its
    interior points are at least as far out along that ray as the least of
    its projected corners. This also covers very oblique and chipped faces.
    """
    cache=gneiss.block(key).sections[gneiss.FINISH]
    pts=cache.positions
    bound=10.
    for i,j,k in cache.triangles:
        a,b,c=pts[i],pts[j],pts[k]
        x=a[0]+b[0]+c[0]
        y=a[1]+b[1]+c[1]
        z=a[2]+b[2]+c[2]
        bound=min(bound,min(x*a[0]+y*a[1]+z*a[2],x*b[0]+y*b[1]+z*b[2],
                            x*c[0]+y*c[1]+z*c[2])/sqrt(x*x+y*y+z*z))
    return bound


def inside(row,points):
    """A positive value certifies material overlap in metres."""
    u,v,w=row.p
    r=radius(row.key)
    (a,b,c),(d,e,f),(g,h,i)=(
        tuple(k/(s*s) for k in axis) for axis,s in zip(row.axes(),row.ext))
    best=1.e6
    for p,q,l in points:
        x,y,z=p-u,q-v,l-w
        best=min(best,(a*x+b*y+c*z)**2+(d*x+e*y+f*z)**2+(g*x+h*y+i*z)**2)
    return (r-sqrt(best))*min(row.ext)


def support(t,s,items,clouds):
    grounded={}
    joint={}
    for i,(piece,pts) in enumerate(zip(items,clouds)):
        base=max(t.ground(*s.xy(u,v))-w-s.origin[2] for u,v,w in pts)
        if base>.035:
            grounded[i]=base
    remaining=set(range(len(items)))-set(grounded)
    while remaining:
        ties={}
        for i in sorted(remaining):
            for j in sorted(set(grounded)|set(joint)):
                # Project a vertex into an ellipsoid strictly contained
                # by the neighbour, or inspect the reverse contact.
                if dist(items[i].p,items[j].p)>sum(items[i].ext)+max(items[j].ext):
                    continue
                inset=max(inside(items[j],clouds[i]),inside(items[i],clouds[j]))
                if inset>.031:
                    ties[i]=(j,inset)
                    break
        if not ties:
            break
        joint.update(ties)
        remaining-=set(ties)
    return grounded,joint,sorted(remaining)


def section(row,probe):
    """Find the furthest downstream triangle at each (v,h) in a throat."""
    pts=list(row.points())
    values={k:-100. for k in probe}
    for i,j,k in gneiss.block(row.key).sections[gneiss.FINISH].triangles:
        (x,a,b),(y,c,d),(z,e,f)=pts[i],pts[j],pts[k]
        lo,hi=min(a,c,e),max(a,c,e)
        down,up=min(b,d,f),max(b,d,f)
        c,d,e,f=c-a,d-b,e-a,f-b
        det=c*f-e*d
        if abs(det)<1.e-10:
            continue
        for p,q in probe:
            if not (lo<=p<=hi and down<=q<=up):
                continue
            r=((p-a)*f-(q-b)*e)/det
            t=((q-b)*c-(p-a)*d)/det
            if r>=-.00001 and t>=-.00001 and r+t<1.00001:
                values[p,q]=max(values[p,q],x*(1.-r-t)+y*r+z*t)
    return values


def throat(s,items):
    """The rear four rows vanish inside solid rock and at the break."""
    probe=[(i*s.width*.05,s.head+h) for i in range(-10,11) for h in (-.22,0.,.32)]
    front=section(items[0],probe)
    return min(front.values())-s.lip_u,max(front.values())-s.lip_u


def measure(t,s,rows,*,strict=True):
    # Every linked stone must overlap another supported piece in depth.
    # No graph component can float in air on the other side of a seam.
    clouds=[list(row.points())[::41] for row in rows]
    bed,joints,missing=support(t,s,rows,clouds)
    back=throat(s,rows)
    roof=min(z-max(0.,u)*s.grade for r in rows if r.role=="roof"
             for u,v,z in r.points() if abs(v)<2.95 and u>=.42)
    # Survey the dry approach. Below the sloping roof the walking corridor
    # follows the right bank. The character can also wade up the stream.
    verge=min(v for r in rows if r.role in ("buttress","foot","wall") and r.p[1]>0.
              for u,v,w in r.points() if 3.2<=u<=32. and .05<w-max(0.,u)*s.grade<2.66)
    if strict and (missing or back[0]<-.548 or back[1]>.005 or roof<2.88 or verge<2.81):
        raise ValueError(f"{s.name} remaining={missing} rear={back} roof={roof} verge={verge}")
    return dict(counts=dict(Counter(r.role for r in rows)),pieces=len(rows),grounded=len(bed),
                jointed=len(joints),unsupported=missing,least_ground_m=round(min(bed.values()),4),
                least_overlap_m=round(min([gap for j,gap in joints.values()]or [0.]),4),
                roof_above_grade_m=round(roof,3),right_bank_m=round(verge,3),
                back_at_lip_m=list(map(lambda x:round(x,3),back)))


def survey(t,strict=True):
    return {k:measure(t,s,jumble.layout(s),strict=strict) for k,s in jumble.springs.sockets(t).items()}
