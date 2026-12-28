"""Reed beds follow sheltered banks, with local washout beside steep rapids.

The index uses surveyed Epic Water stations, in metres and m/s. Its weights
are authoring controls for this catchment. Flow near the margin is estimated
from the channel survey, with a bias for rock slots cut into the Landscape.
"""
from dataclasses import dataclass
from math import floor, hypot, isfinite

from .habitat import ramp


@dataclass(frozen=True)
class Reach:
    name: str
    bank: float
    grade: float
    speed: float
    rock: float
    edge: float

    def weight(self, kind="reed"):
        """One preserves the original suitability. Zero excludes even a single stem."""
        if kind not in ("reed", "lily"):
            raise ValueError(f"Unknown marginal guild {kind}")
        # A nearly level reach of the same stream should keep its old stands.
        # A steep, narrow headwater need not run fast to scour its shallow bed.
        slope = self.grade
        swift = ramp(.91, 1.57, self.speed)*ramp(.052, .168, slope)
        drop = ramp(.37, .88, self.speed)*ramp(.106, .222, slope)
        slot = self.rock*ramp(.68, 1.26, self.speed)*ramp(.046, .114, slope)
        pressure = max(swift, drop, slot)
        if kind == "lily":
            # Floating pads require a quieter surface than rooted rushes.
            pressure = max(pressure, ramp(.47, .98, self.speed)*ramp(.012, .073, slope))
        fringe = ramp(4.6+1.4*self.rock, 1.55+1.2*self.rock, self.bank)
        return 1.-pressure*fringe*self.edge


class Current:
    """A local, padded nearest-segment survey extending past the wet footprint."""
    cell = 5.
    padding = 6.

    def __init__(self, water, ground):
        if not hasattr(water, "stations") or "rivers" not in water.stations:
            raise ValueError("A wet-bank current needs sampled river stations")
        self.bins = {}
        self.tally = {}
        for name, stations in water.stations["rivers"].items():
            for index, (a, b) in enumerate(zip(stations, stations[1:])):
                if min(len(a), len(b)) < 5 or not all(isfinite(v) for v in (*a[:5], *b[:5])):
                    raise ValueError(f"Missing width, speed or elevation in {name}")
                dx, dy = b[0]-a[0], b[1]-a[1]
                span = hypot(dx, dy)
                if span < .0001 or min(a[3], b[3]) <= 0.:
                    raise ValueError(f"Invalid width or station spacing in {name}")
                mx, my, mz, radius = ((a[i]+b[i])*.5 for i in range(4))
                ux, uy = -dy/span*(radius+2.4), dx/span*(radius+2.4)
                # Both rock walls must rise above the channel. A single high
                # bank opposite an open floodplain is weaker evidence.
                left, right = ground(mx+ux, my+uy)-mz, ground(mx-ux, my-uy)-mz
                rock = ramp(.58, 2.8, .73*min(left, right)+.27*max(left, right))
                row = (name, a[0], a[1], dx, dy, 1./(span*span), a[3], b[3]-a[3],
                       abs(a[4]), abs(b[4])-abs(a[4]), abs(b[2]-a[2])/span, rock,
                       index == 0, index == len(stations)-2, span)
                cover = max(a[3], b[3])+self.padding
                def cells(k):
                    return range(floor((min(a[k], b[k])-cover)/self.cell),
                                 floor((max(a[k], b[k])+cover)/self.cell)+1)
                for j in cells(1):
                    for i in cells(0):
                        self.bins.setdefault((i, j), []).append(row)

    def reach(self, x, y):
        # First find the closest centre on each river. Choosing the biggest
        # pressure instead would incorrectly flood a neighbouring calm pool.
        reaches = {}
        for name, u, v, dx, dy, inv, r, dr, speed, ds, grade, rock, first, last, span in (
                self.bins.get((floor(x/self.cell), floor(y/self.cell)), ())):
            raw = ((x-u)*dx+(y-v)*dy)*inv
            t = max(0., min(1., raw))
            off = hypot(x-u-dx*t, y-v-dy*t)
            if name in reaches and off >= reaches[name][0]:
                continue
            bank = off-(r+dr*t)
            over = -raw*span if first and raw < 0. else (raw-1.)*span if last and raw > 1. else 0.
            reaches[name] = off, bank, speed+t*ds, grade, rock, over
        if not reaches:
            return None
        name, (_, bank, speed, grade, rock, over) = min(reaches.items(), key=lambda p: (p[1][1], p[0]))
        if bank >= self.padding:
            return None
        return Reach(name, bank, grade, speed, rock, ramp(4.2, 1.85, over))

    def weight(self, x, y, kind="reed"):
        reach = self.reach(x, y)
        return reach.weight(kind) if reach else 1.

    def filter(self, field):
        """Keep the original sampling spline while changing only the blue channel."""
        if field.reed_envelope is not None:
            raise ValueError("The current filter was already applied")
        x0, y0, x1, y1 = field.bounds
        dx, dy = (x1-x0)/field.width, (y1-y0)/field.height
        source = field.reed_envelope = field.channel("reed")
        data = field.pixels["Grassland"]
        counts = {}
        for k, value in enumerate(source):
            if not value:
                continue
            j, i = divmod(k, field.width)
            reach = self.reach(x0+(i+.5)*dx, y0+(j+.5)*dy)
            if not reach:
                continue
            reduced = round(value*reach.weight())
            if reduced != value:
                tally = counts.setdefault(reach.name, dict(reduced=0, excluded=0, lost_weight=0))
                tally["reduced"] += 1
                tally["excluded"] += int(not reduced)
                tally["lost_weight"] += value-reduced
                data[3*k] = reduced
        self.tally = counts


def apply(region):
    """Opt in after moor.apply. Omitting this call restores the original profile."""
    return dict(region, rapids=Current(region["water"], region["height"]))
