"""Small, deterministic mesh builder for the Weirfold kit.

All distances in metres. Mathematical face normals point outwards. Reverse
the triangle order once, at the UE buffer boundary. The local front of a
building is -X. Facade frames use u along the wall, v outwards, z up.
"""
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from math import cos, sin, sqrt, radians, tau
from random import Random

X, Y, Z = (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)
ORIGIN = (0., 0., 0.)
WHITE = (1., 1., 1.)
# Real repeat widths. The older project materials have different grain axes.
REPEAT = {
    "stone": 2.65, "brick": 1.89, "paving": 1.60, "wood": 1.96,
    "siding": 2.30, "boards": 2.42, "render": 2.76, "slate": .74,
    "glass": 1., "metal": 1., "lamp": 1., "cloth": 1.12, "plain": 1.,
    "tile": 2.13, "mortar": 1.95, "rock": 1.48, "lime": 3.71,
    "smoke": 1., "wash": 1., "fowl": 1., "wake": 1., "mooring": 1.26,
    "gneiss": .98, "meadow": 1., "joinery": 1.96, "millwood": 1.96, "ember": .13,
}


def add(a, b):
    return a[0]+b[0], a[1]+b[1], a[2]+b[2]


def sub(a, b):
    return a[0]-b[0], a[1]-b[1], a[2]-b[2]


def mul(a, s):
    return a[0]*s, a[1]*s, a[2]*s


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def length(a):
    return sqrt(dot(a, a))


def unit(a):
    n = length(a)
    if n < 1.e-9:
        raise ValueError(f"Zero-length edge {a}")
    return mul(a, 1./n)


def rotate(p, yaw):
    cs, sn = cos(radians(yaw)), sin(radians(yaw))
    return p[0]*cs - p[1]*sn, p[0]*sn + p[1]*cs, p[2]


def colour(hexcode):
    return tuple((int(hexcode[k:k+2], 16)/255.)**2.2 for k in (0, 2, 4))


def tint(c, gain):
    return tuple(min(1., gain*v) for v in c)


def mix(a, b, t):
    return tuple(x+(y-x)*t for x, y in zip(a, b))


# Multipliers for texture maps.
OAK = (.66, .48, .32)
OILED = (.39, .245, .135)
SMOKED = (.165, .11, .070)
ASH = (.82, .76, .64)
DRIFT = (.54, .52, .47)
MOSS = (.38, .43, .23)
LIME = (.95, .87, .70)
PINE = (.14, .30, .24)
RUST = (.64, .19, .105)
INDIGO = (.10, .20, .26)
HAY = (.93, .69, .31)
STONE = (.81, .81, .76)
COAL = (.11, .115, .12)
# Absolute linear colours for plain, metal and cloth.
IRON = colour("373331")
BRASS = colour("ac8556")
INK = colour("211b15")
PARCHMENT = colour("dfcda0")
RED = colour("8a4230")
CREAM = colour("d3c4a4")
GLAZE = colour("658385")


class Surface:
    """Hard edges and UV seams share positions within each polygon only."""
    def __init__(self):
        self.positions, self.normals, self.uv, self.colours, self.triangles = [], [], [], [], []

    def append(self, points, normal, c, texcoords, smooth=None):
        base, n = len(self.positions), len(points)
        self.positions.extend(points)
        self.normals.extend([normal]*n if smooth is None else smooth)
        self.uv.extend(texcoords)
        self.colours.extend([c]*n)
        for k in range(2, n):
            self.triangles.append((base, base+k, base+k-1))


@dataclass(frozen=True)
class Placement:
    name: str
    position: tuple = ORIGIN
    yaw: float = 0.
    movable: bool = False


class Design:
    """The same recipe can drive runtime placement or a local test fixture."""
    def __init__(self, kind, seed):
        self.kind = kind
        self.seed = seed
        self.rng = Random(seed)
        self.parts, self.lamps = [], []
        self.meshes = {}

    def mesh(self, name, collision=True, pivot=ORIGIN, movable=False):
        if name in self.meshes:
            raise ValueError(f"Duplicate mesh {name}")
        part = Mesh(self, collision)
        self.meshes[name] = part
        self.parts.append(Placement(name, pivot, movable=movable))
        return part

    def place(self, name, position, yaw=0.):
        self.parts.append(Placement(name, position, yaw))

    def lamp(self, position, lumens, radius):
        self.lamps.append((position, lumens, radius))


class Mesh:
    def __init__(self, design, collision):
        self.design = design
        self.rng = design.rng
        self.collision = collision
        self.sections = defaultdict(Surface)
        self.mounts = {}
        self.pitches = 0
        self.pivot, self.yaw, self.cs, self.sn = ORIGIN, 0., 1., 0.

    def direction(self, p):
        return p[0]*self.cs - p[1]*self.sn, p[0]*self.sn + p[1]*self.cs, p[2]

    def at(self, p):
        return add(self.pivot, self.direction(p))

    def mount(self, name, p):
        """A socket in the same nested frame as the timber it belongs to."""
        if not name.startswith("Vale_") or name in self.mounts:
            raise ValueError(f"Bad or repeated kit socket {name!r}")
        self.mounts[name] = self.at(p)

    @contextmanager
    def frame(self, p, yaw=0.):
        last = self.pivot, self.yaw, self.cs, self.sn
        self.pivot, self.yaw = self.at(p), self.yaw+yaw
        self.cs, self.sn = cos(radians(self.yaw)), sin(radians(self.yaw))
        try:
            yield self
        finally:
            self.pivot, self.yaw, self.cs, self.sn = last

    @contextmanager
    def detail(self, seed, *, legacy_draws=0):
        """Keep small edits independent of adjacent assets in an older design.

        The original shells and stalls shared one random stream with the
        furniture. Reserve the draws their old props took, then work from
        a private seed so a new stitch cannot move a field crop or door.
        """
        prior = self.rng
        for _ in range(legacy_draws):
            prior.random()
        self.rng = Random(seed)
        try:
            yield self
        finally:
            self.rng = prior

    def place(self, name, p, yaw=0.):
        self.design.place(name, self.at(p), self.yaw+yaw)

    def lamp(self, p, lumens=250., radius=3.1):
        self.design.lamp(self.at(p), lumens, radius)

    def varied(self, c, dev=.12):
        return tint(c, self.rng.uniform(1.-dev, 1.+dev))

    def face(self, mat, pts, c=WHITE, uv=None, smooth=None):
        normal = unit(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])))
        if uv is None:
            dominant = max(range(3), key=lambda k: abs(normal[k]))
            ax, bx = ((1, 2), (0, 2), (0, 1))[dominant]
            t = REPEAT[mat]
            uv = [(p[ax]/t, -p[bx]/t) for p in pts]
        self.sections[mat].append([self.at(p) for p in pts], self.direction(normal), c, uv,
                                  None if smooth is None else [self.direction(n) for n in smooth])

    def box(self, mat, x, y, z, w, d, h, c=WHITE, chamfer=0.):
        self.block(mat, (x, y, z), (X, Y, Z), (w, d, h), c, chamfer)

    def block(self, mat, origin, axes, dims, c=WHITE, chamfer=0.):
        if min(dims) <= .0001:
            raise ValueError(f"Invalid stock {mat} {dims}")
        if chamfer:
            # Leave saw cuts square, soften the four arrises that catch the light.
            k = max(range(3), key=lambda j: dims[j])
            i, j = (k+1)%3, (k+2)%3
            a, b = dims[i]*.5, dims[j]*.5
            v = min(chamfer, a*.6, b*.6)
            outline = [(-a+v,-b), (a-v,-b), (a,-b+v), (a,b-v),
                       (a-v,b), (-a+v,b), (-a,b-v), (-a,-b+v)]
            plane = [add(origin,add(mul(axes[i],x), mul(axes[j],y))) for x, y in outline]
            start = [sub(p,mul(axes[k],dims[k]*.5)) for p in plane]
            self.prism(mat, start, mul(axes[k],dims[k]), c)
            return
        grain = mat in ("wood", "boards", "siding")
        v = [mul(a,b*.5) for a,b in zip(axes,dims)]
        for i in range(3):
            j, k = (i+1)%3, (i+2)%3
            for sign in (-1, 1):
                center = add(origin, mul(v[i], sign))
                corners = [(-1,-sign), (1,-sign), (1,sign), (-1,sign)]
                points = [add(center,add(mul(v[j],a),mul(v[k],b))) for a,b in corners]
                uv = None
                if grain:
                    s, t = self.rng.random(), self.rng.random()
                    w, h = dims[j]/REPEAT[mat]*.5, dims[k]/REPEAT[mat]*.5
                    swap = (w > h) == (mat == "wood")
                    uv = [(s+b*h, t+a*w) if swap else (s+a*w, t-b*h) for a, b in corners]
                self.face(mat, points, c, uv)

    def prism(self, mat, base, vector, c=WHITE):
        """Extrude a convex polygon. The order of the input ring can be arbitrary clockwise."""
        if dot(cross(sub(base[1],base[0]), sub(base[2],base[0])), vector) < 0:
            base = list(reversed(base))
        end = [add(p,vector) for p in base]
        self.face(mat, list(reversed(base)), c)
        self.face(mat, end, c)
        t = REPEAT[mat]
        s = self.rng.random() if mat in ("wood","siding","boards") else 0.
        h = length(vector)/t
        for i in range(len(base)):
            j = (i+1) % len(base)
            w = length(sub(base[j],base[i]))/t
            uv = [(s,0),(s+w,0),(s+w,h),(s,h)] if mat == "wood" else None
            self.face(mat, [base[i],base[j],end[j],end[i]], c, uv)
            s += w

    def beam(self, a, b, w, d=None, c=OAK, mat="wood", chamfer=0.):
        forward = unit(sub(b,a))
        side = unit(cross(Z if abs(forward[2]) < .995 else Y, forward))
        self.block(mat, mul(add(a,b),.5), (forward,side,cross(forward,side)),
                   (length(sub(b,a)), w, d or w), c, chamfer)

    def rod(self, a, b, r, c=OAK, mat="wood", n=10, r2=None, caps=True, smooth=False):
        axis = unit(sub(b,a))
        right = unit(cross(axis, Z if abs(axis[2]) < .995 else X))
        up = cross(axis,right)
        radial = [add(mul(right,cos(tau*i/n)),mul(up,sin(tau*i/n))) for i in range(n)]
        r2 = r if r2 is None else r2
        aa = [add(a,mul(v,r)) for v in radial]
        bb = [add(b,mul(v,r2)) for v in radial]
        t, w = REPEAT[mat], length(sub(a,b))
        phase = self.rng.random()
        for i in range(n):
            j = (i+1)%n
            start, end = phase + i*tau*r/n/t, phase + (i+1)*tau*r/n/t
            normals = [unit(add(radial[k],mul(axis,(r-r2)/w))) for k in (i,j,j,i)] if smooth else None
            self.face(mat,[aa[i],aa[j],bb[j],bb[i]],c,
                      [(start,0),(end,0),(end,w/t),(start,w/t)],normals)
        if caps:
            self.face(mat,list(reversed(aa)),c)
            self.face(mat,bb,c)

    def post(self, x, y, z0, z1, w, d=None, c=OAK, mat="wood", chamfer=0.):
        self.box(mat,x,y,(z0+z1)/2,w,d or w,z1-z0,c,chamfer)

    def turned(self, x, y, z, profile, c, mat="plain", n=12, smooth=True):
        """Lathe a sequence of (height, radius) control points."""
        for i, ((a,r),(b,r2)) in enumerate(zip(profile,profile[1:])):
            if not smooth:
                self.rod((x,y,z+a),(x,y,z+b),r,c,mat,n,r2,caps=False)
                continue
            def normal(j, angle):
                low, high = profile[max(j-1,0)], profile[min(j+1,len(profile)-1)]
                return unit((cos(angle),sin(angle),(low[1]-high[1])/(high[0]-low[0])))
            for k in range(n):
                u, v = tau*k/n, tau*(k+1)/n
                ring = [(x+rr*cos(t),y+rr*sin(t),z+zz) for t,rr,zz in ((u,r,a),(v,r,a),(v,r2,b),(u,r2,b))]
                self.face(mat,ring,c,smooth=[normal(i,u),normal(i,v),normal(i+1,v),normal(i+1,u)])
        for i, sign in ((0,-1),(-1,1)):
            a, r = profile[i]
            self.face(mat, [(x+r*cos(tau*j/n),y+sign*r*sin(tau*j/n),z+a) for j in range(n)], c)
