"""Wind-shaped ling and arching bracken for the high shoulders.

Dimensions are centimetres. The roots, crown positions and main fronds are
generated from the same seeds at all three LODs. The meadow material reads
the vertex pigments and bends the tips without moving the bases.
"""
from math import cos, sin, sqrt
from random import Random

from .forms import Mesh, GOLDEN, UP, cross, mix, move, mul, radial, rgb, sub, unit


SPECIES = ("Heath_A", "Heath_B", "Bracken")
SCREENS = {"Heath_A": (1., .17, .061), "Heath_B": (1., .17, .061), "Bracken": (1., .152, .052)}
LING = (("575936", "665636", "485435", "63663d", "797044"),
        ("54593d", "5a6746", "5c6940", "7c7046", "4d613c"))
TIPS = (("9f765f", "9b7c54", "947368", "ab8166"),
        ("8d656b", "996873", "ae807c", "905d68"))


def _distant(mesh, root, bend, tip, axis, spread, base, hue, top):
    """Keep the basal point and the crest while dropping the lower strip."""
    low = unit(cross(sub(bend, root), axis))
    high = unit(cross(sub(tip, bend), axis))
    shade = move(unit(mix(low, high, .56)), UP, .75)
    a = mesh.vertex(root, low, base, (.5, 0.))
    b = mesh.vertex(move(bend, axis, -spread), shade, mul(hue, .94), (0., .61))
    c = mesh.vertex(move(bend, axis, spread), shade, hue, (1., .61))
    d = mesh.vertex(tip, move(high, UP, .62), top, (.5, 1.))
    mesh.triangles.extend(((a, b, c), (b, d, c)))


def _bush(mesh, variant):
    seed = 7501+1789*variant
    drift = radial(.32 if variant else -.42)
    dark = rgb("332d20")
    for i in range(7):
        rng = Random(seed+i*53)
        theta = i*GOLDEN+rng.uniform(-.24, .24)+1.4*variant
        reach = sqrt((i+.32)/7.)
        x = reach*cos(theta)*(73. if variant else 88.)
        y = reach*sin(theta)*(57. if variant else 49.)
        root = (x*.75, y*.75, -11.2)
        height = rng.uniform(38., 55.)*(1.12-.32*reach)
        crown = move((x, y, height), drift, rng.uniform(9., 18.))
        hue = rgb(rng.choice(LING[variant]))
        blush = rgb(rng.choice(TIPS[variant]))
        flowering = rng.random() < (.66 if variant else .29)
        warm = mix(hue, blush, .45 if flowering else .12)
        # A low, asymmetric mass at long range. The crown bends downwind,
        # alternating its broad and narrow side across neighbouring shoots.
        if mesh.lod == 2:
            end = move(crown, radial(theta), 11.)
            shoulder = move(mix(root, end, .59), radial(theta), 4.)
            _distant(mesh, root, shoulder, end, radial(theta+1.17), 36., dark, hue, warm)
            continue
        # The middle mesh keeps three silhouettes per crown and the same
        # broken crest, with broader branch sections.
        for j in range(8):
            if mesh.lod == 1 and j not in (0, 2, 4):
                continue
            shoot = Random(seed+i*971+j*107)
            a = theta+j*GOLDEN+shoot.uniform(-.21, .21)
            heading, across = radial(a), radial(a+1.57)
            end = move(move(crown, heading, shoot.uniform(10., 29.)), UP, shoot.uniform(-8., 7.))
            elbow = move(mix(root, end, .43), heading, shoot.uniform(2., 9.))
            shade = mul(hue, shoot.uniform(.69, 1.16))
            cap = blush if flowering and j%2 else mul(hue, 1.21)
            if mesh.lod:
                tip = move(mix(elbow, end, .63), drift, 3.)
                mesh.ribbon([root, elbow, tip, end], [6., 24., 20., 0.],
                            [across, across, radial(a+1.22), across], [dark, shade, hue, cap], upright=.58)
                continue
            # One woody leader bearing alternating sprays of small leaves.
            joint = mix(elbow, end, .69)
            mesh.ribbon([root, elbow, joint, end], [1.35, 3.73, 4.93, 0.],
                        [across, across, radial(a+1.29), across], [dark, shade, hue, cap])
            for k in range(4):
                phi = a+(1.35 if k%2 else -1.32)+shoot.uniform(-.27, .27)
                stem = mix(elbow, end, .105+.192*k)
                lead = radial(phi)
                twig = move(move(stem, lead, shoot.uniform(9., 17.)), UP, shoot.uniform(7., 13.))
                bend = move(mix(stem, twig, .61), drift, 1.6)
                axis = radial(phi+1.57)
                tint = warm if k == 3 else mul(hue, shoot.uniform(.88, 1.34))
                mesh.ribbon([stem, bend, twig], [.52, 5.84, 0.],
                            [axis, radial(phi+1.31), axis], [shade, hue, tint], upright=.53)
                if k%2:
                    side = move(move(bend, axis, -4.7), UP, 4.5)
                    mesh.ribbon([mix(stem, bend, .24), side], [3.8, 0.], [lead, lead], [shade, tint])
            if flowering and j%3:
                # Rosy and spent bronze tips intermix within one plant.
                for k, side in enumerate((-1., 1.)):
                    start = mix(joint, end, .25+.23*k)
                    flower = move(move(start, across, 3.1*side), UP, 4.)
                    mesh.ribbon([start, mix(start, flower, .72), flower], [.38, 2.63, 0.],
                                [heading]*3, [hue, blush, mul(blush, 1.33)], upright=.63)


def _bracken(mesh):
    stem = rgb("626236")
    for i in range(12):
        rng = Random(1977+i*809)
        base = (i//3)*GOLDEN
        root = (45.*cos(base), 33.*sin(base), -12.8)
        a = base+(i%3-1)*1.46+rng.uniform(-.47, .47)
        heading, across = radial(a), radial(a+1.5708)
        reach = rng.uniform(42., 67.)
        rise = rng.uniform(58., 89.)
        drop = rng.uniform(14., 39.)
        sway = rng.uniform(-9., 9.)
        shade = rgb(rng.choice(("364927", "474e28", "35482b")))
        hue = rgb(rng.choice(("71833d", "778145", "5c763b", "648048", "897947")))
        tip = mul(hue, rng.uniform(1.09, 1.35))

        def arc(t):
            # Stiff green stipe below the arch, the blade turning out at
            # its shoulder. Old leaves hang below the central branch.
            point = move(move(root, heading, reach*t*t), across, sway*sin(3.14*t))
            return move(point, UP, rise*t*(1.83-.83*t)-drop*t**4)

        if mesh.lod == 2:
            if i%4 != 3:
                _distant(mesh, root, arc(.72), arc(1.), across, 8.5, shade, hue, tip)
            continue
        if mesh.lod == 1:
            mesh.ribbon([root, arc(.31), arc(.54), arc(.75), arc(.88), arc(1.)],
                        [.81, 1.2, 19.8, 12.6, 8.6, 0.], [across]*6,
                        [shade, shade, hue, mul(hue, .86), hue, tip])
            continue
        mesh.ribbon([root]+[arc(j*.125) for j in range(1, 9)],
                    [1.14, 1.04, .94, .81, .75, .68, .59, .47, 0.], [across]*9,
                    [shade, stem, stem, stem, hue, hue, hue, hue, tip])
        for k in range(6):
            for sign in (-1., 1.):
                t = .394+k*.091+sign*.012
                p = arc(t)
                span = (20.-12.*(k/5.)**1.65)*rng.uniform(.82, 1.07)
                side = mul(across, sign)
                end = move(move(move(p, side, span), heading, span*.36), UP, rng.uniform(-6., 4.))
                mid = move(mix(p, end, .54), UP, 1.9)
                tint = mul(hue, rng.uniform(.86, 1.22))
                mesh.ribbon([p, mid, end], [1.2, .308*span, 0.],
                            [heading]*3, [shade, tint, tip], upright=.43)
                for q in range(4):
                    start = mix(p, end, .13+.17*q)
                    leaf = move(move(move(start, heading, span*(.34 if q%2 else -.29)),
                                     side, 3.1), UP, 1.86)
                    mesh.ribbon([start, leaf], [.248*span, 0.], [side]*2, [hue, tint])


def model(kind, lod):
    if kind not in SPECIES or lod not in (0, 1, 2):
        raise ValueError(f"Unknown upland specimen {kind}, LOD {lod}")
    mesh = Mesh(lod)
    if kind == "Bracken":
        _bracken(mesh)
    else:
        _bush(mesh, int(kind == "Heath_B"))
    return mesh
