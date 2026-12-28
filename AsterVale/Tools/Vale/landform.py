"""Metre-grid landforms, water incision and road grading shared by PCG and the survey.

Standalone mode uses Water/export_field.py's actual UE spline samples. The region
commandlet uses the current world directly. No external Python packages or DCC.
"""
from array import array
from collections import defaultdict
from dataclasses import dataclass
from math import ceil, cos, floor, hypot, radians, sin, sqrt
from pathlib import Path
from random import Random
import json
import time

import basin
from Biomes.habitat import ramp, saturate

OUT = Path(__file__).resolve().parents[2] / "Saved" / "Vale"
OUT.mkdir(exist_ok=True, parents=True)


def mix(a, b, weight):
    return a + (b-a)*weight


class Noise:
    """Band-limited noise for upland folds and sediment. Stable for negative metres."""
    def __init__(self, seed):
        rng = Random(seed)
        self.values = [rng.uniform(-1,1) for _ in range(65536)]

    def __call__(self, x, y):
        table = self.values
        a, b = floor(x), floor(y)
        u, v = x-a, y-b
        u *= u*(3.-2.*u)
        v *= v*(3.-2.*v)
        j = (a+317*b) & 65535
        lo = table[j] + (table[(j+1)&65535]-table[j])*u
        j = (j+317)&65535
        return lo+(table[j]+(table[(j+1)&65535]-table[j])*u-lo)*v


@dataclass
class Grid:
    half: int

    def __post_init__(self):
        self.w = self.half*2+1
        self.data = array("f", [0.]) * (self.w*self.w)

    def __call__(self, x, y):
        h, w = self.half, self.w
        x, y = max(0., min(x+h, 2*h-.00001)), max(0., min(y+h, 2*h-.00001))
        i,j = int(x), int(y)
        u, v, k = x-i, y-j, j*w+i
        d = self.data
        return mix(mix(d[k],d[k+1],u), mix(d[k+w],d[k+w+1],u), v)

    def gradient(self, x, y):
        return .5*(self(x+1,y)-self(x-1,y)), .5*(self(x,y+1)-self(x,y-1))

    def rect(self,x0,y0,x1,y1):
        h, w = self.half, self.w
        for y in range(max(-h,floor(y0)), min(h,ceil(y1))+1):
            start = (y+h)*w+h
            for x in range(max(-h,floor(x0)), min(h,ceil(x1))+1):
                yield x,y,start+x


# Resistant strata over friable shale. Two short ridge spurs flank the drop,
# and the tilted bench east of the town gives a view down the flooded moraine.
def relief(x, y, n):
    bend = n(x*.0087+19,y*.0072-7)
    cross = n(x*.014-16., y*.012+14.)
    grain = n(x*.090+y*.035, y*.1-x*.022)
    valley = y + 44.*ramp(93,260,x) + 32.*ramp(310,445,x) - 25.*ramp(-260,-365,x)
    gap = (67. + 24.*sin(.017*x+.62) + 22.*bend
           + 41.*ramp(-57.,-110.,x)*ramp(-320.,-225.,x))
    east = max(0.,valley-gap)
    west = max(0.,-valley-gap-19.)
    shoulder = east+west
    ridges = ramp(0.,175.,shoulder)
    low = 9.18 + .014*x + .18*bend+.17*cross + .049*grain
    if x < -46.:
        low -= .75*ramp(-46.,-138.,x)
    high = (low+3.6*ramp(70.,135.,x)+15.6*ramp(136.,157.,x)
            + 27.*ramp(157.,286.,x)+43*ramp(339.,464.,x)+22*ramp(419.,540.,x))
    # Domain warping and crossing folds break up continuous parallel slopes.
    east_wall = ramp(83,190,y)*ramp(139,46,abs(x-50.))
    # Long strike, short transverse couloirs. Steepen only the upper cirque.
    u = .0064*x+.0022*y + .17*bend
    v = .0042*y-.0015*x + .13*cross
    crest = 1.-abs(n(u,v))
    split = 1.-abs(n(1.84*u+1.33*v,1.71*v-.83*u))
    minor = n(.035*x,.038*y)
    ribs = (1.-abs(n(4.3*u-1.6*v,3.8*v+.34*u)))
    spine = (41.*crest+17.*split + 14.*bend + ribs*8.6 + 2.8*minor + 1.65*grain
             + .64*n(.21*x,.22*y)+.21*n(.39*x,.45*y))
    high += (.248+.037*sin(.013*x))*shoulder + ridges*spine
    high += east_wall*(32.+9*crest+1.9*minor)
    high += (ramp(12,65,abs(valley))*ramp(40,143,x) * (9.+14.*crest+6.*cross))
    high += ramp(8.,75.,shoulder)*(2.1*minor+.46*grain)
    high += ramp(178.,384.,shoulder)*(23.*crest+17.*split)
    if shoulder>48.:
        # Eroded ribs run downslope. Gullies carry the snowmelt, leaving a
        # sequence of exposed steps where the gullies meet resistant beds.
        relief_mask=ramp(48.,173.,shoulder)*ramp(22.,81.,high)
        p=.023*x-.0023*y+.17*minor+.06*grain+.62*bend
        q=y*.0082+.0054*x+.23*cross
        flute=abs(n(p,q))
        cleft=ramp(.22,.015,flute)
        core=n(p*2.07-21.,q*1.98+5.73)
        bench=high*.059+.32*core+.024*grain
        ledge=ramp(.28,.61,bench-floor(bench))-(bench-floor(bench))
        high+=relief_mask*(11.7*(flute-.27)-5.9*cleft+2.6*core+4.1*ledge+.33*grain)
    if -191.<x<23. and 25.<y<228.:
        fen = ramp(1.,.32,hypot((x+93.)/97.,(y-111.)/108.))
        terrace = 6.7+.022*(y-93.)+min(18.,max(0.,y-145.)*.18)+.93*cross+.25*minor
        high = mix(high,terrace,fen)
    # An outlying terminal moraine and a rolling pasture above the opening bend.
    high += 9.*ramp(78.,17.,hypot(x+290.,y-76.))
    high += 1.63*ramp(25.,1.,hypot(x-1.,y-8.))
    return high


def incision(x,y,d,lip,natural,n,chain,grain):
    """Interleaved hard beds and short landslides above a mountain stream.

    The resistant outer wall can recede along a fracture. The inner shelf
    erodes on a shorter wavelength. Never pull the channel or move a bank
    under the reach sampler. Support falls to zero before the 32 m edit edge.
    """
    fold=n(.023*x+.012*y+4.,.026*y-.019*x-15.)
    stripe=n(.037*x+.012*y+12.,.035*y-.022*x-3.)
    split=n(.143*x+.052*y+stripe*.22,.131*y-.053*x+.27*chain)
    frac=ramp(.39,.021,abs(stripe+.017*grain))
    span=22.3+5.17*fold+1.6*chain+3.3*frac
    span=min(31.3,max(14.,span))
    # A warped ledge above a steep toe, then weathered gullies running
    # through the outer ramp. The layer step is tied to world elevation.
    toe=2.15+.81*chain+.44*split
    s=saturate((d-toe)/(span-toe))
    k=.39+.084*stripe+.047*chain
    arm=.42+.068*chain+.085*fold
    fraction=.81*(k*ramp(.0,arm,s)+(1.-k)*ramp(arm+.021,1.,s))+.19*ramp(.0,1.,s)
    stone=mix(lip,max(lip,natural),fraction)
    bed=stone*.104+.032*x-.016*y+.27*split
    layer=bed-floor(bed)
    scarp=3.35*(ramp(.28,.65,layer)-layer)
    rough=(1.34*grain+.84*split+scarp-1.6*frac)
    return max(lip,stone+rough*ramp(.01,.21,s)*ramp(1.,.75,s))


def channel(x,y,d,stage,natural,n,walls=None):
    """Continuous wet shelf, thalweg and gravel apron. Keep flood room on low banks."""
    if d >= 32.:
        return natural
    island = apron = 0.
    if -245 < x < -155 and -27 < y < 51:
        # A low granite islet split into a tree crown and a storm-washed spit.
        first=hypot((x+200)*.72,(y-17)*1.31)
        second=hypot((x+211)*.69,(y-23)*1.18)
        island=max(ramp(18,3,first),.84*ramp(12,3,second))
        apron=max(ramp(32,18,first),ramp(23,12,second))
    coarse = n(.14*x+12.,.11*y+3.)
    cobble = n(.32*x,.3*y)
    chain = n(.051*x,.062*y)
    bench = ramp(.4,4.,d)
    fen = ramp(55,30,hypot(x+93,y-101.))
    if d <= 0.:
        # The dry landscape and actual terrain depth are used by WaterInfo.
        falloff = (.34 + .076*chain + .035*cobble)
        depth = min(9.2, -d*falloff)
        if fen:
            depth = mix(depth,min(1.38,depth*.62),fen)
        if -40 < x < -14 and -20 < y < 12:
            depth = mix(depth,min(.48, -d*.192),ramp(11.,1.4,abs(x+27.)))
        if 125 < x < 148 and -31 < y < 2:
            depth += 1.33*ramp(9.,0.,hypot(x-136.,y+17.))
        bed = stage - depth + min(1.,-d)*(.05*coarse+.032*cobble)
    else:
        bite = .24+.084*coarse+.046*cobble+.08*chain
        bank = min(d,3.8)*bite + max(0.,d-3.8)*.092
        bank += bench*(.13*chain+.11*coarse+.06*cobble)
        bank *= 1.-.67*fen
        lip = stage + max(.026,bank)
        bed = mix(lip, max(lip,natural),ramp(1.6,18.,d))
        bed = mix(bed,natural,ramp(10.,32.,d))
        if walls is not None and d>1.8 and natural>lip+9.:
            gap,sill=walls(x,y)
            exposure=(ramp(9.,23.,natural-lip)*ramp(1.8,4.35,d)*ramp(32.,27.,d)
                      *ramp(4.4,.15,abs(gap-d))*ramp(7.5,.1,abs(sill-stage)))
            if exposure>0.:
                bed=mix(bed,incision(x,y,d,lip,natural,n,chain,coarse),exposure)
    if apron > 0.:
        bed=mix(bed,max(bed,stage+5.25*island-2.23+.6*chain+.31*coarse),apron)
    if 127. < x < 175. and -51. < y < 16.:
        # The plunge pool is wider than the horizontal throw. Nearest-surface
        # estimates alone would cut through the upper ledge at Seven Veils.
        edge = x-147.7+.23*coarse + .075*(y+18.)
        across = abs(y+18.-.1*(x-149.))
        top = 28.1 + .057*(x-149.) + (across-3.)*.28 + .07*coarse
        bottom = 11.8 - min(3.55,max(-3.,(7.5-across)*.43)) + .3*coarse
        edgeheight = mix(bottom,top,ramp(-.94,1.05,edge))
        # A long seam behind the lip is nearest to the lower pool when
        # measured in plan. Carry the upper shelf back along the beck to
        # avoid a trench cut to the lower level on the dry side.
        upper=ramp(1.05,2.,edge)*ramp(23.,6.,edge)*ramp(24.,6.,across)
        if upper and stage<21.:
            bed=mix(bed,max(bed,top-.24+.47*coarse),upper)
        bed = mix(bed,edgeheight,ramp(8.,2.,abs(edge))*ramp(24.,7.,across))
        # A scallop eroded into the bottom of the rock face carries the centre
        # of the low channel beneath the falling water. Keep the two channels
        # a full Landscape quad apart, including the upper stream's wet shelf.
        pocket = ramp(146.1,147.98,x)*ramp(149.,148.,x)*ramp(2.62,.92,across)
        bed = mix(bed,min(bed,bottom-.28),pocket)
        # A narrow spillway scoured through the uphill shelf feeds the
        # left-hand filament even at the late-summer minimum.
        bed -= .34*ramp(2.6,.7,abs(x-149.7))*ramp(1.7,.67,abs(y+15.35))
    if d<2.:
        for (u,v),(a,b),length,width,cut in basin.SCOURS:
            dx,dy=x-u,y-v
            if abs(dx)<length+width and abs(dy)<length+width:
                along,across=abs(dx*a+dy*b),abs(dx*b-dy*a)
                bed-=cut*ramp(length,.42*length,along)*ramp(width,.32*width,across)
    return bed


class Parcels:
    def __init__(self, sites, fields):
        self.pads = []
        self.fields = []
        self.wheels = {}
        dimensions = dict(mill=(4.1,5.48),cottage=(3.25,4.25),keeper=(3.45,3.85),
                          farm=(3.84,5.28),cabin=(3.25,4.25),market=(2.18,3.9),
                          well=(1.74,1.74),shed=(2.52,3.17))
        for site in sites:
            ax,ay = dimensions[site['kind']]
            theta = radians(site['yaw'])
            self.pads.append((site['x'],site['y'],cos(theta),sin(theta),ax,ay,site['z'],site['kind']))
            if site["kind"]=="mill":
                side=site.get("wheel_side","-Y")
                if side not in ("-Y","+Y"):
                    raise ValueError(f"Unknown wheel side {side}")
                self.wheels[site['x'],site['y']]=-1 if side=="+Y" else 1
        # A neighbouring yard can overlap the lowest pad on this terrace.
        # Resolve the wheelhouse last so its timber floor stays above ground.
        self.pads.sort(key=lambda p:p[-1]=="mill")
        for x,y,a,b,yaw in fields:
            theta = radians(yaw)
            self.fields.append((x,y,cos(theta),sin(theta),a,b))

    def crop(self,x,y):
        if not (-47. < x < 34. and -108. < y < -29.):
            return 0.
        weight = 0.
        for cx,cy,c,s,a,b in self.fields:
            u,v = x-cx,y-cy
            inside = min(a-abs(u*c+v*s),b-abs(v*c-u*s))
            if inside > .32:
                weight = max(weight,ramp(.32,1.05,inside))
        return weight

    def apply(self,terrain,clear,tread=None):
        h,d = terrain.data,clear.data
        for cx,cy,c,s,a,b in self.fields:
            for x,y,k in terrain.rect(cx-a-11,cy-b-11,cx+a+11,cy+b+11):
                u,v = x-cx,y-cy
                boundary = max(abs(u*c+v*s)-a,abs(v*c-u*s)-b)
                d[k] = min(d[k],boundary-.48)
                w = ramp(7,0,boundary)*.91
                if tread and boundary>.24:
                    w *= ramp(.93,.02,tread.data[k])
                h[k] = mix(h[k],9.23+.012*x-.006*(y+52.)+.033*sin((v*c-u*s)*2.1),w)
        for cx,cy,c,s,a,b,z,kind in self.pads:
            for x,y,k in terrain.rect(cx-18,cy-18,cx+18,cy+18):
                u,v = x-cx,y-cy
                lon,lat = u*c+v*s,v*c-u*s
                edge = max(lon-a,-lon-a-1.6,abs(lat)-b)
                d[k] = min(d[k],edge-1.06)
                w = ramp(5.5,.51,edge)
                if kind=="mill":
                    w *= ramp(-6.48,-5.27,lat*self.wheels[cx,cy])
                h[k] = mix(h[k],z,w)
        return self


def meadows(x,y):
    # Three anthracite-rich alluvial openings and an alpine hay meadow.
    if -135. < x < 148. and -119. < y < 95.:
        border = 5.*sin(.108*x-.065*y)+4.*cos(.081*y+.13*x)
        return max(ramp(87.,54.,hypot((x-29.)*.70,y-2.)+border),
                   ramp(69.,32.,hypot((x+5.)*.9,y+52.)+border),
                   ramp(53.,21.,hypot(x+65.,y-44.)+border))
    if 229. < x < 361. and -90. < y < 48.:
        return ramp(63.,20.,hypot(x-294.,y+17.))
    return 0.


def grade(x,y,terrain):
    if (x,y) in GRADE:
        return GRADE[x,y]
    return terrain(x,y)


GRADE = {basin.NODES[name]:level for name,level in basin.DECK.items()}
GRADE.update({(38.,12.):9.6,(38.,22.):9.95,(38.,-17.):9.61,(-27.,5.2):7.12,
              (106.,24.):14.9,(-11.,-97.):9.73,(-3.,-119.):17.83,
              (-27.,-32.):9.04,(1.,9.):10.59,(-13.,10.5):9.42,(12.,8.):9.31,
              (-17.,-34.):9.13,(11.,-34.):9.13,(26.,-34.):9.14,
              (48.4,12.45):8.77,(48.,21.):9.87,(57.,22.):10.1,
              (-74.,-69.):8.33,(-86.,-67.5):8.33,(51.,167.):81.7,
              (-157.,-64.):8.91})


def road_profiles(terrain):
    """Keep long distances tied to local contours, limit the slope of each approach."""
    for radius, controls in basin.roads():
        if all(p in {basin.NODES[n] for n in basin.DECK} for p in controls) or controls == [(-74,-69),(-86,-67.5)]:
            yield radius, [(x,y,GRADE[x,y]) for x,y in controls], True
            continue
        path = [controls[0]]
        for a,b in zip(controls,controls[1:]):
            steps = max(1,ceil(hypot(a[0]-b[0],a[1]-b[1])/4.))
            path.extend((mix(a[0],b[0],i/steps),mix(a[1],b[1],i/steps)) for i in range(1,steps+1))
        heights = [grade(x,y,terrain) for x,y in path]
        # Bench switchbacks into the eastern spur. Stations along the footpath
        # specify grade independently of noisy rock outcrops on either side.
        if controls[0] in ((65,54),(106,24)):
            targets = ([12.2,17.1,22.3,25.9,30.7,36.8,39.,46.5,53.,59.,62.,69.1,77.8,81.7]
                       if controls[0] == (65,54) else
                       [14.9,19.7,22.6,25.,30.6,38.,41.,47.5,50.,54.4,55.6,57.1,
                        60.,63.3,64.2,64.8,64.8,64.7,64.55,62.4])
            assert len(controls)==len(targets)
            heights = [targets[0]]
            for a,b,p,q in zip(controls,controls[1:],targets,targets[1:]):
                steps = max(1,ceil(hypot(a[0]-b[0],a[1]-b[1])/4.))
                heights.extend(mix(p,q,i/steps) for i in range(1,steps+1))
        for j in range(5):
            old = heights.copy()
            for i,point in enumerate(path[1:-1],1):
                if point not in GRADE:
                    heights[i] = .25*(old[i-1]+2.*old[i]+old[i+1])
        for i,point in enumerate(path):
            if controls[0]==(38,-17) and -119.<=point[1]<=-97. and point[0]<0.:
                # The last 23 m through the cut are a single pitched road.
                heights[i]=mix(17.83,9.73,(point[1]+119.)/22.)
            if -20 <= point[0] < 24 and abs(point[1]+34.) < .001:
                heights[i] = 9.13
        yield radius, [(*point,z) for point,z in zip(path,heights)], False


def tracks(terrain,clear,wear,water,n):
    paths = list(road_profiles(terrain))
    h, d, r = terrain.data, clear.data, wear.data
    weights = defaultdict(float)
    grades = defaultdict(float)
    totals = defaultdict(float)
    for width,points,deck in paths:
        for (x1,y1,h1),(x2,y2,h2) in zip(points,points[1:]):
            dx,dy = x2-x1,y2-y1
            q = dx*dx+dy*dy
            mountain = ramp(11.,18.,min(h1,h2))
            margin = width+5.+7.*mountain
            for x,y,k in terrain.rect(min(x1,x2)-margin,min(y1,y2)-margin,
                                      max(x1,x2)+margin,max(y1,y2)+margin):
                t = saturate(((x-x1)*dx+(y-y1)*dy)/q)
                radius = hypot(x-x1-dx*t,y-y1-dy*t)
                edge = radius-width
                d[k] = min(d[k],edge-.25)
                if deck:
                    continue
                dust = ramp(.62,-.51,edge+.22*n(.38*x,.41*y))
                r[k] = max(r[k], dust)
                if edge <= 3.5+6.5*mountain:
                    weight = ramp(3.5+6.5*mountain,.72*mountain,edge)
                    if edge > .12:
                        weight *= ramp(.03,1.7,water(x,y)[0])
                    z = mix(h1,h2,t) + .032*min(1,radius/width)**2
                    if not weight:
                        continue
                    # Intersecting tracks share their shoulders. Choosing
                    # only the nearest centreline caused a sharp crossfall
                    # exactly halfway between the two branches of a fork.
                    distance2=radius*radius+.28
                    confidence=weight/(distance2*distance2)
                    grades[k] += confidence*z
                    totals[k] += confidence
                    weights[k] = max(weight,weights[k])
    for k,target in grades.items():
        h[k] = mix(h[k],target/totals[k],weights[k])
    return paths


def land(half,water,seed):
    noise = Noise(seed)
    from Water.field import HydroField
    high={name:stations for name,stations in getattr(water,"stations",{}).get("rivers",{}).items()
          if name.removeprefix("River_") in basin.INCISED}
    walls=HydroField(high,{},band=32.) if high else None
    terrain = Grid(half)
    clear, wear, wet, stage = (Grid(half) for _ in range(4))
    t,d,b,s = terrain.data,clear.data,wet.data,stage.data
    for x,y,i in terrain.rect(-half,-half,half,half):
        distance, level = water(x,y)
        d[i], b[i], s[i] = 30.,distance,level
        upland = relief(x,y,noise)
        t[i] = channel(x,y,distance,level,upland,noise,walls)
    return terrain,clear,wear,wet,stage


class Terrain:
    def __init__(self, water, *, seed=basin.SEED, half=basin.HALF):
        self.water = water
        # A deeper path along a dry-season boulder does not make the
        # surrounding rock face a safe site for an unbroken white crest.
        self.rock_chutes = tuple((*p, length+1.) for p,_,length,_,_ in basin.SCOURS)
        self.seed = seed
        self.half = half
        self.ground,self.space,self.wear,self.bank,self.level = land(half,water,seed)
        self.parcels = Parcels(basin.SITES,basin.FIELDS).apply(self.ground,self.space)
        self.paths = tracks(self.ground,self.space,self.wear,water,Noise(seed))
        self.parcels.apply(self.ground,self.space,self.wear)
        # A short stone-lined wheel race leaves clearance under the paddles.
        from Hamlet import millwright
        for site in basin.SITES:
            if site["kind"]=="mill":
                millwright.cut_race(self.ground,site)
        for u,v,datum in basin.TOWERS:
            for x,y,k in self.ground.rect(u-9,v-9,u+9,v+9):
                distance=hypot(x-u,y-v)
                w=ramp(4.4,2.1,distance)
                self.ground.data[k]=mix(self.ground.data[k],datum-.04,w)
                self.space.data[k]=min(self.space.data[k],distance-3.05)
                if u>0:
                    road=ramp(1.43,.5,abs(y-v))*ramp(5.5,2.,abs(x-u))
                    self.wear.data[k]=max(self.wear.data[k],road)
                    self.space.data[k]=min(self.space.data[k],hypot(x-u-2.,y-v)-1.4)
        crag_rim={}
        for x,y,k in self.ground.rect(34.,150.,68.,184.):
            w = ramp(15.,3.8,hypot(x-51.,y-167.))*ramp(-1.,1.4,self.space.data[k])
            self.ground.data[k] = mix(self.ground.data[k],81.7+.033*(y-167.),w)
            distance=hypot(x-51.,y-166.)
            if distance<10.:
                # Preserve the uphill walking route through the low plants.
                # The wider reservation below keeps trees out of the view.
                crag_rim[k]=min(self.space.data[k],distance-2.2)
            self.space.data[k] = min(self.space.data[k],distance-5.2)
        # The projecting lip above Weirfold gives a clear line of sight to
        # the river. Reserve the view below the rail for scree and low grass.
        for x,y,k in self.ground.rect(-30.,83.,107.,177.):
            drop=max(0.,164.5-y)
            arc=abs(x-51.+drop*.25)
            w=ramp(52.,24.,arc)*ramp(92.,116.,y)*ramp(173.,166.,y)
            # Preserve the last switchback along the edge of the projecting lip.
            if x>56. and y>147.:
                w*=ramp(-1.,1.8,self.space.data[k])
            z=81.7-.81*drop
            old=self.ground.data[k]
            self.ground.data[k]=mix(old,min(old,z),w)
            if arc<15. and 135.<y<165.:
                self.space.data[k]=min(self.space.data[k],.26)
        for u,v in [(-74.,-69.),(-86.,-67.5)]:
            for x,y,k in self.ground.rect(u-5,v-5,u+5,v+5):
                w = ramp(3.2,.92,hypot(x-u,y-v))*ramp(.1,1.3,self.bank.data[k])
                self.ground.data[k] = mix(self.ground.data[k],8.31,w)
        # One flat landing per end of each solid crossing. Leave the riverbed
        # under the structures free of road embankment.
        for name,z in basin.DECK.items():
            if name in ("Ford","Crown"):
                continue
            u,v = basin.NODES[name]
            for x,y,k in self.ground.rect(u-5,v-5,u+5,v+5):
                edge = max(abs(x-u)-1.9,abs(y-v)-.12)
                shore = (y-v)*(-1 if name in ("Flat","West") else 1)
                w = ramp(2.5,.02,edge)*ramp(-1.32,-.06,shore)
                self.ground.data[k] = mix(self.ground.data[k],z-.03,w)
        for x,y,k in self.ground.rect(30.,18.,52.,39.):
            square = ramp(11.,5.,hypot(x-40.,y-26.))
            self.wear.data[k] = max(self.wear.data[k],square*.77)
            self.space.data[k] = min(self.space.data[k],hypot(x-40.,y-26.)-7.5)
        # Bicycle and character arrivals need headroom, but short blades can
        # grow right up to a stop. Preserve structural and track clearances.
        from Headwaters import reservations,pilgrim
        reservations.reserve(self)
        pilgrim.fit(self)
        self.herb_space=Grid(half)
        self.herb_space.data[:]=self.space.data
        for k,rim in crag_rim.items():
            self.herb_space.data[k]=rim
        # A tree reserves a crown for other trees and a root collar for
        # grasses. The cart-track and market exclusions take priority.
        for key,x,y,shape,size,_ in basin.STANDARDS:
            for a,b,k in self.space.rect(x-6,y-6,x+6,y+6):
                dist=hypot(a-x,b-y)
                self.space.data[k]=min(self.space.data[k],dist*.58-.31*size)
                self.herb_space.data[k]=min(self.herb_space.data[k],dist-.16*size)
        for x,y in [p[1:3] for p in basin.STOPS] + [p[:2] for p in basin.BIKES]:
            for a,b,k in self.space.rect(x-8,y-8,x+8,y+8):
                self.space.data[k] = min(self.space.data[k],hypot(a-x,b-y)-2.36)
        # Graze down the herbaceous layer separately. Woody cover needs
        # to leave a clear route between the shelter and the open pasture.
        for _,x,y,a,b,_ in basin.PASTURES:
            for u,v,k in self.space.rect(x-2*a,y-2*b,x+2*a,y+2*b):
                clearance=min(a,b)*(hypot((u-x)/a,(v-y)/b)-1.)-.4
                self.space.data[k]=min(self.space.data[k],clearance)
        if self.half>=322:
            from Hamlet import folds
            folds.reserve(self)

    def region(self,palette,**overrides):
        h = float(self.half)
        config = dict(id=basin.REGION,seed=self.seed,bounds=(-h,-h,h,h),tile_size=252.,
                      height=self.ground,water=self.water,clearance=self.space,herb_space=self.herb_space,
                      paths=self.paths,wear=self.wear,fields=self.parcels.fields,pastures=basin.PASTURES,
                      datum=4.8,temperature=13.7,rainfall=.71,tree_line=186.,
                      focus=(5.,-12.),focus_radius=243.,palette=palette,meadow=meadows,
                      crop=self.parcels.crop,allow_crop_in_clearance=True,
                      density=dict(flower=2.6,grass=2.25,reed=1.16))
        config.update(overrides)
        return config

    def report(self):
        height,water = self.ground,self.water
        sample = lambda x,y: dict(x=x,y=y,z=round(height(x,y),2),bank=round(water(x,y)[0],2),
            stage=round(water(x,y)[1],2),grade=round(hypot(*height.gradient(x,y)),3))
        stops = {name:sample(x,y) for name,x,y,_,_ in basin.STOPS}
        routes = []
        for width,points,deck in self.paths:
            if deck:
                continue
            for (x1,y1,_),(x2,y2,_) in zip(points,points[1:]):
                for i in range(4):
                    p = sample(mix(x1,x2,i*.25),mix(y1,y2,i*.25))
                    if p["grade"]>.49 or p["bank"]<.4:
                        routes.append(p)
        stations = []
        for name,line in self.water.stations["rivers"].items():
            for x,y,level,halfwidth,speed,depth in line:
                if max(abs(x),abs(y)) > self.half:
                    continue
                if height(x,y) > level-.25:
                    stations.append(sample(x,y))
        # Match the two tyre positions used by ADistrictBikes::FitWheels.
        docks=[]
        for x,y,yaw in basin.BIKES:
            a=radians(yaw)
            tyre=[height(x+cos(a)*d,y+sin(a)*d)-height(x,y) for d in (-.59,.63)]
            docks.append(dict(**sample(x,y),tyre_cm=[round(v*100,1) for v in tyre]))
        return dict(stops=stops,bikes=docks,range=[min(height.data),max(height.data)],difficult=routes,
                    dry=stations,nodes={key:sample(*pt) for key,pt in basin.NODES.items()})


if __name__ == "__main__":
    from Water.field import HydroField
    start = time.monotonic()
    world = Terrain(HydroField.load(OUT/"Aster.json"))
    result = world.report()
    (OUT/"terrain.json").write_text(json.dumps(result,indent=1))
    print(result["stops"])
    print(result["range"],len(result["difficult"]),"difficult",len(result["dry"]),"dry",time.monotonic()-start)
