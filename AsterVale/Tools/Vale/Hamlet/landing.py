"""Reed Landing, a small summer fishery on the Mere.

Reuse the Weirfold workshop and household pieces. Local -X is towards the
water. Shore level, paths, the old stilt house and jetty remain untouched.
"""
from dataclasses import dataclass
from math import cos, dist, hypot, radians, sin
from time import perf_counter
from Hamlet.folds import Box
from Hamlet.joinery import add, rotate

TAG = "Vale.Generated.Landing"
PREFIX = "Vale.Landing."
FOLDER = "Landing"
FLOOR = .32
DECK = 6.985
JETTY = (-171.,-49.1,5.51)


@dataclass(frozen=True)
class Site:
    name: str
    xy: tuple
    yaw: float
    half: tuple
    count: int
    run: float
    rise: float
    path: tuple
    deck: float = DECK

    def position(self, x, y=0., z=0.):
        return add((*self.xy,self.deck-FLOOR),rotate((x,y,z),self.yaw))

    def local(self, x, y, z=0.):
        return rotate((x-self.xy[0],y-self.xy[1],z-self.deck+FLOOR),-self.yaw)

    @property
    def foot(self):
        return -self.half[0]-self.run*self.count

    @property
    def approach(self):
        return self.path+(self.position(self.foot-.42)[:2],)

    def plots(self):
        a,b = self.half
        c,s = cos(radians(self.yaw)),sin(radians(self.yaw))
        length = self.run*self.count
        yield Box(*self.xy,c,s,a+.64,b+.57)
        yield Box(*self.position(-a-length/2.)[:2],c,s,length/2.+.17,1.31)


KILN = Site("Kiln",(-145.,-66.5),-100.,(2.35,3.17),3,.451,.112,
            ((-149.,-55.),(-146.68,-58.86),(-144.34,-61.03)))
LOFT = Site("Loft",(-180.8,-63.65),-104.,(2.125,2.83),6,.473,.176,
            ((-178.,-56.75),(-179.24,-57.48)))
SITES = KILN, LOFT


def segment(x,y,a,b):
    dx,dy = b[0]-a[0],b[1]-a[1]
    f = max(0.,min(1.,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
    return hypot(x-a[0]-dx*f,y-a[1]-dy*f)


def reserve(t,sites=SITES):
    """Only PCG margins and scuffing at the two new thresholds. Idempotent."""
    for site in sites:
        boxes = tuple(site.plots())
        path = site.approach
        extents = [p for box in boxes for p in box.corners()]+list(path)
        xs,ys = zip(*extents)
        for x,y,k in t.space.rect(min(xs)-4.,min(ys)-4.,max(xs)+4.,max(ys)+4.):
            lot = min(box.distance(x,y) for box in boxes)
            trail = min(segment(x,y,a,b) for a,b in zip(path,path[1:]))
            t.space.data[k] = min(t.space.data[k],lot-.44,trail-1.11)
            t.herb_space.data[k] = min(t.herb_space.data[k],lot+.22,trail-.65)
            if trail<1.24:
                f = min(1.,(1.24-trail)*1.13)
                t.wear.data[k] = max(t.wear.data[k],.54*f*f*(3.-2.*f))
    return len(sites)


def survey(t,sites=SITES):
    """Check all step corners against grade. Include the gauge and steep chop."""
    from Hamlet.survey import path_samples
    heights = {}
    for site in sites:
        start = site.foot
        floor_gaps, step_gaps, toe_gaps, wave_gaps = [],[],[],[]
        for n in range(site.count):
            top = site.deck-(site.count-n)*site.rise
            for i in range(7):
                x = start+site.run*(n+i/6.)
                for j in range(-10,11):
                    y = .098*j
                    p = site.position(x,y)[:2]
                    h = t.ground(*p)
                    step_gaps.append(top-h)
                    if i==n==0:
                        toe_gaps.append(top-h)
        a,b = site.half
        for i in range(-12,13):
            for j in range(-15,16):
                p = site.position(i*a/12.,j*b/15.)[:2]
                floor_gaps.append(site.deck-t.ground(*p))
        for _,x,y,radius in path_samples([(site.name,.71,site.approach)]):
            for u,v in ((x,y),(x+radius,y),(x-radius,y),(x,y+radius),(x,y-radius)):
                wave_gaps.append(t.ground(u,v)-(4.8+.38+.16))
        row = dict(min_floor=min(floor_gaps),max_pier=max(floor_gaps),
                   min_step=min(step_gaps),min_toe=min(toe_gaps),
                   max_toe=max(toe_gaps),min_high_water=min(wave_gaps),
                   rise=site.rise,run=site.run,deck=site.deck,
                   approach=sum(dist(a,b) for a,b in zip(site.approach,site.approach[1:])))
        if min(floor_gaps)<.092 or min(step_gaps)<.022 or max(toe_gaps)>.234 or min(wave_gaps)<.046:
            raise ValueError(f"{site.name} is not fitted to this bank {row}")
        heights[site.name] = row
    return heights
