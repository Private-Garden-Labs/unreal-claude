"""Broken low foliage between the track and its existing PCG verge.

Seeds follow surveyed stations on each bank of a road. Neighbouring road
segments, the graded tread, real PCG roots and the landscape under each
small plant decide which shoots survive. No road or PCG instance is moved.
"""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from math import atan2, cos, floor, hypot, sin, tau
from random import Random

from . import trail_plants as flora
from .forms import on_slope
from .. import margins
from ..habitat import ramp, saturate
from ..inventory import POINT


TAG = "ValeShoulder."
MESHES = flora.MESHES
DRAW = flora.DRAW


def _spans(paths,seed):
    """Space shoots by length along the entire polyline, on both sides."""
    for radius, controls, bridge in paths:
        if bridge:
            continue
        route = tuple((round(p[0]*1000),round(p[1]*1000)) for p in controls)
        key = sha256(str((seed,round(radius*1000),route)).encode()).digest()
        for side in (-1.,1.):
            stream = Random(int.from_bytes(key[:8],"big")+int(side))
            start = 0.
            slot = stream.uniform(.04,.31)
            for a,b in zip(controls,controls[1:]):
                dx,dy = b[0]-a[0],b[1]-a[1]
                span = hypot(dx,dy)
                if span<.001:
                    continue
                tx,ty = dx/span,dy/span
                angle = atan2(ty,tx)
                while slot<start+span:
                    x = a[0]+(slot-start)*tx-side*radius*ty
                    y = a[1]+(slot-start)*ty+side*radius*tx
                    yield x,y,tx,ty,side,angle,stream.getrandbits(64),False
                    slot += stream.uniform(.115,.239)
                start += span


def _rims(region):
    """Follow openings that reserve a view for people yet permit low herbs."""
    soft=region.get("herb_space")
    hard=region.get("structural_space",region.get("clearance"))
    if not soft or not hard:
        return
    for cx,cy in region.get("viewpoints",()):
        if hard(cx,cy)>-3.:
            continue
        key=str((region["seed"],round(cx*1000),round(cy*1000),"rim")).encode()
        stream=Random(int.from_bytes(sha256(key).digest()[:8],"big"))
        for i in range(-19,19):
            for j in range(-19,19):
                x,y=cx+(i+stream.random())*.352,cy+(j+stream.random())*.352
                entry=stream.getrandbits(64)
                if hard(x,y)>.29 or soft(x,y)<.4:
                    continue
                angle=atan2(y-cy,x-cx)+tau*.25
                tx,ty=cos(angle),sin(angle)
                yield x,y,tx,ty,-1.,angle,entry,True


def _competitors(roots, spans):
    """Fit the low layer to existing grasses and creeping yard plants."""
    sites=set()
    for x,y,*_ in spans:
        i,j=floor(x/2.),floor(y/2.)
        sites.update((a,b) for a in range(i-1,i+2) for b in range(j-1,j+2))
    radius = dict(grass=.73,flower=.37,verge=.32,regrowth=.21,yard=.22)
    planted=defaultdict(list)
    for kind,packed in roots:
        if kind not in radius:
            continue
        x,y,_,_,_,_,_,u,v,_=POINT.unpack(packed)
        if (x//2000,y//2000) in sites:
            planted[x//1000,y//1000].append((x*.001,y*.001,radius[kind]*max(abs(u),abs(v))*.0001))
    def cover(x,y):
        i,j=floor(x),floor(y)
        best=0.
        for a in (i-1,i,i+1):
            for b in (j-1,j,j+1):
                for u,v,r in planted.get((a,b),()):
                    d=(x-u)**2+(y-v)**2
                    if d<.010:
                        return 1.
                    if d<r*r:
                        best=max(best,1.-d/(r*r))
        return best
    return cover


def _obstacles(plan):
    if not plan:
        return lambda x,y: 1.e6
    @lru_cache(maxsize=512)
    def nearby(i,j):
        x,y=i*8.+4.,j*8.+4.
        pads=[p for p in plan.pads if hypot(p.cx-x,p.cy-y)<p.half_x+p.half_y+p.apron+16.]
        disks=[(a,b,r) for a,b,r in plan.clear if hypot(x-a,y-b)<r+7.]
        return pads,disks
    def space(x,y):
        pads,disks=nearby(floor(x/8.),floor(y/8.))
        limit=1.e6
        for pad in pads:
            limit=min(limit,pad.margin(x,y),pad.portal(x,y))
        for a,b,r in disks:
            limit=min(limit,hypot(x-a,y-b)-r)
        return limit
    return space


def _fit(ground,x,y):
    """Support against either diagonal of the surveyed metre quad."""
    i,j=floor(x),floor(y)
    u,v=x-i,y-j
    z,zx,zy,far=ground(i,j),ground(i+1,j),ground(i,j+1),ground(i+1,j+1)
    cross=far-zx-zy+z
    floor_z=z+(zx-z)*u+(zy-z)*v+cross*(max(0.,u+v-1.) if cross>=0. else min(u,v))
    if ground(x,y)-floor_z>.021:
        return None
    dx=(ground(x+.21,y)-ground(x-.21,y))/.42
    dy=(ground(x,y+.21)-ground(x,y-.21))/.42
    if hypot(dx,dy)>.49:
        return None
    return floor_z-.0085,dx,dy


def _admit(region,route):
    raw=region.get("herb_space")
    if not raw:
        return lambda x,y: True
    @lru_cache(maxsize=16384)
    def canonical(i,j):
        return route(i,j)[0]-.25
    def allowed(x,y):
        clearance=raw(x,y)
        if clearance>.43:
            return True
        # Terrain grading writes its own quarter-metre safety strip into
        # this grid. Release it only where road distance alone explains it.
        i,j=floor(x),floor(y)
        u,v=x-i,y-j
        a=canonical(i,j)*(1.-u)+canonical(i+1,j)*u
        b=canonical(i,j+1)*(1.-u)+canonical(i+1,j+1)*u
        return abs(clearance-a*(1.-v)-b*v)<.003
    return allowed


def _eligible(region,checks,route,cover,source):
    x0,y0,tx,ty,sign,angle,entry,rim=source
    phase=(region["seed"]%1523)*tau/1523.
    local=Random(entry)
    dry=saturate(.49+.28*sin(.27*x0-.39*y0+phase)+.17*cos(.17*x0+.1*y0)+.16*sin(.54*x0+.47*y0))
    patch=saturate(.48+.19*sin(1.05*x0-.63*y0+phase)+.17*sin(1.68*y0+1.18*x0)
                   +.27*cos(.34*x0+.49*y0+phase*sign)+.13*sin(3.43*x0-1.89*y0))
    if local.random()>.41+.97*patch:
        return
    # Scuff close to the tread, surface-running leaves a little farther
    # out and an irregular scatter invading openings in the existing band.
    near=.178+.458*(1.-patch)**1.48+local.uniform(-.062,.224)
    depths=(0.,) if rim else (near,near+local.uniform(.19,.42),near+local.uniform(.47,1.37))
    for depth in depths:
        if not rim and depth!=near and local.random()>.35+.79*patch:
            continue
        along=local.uniform(-.18,.18)
        x=x0+tx*along-sign*ty*depth
        y=y0+ty*along+sign*tx*depth
        left,bot,right,top=region["bounds"]
        if not (left+1.<x<right-1. and bot+1.<y<top-1.):
            continue
        gap,plot=route(x,y)
        if gap<.152 or plot<.27 or (not rim and gap>depth+.02):
            continue
        if rim and (region["herb_space"](x,y)<.43 or gap<.68):
            continue
        worn=region["wear"](x,y)
        if worn>.44 or not checks["admit"](x,y):
            continue
        soil=cover(x,y)
        if soil==1. or local.random()<soil*(.58+.39*ramp(.4,1.4,gap)):
            continue
        bank,level=region["water"](x,y)
        surface=region["height"]
        z=surface(x,y)
        if bank<.41 or (bank<3. and z<level+.34):
            continue
        ground=_fit(surface,x,y)
        if not ground:
            continue
        h,gx,gy=ground
        shade=saturate(.45+.27*gy-.34*gx+.21*ramp(6.7,.45,bank)-.29*dry)
        vigor=saturate(.13+.7*patch+.32*shade-.55*worn+.18*(local.random()-.5))
        pick=local.random()
        if pick<.31+.22*dry+.17*worn:
            kind=flora.TUFT
        elif pick<.67+.12*shade+.09*vigor:
            kind=flora.THYME
        else:
            kind=flora.ROSETTE
        size=local.uniform(.74,1.23)*(.76+.41*vigor)
        height=local.uniform(.79,1.36)*(.52+.28*patch+.42*ramp(.16,.91,gap))
        sx,sy=size,size*local.uniform(.72,1.09)*(.64+.36*ramp(.16,.42,gap))
        for _,ax,ay,rx,ry,_ in region.get("pastures",()):
            if hypot((x-ax)/rx,(y-ay)/ry)<1.07:
                height=min(height,.81)
        yaw=angle+local.uniform(-1.,1.)*(.46+.76*ramp(.2,.68,gap))
        yaw+=tau*.5*local.randrange(2)
        q,slope=on_slope(gx,gy,yaw)
        extent,across,tip=flora.envelope(kind)
        length=extent*sx
        allowance=tip*height*slope+.08
        span=hypot(length,across*sy)+allowance
        free=min(plot,bank-.13,checks["objects"](x,y))-span
        if rim:
            free=min(free,region["herb_space"](x,y)-span)
        if free<.01:
            continue
        # Five discs covering the whole tilted blade patch. Include the
        # largest wind deflection, even for the short, stiff stems.
        step=length*.5
        extent_x,extent_y=cos(yaw)*step,sin(yaw)*step
        width=hypot(.5*step,across*sy)+allowance+length*(1.-(1.-slope*slope)**.5)
        road=min(gap,*(route(x+k*extent_x,y+k*extent_y)[0] for k in (-2,-1,1,2)))
        free=min(free,road-width)
        if free<.008:
            continue
        yield local.random(),dict(kind=kind,plot=f"{round(x/176.)}_{round(y/176.)}",
                                  p=(x,y,h),q=q,scale=(sx,sy,height),
                                  gap_m=gap,clearance_m=free,wear=worn,rim=rim)


def sample(region,roots,plan=None):
    """Sample and thin colonies using the final, post-competition PCG stamps."""
    if not callable(region.get("wear")):
        raise ValueError("Shoulders need the same tread survey as the ground")
    paths=region["paths"]
    if not any(not deck for _,_,deck in paths):
        return []
    route=margins.verges(dict(palette={}),paths,region.get("fields",()))["margins"]
    spans=list(_spans(paths,region["seed"]))
    spans.extend(_rims(region))
    shrubs=_competitors(roots,spans)
    checks=dict(admit=_admit(region,route),objects=_obstacles(plan))
    rows=[row for slot in spans for row in _eligible(region,checks,route,shrubs,slot)]
    occupied=defaultdict(list)
    output=[]
    for _,row in sorted(rows,key=lambda a:a[0]):
        x,y,_=row["p"]
        i,j=floor(x/.36),floor(y/.36)
        size=row["scale"][0]
        if any(hypot(x-u,y-v)<.034+.087*(size+other)
               for a in range(i-1,i+2) for b in range(j-1,j+2) for u,v,other in occupied.get((a,b),())):
            continue
        occupied[i,j].append((x,y,size))
        output.append(row)
    return output


def group_name(row):
    return row["plot"]+"."+row["kind"]


def fingerprint(row):
    from .. import pose_replay
    return pose_replay.pasture(row)


def prepare(region):
    """Supply the regional settlements and viewpoints only for Aster."""
    plan=region.get("yard_plan")
    if "viewpoints" not in region or not plan:
        import basin
        if region["id"]==basin.REGION:
            from . import yard
            plan=plan or yard.aster(region)
            if "viewpoints" not in region:
                region=dict(region,viewpoints=[(x,y) for _,x,y,*_ in basin.STOPS])
    return region,plan


def install(world,region):
    """Replace only the short path-edge plants. The caller saves the world."""
    from . import shoulders, turf, yard_stamps
    local,plan=prepare(region)
    roots=turf._live(world,local,include_shoulders=False)
    rows=sample(local,roots,plan)
    return yard_stamps.commit(world,local,shoulders,rows,"Shoulders")


def inspect(world,region):
    from . import shoulders, yard_stamps
    return yard_stamps.inspect(world,region,shoulders)
