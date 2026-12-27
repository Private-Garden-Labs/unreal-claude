"""Centimetre-scale plant geometry for UE Geometry Script, with no editor dependency.

All detail levels share a deterministic skeleton. The vertex RGB channels carry
linear reflectance. Alpha carries wind flexibility and is zero below ground.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from math import cos, hypot, sin, sqrt, tau


UP = (0., 0., 1.)
NORTH = (0., 1., 0.)
GOLDEN = 2.399963229728653


def add(a, b):
    return a[0]+b[0], a[1]+b[1], a[2]+b[2]


def sub(a, b):
    return a[0]-b[0], a[1]-b[1], a[2]-b[2]


def mul(a, s):
    return a[0]*s, a[1]*s, a[2]*s


def move(p, v, t):
    return add(p, mul(v, t))


def mix(a, b, t):
    return move(a, sub(b, a), t)


def radial(angle):
    return cos(angle), sin(angle), 0.


def on_slope(gx, gy, yaw, amount=1.):
    """Local yaw followed by a shortest rotation onto the sampled surface."""
    h = hypot(amount*gx, amount*gy, 1.)
    a = sqrt(2.*(1.+1./h))
    u, v, w = gy*amount/(h*a), -gx*amount/(h*a), .5*a
    c, s = cos(.5*yaw), sin(.5*yaw)
    return (u*c+v*s, v*c-u*s, w*s, w*c), hypot(gx, gy)*amount/h


def cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def length(a):
    return sqrt(a[0]**2+a[1]**2+a[2]**2)


def unit(a):
    return mul(a, 1./max(1.e-9, length(a)))


def frame(axis):
    a = unit(cross(axis, UP if abs(axis[2]) < .91 else NORTH))
    return a, cross(axis, a)


@lru_cache(maxsize=128)
def rgb(value):
    """Convert a designer swatch to the material's linear vertex colours."""
    def channel(n):
        c = int(value[n:n+2], 16)/255.
        return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    return channel(0), channel(2), channel(4)


@dataclass
class Mesh:
    lod: int
    positions: list = field(default_factory=list)
    normals: list = field(default_factory=list)
    colors: list = field(default_factory=list)
    uv: list = field(default_factory=list)
    triangles: list = field(default_factory=list)

    def vertex(self, point, normal, color, uv):
        index = len(self.positions)
        self.positions.append(point)
        self.normals.append(unit(normal))
        flex = min(1., max(0., point[2]/165.))**1.18
        self.colors.append(tuple(min(.99, max(0., c)) for c in color) + (flex,))
        self.uv.append(uv)
        return index

    def ribbon(self, centers, widths, sides, colors, fold=0., upright=.3):
        """Tapered strips. An optional extra column folds around the midrib."""
        previous = []
        for i, (p, width, side, color) in enumerate(zip(centers, widths, sides, colors)):
            tangent = unit(sub(centers[min(len(centers)-1, i+1)], centers[max(i-1, 0)]))
            normal = unit(cross(tangent, side))
            normal = unit(move(normal, UP, upright))
            v = i/(len(centers)-1)
            if width <= 0.:
                tip = self.vertex(p, normal, color, (.5, v))
                for a, b in zip(previous, previous[1:]):
                    self.triangles.append((a, tip, b))
                return
            row = []
            for t in ((-1., 0., 1.) if fold else (-1., 1.)):
                pos = move(p, side, .5*width*t)
                if fold and t == 0:
                    pos = move(pos, normal, fold*width)
                n = move(normal, side, t*fold*2.7)
                tint = mul(color, 1.08 if t == 0. else 1.+.045*t)
                row.append(self.vertex(pos, n, tint, (.5+.5*t, v)))
            for j in range(len(previous)-1):
                a, b = previous[j:j+2]
                c, d = row[j:j+2]
                self.triangles.extend(((a, c, b), (b, c, d)))
            previous = row

    def blade(self, base, angle, reach, rise, droop, width, start, end,
              steps=4, twist=.35, fold=0., pattern="blade"):
        """Arched grass, a strap leaf, a toothed rosette leaf or a lanceolate leaflet."""
        direction = radial(angle)
        normal = cross(UP, direction)
        centers, widths, sides, colors = [], [], [], []
        for i in range(steps+1):
            t = i/steps
            arc = t*(.44+.56*t) if pattern == "blade" else t
            p = move(move(base, direction, reach*arc), UP, rise*t - droop*t*t)
            p = move(p, normal, .11*reach*twist*sin(t*3.141593))
            centers.append(p)
            sides.append(radial(angle+tau*.25+twist*t*t))
            if pattern == "blade":
                profile = (.77+.35*sin(t*tau*.5))*(1.-t**2.25)
            elif pattern == "strap":
                profile = .72+.28*sin(.5*tau*t)
            else:
                profile = .18+.86*sin(t*tau*.5)**.77
                if pattern == "toothed" and i%2 == 1:
                    profile *= .71
            if steps == 1:
                profile = 1.
            widths.append(0. if i == steps else profile*width)
            colors.append(mix(start, end, t**.81))
        self.ribbon(centers, widths, sides, colors, fold, .42 if pattern == "blade" else .23)

    def tube(self, centers, radii, colors, sides, cap=True):
        """A low-sided tapered stem or a waisted seed head, with smooth normals."""
        axis = unit(sub(centers[-1], centers[0]))
        right, front = frame(axis)
        previous = []
        for i, (p, radius, color) in enumerate(zip(centers, radii, colors)):
            ring = []
            for j in range(sides+1):
                phi = tau*j/sides
                direction = add(mul(right, cos(phi)), mul(front, sin(phi)))
                shade = .93+.07*cos(phi)
                ring.append(self.vertex(move(p, direction, radius), direction,
                                        mul(color, shade), (j/sides, i/(len(centers)-1))))
            if previous:
                for j in range(sides):
                    a, b = previous[j:j+2]
                    c, d = ring[j:j+2]
                    self.triangles.extend(((a, b, d), (a, d, c)))
            previous = ring
        if cap:
            self.disc(centers[-1], axis, radii[-1], colors[-1], colors[-1], sides)

    def disc(self, center, axis, radius, outer, inner, sides, dome=0.):
        right, front = frame(axis)
        mid = self.vertex(move(center, axis, dome), axis, inner, (.5, .5))
        edge = []
        for i in range(sides):
            a = tau*i/sides
            d = add(mul(right, cos(a)), mul(front, sin(a)))
            edge.append(self.vertex(move(center, d, radius), move(axis, d, dome/radius),
                                    outer, (.5+.5*cos(a), .5+.5*sin(a))))
        for a, b in zip(edge, edge[1:]+edge[:1]):
            self.triangles.append((mid, a, b))

    def stalk(self, root, tip, radius, color, angle, detail=True):
        """Use a tube up close and crossed, narrow strips for distant stems."""
        mid = move(mix(root, tip, .47), radial(angle), -.024*length(sub(root, tip)))
        shade = mul(color, .54)
        if self.lod == 0 and detail:
            self.tube([root, mid, tip], [radius*1.14, radius, radius*.77],
                      [shade, color, mul(color, 1.05)], 4, False)
        else:
            thickness = radius*(2.2 if self.lod == 1 else 2.8)
            for i in range(2 if detail and self.lod == 1 else 1):
                side = radial(angle+i*tau*.25)
                if self.lod < 2:
                    self.ribbon([root, mid, tip], [thickness, thickness, thickness*.75],
                                [side]*3, [shade, color, color])
                else:
                    self.ribbon([root, tip], [thickness, thickness], [side]*2, [shade, color])
        return mid

    def bounds(self):
        return tuple(min(d) for d in zip(*self.positions)), tuple(max(d) for d in zip(*self.positions))

