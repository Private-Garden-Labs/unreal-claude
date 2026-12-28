"""Short pasture regrowth. Dimensions are centimetres before placement."""
from math import cos, sin, sqrt, tau
from random import Random

from . import plants
from .forms import GOLDEN, UP, Mesh, mix, move, mul, radial, rgb


GRASS = "SheepFescue"
CLOVER = "DutchClover"
SPECIES = GRASS, CLOVER
DRAW = {GRASS: 2620, CLOVER: 2350}
SCREENS = {GRASS: (1., .11, .036), CLOVER: (1., .089, .031)}
RADIUS = {GRASS: .47, CLOVER: .37}


def path(kind):
    if kind not in SPECIES:
        raise ValueError(f"Unknown paddock plant {kind}")
    return plants.ROOT+"/SM_Vale_"+kind


def grass(mesh, count, span):
    lod = mesh.lod
    for i in range(count):
        rng = Random(541*i+131*count)
        theta = i*GOLDEN+rng.uniform(-.35, .35)
        distance = span*sqrt((i+rng.random())/count)*(.95+.099*sin(3.*theta))
        centre = distance*cos(theta), .85*distance*sin(theta), -1.95
        shade = rgb(rng.choice(("26381f", "344622", "253821", "2e4124")))
        tint = rgb(rng.choice(("668347", "7c9149", "8d9752", "537046", "728242")))
        height = rng.uniform(8.7, 13.5)+1.4*cos(.16*centre[0]-.07*centre[1])
        for j in range(7):
            angle = i*GOLDEN+j*2.83+rng.uniform(-.52, .52)
            arc = radial(angle)
            foot = move(centre, arc, rng.uniform(.11, .99))
            lift = min(16., height*rng.uniform(.69, 1.22))
            reach = lift*rng.uniform(.08, .39)
            curl = rng.uniform(.18, .67)
            width = rng.uniform(.30, .65)
            colour = mul(tint, rng.uniform(.6, 1.4))
            twist = rng.uniform(-1.32, 1.32)
            if lod == 2 and (j or i%2):
                continue
            if lod == 1 and j not in (0, 3):
                continue
            if not lod and j in (1, 4):
                # The grazed ends show a small pale, torn edge. Do not bend
                # their tips down in proportion to the shorter stem height.
                tip = move(move(foot, UP, lift*.87), arc, reach)
                end = move(move(tip, UP, .41), arc, .11)
                side = radial(angle+tau*.25)
                mesh.ribbon([foot, tip, end], [width*.87, width*.71, width*.39],
                            [side, radial(angle+1.57+twist), side],
                            [shade, colour, mix(colour, rgb("c3ab73"), .57)])
            else:
                # Keep the same tuft centre in all three LODs.
                mesh.blade(foot, angle, reach, lift, curl*reach, width*(1., 1.8, 3.12)[lod],
                           shade, colour, steps=2 if not lod and j in (0, 2) else 1, twist=twist)


def trefoil(mesh, joint, angle, tint):
    for i in range(3):
        a = angle+i*tau/3.
        side, arc = radial(a+tau*.25), radial(a)
        point = move(move(joint, arc, 3.12+.32*cos(3.*a)), UP, .69+.44*cos(a))
        if mesh.lod:
            mesh.ribbon([joint, point], [2.26, 1.5], [side]*2, [rgb("36572d"), tint])
            continue
        # A pale crescent through the leaflets, just before their broad tips.
        rise = move(mix(joint, point, .53), UP, .39)
        end = move(mix(rise, point, .68), UP, .16)
        mesh.ribbon([joint, mix(joint, rise, .76), rise, end, point], [.16, 1.97, 2.19, 2.09, 1.07],
                    [side]*5, [rgb("284f2e"), tint, mix(tint, rgb("acc688"), .72), tint, mul(tint, .86)],
                    upright=.64)


def clover(mesh):
    for i in range(12):
        if mesh.lod == 2 and i%3:
            continue
        if mesh.lod == 1 and i%2:
            continue
        rng = Random(9421+i*383)
        angle = i*GOLDEN+rng.uniform(-.32, .32)
        radius = 16.7*sqrt((i+rng.random())/12.)
        base = radius*cos(angle), .85*radius*sin(angle), -1.75
        joint = move(move(base, UP, rng.uniform(7.5, 11.6)), radial(angle), rng.uniform(1., 5.2))
        tint = rgb(rng.choice(("527442", "4f793d", "52773c", "54824e", "668751")))
        if mesh.lod == 2:
            mesh.disc(joint, UP, 3.9, tint, rgb("73965c"), 4, .45)
            continue
        mesh.stalk(base, joint, .12, tint, angle, False)
        trefoil(mesh, joint, angle+1.44, tint)
        if i not in (2, 8):
            continue
        tip = move(move(joint, UP, 2.5), radial(angle+1.26), 3.4)
        mesh.stalk(base, tip, .12, rgb("67844a"), angle, False)
        if mesh.lod:
            mesh.disc(tip, UP, 1.13, rgb("b5ab8e"), rgb("ebddca"), 5, .76)
            continue
        for j in range(9):
            arc = radial(j*GOLDEN)
            foot = move(tip, arc, .36)
            top = move(move(tip, arc, 1.03-.07*j), UP, .05+.134*j)
            mid = move(mix(foot, top, .68), UP, .21)
            side = radial(j*GOLDEN+1.57)
            mesh.ribbon([foot, mid, top], [.24, .76, .13], [side]*3,
                        [rgb("a37962"), rgb("ead9c5"), rgb("faf1ec")])


def model(kind, lod):
    if kind not in SPECIES or lod not in (0, 1, 2):
        raise ValueError(f"Invalid paddock plant {kind} LOD {lod}")
    mesh = Mesh(lod)
    if kind == GRASS:
        grass(mesh, 32, 30.)
    else:
        grass(mesh, 6, 14.)
        clover(mesh)
    mesh.triangles[:] = [(a, c, b) for a, b, c in mesh.triangles]
    return mesh
