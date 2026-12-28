"""Short heath and bracken in pockets of retained soil on high ground.

The original hillside mask grows young woodland on sheltered faces. This
optional layer also reaches windward shoulders and the broken ground at
the edge of a chute. It neither rescales nor replaces existing plants.
"""
from array import array
from math import cos, floor, hypot, sin

if __package__:
    from .habitat import ramp, saturate
    from .hillside import Hillside, STEP
else:
    from habitat import ramp, saturate
    from hillside import Hillside, STEP


NAMES = ("heath", "bracken")
RATES = dict(heath=.046, bracken=.084)
DRAW = dict(heath=485, bracken=180)
NONE = (0., 0., 0.)
ROOT = "/Game/Vale/Biomes/Botany/SM_Vale_"


def palette():
    return dict(heath=[dict(mesh=ROOT+"Heath_A", weight=1.2, clearance_radius=1.58),
                       dict(mesh=ROOT+"Heath_B", weight=1., clearance_radius=1.58)],
                bracken=[dict(mesh=ROOT+"Bracken", clearance_radius=1.32)])


class Moorland:
    """Resolve broad, broken belts over the existing three-metre slope survey."""

    def __init__(self, hills):
        if not isinstance(hills, Hillside):
            raise TypeError("Moorland needs a Hillside survey of the same region")
        self.hills = hills
        z, lee = hills.terrain, hills.map
        w, h = hills.width, hills.height
        p, radius = hills.phase, hills.radius
        hx, hy = hills.focus
        heath = self.heath = array("f", [0.])*(w*h)
        bracken = self.bracken = array("f", [0.])*(w*h)
        edge = self.edge = array("f", [0.])*(w*h)
        for j in range(4, h-4):
            y = (hills.j0+j)*STEP
            for i in range(4, w-4):
                k = j*w+i
                x, height = (hills.i0+i)*STEP, z[k]
                gx = (z[k+1]-z[k-1])/(2*STEP)
                gy = (z[k+w]-z[k-w])/(2*STEP)
                width = hypot(1., gx, gy)
                broad = (.25*(z[k-4]+z[k+4]+z[k-4*w]+z[k+4*w])-height)/(4*STEP*width)
                narrow = (.25*(z[k-1]+z[k+1]+z[k-w]+z[k+w])-height)/(STEP*width)
                # The highest noses have little substrate. Open rock also
                # remains visible down the middle of deep erosion channels.
                retention = ramp(-.165, -.023, broad)*ramp(-.21, -.045, narrow)
                retention *= ramp(.254, .034, narrow)*ramp(.42, .12, broad)
                # Thin pockets of fine debris collect on a shoulder when
                # the local ground is smoother than the surrounding ridge.
                shoulder = (ramp(.068, .18, abs(broad))*ramp(.44, .265, abs(broad))*
                            ramp(.164, .035, abs(narrow))*ramp(.43, .69, hypot(gx, gy)))
                if retention+shoulder <= 0.:
                    continue
                wind = saturate(.47+.57*gx/width+.19*gy/width)
                aspect = saturate(.45+(.41*gx+.33*gy)/width)
                shelter = lee[k]
                rim = max(lee[k-2], lee[k+2], lee[k-w*2], lee[k+w*2])
                pocket = ramp(.03, .57, max(shelter, .66*rim))
                far = ramp(2.31*radius, 1.08*radius, hypot(x-hx, y-hy))
                # Long drifts cross the contours. Height warps the phase
                # between adjacent rock steps on otherwise similar slopes.
                swale = (.46*sin(.096*x+.047*y+.079*height+1.6*cos(.109*y+p))+
                         .35*cos(.167*y-.092*x+.066*height+p)+
                         .19*sin(.35*x+.24*y-.27*height-p))
                drift = ramp(-.47, .42, swale+.25*wind-.10)
                edge[k] = shoulder*(.23+.77*drift)*(.73+.27*wind)
                heath[k] = (retention*(.42+.58*far)*(.61+.39*pocket)*(.39+.61*wind)*
                            (.14+.86*drift)*(.74+.26*hills.rain))
                bracken[k] = (retention*far*ramp(.04, .54, shelter)*(.53+.47*hills.rain)*
                              (1.-.49*aspect)*(.28+.72*ramp(.36, -.23, swale))*(1.-.34*wind))

    def weights(self, x, y, level, grade, bank, space):
        """Return heath, bracken and exposed humus in that order."""
        p = self.hills
        z = level-p.datum
        if (grade <= .24 or grade >= 2.75 or z <= 1.75 or z >= 1.13*p.line
                or space <= 1.59 or bank <= 2.48):
            return NONE
        a, b = x/STEP-p.i0, y/STEP-p.j0
        i, j = floor(a), floor(b)
        if not (0 <= i < p.width-1 and 0 <= j < p.height-1):
            return NONE
        u, v, w = a-i, b-j, p.width
        k = j*w+i
        m = self.heath
        h = (m[k]*(1.-u)+m[k+1]*u)*(1.-v)+(m[k+w]*(1.-u)+m[k+w+1]*u)*v
        m = self.bracken
        f = (m[k]*(1.-u)+m[k+1]*u)*(1.-v)+(m[k+w]*(1.-u)+m[k+w+1]*u)*v
        m = self.edge
        seam = (m[k]*(1.-u)+m[k+1]*u)*(1.-v)+(m[k+w]*(1.-u)+m[k+w+1]*u)*v
        if h+f+seam <= .001:
            return NONE
        detail = (.48*sin(.76*x+.19*y+.48*z+p.phase)+.29*cos(.51*y-.34*x-.36*z)
                  +.23*cos(1.21*y-.94*x+.89*z-p.phase))
        keep = (ramp(1.59, 3.88, space)*ramp(2.48, 7.15, bank)*ramp(1.75, 12.5, z)
                *ramp(.24, .58, grade)*ramp(1.13*p.line, .72*p.line, z))
        heath = max(h, .61*seam)*keep*ramp(2.45, 1.13, grade)
        fern = f*keep*ramp(1.46, .71, grade)*ramp(.65*p.line, .19*p.line, z)
        clump = saturate(heath*(1.97+.99*detail))
        fans = saturate(fern*(1.73-.71*detail))
        pigment = max(heath, fern, .68*seam*keep*ramp(2.75, 1.86, grade))
        humus = ramp(.021, .51, pigment*(1.+.105*detail))
        return clump, fans, humus

    def surface(self, x, y, level, grade, bank, space, exposed, litter):
        heath, fern, humus = self.weights(x, y, level, grade, bank, space)
        if not humus:
            return exposed, litter
        share = .61*humus
        return exposed*(1.-share), litter*(1.-share)+share*(.29+.33*heath+.11*fern)


def apply(region):
    """Enable both species after the ordinary sheltered slope profile."""
    plants = dict(region["palette"])
    plants.update(palette())
    return dict(region, moor=Moorland(region.get("hills")), palette=plants)
