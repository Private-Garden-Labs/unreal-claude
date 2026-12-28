"""Short planting along eaves, stone foundations and dry bridge approaches.

The original PCG clearance stays in effect for the taller plants. Thin
stems can occupy part of that margin with their own exact door, wall,
path, field, water and working-area checks. Units are world metres.
"""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import ceil, cos, floor, hypot, sin, tau
from random import Random

from . import regrowth, sward
from .forms import on_slope
from .. import margins
from ..habitat import ramp, saturate


TAG = "ValeYard."
MESHES = {k: regrowth.path(k) for k in regrowth.SPECIES}
MESHES.update({k: sward.path(k) for k in sward.FRINGE})
DRAW = dict(regrowth.DRAW, FineBent=2460, Woodrush=2800)
# Maximum horizontal reach and tip height across all three mesh LODs.
EXTENT = {"FineBent": (.135, .13), "Woodrush": (.129, .195),
          "SheepFescue": (.31, .128), "DutchClover": (.236, .136)}


@dataclass(frozen=True)
class Pad:
    name: str
    kind: str
    cx: float
    cy: float
    c: float
    s: float
    half_x: float
    half_y: float
    apron: float
    entry: float = 1.87

    def relative(self, x, y):
        x, y = x-self.cx, y-self.cy
        return x*self.c+y*self.s, y*self.c-x*self.s

    def margin(self, x, y):
        """Signed gap from the occupied pad, including the porch."""
        u, v = self.relative(x, y)
        return max(u-self.half_x, -u-self.half_x-self.apron, abs(v)-self.half_y)

    def portal(self, x, y):
        """Keep both ends of a through passage and all door approaches clear."""
        u, v = self.relative(x, y)
        if self.kind == "tower":
            return max(abs(v)-self.entry, abs(u)-8.)
        if self.kind == "bridge":
            return max(abs(u)-self.entry, abs(v)-self.half_y-6.)
        return max(abs(v)-self.entry, u+self.half_x, -u-self.half_x-self.apron-4.8)


@dataclass
class Plan:
    pads: list
    sites: list
    clear: list
    routes: object

    def local(self, pad):
        """Prune distant exclusions before surveying one yard."""
        span = 5.+hypot(pad.half_x+pad.apron, pad.half_y)
        nearby = [p for p in self.pads
                  if hypot(p.cx-pad.cx, p.cy-pad.cy) <= span+10.+p.half_x+p.half_y]
        disks = [(u, v, r) for u, v, r in self.clear if hypot(u-pad.cx, v-pad.cy) <= span+r]

        def distance(x, y):
            route, crop = self.routes(x, y)
            gap = min((hypot(x-u, y-v)-r for u, v, r in disks), default=1.e6)
            for p in nearby:
                gap = min(gap, p.margin(x, y), p.portal(x, y))
            return gap, route, crop
        return distance


def aster(region):
    """Derive the eligible margins from the current site and route surveys."""
    import basin
    from landform import Parcels
    from Hamlet import dressing
    plots = Parcels(basin.SITES, basin.FIELDS)
    all_pads, sites, clear = [], [], []
    for x, y, c, s, a, b, _, kind in plots.pads:
        site = next(z for z in basin.SITES if (z["x"], z["y"]) == (x, y))
        p = Pad(site["name"], kind, x, y, c, s, a, b, 1.6)
        all_pads.append(p)
        if kind in ("cabin", "farm", "cottage", "keeper", "shed"):
            sites.append(p)
    for _, piece, point in dressing.schedule(basin.SITES, region["height"]):
        if piece.foot:
            clear.append((*point[:2], hypot(*piece.foot)+.13))
    # Reserve the market, bike stands, established tree stems and entrances.
    clear.extend((x, y, .21*scale+.12) for _, x, y, _, scale, _ in basin.STANDARDS)
    clear.extend((x, y, 1.05) for x, y, _ in basin.BIKES)
    clear.extend(((40., 26., 7.5), (39.8, 27.3, 1.9)))
    x, y, _ = basin.TOWERS[0]
    watch = Pad("Watch", "tower", x, y, 1., 0., 2.45, 2.45, 0., 1.46)
    bridge_x, bridge_y = basin.NODES["Crown"]
    half = .5*abs(basin.NODES["East"][1]-basin.NODES["West"][1])
    bridge = Pad("Crown", "bridge", bridge_x, bridge_y, 1., 0., 2.45, half+.12, 0., 1.93)
    all_pads.extend((watch, bridge))
    sites.extend((watch, bridge))
    survey = margins.verges(dict(palette={}), region["paths"], region["fields"])["margins"]
    return Plan(all_pads, sites, clear, survey)


def _draw(random, shelter, edge, vigour):
    """Choose one low irregular clump with shorter growth near the door."""
    pick = random.random()
    if edge < .39:
        return "Woodrush" if pick < .24+.45*shelter else "FineBent"
    if pick < .09+.24*vigour+.09*(1.-shelter):
        return regrowth.CLOVER
    if pick < .48+.26*vigour:
        return regrowth.GRASS
    return "Woodrush" if random.random() < .18+.58*shelter else "FineBent"


def reach(kind, size, height, slope):
    radius, rise = EXTENT[kind]
    return size*radius+rise*height*slope+.08


def _patch(region, pad, plan):
    distance = plan.local(pad)
    ground, water = region["height"], region["water"]
    seed = sha256(f"{region['seed']}:{pad.name}".encode()).digest()
    phase = tau*int.from_bytes(seed[:4], "big")/(2**32)
    rng = Random(seed[:8])
    # Each candidate has its own random stream. A local change to the water
    # or paths will not re-roll the rest of the yard.
    step = .224
    for i in range(-ceil((pad.half_x+pad.apron+3.)/step), ceil((pad.half_x+3.)/step)):
        across = ceil((pad.half_y+3.)/step)
        for j in range(-across, across):
            entry = rng.getrandbits(64)
            u, v = (i+rng.random())*step, (j+rng.random())*step
            x, y = pad.cx+pad.c*u-pad.s*v, pad.cy+pad.s*u+pad.c*v
            edge = pad.margin(x, y)
            if not .159 < edge < 2.86:
                continue
            if pad.kind == "bridge" and abs(v) < pad.half_y-1.6:
                continue
            gaps = distance(x, y)
            if min(gaps) <= .169:
                continue
            local = Random(entry)
            cover = saturate(.52+.28*sin(1.71*u-.64*v+phase)+.23*cos(.95*u+2.18*v)
                             +.14*sin(4.51*u-2.27*v-phase))
            border = 1.75+1.07*cover
            odds = (.39+.52*cover)*ramp(border, .91, edge)
            if local.random() > odds:
                continue
            bank, level = water(x, y)
            z = ground(x, y)
            if bank < .44 or (bank < 3. and z < level+.38):
                continue
            dx = (ground(x+.22, y)-ground(x-.22, y))/.44
            dy = (ground(x, y+.22)-ground(x, y-.22))/.44
            if hypot(dx, dy) > .51:
                continue
            shelter = saturate(.46+.22*cos(.69*x-.24*y+phase)+.34*ramp(6., .88, bank)-dy)
            kind = _draw(local, shelter, edge, cover)
            scale = local.uniform(.78, 1.19)*(.84+.25*ramp(.17, .85, edge))
            lift = (.49+.36*cover+.46*ramp(.15, 2., edge))*local.uniform(.82, 1.19)
            q, slope = on_slope(dx, dy, local.random()*tau)
            radius = reach(kind, scale, lift, slope)
            free = min(*gaps, bank-.15)-radius
            if free < .012:
                continue
            yield (local.random(), dict(plot=pad.name, kind=kind, p=(x, y, z-.006), q=q,
                                        scale=(scale, scale, lift), clearance_m=free))


def sample(region, plan=None):
    """Resolve competition across adjoining plots, with stable generation order."""
    plan = plan or aster(region)
    rows = (candidate for pad in plan.sites for candidate in _patch(region, pad, plan))
    occupied, output = defaultdict(list), []
    for _, item in sorted(rows, key=lambda row: (row[0], row[1]["plot"], row[1]["p"])):
        x, y = item["p"][:2]
        i, j = floor(x/.38), floor(y/.38)
        spread = EXTENT[item["kind"]][0]*item["scale"][0]
        if any(hypot(x-u, y-v) < .108+.34*(spread+r)
               for a in range(i-1, i+2) for b in range(j-1, j+2) for u, v, r in occupied.get((a, b), ())):
            continue
        occupied[i, j].append((x, y, spread))
        output.append(item)
    return output


def group_name(row):
    """Share one ISM per species in a local group of nearby houses."""
    x, y = row["p"][:2]
    return f"{round(x/152.)}_{round(y/152.)}.{row['kind']}"


def fingerprint(row):
    from .. import pose_replay
    return group_name(row), pose_replay.pasture(row)[1]


def install(world, region):
    from . import yard_stamps
    return yard_stamps.install(world, region)


def inspect(world, region):
    from . import yard_stamps
    return yard_stamps.inspect(world, region)
