"""Metre-space geometry for a free jet breaking into separate streams.

No editor imports. A caller supplies grid(columns, rows, sampler). Each sample
returns position, normal, UV and three vertex channels. UV.y is flight time
on the stream and a negative material band on the airborne or submerged drops.
"""

from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class Jet:
    # Centre, width and sideways velocity integrated over one flight, as
    # fractions of the source width. Launch speed is relative to throw / time.
    centre: float
    breadth: float
    launch: float
    spread: float
    phase: float
    density: float
    fine: bool = False


# Runnels initially leave adjoining portions of a ledge. Stones on the lip
# separate the larger streams. Deflection is constrained by the landing width.
FEEDS = (
    Jet(-.456, .111, .77, -.122, 1.81, .43),
    Jet(-.305, .210, 1.08, -.073, .64, .90),
    Jet(-.030, .327, .96, .094, 4.71, .98),
    Jet( .205, .242, 1.11, -.014, 3.62, .81),
    Jet( .415, .188, .84, .122, .93, .50),
)


def jets(seed):
    """Fray both sides of each main jet, leaving open gaps between groups."""
    rng = random.Random(seed)
    yield from FEEDS
    for feed, count in zip(FEEDS, (2, 3, 5, 3, 2)):
        for i in range(count):
            sign = 1. if i % 2 else -1.
            yield Jet(
                feed.centre + feed.breadth * sign * rng.uniform(.26, .48),
                feed.breadth * rng.uniform(.085, .275),
                feed.launch * rng.uniform(.78, 1.16),
                feed.spread + sign*rng.uniform(.016, .096),
                rng.uniform(.1, 9.8),
                rng.uniform(.38, .82),
                True,
            )


def smooth(start, end, value):
    u = min(1., max(0., (value - start)/(end - start)))
    return u*u*(3. - 2.*u)


# Local across/along distances in metres for the downstream pressure waves.
# The receiving channel narrows on the negative side around a mossy ledge.
IMPACT_GRID = (61, 36)
PRESSURE = (.18, 1.86, .65, 5.12)


@dataclass(frozen=True)
class Fall:
    throw: float
    drop: float
    width: float
    seed: int = 5049
    entrainment: bool = False

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0. for v in (self.throw, self.drop, self.width)):
            raise ValueError("A fall needs positive finite dimensions")
        if not isinstance(self.entrainment, bool):
            raise ValueError("Set entrainment to True or False")

    @classmethod
    def from_site(cls, site):
        lip, pool = site["lip"], site["pool"]
        return cls(round(math.dist(lip[:2], pool[:2]), 3), round(lip[2]-pool[2], 3),
                   round(site["width"], 3), int(site.get("seed", 5049)),
                   site.get("entrainment", False))

    def parameters(self):
        """Keep the original asset key for sites without the extra bubble trains."""
        key = (self.throw, self.drop, self.width, self.seed)
        return key + ("plunge_air_1",) if self.entrainment else key

    @property
    def flight(self):
        return math.sqrt(2. * self.drop / 9.81)

    @property
    def lead(self):
        return -min(.37, .82 / max(.3, self.throw / self.flight))

    def vertex(self, jet, s, time):
        """Ballistic centre line, a narrowing jet and a lower fan of spray."""
        f = max(0., time) / self.flight
        phase = jet.phase
        width = jet.breadth * self.width
        bank = jet.centre * self.width
        initial = bank + (s - .5) * width
        vx = self.throw / self.flight * jet.launch * (
            1. + .042 * math.sin(initial * 5.1 + phase) + .038 * math.cos(initial * 3.8))
        vy = jet.spread * min(self.width, .52*self.drop, 1.65*self.throw) / self.flight
        vz = 9.81 * max(0., time)
        speed = math.hypot(vx, vy)
        length = math.hypot(speed, vz)
        # Acceleration shrinks the flow section. Retain more spread laterally
        # than in depth, then fan out as the jet entrains air near impact.
        neck = max(.45, (speed/length)**.29)
        fan = smooth(.64, 1.03, f) * (.31 if jet.fine else .19)
        scallop = .042 * math.sin(phase + 8.3*f) + .033 * math.cos(2.1*phase + 13.2*f)
        span = width * (neck + fan + scallop*f)
        crest = min(.18, .056*self.throw, .041*self.width) * math.sin(3.9*initial + phase)
        shoulder = min(.14, .038*self.width) * math.sin(phase*1.7 + 4.6*f) * f
        x = vx * time + crest*(1.-f)
        if jet.fine:
            x += min(.15, .043*self.throw)*f*math.sin(phase + f*6.)
        y = bank + (s-.5)*span + vy*max(0., time) + shoulder
        z = -self.drop*f*f + min(.018, self.drop*.01)*(1.+math.sin(4.2*initial + phase))
        # Upstream samples lie on the water plane until they leave the ledge.
        edge = smooth(0., .26 if jet.fine else .117, min(s, 1.-s))
        edge *= smooth(self.lead, self.lead*.16, time)
        # A submerged viewer sees through the aerated tail. Keep the impact
        # intact, then dissolve the curtain at a different depth per runnel.
        breakup = .50 + .31*math.sin(11.9*initial+phase) + .19*math.cos(5.2*initial-2.7*phase)
        edge *= 1. - smooth(1., 1.005 + .012*breakup, f)
        # The sheets are parameterised across the bank. Their normals face
        # downstream and turn from horizontal water to vertical free fall.
        norm = math.hypot(vx, vz)
        return ((x, y, z), (vz/norm, 0., vx/norm), (initial + phase, time + .18*phase),
                (edge*jet.density, min(1., f), float(jet.fine)))

    def sheets(self, grid):
        """Emit a continuous top and separated lower curtains at any bearing."""
        for jet in jets(self.seed):
            columns = max(6, min(92, math.ceil(self.width * jet.breadth * 14)))
            rows = 34 if jet.fine else 54
            def sample(s, t, jet=jet, rows=rows):
                # Four original rows move below the receiving plane, giving
                # a gradual silhouette with no additional geometry or draws.
                a = t*rows / (rows-4)
                if a <= 1.:
                    time = self.lead + a*(self.flight-self.lead)
                else:
                    time = self.flight*(1. + .023*((t*rows-rows+4.)*.25)**1.39)
                return self.vertex(jet, s, time)
            grid(columns, rows, sample)

    def impact(self, s, t):
        """Recover the surface grid stored in both generations of the fall.

        The centre line stays attached to the impact. UV is in local metres,
        so the travelling crests retain their speed at arbitrary bearings.
        """
        sideways = (s - .5) * self.width * (1.29 + t * .48)
        travel = 1. + .11*math.sin(17.*s + 1.9) + .09*math.sin(31.*s - 2.1)
        downstream = (t - .25) * min(8.7, 1.21 * self.width) * travel
        line = .21*math.sin(sideways*2.35) + .17*math.sin(sideways*4.77-.91)
        arc = math.exp(-((downstream - line) * 1.54) ** 2)
        height = .033 + arc * (.049 + .025*math.sin(sideways*2.43 + 3.4*line)) - .038*t*t
        tail = (t - .25) / (.75 if t > .25 else .25)
        rim = max(0., 1. - abs(s*2. - 1.) ** 3)
        mask = rim ** 1.3 * max(0., 1. - tail*tail) ** 1.5
        return ((self.throw * .96 + downstream, sideways, -self.drop + height), (0., 0., 1.),
                (sideways, downstream - 24.), (mask, 1., .63))

    def air(self, grid):
        """Emit small groups of bubbles, each born below a particular stream.

        Existing splash and mist use -52 and -36. The submerged band is -68.
        The shader raises a bubble to the surface and fades it before reset.
        """
        rng = random.Random(self.seed ^ 0x54DA)
        clusters = min(30, max(7, round(2.8*self.width)))
        for i in range(clusters):
            jet = FEEDS[i % len(FEEDS)]
            centre = self.vertex(jet, rng.uniform(.18, .82), self.flight)[0]
            # The first side runnels graze boulders. Converge into the
            # scoured pocket immediately downstream of the standing wave.
            x = self.throw + .99 + .34*(centre[0]-self.throw) + rng.uniform(-.20, .92)
            y = centre[1] * .33 + rng.uniform(-.09, .09)
            for _ in range(rng.randint(7, 12)):
                angle = rng.uniform(-.70, .70)
                co, si = math.cos(angle), math.sin(angle)
                px = max(self.throw+.58, x + rng.uniform(-.21, .29))
                py = y + rng.uniform(-.17, .17)
                radius = .006 + .021 * rng.random()**2
                # Integer bands in U keep the physical distance from the
                # surface exact regardless of the platform colour encoding.
                band = round(min(1., self.drop*.15) * rng.uniform(.5, 8.))
                z = -self.drop - (.255 + .135*band)
                opacity = rng.uniform(.39, .87)
                phase = rng.random()

                self._bubble(grid, px, py, z, co, si, radius, band, opacity, phase)
        if self.entrainment:
            self._trains(grid)

    @staticmethod
    def _bubble(grid, px, py, z, co, si, radius, band, opacity, phase):
        def bubble(u, v):
            h = (u - .5) * radius * 2.
            return ((px-si*h, py+co*h, z+(v-.5)*1.78*radius), (co, si, 0.),
                    (u+2.*band, v-68.), (opacity, phase, 1.))
        grid(1, 1, bubble)

    def _trains(self, grid):
        """Short bursts of finer air pulled inwards by the main pool eddy.

        Keep the outer rivulets free where they graze the rocks. Each group
        starts near an actual landing, with a related phase and azimuth.
        A separate random sequence leaves the downstream bubbles unchanged.
        """
        rng = random.Random(self.seed ^ 0xA31C)
        size = min(1., self.width/4.)

        def gap(jet):
            x, y, _ = self.vertex(jet, .5, self.flight)[0]
            return math.hypot(x-self.throw, y+self.width*.16)

        runnel = min((j for j in jets(self.seed) if j.fine), key=gap)
        feeds = ((FEEDS[1], 2, .59), (runnel, 2, .74), (FEEDS[2], 3, .96), (FEEDS[3], 1, .96))
        for feed, clusters, inward in feeds:
            for j in range(clusters):
                t = (j+rng.uniform(.16, .84))/clusters
                x, y, _ = self.vertex(feed, t, self.flight)[0]
                y *= inward
                x += rng.uniform(-.02, .12)*size
                angle = rng.uniform(.09, .34) if feed is FEEDS[1] else rng.uniform(-.36, .36)
                offset = rng.uniform(.21, .56)
                descent = rng.uniform(3.2, 5.5)
                count = rng.randint(11, 17)
                for i in range(count):
                    phase = (offset + (i+rng.random())/count*.37) % 1.
                    scatter = size*(.07+.065*rng.random())
                    px = x+rng.uniform(-.75, 1.3)*scatter
                    py = y+rng.uniform(-1., 1.)*scatter
                    azimuth = angle+rng.uniform(-.39, .39)
                    radius = size*(.0043+.0121*rng.random()**1.65)
                    opacity = rng.uniform(.49, .94)
                    band = round(min(1., self.drop*.13)*rng.uniform(.4, descent))
                    z = -self.drop-(.255+.135*band)
                    self._bubble(grid, px, py, z, math.cos(azimuth), math.sin(azimuth),
                                 radius, band, opacity, phase)
