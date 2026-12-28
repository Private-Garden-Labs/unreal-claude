"""Low plants for the scuffed strip between the dirt and tall hill grass.

The patches extend farther along local X than Y. Leaves, seed sprays and
the same bent runners survive across all three levels of detail. Geometry
uses centimetres. The tiny stone fragments have no wind response.
"""
from functools import lru_cache
from math import cos, sin, sqrt, tau
from random import Random

from . import plants
from .forms import Mesh, GOLDEN, UP, mix, move, mul, radial, rgb


THYME = "WildThyme"
ROSETTE = "Hawkweed"
TUFT = "HairGrass"
SPECIES = (THYME, ROSETTE, TUFT)
MESHES = {name:plants.ROOT+"/SM_Vale_"+name for name in SPECIES}
DRAW = {THYME:1790, ROSETTE:2060, TUFT:2340}
SCREENS = {THYME:(1.,.132,.074), ROSETTE:(1.,.138,.076), TUFT:(1.,.128,.069)}


def _bloom(mesh, base, angle, count, outer, heart, extent):
    """A domed centre among overlapping petals and one irregular opening."""
    if mesh.lod:
        mesh.disc(base, UP, extent, outer, heart, 5, .31)
        return
    for i in range(count):
        a = angle+tau*(i+.16*sin(i*3.1))/count
        length = extent*(1.+.17*cos(i*1.41))
        end = move(move(base, radial(a), length), UP, .27+.33*sin(1.7*i))
        side = radial(a+tau*.25)
        mesh.ribbon([base, end], [.34, .6*length], [side]*2, [heart, outer])
    mesh.disc(base, UP, .35*extent, outer, heart, 6, .39)


def thyme(mesh):
    """Three wiry stems. Each creeping stem takes root again at the nodes."""
    for branch in range(3):
        start = (branch-1)*11.1, (-1, 1, -1)[branch]*5., -1.65
        shade = rgb(("203b2e","2a4027","34442b")[branch])
        tint = rgb(("60794e","647347","687644")[branch])
        wood = rgb("694c3c")
        previous = start
        for j in range(5):
            rand = Random(863+branch*47+j*251)
            a = branch*2.35-.8+.42*sin(j*1.81)
            x = start[0]+(1. if branch!=2 else -1.)*(j-1.)*3.97
            y = start[1]+3.2*sin(1.13*j+branch*2.75)
            joint = (x,y,1.8+1.6*rand.random())
            if not mesh.lod:
                # Finer buried roots take the changing ground across the mat.
                mesh.ribbon([previous,joint],[.41,.29],[radial(a+.88)]*2,[shade,wood])
                if j%2==0:
                    mesh.stalk((x,y,-1.84),joint,.13,wood,a,False)
            previous = joint
            if mesh.lod==2 and j%2:
                continue
            for side in (-1.,1.):
                aa = a+tau*.25*side
                foot = move(joint, UP, .2*side)
                length = rand.uniform(2.6,4.2)
                direction = radial(aa)
                right = radial(aa+tau*.25)
                tip = move(move(foot,direction,length),UP,.91+1.1*rand.random())
                light = mul(tint,.81+.32*rand.random())
                if mesh.lod:
                    # Preserve a scuffed broad end in the middle tier.
                    foot = x,y,-1.23
                    mesh.ribbon([foot,tip],[1.68+.57*mesh.lod,1.66 if mesh.lod==1 else 0.],
                                [right]*2,[shade,light],upright=.73)
                else:
                    middle = move(mix(foot,tip,.62),UP,.64)
                    mesh.ribbon([foot,middle,tip],[.57,2.1,.84],[right]*3,
                                [shade,light,mul(light,.86)],upright=.38)
            if j==3 and branch!=1 and mesh.lod<2:
                bud = move(move(joint,UP,2.15+1.18*branch),radial(a),1.25)
                mesh.stalk(joint,bud,.16,tint,a,False)
                _bloom(mesh,bud,a,5,rgb("ae7d97"),rgb("e2beaf"),1.07)


def hawkweed(mesh):
    for n,(x,y) in enumerate(((-4.,-1.),(11.,5.),(-15.3,4.3),(4.1,-7.3))):
        foot = x,y,-1.64
        for j in range(7):
            rng = Random(1271+461*j+17*n)
            a = j*GOLDEN+n*1.273
            angle = a+tau*.25
            d,side = radial(a),radial(angle)
            grow = (1.29 if not n else 1.)*rng.uniform(.84,1.1)
            reach = grow*(8.9-.59*j)
            rise = grow*(3.25+.72*j)
            start = rgb("2c4028")
            pale = rgb(rng.choice(("89935a","81814e","738459","758459","87905e")))
            if j==0:
                pale = mix(pale,rgb("9a6942"),.73)
            if mesh.lod==2:
                if j in (0,1,2,4,5):
                    mesh.blade(foot,a,reach,rise+.9,.4,4.,start,pale,steps=1)
            elif mesh.lod:
                if j in (0,1,2,4,5):
                    mesh.blade(foot,a,reach,rise+2.1,2.1,3.98,start,pale,steps=2,pattern="lance")
            else:
                # Broad apex on an ascending stalk and pale rolled edge.
                stem = move(move(foot,d,reach*.24),UP,rise*.52)
                bend = move(move(foot,d,reach*.72),UP,rise*1.06)
                apex = move(move(foot,d,reach),UP,rise*.95)
                torn = j%5==1
                mesh.ribbon([foot,stem,bend,apex],[.45,1.18,2.72*grow,1.83 if torn else .66],
                            [side,side,radial(angle+.17),radial(angle-.31)],
                            [start,mul(pale,.43),pale,mix(pale,rgb("b1ab78"),.36)],
                            fold=.073 if j==3 else 0.,upright=.48)
        if not n and mesh.lod<2:
            p = x+2.5,y+2.,12.17
            mesh.stalk(foot,p,.16,rgb("827441"),.31,False)
            _bloom(mesh,p,.72,11,rgb("d3ae56"),rgb("905f31"),1.62)


def _chip(mesh, x, y, a, r):
    # A broken shale flake. Sink the outside polygon into the soil rather
    # than placing a floating disc on the uphill side of a tuft.
    center = (x,y,1.41)
    dark = rgb("575446")
    light = rgb("928676")
    crown = mesh.vertex(center,UP,light,(.5,.5))
    ring = []
    for j in range(5):
        arc = radial(a+tau*j/5.)
        p = x+1.17*r*arc[0],y+.7*r*arc[1],-1.6
        ring.append(mesh.vertex(p,move(UP,arc,.82),dark,(.5+.5*arc[0],.5+.5*arc[1])))
    for i,j in zip(ring,ring[1:]+ring[:1]):
        mesh.triangles.append((crown,i,j))
    for i in [crown]+ring:
        mesh.colors[i]=(*mesh.colors[i][:3],0.)


def hairgrass(mesh):
    for i in range(16):
        rng = Random(2132+i*173)
        a = i*GOLDEN+.73
        radius = sqrt((i+.6)/16.)
        foot = radius*cos(a)*21.,radius*sin(a)*10.,-1.95
        dry = i in (0,6,9,13)
        dark = rgb("403629" if dry else "26371e")
        pale = rgb("a68f62" if dry else rng.choice(("7b8942","687544","687b45","7f9057","5f7c43")))
        for j in range(6):
            angle = a+j*2.517+rng.uniform(-.45,.45)
            start = move(foot,radial(angle),rng.uniform(.44,1.55))
            scale = .68+.41*rng.random()
            reach = rng.uniform(2.45,6.45)*scale
            rise = (11.+3.85*sin(i+angle))*scale
            width = rng.uniform(.31,.59)
            bend = .27*reach+(.18*rise if dry else 0.)
            if mesh.lod==1 and j not in (0,2,4):
                continue
            if mesh.lod==2 and j:
                continue
            steps = 2 if not mesh.lod and j<4 else 1
            mesh.blade(start,angle,reach,rise,bend,width*(1.,1.75,3.1)[mesh.lod],dark,pale,
                       steps=steps,twist=.71*sin(a+j))
    if not mesh.lod:
        _chip(mesh,-7.,-4.1,.6,3.49)
        _chip(mesh,-11.2,-4.8,1.3,1.59)
        _chip(mesh,7.,8.5,2.1,2.38)


def model(kind, lod):
    if lod not in (0,1,2) or kind not in SPECIES:
        raise ValueError(f"Unknown trail plant {kind}, LOD {lod}")
    mesh = Mesh(lod)
    {THYME:thyme,ROSETTE:hawkweed,TUFT:hairgrass}[kind](mesh)
    mesh.triangles[:] = [(a,c,b) for a,b,c in mesh.triangles]
    return mesh


@lru_cache(maxsize=3)
def envelope(kind):
    """Horizontal extents and tip height across all three shapes, in metres."""
    vertices = [p for lod in range(3) for p in model(kind,lod).positions]
    return tuple(.01*max(abs(p[i]) for p in vertices) for i in range(3))
