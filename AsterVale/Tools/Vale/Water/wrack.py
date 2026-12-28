"""Sorted lag gravel and drift branches in two short stretches of lake shore.

Use the live Water contours, the same bed as the Landscape and the real boat
mount. Everything is a small noncolliding instance. Keep the deck, ropes,
boat, two access lanes, approaches and deeper water clear of the full bounds.
Distances are in metres, headings in degrees.
"""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from itertools import product
from math import atan, atan2, cos, degrees, dist, floor, hypot, radians, sin
from random import Random

import shingle
from .talus import _lower, _transform


TAG = "Vale.Rock.Wrack_"
DRAW_M = 54
TIMBER = "OldTreeBranch_06"
STONE = "NordicBeachRock_01"
PEBBLES = ("SmallStonesPack_02", "SmallStonesPack_06", "SmallStonesPack_11", "SmallStonesPack_13")
# Original local-space boxes from the same scans in the regional inventory.
# Recheck these against UStaticMesh on every reload.
BOUNDS = {
    STONE: ((-.12723,-.10925,-.08264),(.12794,.10965,.08145)),
    TIMBER: ((-2.05498,-.20887,-.06709),(2.05437,.27869,.32018)),
    PEBBLES[0]: ((-.05536,-.03380,-.03853),(.05546,.03380,.03855)),
    PEBBLES[1]: ((-.07046,-.05865,-.03220),(.07046,.05832,.03213)),
    PEBBLES[2]: ((-.06052,-.03287,-.04551),(.06037,.03287,.04537)),
    PEBBLES[3]: ((-.07008,-.05809,-.03194),(.07008,.05809,.03274)),
}


@dataclass(frozen=True)
class Shore:
    lake: str
    origin: tuple
    landing: tuple
    runs: tuple
    seed: int


# Runs are measured along the moving contour. Each tuple gives the along-bank
# station, half-length, stone scale and direction of a stranded branch.
SHORES = (
    Shore("Lake_Mere", (-156., -49.35), (-162.5, -52.28), (
        (-24.1, 1.57, 1.09, 0), (-20.2, .88, .78, 0), (-11.91, 1.41, .98, 1),
        (-9.69, .72, .66, 0), (-4.49, 1.22, 1.04, -1), (-1.88, .83, .72, 0),
        (.62, 1.37, 1.07, 1), (3.61, .89, .64, 0), (6.4, 1.46, 1., 0),
        (9.84, .83, .77, 0)), 4741),
    Shore("Lake_Glass_Tarn", (296.2, -43.34), (296.2, -43.34), (
        (-16.36, 1.68, 1.21, 0), (-10.43, 1.6, .88, 1), (-6.2, .9, 1.14, 0),
        (-2.82, .93, .77, 0), (2.97, 1.1, .9, 0), (4.72, .76, .68, 0),
        (9.31, 1.69, 1.18, -1), (13.7, 1.02, .94, 0)), 6779),
)


class Arc:
    """Arc length re-centred at a nearby survey monument, east-west stable."""
    def __init__(self, ring, anchor):
        if len(ring) < 3:
            raise ValueError("A lake shore needs a closed contour")
        self.points = []
        self.cumulative = [0.]
        for a,b in zip(ring,[*ring[1:],ring[0]]):
            length = dist(a,b)
            if length > 1.e-6:
                self.points.append((a,b,length))
                self.cumulative.append(self.cumulative[-1]+length)
        if len(self.points) < 3:
            raise ValueError("A lake shore needs a closed contour")
        self.origin = self.station(anchor)
        a, b = self.at(self.origin-.65), self.at(self.origin+.65)
        # Use the dominant axis to avoid flipping a near-vertical reach when a
        # knot moves a few millimetres east or west.
        axis = int(abs(b[1]-a[1]) > abs(b[0]-a[0]))
        self.sign = 1 if b[axis] >= a[axis] else -1

    def station(self, point):
        best, station = float("inf"), 0.
        for i, ((x,y), (u,v), length) in enumerate(self.points):
            dx,dy = u-x,v-y
            k = min(1.,max(0.,((point[0]-x)*dx+(point[1]-y)*dy)/length**2))
            gap = dist(point,(x+dx*k,y+dy*k))
            if gap < best:
                best, station = gap,self.cumulative[i]+k*length
        if best>6.:
            raise ValueError(f"Shore moved {best:.2f} m from anchor {point}. Refit the reach.")
        return station

    def at(self, s):
        s %= self.cumulative[-1]
        i = bisect_right(self.cumulative,s)-1
        (x,y),(u,v),length = self.points[i]
        k = (s-self.cumulative[i])/length
        return x+k*(u-x),y+k*(v-y)

    def frame(self, ground, level, offset):
        """Return the actual stage crossing and a local uphill normal."""
        station = self.origin+self.sign*offset
        x,y = self.at(station)
        p,q = (self.at(station+self.sign*j) for j in (-.68,.68))
        along = atan2(q[1]-p[1],q[0]-p[0])
        a,b = -sin(along),cos(along)
        if ground(x+a,y+b) < ground(x-a,y-b):
            a,b = -a,-b
        lo,hi = -1.,1.
        if ground(x-a,y-b)>level or ground(x+a,y+b)<level:
            return None
        for _ in range(10):
            mid = (lo+hi)*.5
            if ground(x+a*mid,y+b*mid)>level:
                hi = mid
            else:
                lo = mid
        return (x+a*mid,y+b*mid),along,(a,b)


def berth(t):
    """Recover the jetty from the actual skiff, including its loaded yaw."""
    from Hamlet import moorings, outwork
    boat, = [r for r in outwork.aster(t) if r.mesh=="Work_Skiff"]
    deck = boat.local(tuple(-v for v in moorings.BERTH))
    return dict(boat=boat.point, deck=deck, yaw=boat.yaw, width=moorings.WIDTH,
                span=moorings.SPAN, keel=outwork.at_water(boat,t))


def _gap(x,y,site):
    """Conservative local boxes include the painters and a landward ramp."""
    a = radians(site["yaw"])
    def rect(anchor, w, start, end):
        dx,dy = x-anchor[0],y-anchor[1]
        u,v = dx*cos(a)+dy*sin(a),dy*cos(a)-dx*sin(a)
        return hypot(max(0.,abs(u)-w), max(0.,start-v,v-end))
    return (rect(site["deck"],site["width"]*.5+.03,-site["span"]*.5-5.,site["span"]*.5+.34),
            rect(site["boat"],1.34,-2.39,2.39))


def _bed_min(ground, xy):
    """Exact minimum on an XY rectangle for either Landscape triangle split.

    On each cell a minimum occurs at a corner or where either diagonal
    intersects a box edge. Use the complete world box of the rotated scan.
    """
    (x0,x1),(y0,y1) = xy
    low = float("inf")
    for i in range(floor(x0),floor(x1)+1):
        for j in range(floor(y0),floor(y1)+1):
            u0,u1 = max(0.,x0-i),min(1.,x1-i)
            v0,v1 = max(0.,y0-j),min(1.,y1-j)
            a,b,c,d = ground(i,j),ground(i+1,j),ground(i,j+1),ground(i+1,j+1)
            cross = d+a-b-c
            def at(u,v):
                return a+u*(b-a)+v*(c-a)+min(cross*min(u,v),cross*max(0.,u+v-1.))
            for u in (u0,u1):
                low = min(low,at(u,v0),at(u,v1))
                for v in (u,1.-u):
                    if v0<v<v1:
                        low = min(low,at(u,v))
            for v in (v0,v1):
                for u in (v,1.-v):
                    if u0<u<u1:
                        low = min(low,at(u,v))
    return low


def _corners(row):
    place = _transform(row)
    return [place(*c) for c in product(*zip(*BOUNDS[row[0]]))]


def _support(t,row):
    """Test the projected bottom through both shoulders and under the root."""
    place = _transform(row)
    (x0,y0,z0),(x1,y1,_) = BOUNDS[row[0]]
    n = 10 if row[0]==TIMBER else 2
    for i in range(n+1):
        for j in (-1,0,1):
            x,y,z = place((x0+(x1-x0)*i/n)*.82, y0*.64 if j<0 else y1*.64*j, z0)
            yield _lower(t.ground,x,y)-z


def _fit(t, lake, level, landing, dock, key, x, y, angle, scale, phase):
    hit = shingle.plane(t.ground,x,y)
    if not hit or not -.253<hit[0]-level<.273:
        return
    delta,stage = t.water(x,y)
    if abs(delta)>1.24 or abs(stage-level)>.013:
        return
    z,dx,dy = hit
    along = atan(dx*cos(angle)+dy*sin(angle))
    across = atan((dx*sin(angle)-dy*cos(angle))*cos(along))
    pitch,roll = degrees(along),degrees(across)
    depth = BOUNDS[key][1][2]-BOUNDS[key][0][2]
    sink = .243 if key==TIMBER else .506+.087*phase
    z -= (BOUNDS[key][0][2]+sink*depth)*scale[2]
    row = key,(x,y,z),degrees(angle),pitch,roll,scale
    z -= max(0.,.004-min(_support(t,row)))
    if z+BOUNDS[key][1][2]*scale[2] < t.ground(x,y)+.18*depth*scale[2]:
        return
    row = key,(x,y,z),degrees(angle),pitch,roll,scale
    corners = _corners(row)
    radius = max(hypot(a-x,b-y) for a,b,_ in corners)
    lane = dist((x,y),landing)-radius
    road = t.space(x,y)-radius
    if lane < 1.24 or road < .36:
        return
    deck,boat = (d-radius for d in _gap(x,y,dock))
    if deck < .81 or boat < 1.35:
        return
    xy = [(min(axis),max(axis)) for axis in list(zip(*corners))[:2]]
    # Even at maximum stage this leaves all new detail clear of swimming water.
    wet = level-_bed_min(t.ground,xy)
    if wet > .385:
        return
    return row,dict(lake=lake, lane=lane, road=road, boat=boat, deck=deck,
                    wet=wet, pivot=t.ground(x,y)-level, base=min(_support(t,row)))


def _candidates(rng, run):
    """Coarser gravel on the outer edge, drifts of finer stones in its lee."""
    centre, width, size, wood = run
    if wood:
        yield (centre-.17*width, rng.uniform(.14,.31), TIMBER, rng.uniform(-.26,.24)+(3.14159 if wood<0 else 0.),
               size*rng.uniform(.25,.36), .5)
    angle = rng.uniform(-.21,.21)
    for i in range(round(4.*width)):
        u = rng.uniform(-.91,.91)
        yield (centre+u*width, -.07+angle*u+rng.uniform(-.19,.24), STONE, rng.uniform(-3.1,3.1),
               size*rng.uniform(.66,1.37)*(1.-.32*u*u),rng.random())
    for i in range(round(27.*width)):
        u = rng.triangular(-1.15,1.15,.27)
        q = rng.gauss(.076+u*angle-.071*u*u,.24)
        yield (centre+u*width, q, rng.choice(PEBBLES), rng.uniform(-3.1,3.1),
               size*rng.uniform(.67,1.69)*(1.-.33*min(1.,abs(q))),rng.random())


def plan(t, shores=SHORES, *, dock=None):
    """A stable local seed isolates a changed contour from the other lake."""
    dock = berth(t) if dock is None else dock
    for shore in shores:
        level, ring = t.water.stations["lakes"][shore.lake]
        arc = Arc(ring,shore.origin)
        landing = arc.at(arc.station(shore.landing))
        centres = []
        for i,run in enumerate(shore.runs):
            rng = Random(t.seed+shore.seed+7369*i)
            for s,off,key,tilt,size,phase in _candidates(rng,run):
                scale = size,size*rng.uniform(.84,1.10),size*rng.uniform(.76,1.07)
                frame = arc.frame(t.ground,level,s)
                if frame is None:
                    continue
                (x,y),angle,(a,b) = frame
                x,y = x+a*off,y+b*off
                radius = .72*size*BOUNDS[key][1][0]
                if key!=TIMBER and any(hypot(x-u,y-v)<radius+r for u,v,r in centres):
                    continue
                record = _fit(t,shore.lake,level,landing,dock,key,x,y,angle+tilt,scale,phase)
                if record:
                    if key!=TIMBER:
                        centres.append((x,y,radius))
                    yield record


def placements(t, shores=SHORES):
    for row,_ in plan(t,shores):
        yield row


def survey(t, shores=SHORES):
    dock = berth(t)
    records = list(plan(t,shores,dock=dock))
    report = {}
    for shore in shores:
        rows = [(r,m) for r,m in records if m["lake"]==shore.lake]
        if not rows:
            raise ValueError(f"Empty gravel reach at {shore.lake}")
        report[shore.lake] = dict(instances=len(rows), meshes=dict(Counter(r[0] for r,_ in rows)),
            dry=sum(m["pivot"]>0. for _,m in rows), wet=sum(m["pivot"]<=0. for _,m in rows),
            around_line=sum(abs(m["pivot"])<=.05 for _,m in rows),
            min_margins_m={k:round(min(m[k] for _,m in rows),4) for k in ("lane","road","base")},
            max_depth_m=round(max(m["wet"] for _,m in rows),4))
    return dict(lakes=report, instances=len(records), groups=len({r[0] for r,_ in records}),
        min_keel_m=round(dock["keel"],4), min_boat_m=round(min(m["boat"] for _,m in records),4),
        min_deck_m=round(min(m["deck"] for _,m in records),4))


def install(world,t):
    """Call once after the regional builder has retired the Gravel groups."""
    import strata
    return strata.groups(world,placements(t),layer="Gravel",name="Wrack",
                         solid=False,visible=DRAW_M,shadow=False)


def inspect(world,t):
    """Recheck every saved transform and the unchanged berthing envelope."""
    import unreal as u
    import strata
    pending = {}
    for row in placements(t):
        pending.setdefault(row[0],[]).append(row)
    worst = 0.
    for actor in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        tags = [str(n)[len(TAG):] for n in actor.tags if str(n).startswith(TAG)]
        if not tags:
            continue
        key, = tags
        group, = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        rows = pending.pop(key)
        if (group.is_collision_enabled() or group.get_editor_property("cast_shadow")
                or group.instance_end_cull_distance != DRAW_M*100
                or group.instance_start_cull_distance != DRAW_M*90
                or actor.actor_has_tag("ValeWaterTerrain")
                or not actor.actor_has_tag("Vale.Generated.Gravel")
                or group.static_mesh.get_path_name().partition(".")[0]!=strata.package(key)
                or group.get_instance_count()!=len(rows)):
            raise ValueError(f"Unexpected gravel group {key}")
        box = group.static_mesh.get_bounding_box()
        for pt,reference in zip((box.min,box.max),BOUNDS[key]):
            if dist((pt*.01).to_tuple(),reference)>.001:
                raise ValueError(f"Source bounds changed for {key}")
        for j in range(group.get_instance_count()):
            tf = group.get_instance_transform(j,True)
            pt = (tf.translation*.01).to_tuple()
            row = min(rows,key=lambda r:dist(pt,r[1]))
            rows.remove(row)
            for local,actual in zip(product(*zip(*BOUNDS[key])),_corners(row)):
                q = u.MathLibrary.transform_location(tf,u.Vector(*local)*100.)
                worst = max(worst,dist((q*.01).to_tuple(),actual))
    if pending or worst>.003:
        raise ValueError(f"Missing gravel {list(pending)} or displaced corners {worst:.4f} m")
    return dict(survey(t),worst_corner_mm=round(worst*1000.,3))
