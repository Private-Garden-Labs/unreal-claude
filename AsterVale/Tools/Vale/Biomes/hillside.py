"""Short-run hillslope drainage, lee scrub and moss seams for the valley.

The surface survey and the PCG masks use the same metre-space profile.
Routing is local so a small terrain edit cannot reseed a downstream valley.
"""
from array import array
from math import ceil, cos, floor, hypot, isfinite, sin

if __package__:
    from .habitat import ramp, saturate
else:
    from habitat import ramp, saturate


NAMES = ("thicket", "scrub", "moss")
RATES = dict(thicket=.091, scrub=.193, moss=.242)
DRAW = dict(thicket=356, scrub=246, moss=142)
ZERO = (0., 0., 0.)
STEP = 3.


def palette():
    """Direct choices measured on the temperate Electric Dreams and PCG stamps."""
    plants = "/Game/Megascans/3D_Plants/"
    assets = "/Game/Megascans/3D_Assets/"

    def plant(family, number, scale, weight, radius):
        folder = family+"/"
        stem = family
        if family == "EuropeanHornbeam":
            folder += "Geometry/SimpleWind/"
            stem += "_Sapling"
        return dict(mesh=f"{plants}{folder}SM_{stem}_{number:02}", scale=scale,
                    weight=weight, clearance_radius=radius)

    def stone(family, number, scale, weight, radius, sink):
        return dict(mesh=f"{assets}{family}/SM_{family}_{number:02}", scale=scale,
                    weight=weight, clearance_radius=radius, sink=sink)

    return dict(
        thicket=[plant("Elderberry", 8, 1.06, 1.26, 1.63),
                 plant("Elderberry", 9, 1.12, 1.32, 1.57),
                 plant("EuropeanHornbeam", 2, .92, .63, 1.56),
                 plant("EuropeanHornbeam", 5, 1.11, .38, 1.14)],
        scrub=[plant("Elderberry", i, s, w, .94) for i, s, w in (
            (2, 1.11, .94), (6, .82, 1.04), (7, 1.01, .85), (10, 1.11, 1.), (13, 1., 1.06))],
        moss=[plant("BeechFern", i, scale, 1.01, .41) for i, scale in ((5, 1.85), (9, 1.79), (10, 1.92))]
              + [stone("MossyForestRock", 1, 1.24, .93, .69, .067),
                 stone("MossyForestRock", 3, .83, .68, 1.01, .045),
                 stone("MossyRocks", 1, .77, .77, 1.52, .085),
                 stone("MossyRocks", 2, .57, .51, 1.98, .091)])


def _runoff(z, width, height):
    """Route four pulses of rain to all lower neighbours on the coarse grid.

    The squared gradient favours the line of steepest descent but still
    distributes flow across oblique slopes. Normalize against a planar face.
    """
    edges = []
    neighbours = ((-1, 1.), (1, 1.), (-width, 1.), (width, 1.),
                  (-width-1, .5), (-width+1, .5), (width-1, .5), (width+1, .5))
    for j in range(1, height-1):
        for i in range(1, width-1):
            k = j*width+i
            level = z[k]
            row = [(k+n, (level-z[k+n])**2*factor) for n, factor in neighbours if z[k+n] < level]
            loss = .82/max(.01, sum(f for _, f in row))
            edges.extend((k, o, f*loss) for o, f in row)
    count = width*height
    flux = [1.]*count
    planar = 1.
    for _ in range(4):
        incoming = [1.]*count
        for a, b, weight in edges:
            incoming[b] += flux[a]*weight
        flux = incoming
        planar = 1.+.82*planar
    return [v/planar for v in flux]


class Hillside:
    """Precompute shelter at 3 m, then resolve close structure at survey density."""

    def __init__(self, region):
        self.seed = int(region["seed"])
        self.phase = self.seed*.0237
        self.line = float(region.get("tree_line", 260.))
        self.datum = float(region.get("datum", 0.))
        x0, y0, x1, y1 = region["bounds"]
        self.focus = region.get("focus", ((x0+x1)*.5, (y0+y1)*.5))
        self.radius = float(region.get("focus_radius", 225.))
        self.rain = float(region.get("rainfall", .62))
        if not (isfinite(self.line) and isfinite(self.radius) and self.line > 0. and self.radius > 0.
                and 0. <= self.rain <= 1. and x1 > x0 and y1 > y0):
            raise ValueError("Invalid hillside extent, climate or focus")
        # A fixed world grid keeps a cropped regional study aligned to its original.
        self.i0, self.j0 = floor(x0/STEP)-6, floor(y0/STEP)-6
        w = self.width = ceil(x1/STEP)-self.i0+7
        h = self.height = ceil(y1/STEP)-self.j0+7
        if w*h > 4096**2:
            raise ValueError("Split oversized hillside surveys into smaller regions")
        ground = region["height"]
        # Share the same slope lattice with the optional heath survey.
        z = self.terrain = array("f", (ground((self.i0+i)*STEP, (self.j0+j)*STEP)
                                       for j in range(h) for i in range(w)))
        flux = _runoff(z, w, h)
        shelter = self.map = array("f", [0.])*(w*h)
        for j in range(4, h-4):
            for i in range(4, w-4):
                k = j*w+i
                level = z[k]
                gx = (z[k+1]-z[k-1])/(2*STEP)
                gy = (z[k+w]-z[k-w])/(2*STEP)
                span = hypot(1., gx, gy)
                # Exposed noses shed their soil. A gully can remain moist
                # even where the surrounding convex slopes are loose scree.
                short = (.25*(z[k-1]+z[k+1]+z[k-w]+z[k+w])-level)/(STEP*span)
                broad = (.25*(z[k-4]+z[k+4]+z[k-4*w]+z[k+4*w])-level)/(4*STEP*span)
                hollow = ramp(-.073, .083, .51*short+.49*broad)
                lee = saturate(.52-(.46*gx+.21*gy)/span)
                feed = ramp(.57, 1.64, flux[k])
                crest = ramp(-.105, -.012, broad)*ramp(-.13, -.03, short)
                # A dry, shedding face and a deeply scoured chute retain
                # their open stone. Plants favour the edges of these runs.
                talus = ramp(.37, .88, flux[k])*ramp(3.76, 2.19, flux[k])
                shelter[k] = crest*talus*(.29+.36*hollow+.21*feed+.23*lee)

    def shelter(self, x, y):
        a, b = x/STEP-self.i0, y/STEP-self.j0
        i, j = floor(a), floor(b)
        if not (0 <= i < self.width-1 and 0 <= j < self.height-1):
            return 0.
        u, v, w = a-i, b-j, self.width
        k, m = j*w+i, self.map
        return (m[k]*(1.-u)+m[k+1]*u)*(1.-v)+(m[k+w]*(1.-u)+m[k+w+1]*u)*v

    def weights(self, x, y, level, grade, bank, space):
        """Return woody, low bush and moss suitability from one survey sample."""
        z = level-self.datum
        if grade < .32 or grade > 3.48 or z >= self.line*.95 or space <= 1.42 or bank <= 2.62:
            return ZERO
        centre = hypot(x-self.focus[0], y-self.focus[1])
        near = ramp(self.radius*1.77, self.radius*.93, centre)
        if not near:
            return ZERO
        lee = self.shelter(x, y)
        if lee <= .09:
            return ZERO
        p = self.phase
        band = (.42*sin(.134*x+.041*y+.13*z+1.6*cos(.105*y+p))+
                .32*cos(.21*y-.078*x+.157*z+p)+.26*sin(.47*x-.13*y+.21*z-p))
        fine = (.42*sin(.62*x+.33*y+.44*z-p)+.29*cos(.28*x-.41*y+p)+
                .29*sin(1.37*x-.93*y+1.25*z))
        island = ramp(.037, .83, lee+.31*band+.18*fine)
        moist = (.5+.5*self.rain)*(.81+.19*ramp(35., 7., bank))
        ground = (moist*near*ramp(.32, .78, grade)*ramp(self.line*.95, self.line*.51, z)*
                  ramp(2.62, 7.3, bank)*ramp(1.42, 3.16, space)*ramp(.09, .53, lee))
        low = ground*(.12+.88*island)
        woods = low*ramp(1.59, .87, grade)*ramp(2.26, 4.07, space)*ramp(-.54, .42, band+.37*fine)
        scrub = low*ramp(2.35, 1.16, grade)*(.68+.32*ramp(-.74, .56, fine-.48*band))
        moss = ground*ramp(3.48, 1.62, grade)*(.19+.81*ramp(-.48, .42, .61*fine-.37*band+lee-.46))
        return saturate(woods*1.64), saturate(scrub*1.42), saturate(moss*1.08)

    def surface(self, x, y, level, grade, bank, space, exposed, litter):
        """Open matching bands in the stone texture to reveal damp soil and moss."""
        woody, low, moss = self.weights(x, y, level, grade, bank, space)
        growth = max(.81*woody, low, .77*moss)
        if not growth:
            return exposed, litter
        cover = ramp(.04, .91, growth)
        return exposed*(1.-.73*cover), litter*(1.-.71*cover)+cover*(.22+.42*woody)


def apply(region):
    plants = dict(region["palette"])
    plants.update(palette())
    return dict(region, hills=Hillside(region), palette=plants)
