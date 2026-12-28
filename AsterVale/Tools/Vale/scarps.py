"""Broken rock faces along surveyed river walls and harder bands above the valley.

A strike angle follows the contour. Positive local Y climbs the bank. The
heightfield owns the silhouette and the scanned joints add real relief along it.
All dimensions are metres. This pass reads the same water stations and route
reservation as the biomes. It never writes a new water or terrain surface.
"""
from collections import Counter
from math import atan, atan2, ceil, cos, degrees, hypot, radians, sin
from random import Random

from bedding import basis, offsets
import basin
import strata

SHEET="MassiveTundraRockFormation_02"
FACES=("HugeNordicCoastalCliff_01","HugeNordicCoastalCliff_02","MassiveNordicCoastalCliff_01")
KNEES=("NordicBoulder_01","NordicBoulder_02","TundraMossyBoulder_01")
# Names resolve against the same Epic Water station survey as outcrops.attach.
RIVERS=basin.INCISED


def cross(x,y,strike,along,up):
    a,b=cos(strike),sin(strike)
    return x+a*along-b*up,y+b*along+a*up


def projected(row):
    """Conservative horizontal and vertical radii of the transformed scan."""
    key,_,yaw,p,r,sc=row
    dims=strata.PROFILE[key]
    u,v,w=basis(yaw,p,r)
    width,depth,height=(a*b for a,b in zip(sc,dims))
    # Scan origin sits on the trimmed end. Use its actual bottom-to-top range.
    limits=[(d,e,f) for d in (-width,width) for e in (-depth,depth)
            for f in (-.36*sc[2],height+.04*sc[2])]
    return [(u[0]*i+v[0]*j+w[0]*k,u[1]*i+v[1]*j+w[1]*k,
             u[2]*i+v[2]*j+w[2]*k) for i,j,k in limits]


def acceptable(t,row):
    corners=projected(row)
    x,y,z=row[1]
    radius=max(hypot(a,b) for a,b,_ in corners)
    if max(abs(x),abs(y))+radius>t.half-1. or t.space(x,y)<radius+1.4:
        return False
    # In a narrow gorge part of a vertical scan can be directly above water.
    # Require either a dry footprint or a clear span above the highest bank.
    d,level=t.water(x,y)
    if d>radius+1.6:
        return True
    lower=z+min(o[2] for o in corners)
    if d<2.8 or lower<level+5.4:
        return False
    return all(lower>t.water(x+a,y+b)[1]+3.6 for a,b,_ in corners)


def dip(t,rng,name,x,y,width,depth,relief):
    """Push the cut plane into the face along its normal, retaining strata.

    Lowering by the vertical error alone buries a whole tooth on very steep
    faces and exaggerates relief on others. Project the height error onto
    the local normal, then check the full base after every move.
    """
    g=t.ground
    strike,grade=strata.bearings(t,x,y,max(1.05,min(3.9,.61*width)))
    if grade<.18:
        return None
    scale=tuple(value/base for value,base in zip((width,depth,relief),strata.PROFILE[name]))
    reverse=rng.choice((-1,1))
    yaw=degrees(strike)+(180. if reverse<0 else 0.)+rng.uniform(-5.,5.)
    pitch=rng.uniform(-6.,6.)
    roll=reverse*(-min(81.,degrees(atan(grade)))+rng.uniform(-5.,5.))
    _,_,w=basis(yaw,pitch,roll)
    plunge=max(.21,relief*rng.uniform(.28,.50))
    z=g(x,y)
    padding=min(.31,.1+.021*width)
    for it in range(6):
        origin=(x-w[0]*plunge,y-w[1]*plunge,z-w[2]*plunge)
        row=(name,origin,yaw,pitch,roll,scale)
        worst=max(offsets(g,row,strata.PROFILE,step=.39 if grade>2. else .86 if it==0 else .6))
        if worst<=-padding:
            if plunge>.81*relief or not acceptable(t,row):
                return None
            return row
        plunge+=max(.1,(worst+padding*1.6)*max(.18,w[2]))
        if plunge>.81*relief:
            return None
    return None


def broken(t,source):
    """Replace a broad, straight-edged bench with independent fault blocks."""
    name,(x,y,z),yaw,p,r,(sx,sy,sz)=source
    axis,grade=strata.bearings(t,x,y)
    if name!=SHEET or grade<.31:
        yield source
        return
    rng=Random(t.seed+round(x*1283)+round(y*1887))
    run=sx*13.
    # The upper row cuts down to a staggered transition into the scree.
    # Each small group has a private stream to preserve adjacent placements.
    for j in range(3):
        q=(-.64,.01,.59)[j]+rng.uniform(-.13,.13)
        u,v=cross(x,y,axis,q*run,rng.uniform(-.15,.18)*run)
        w=run*rng.uniform(.32,.54)
        row=dip(t,rng,rng.choice(FACES[:2]),u,v,w,w*rng.uniform(.46,.90),
                min(w*1.42,sz*rng.uniform(4.5,8.5)))
        if row:
            yield row
        for _ in range(rng.randint(1,3)):
            u,v=cross(x,y,axis,q*run+rng.uniform(-.76,.76)*w,-w*rng.uniform(.45,1.3))
            a=w*rng.uniform(.31,.67)
            row=dip(t,rng,rng.choice(KNEES),u,v,a,a*rng.uniform(.71,1.2),a*rng.uniform(.65,1.26))
            if row:
                yield row


def split(t,rows):
    for row in rows:
        if row[0]==SHEET:
            yield from broken(t,row)
        else:
            yield row


def gorge(t,river):
    """Split the banks into columns where erosion has cut a deep channel.

    Sample actual stream normals. Step by measured relief so a high headwall
    receives several interleaved rows, with space for exposed soil and gullies
    between clusters. A low meadow bank receives no stone from this rule.
    """
    line=t.water.stations["rivers"]["River_"+river]
    salt=t.seed+sum((ord(c)+37)*(i+217) for i,c in enumerate(river))
    for sign in (-1,1):
        next_station=0.
        distance=0.
        for j,(x,y,level,half,*_) in enumerate(line):
            if j:
                distance+=hypot(x-line[j-1][0],y-line[j-1][1])
            if distance<next_station:
                continue
            rng=Random(salt+j*1987+sign*733)
            before,after=line[max(0,j-4)],line[min(len(line)-1,j+4)]
            strike=atan2(after[1]-before[1],after[0]-before[0])
            lip=rng.uniform(14.5,20.8)
            u,v=cross(x,y,strike,0.,sign*(half+lip))
            rise=t.ground(u,v)-level
            if rise<17.5:
                next_station=distance+5.
                continue
            span=min(11.6,max(5.,rise*.158))*rng.uniform(.75,1.35)
            next_station=distance+span*rng.uniform(.78,1.59)
            if rng.random()<.074:
                continue
            # Keep erosion cracks running down the face. The strike changes
            # at each column and each piece is independently fitted to bedrock.
            heights=[0.]+[t.ground(*cross(x,y,strike,0.,sign*(half+d)))-level
                           for d in range(1,ceil(lip)+1)]
            cursor=rng.uniform(3.9,min(9.8,rise*.46))
            drift=rng.uniform(-.13,.13)
            while cursor<rise+1.:
                d=next((k for k,h in enumerate(heights) if h>=cursor),len(heights)-1)
                fraction=(cursor-heights[d-1])/max(.01,heights[d]-heights[d-1])
                along=drift*(cursor-.45*rise)+rng.uniform(-.21,.21)*span
                u,v=cross(x,y,strike,along,sign*(half+d-1+min(1.,fraction)))
                grade=strata.bearings(t,u,v,2.)[1]
                width=span*rng.uniform(.67,1.1)
                depth=width*rng.uniform(.58,1.37)
                relief=min(8.7,width*rng.uniform(.43,.92))
                cursor+=depth*rng.uniform(1.,1.61)
                if grade<1.01:
                    continue
                name=rng.choices(FACES,(.34,.27,.39))[0]
                for shrink in (1.,.68,.46):
                    row=dip(t,rng,name,u,v,width*shrink,depth*shrink,relief*shrink)
                    if row is not None:
                        yield row
                        break
                for _ in range(rng.randint(0,3)):
                    du,dv=cross(u,v,strike,rng.uniform(-1.04,1.04)*width,
                                -sign*rng.uniform(.43,1.38)*depth/hypot(1.,grade))
                    size=width*rng.uniform(.17,.48)
                    knee=dip(t,rng,rng.choice(KNEES),du,dv,size,size*rng.uniform(.72,1.53),
                             size*rng.uniform(.88,1.38))
                    if knee:
                        yield knee


def cuttings(t):
    """Broken granite in exposed uphill cuts on graded mountain trails.

    Never place an instance into the walking corridor. A reserve beyond
    each complete projected footprint leaves the herbaceous verge intact.
    """
    for index,(width,line,deck) in enumerate(t.paths):
        if deck or max(p[2] for p in line)<23.:
            continue
        rng=Random(t.seed+775*index+12063)
        remain=rng.uniform(-1.9,1.9)
        for a,b in zip(line,line[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=hypot(dx,dy)
            if length<.01:
                continue
            strike=atan2(dy,dx)
            while remain<length:
                station=max(0.,remain)
                remain+=rng.uniform(1.7,4.7)
                for sign in (-1,1):
                    x,y=cross(*a[:2],strike,station,sign*(width+4.22))
                    grade=(t.ground(x,y)-(a[2]+station/length*(b[2]-a[2])))/4.22
                    if grade<.38 or rng.random()>.87:
                        continue
                    # Most exposures stop just above the path. On a tall
                    # cut, leave one higher tooth keyed into the same band.
                    for j in range(2+rng.randint(0,4)):
                        along=station+rng.uniform(-1.57,1.57)
                        spread=rng.uniform(1.87,4.56) if j else rng.uniform(4.5,6.65)
                        u,v=cross(*a[:2],strike,along,sign*(width+spread))
                        w=spread*rng.uniform(.135,.335)
                        if strata.bearings(t,u,v,1.)[1]<.59:
                            continue
                        key=rng.choice(KNEES+("MossyRockFace_01",))
                        row=dip(t,rng,key,u,v,w,w*rng.uniform(.46,.93),w*rng.uniform(.38,.95))
                        if row:
                            yield row
            remain-=length


def buttress(t,crest):
    """Battered shoulder at the foot of a detached tor. Lower blocks key
    into valley scree, taller members connect the crown to the uphill spur.
    The crest station and strike are measured at the assembly anchor.
    """
    cx,cy,strike,scale=crest
    seed=t.seed+int(cx*4051)+int(cy*3241)
    for j,(along,up,width,depth,relief) in enumerate((
            (-18.,5.,6.1,3.8,9.3),(-11.,4.,5.3,4.3,15.2),(-6.,1.,4.7,5.3,20.8),
            (-3.,5.,6.1,5.4,23.2),(3.,8.,8.3,6.9,25.1),(8.,5.2,6.2,4.4,15.3),
            (12.,3.,5.4,4.3,8.7),(15.,7.,6.1,5.2,9.4),
            (-11.,-2.,4.6,4.8,10.7),(-5.4,-5.,4.3,3.4,11.9),(1.,-5.,4.1,3.2,8.7),
            (7.,-4.,4.7,4.,9.2),(-16.,-7.,3.8,3.3,6.8),(-20.,-4.,2.8,2.1,4.2))):
        rng=Random(seed+431*j)
        x,y=cross(cx,cy,radians(strike),along*scale,up*scale)
        yaw=strike+rng.uniform(-29.,22.)
        name=rng.choice(FACES[:2] if width<5.4 else FACES)
        dims=strata.PROFILE[name]
        sc=tuple(scale*q/v for q,v in zip((width,depth,relief),dims))
        origin=(x,y,t.ground(x,y)-relief*scale*rng.uniform(.23,.36))
        source=name,origin,yaw,rng.uniform(-13.,-2.),rng.uniform(-8.,7.),sc
        from bedding import seat
        row=seat(t.ground,source,strata.PROFILE)
        if acceptable(t,row):
            yield row
        # Finer material slumps down around each member, breaking the base.
        for _ in range(8):
            u,v=cross(x,y,radians(strike),rng.gauss(0.,width*.85)*scale,-rng.uniform(.4,1.95)*depth*scale)
            a=rng.uniform(.34,2.56)*scale
            stone=dip(t,rng,rng.choice(KNEES),u,v,a,a*rng.uniform(.51,.91),a*rng.uniform(.69,1.5))
            if stone:
                yield stone


# Exposures are keyed to the same named composition, not a second placement.
def tor_foot(t):
    from outcrops import SLOPES
    for tag,_,x,y,_,_,scale in SLOPES:
        if tag=="Sentry":
            yield from buttress(t,(x,y,51.,scale/1.31))


def walls(t,rivers=RIVERS):
    for river in rivers:
        yield from gorge(t,river)
    yield from cuttings(t)
    yield from tor_foot(t)


def study(t):
    from landform import OUT
    import json
    from hashlib import sha256
    result={}
    originals=[r for b in strata.BANDS for r in strata.fault(t,b,split_faces=False) if r[0]==SHEET]
    untouched=sum(strata.bearings(t,*r[1][:2])[1]<.31 for r in originals)
    result["benches"]=dict(original=len(originals),retained=untouched,
                           divided=len(originals)-untouched)
    def ledges():
        return (q for r in originals for q in broken(t,r) if q[0]!=SHEET)
    tests=[("faults",ledges),("roads",lambda:cuttings(t)),("tor",lambda:tor_foot(t))]
    for name,make in tests+[(r,lambda r=r:gorge(t,r)) for r in RIVERS]:
        poses=list(make())
        assert len(set(poses))==len(poses) and poses==list(make())
        assert all(acceptable(t,p) for p in poses)
        heights=[max(offsets(t.ground,row,strata.PROFILE,.29)) for row in poses]
        water_gap=min(t.water(*row[1][:2])[0] for row in poses)
        route_gap=min(t.space(*row[1][:2])-max(hypot(a,b) for a,b,_ in projected(row)) for row in poses)
        assert max(heights)<.05, (name,max(heights),poses[heights.index(max(heights))])
        result[name]=dict(instances=len(poses),worst_base_m=round(max(heights),4),
                          min_pivot_bank_m=round(water_gap,4),min_path_m=round(route_gap,4),
                          meshes=dict(Counter(r[0] for r in poses)),
                          digest=sha256(json.dumps(poses).encode()).hexdigest())
    (OUT/"Scarps.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=1))


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    study(Terrain(HydroField.load(OUT/"Aster.json")))
