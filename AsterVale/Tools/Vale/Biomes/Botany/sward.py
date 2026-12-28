"""Layered field grasses and tangential verges for the optional pasture profile.

Coordinates are centimetres. The shape of a verge follows its local X axis.
"""
from math import cos, sin, sqrt, tau
from random import Random

from . import plants, specimens
from .forms import Mesh, GOLDEN, UP, mix, move, mul, radial, rgb


FIELD = {"Bent": .33, "Brome": .22, "Fescue": .32, "Cocksfoot": .13}
EDGE = {"WhiteClover": .42, "Plantain": .35, "Yarrow": .23}
FIELDS = tuple(FIELD)+tuple(EDGE)
FRINGE = {"FineBent": .155, "Woodrush": .165}
ALL = FIELDS+tuple(FRINGE)
TUFT_RADIUS = .22
TUFT_HEIGHT = .20
# Includes an allowance for the short blades' material displacement.
RADIUS = 1.13
HALF_WIDTH = .32
HALF_LENGTH = .73
HEIGHT = .35
TINTS = (
    ("779345", "708647", "849345", "97a558", "6e9141"),
    ("839240", "8e984d", "829648", "a29e57", "899457"),
    ("699044", "789246", "7f8d3e", "7c9457", "8d9b4f"),
    ("627f45", "769247", "8f9e54", "769353", "809d51"),
)
ARCH_TINTS = (
    ("516c3f", "54693f", "697443", "75804c", "496a42"),
    ("6e7543", "746f43", "647444", "857b50", "667447"),
    ("416441", "537040", "606941", "56744e", "6e784d"),
    ("435f3f", "507143", "66784f", "50714a", "51794e"),
)


def path(name):
    if name not in ALL:
        raise ValueError(f"Unknown pasture specimen {name}")
    return plants.ROOT+"/SM_Vale_"+name


def palette(frayed=False):
    def entries(choices, radius, draw):
        return [dict(mesh=path(name), weight=weight, sink=.006, draw=draw,
                     clearance_radius=radius, collision=False) for name, weight in choices.items()]
    high = 1.-sum(FRINGE.values()) if frayed else 1.
    verge = entries({k: w*high for k, w in EDGE.items()}, HALF_WIDTH, 36.)
    if frayed:
        verge.extend(entries(FRINGE, TUFT_RADIUS, 31.))
    return dict(grass=entries(FIELD, RADIUS, 65.), verge=verge)


def root(index, total, rng, strip, variety):
    if strip:
        # Two staggered rows make neighbouring strips interleave. The ends
        # are denser on alternate sides, avoiding a continuous straight cut.
        x = -52.+104.*(index+rng.random())/total
        y = 9.*(-1 if index % 2 else 1)+rng.uniform(-4.3, 4.3)
        return x, y, -3.1
    theta = index*GOLDEN + rng.uniform(-.26, .26)
    rho = sqrt((index+rng.random())/total)
    radius = (77.+4.*cos(3.*theta+variety))*rho
    return radius*cos(theta), (.9+.065*sin(theta+variety))*radius*sin(theta), -5.3


def arch(mesh, base, angle, reach, rise, width, tint, pigment, twist, steps, curvature):
    """Keep the basal section steep. Let the top quarter turn out and over."""
    arc = radial(angle)
    wind = radial(angle+tau*.25)
    points, widths, axes, colours = [], [], [], []
    for i in range(steps+1):
        t = i/steps
        # A soft elbow below the crest keeps the changing silhouette visible
        # at the two-segment budget. Tips tend outward in a shared breeze.
        height = rise*(1.55*t-.55*t*t-curvature*t**3)
        p = move(base, arc, reach*t*(.26+.74*t))
        p = move(p, wind, .17*reach*twist*sin(.5*tau*t))
        points.append(move(p, UP, height))
        widths.append(0. if i == steps else width*(.8+.28*sin(t*3.97))*(1.-.24*t))
        axes.append(radial(angle+tau*.25+twist*t*t))
        colours.append(mix(tint, pigment, t**.71))
    mesh.ribbon(points, widths, axes, colours, upright=.13)


def shoots(mesh, seed, variety, strip, arched=False, crowns=False):
    lod = mesh.lod
    wide = crowns and arched and not strip and lod > 0
    total = 26 if strip else 58
    for i in range(total):
        rng = Random(seed*1117+i*83)
        center = root(i, total, rng, strip, variety)
        # Alternate tall, fresh growth and shorter, more prostrate tillers
        # continuously over the patch instead of a tall centre with a rim.
        wave = sin(.093*center[0]+.061*center[1]+variety)
        tint = rgb(rng.choice((ARCH_TINTS if arched else TINTS)[variety]))
        if arched:
            dry = rgb("a48a56" if variety == 1 else "93824e")
            base = rgb(rng.choice(("28391f", "2f371e", "313e28", "2b351b")))
        else:
            dry = rgb("c3a566" if variety == 1 else "b5a971")
            base = rgb(rng.choice(("2f401e", "33421a", "34431b", "343c1a")))
        height = rng.uniform(15., 25.) if strip else (30.+5.*wave+2.6*variety)*rng.uniform(.8, 1.23)
        # A few shoots on each tuft catch the light above their neighbours.
        count = 5
        for j in range(count):
            angle = i*1.72+j*GOLDEN+rng.uniform(-.42, .42)
            foot = move(center, radial(angle), rng.uniform(.41, 2.45))
            lift = height*rng.uniform(.72, 1.18)
            if j == 0:
                lift *= 1.25
            reach = min(9. if strip else 22., lift*rng.uniform(.15, .81))
            bend = min(.67*lift, reach*rng.uniform(.24, .93))
            width = rng.uniform(.85, 1.56) * (1.09 if variety == 3 else 1.)
            pigment = mul(tint, rng.uniform(.63, 1.18))
            if (i*3+j)%17 == 4:
                pigment = dry
            twist = rng.uniform(-1.07, 1.07)
            if arched:
                # The tallest blades get a full three-segment arc. Alternate
                # two shorter curves with a second full arc and a reclining
                # shoot, using the same 13 triangles throughout.
                if lod == 2 and (j != 0 or i%2):
                    continue
                if wide and lod == 2 and i%4:
                    continue
                profile = (3, 3, 1, 1, 1) if i%3 == 1 else (3, 2, 1, 2, 1)
                steps = profile[j] if not lod else 1
                if wide and lod == 2 and i%8 == 4:
                    # Swap two of the thin, nearly vertical spikes for a
                    # second segment. Seven bowed crowns and eight fine
                    # rises use exactly the previous 29 blade triangles.
                    steps = 2
                if lod == 1:
                    if i%3 == 0:
                        if j not in (0, 3):
                            continue
                    elif j == 0:
                        steps = 2 if i%2 else 1
                    else:
                        continue
                age = ((i*11+j*5+variety*3)%17)/16.
                wear = .24+.34*age+.091*wave+.066*twist
                if profile[j] == 2:
                    wear *= .86
                if steps == 1 and profile[j] > 1:
                    # Preserve the height of the crest in a collapsed distant
                    # blade. The end of a bowed shoot can hang well below it.
                    t = (profile[j]-1.)/profile[j]
                    wear = min(wear, 1.-(1.55*t-.55*t*t-wear*t**3))
                angle += .35*wave+.23*cos(i*1.73+variety)
                spread = min(9. if strip else 22., reach*.71+lift*(.24+.14*age))
                peak = min(31. if strip else 53., lift*(1.05-.23*age))
                if strip and lod == 2:
                    # The verge's broadleaf stalks disappear at this distance.
                    # Keep their upper silhouette on the few remaining blades.
                    peak *= 1.18
                if j == 4:
                    peak *= .69
                elif profile[j] == 1:
                    peak *= .88
                # The distant planes carry a broader stroke, never a repeated
                # taper standing vertically above the same root.
                width *= (.99, 1.99 if steps == 2 else 2.34, 3.78)[lod]
                if wide:
                    width *= 1.36 if lod == 1 else (2.31 if steps == 2 else 1.76)
                    if lod == 2:
                        # The far tuft represents several leaning blades
                        # catching light at differing angles. Keep tips and
                        # roots inside the same culling and path envelope.
                        spread = min(21., spread*(1.17+.12*age))
                        peak *= .96+.04*wave
                        if steps == 2:
                            wear = min(wear, .3+.10*age)
                        pigment = mix(pigment, tint, .28)
                arch(mesh, foot, angle, spread, peak, width, base, pigment, twist, steps, wear)
                continue
            if (lod == 1 and not (j in (0, 3) or (j == 1 and i % 3 == 0))) or (lod == 2 and (j != 0 or i%2)):
                continue
            steps = 1 if lod else (3 if j == 0 else 2 if j in (1, 3) else 1)
            mesh.blade(foot, angle, reach, lift, bend, width*(1., 1.89, 4.21)[lod],
                       base, pigment, steps=steps, twist=twist)


def heads(mesh, seed, variety):
    lod = mesh.lod
    # Fine bentgrass, nodding brome, occasional fescue, dense cocksfoot.
    count = (4, 5, 1, 3)[variety]
    for i in range(count):
        rng = Random(seed*743+i)
        root_point = specimens.anchor(rng, 58., 4.7)
        angle = rng.random()*tau
        tip = move(move(root_point, radial(angle), rng.uniform(4., 14.)), UP,
                   rng.uniform(40., 66.)+(4. if variety == 1 else 0.))
        pigment = rgb(("b3a468", "c8ba7a", "a5a558", "b3ae64")[variety])
        if lod == 2:
            if i%2 == 0:
                mesh.ribbon([root_point, tip], [.8, .42], [radial(angle+1.3)]*2,
                            [rgb("39491a"), pigment])
            continue
        mesh.stalk(root_point, tip, .113, rgb("899451"), angle, False)
        if variety == 3:
            end = move(move(tip, UP, 8.), radial(angle), 2.)
            specimens.spike(mesh, tip, end, 1.17, rgb("606236"), pigment, angle, 3 if not lod else 2)
        else:
            specimens.panicle(mesh, tip, angle, rng.uniform(6., 11.), (2.1, 2.6, 1.2, 1.4)[variety],
                              pigment, 6 if not lod else 2)


def clover(mesh, seed):
    lod = mesh.lod
    for i in range(8):
        rng = Random(seed*13+i)
        angle = i*GOLDEN
        p = (-44.+12.1*i, rng.uniform(-7., 7.), -1.7)
        joint = move(move(p, radial(angle), 4.), UP, rng.uniform(10., 17.))
        if lod == 2:
            continue
        mesh.stalk(p, joint, .121, rgb("52743b"), angle, False)
        for j in range(3):
            theta = angle+j*tau/3.
            side = radial(theta+.25*tau)
            tip = move(move(joint, radial(theta), rng.uniform(3.2, 4.4)), UP, .96)
            mid = move(mix(joint, tip, .59), UP, .49)
            if not lod:
                mesh.ribbon([joint, mix(joint, mid, .66), mid, mix(mid, tip, .6), tip],
                            [.19, 2.21, 2.72, 2.3, 1.25], [side]*5,
                            [rgb(c) for c in ("315629", "537737", "97ae69", "577d3e", "426c35")])
            else:
                mesh.ribbon([joint, tip], [2.4, 1.6], [side]*2, [rgb("315629"), rgb("779552")])
        if i in (2, 6) and not lod:
            top = move(joint, UP, 5.2)
            mesh.stalk(joint, top, .098, rgb("708742"), angle, False)
            mesh.disc(top, UP, 1.17, rgb("c6bea4"), rgb("fff6eb"), 7, .83)


def plantain(mesh, seed):
    lod = mesh.lod
    if lod == 2:
        return
    for k in range(3):
        rng = Random(seed+k*273)
        center = (28.*(k-1), rng.uniform(-3., 3.), -2.6)
        for i in range(11):
            angle = (i+k)*GOLDEN
            reach = rng.uniform(10., 16.)
            lift = rng.uniform(14., 22.)
            if lod and i%2:
                continue
            mesh.blade(center, angle, reach, lift, 8., 3.8 if not lod else 4.6, rgb("304c23"),
                       mul(rgb("749246"), 1.+.14*cos(3.*angle)),
                       steps=3 if not lod else 2, twist=.39*sin(angle), pattern="lance")
        end = move(move(center, radial(k*GOLDEN), 5.), UP, 26.+k*1.7)
        mesh.stalk(center, end, .119, rgb("8d924b"), k, False)
        tip = move(end, UP, 3.61)
        specimens.spike(mesh, end, tip, 1., rgb("59412a"), rgb("b69858"), k, 3 if not lod else 1)


def yarrow(mesh, seed):
    lod = mesh.lod
    if lod == 2:
        return
    for i in range(3):
        rng = Random(seed+i*31)
        p = (30.*(i-1), rng.uniform(-6., 6.), -2.6)
        q = move(move(p, radial(i), 5.), UP, rng.uniform(25., 37.))
        mesh.stalk(p, q, .13, rgb("5b7936"), i, False)
        for j in range(6):
            theta = i+j*GOLDEN
            branch = mix(p, q, .31+.088*j)
            if lod and j%2:
                continue
            mesh.blade(branch, theta, 7., 4., 1., 2.8, rgb("4e692d"), rgb("8fa24c"),
                       pattern="toothed", steps=4 if not lod else 2)
        buds = 4 if not lod else 1
        for j in range(buds):
            tip = move(move(q, radial(j*GOLDEN), 2.35 if not lod else 0.), UP, 2.5+.55*cos(j))
            mesh.ribbon([q, tip], [.22, .17], [radial(j*GOLDEN+1.04)]*2,
                        [rgb("698444"), rgb("8b9952")])
            mesh.disc(tip, UP, 1.27 if not lod else 2., rgb("e7ddc4"), rgb("c2ad60"), 5, .47)


def fringe(mesh, seed, shade):
    """Low, uneven colonies of fine dry grass or darker shade-tolerant rushes."""
    blades = 6 if shade else 8
    bases = ("24331b", "283920", "243821", "2e3b1b")
    tips = (("486b32", "567539", "43652e", "465d27", "75853e") if shade else
            ("617236", "657632", "626d2f", "75823d", "818744"))
    lod = mesh.lod
    for i in range(12):
        rng = Random(seed*713+i)
        theta = i*GOLDEN+rng.uniform(-.45, .45)
        radius = 8.6*sqrt((i+rng.random())/12.)
        point = radius*cos(theta), .75*radius*sin(theta), -2.35
        start = rgb(rng.choice(bases))
        pigment = rgb(rng.choice(tips))
        shade_height = (16. if shade else 11.6)*(1.-.26*radius/9.)*rng.uniform(.73, 1.17)
        for j in range(blades):
            az = theta+j*GOLDEN+rng.uniform(-.52, .52)
            foot = move(point, radial(az), rng.uniform(.12, 1.21))
            rise = shade_height*rng.uniform(.66, 1.19)
            if j == 0:
                rise *= 1.37
            reach = rng.uniform(2.4, 6.3)
            droop = reach*rng.uniform(.15, .81)
            width = (1.01 if shade else .58)*rng.uniform(.69, 1.2)
            tip = mul(pigment, rng.uniform(.67, 1.23))
            if (i+j*3) % 25 == 0:
                tip = rgb("8c7c40")
            twist = rng.uniform(-1.3, 1.3)
            if (lod == 1 and j not in (0, 2, 4)) or (lod == 2 and (j != 0 or i%2)):
                continue
            steps = 1 if lod else (3 if j == 0 else 2 if j in (1, 2) else 1)
            mesh.blade(foot, az, reach, rise, droop, width*(1., 1.9, 3.8)[lod],
                       start, tip, steps=steps, twist=twist)
    if shade and not lod:
        for i in range(2):
            start = (i*8.-3., i*3.-1., -2.)
            tip = move(move(start, radial(i+.41), 3.), UP, 16.+3.*i)
            mesh.stalk(start, tip, .091, rgb("576b39"), i, False)
            for j in range(3):
                angle = j*GOLDEN+i
                p = move(move(tip, radial(angle), .45+.07*j), UP, .75-.15*j)
                mesh.ribbon([tip, p], [.49, .19], [radial(angle+1.3)]*2, [rgb("544020"), rgb("8e7237")])


def model(name, lod, *, arched=True, crowns=False):
    if name not in ALL or lod not in (0, 1, 2):
        raise ValueError(f"Invalid pasture geometry {name} {lod}")
    i = ALL.index(name)
    seed = 43+251*i
    mesh = Mesh(lod)
    if name in FRINGE:
        fringe(mesh, seed, name == "Woodrush")
    else:
        shoots(mesh, seed, i%4, name in EDGE, arched=arched, crowns=crowns)
        if name in FIELD:
            heads(mesh, seed, i)
        else:
            {"WhiteClover": clover, "Plantain": plantain, "Yarrow": yarrow}[name](mesh, seed)
    mesh.triangles[:] = [(a, c, b) for a, b, c in mesh.triangles]
    return mesh
