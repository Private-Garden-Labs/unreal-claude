"""Rooted freshwater silhouettes, in centimetres, for the Vale lake shelves.

All three detail levels follow the same stems. Bent branches, damaged tips
and pigment are seeded by specimen. Vertex alpha is compliance in the flow.
"""
from math import cos, sin, tau, pi
from random import Random

from .forms import Mesh, UP, GOLDEN, add, cross, length, mix, move, mul, radial, rgb, sub, unit


SPECIES = ("Quillwort", "Milfoil", "Stonewort", "Pondweed", "LakeMoss")
VARIANTS = "AB"
# Height scale of the flexible part in cm and maximum response to a wave.
FLEX = dict(Quillwort=(18., .28), Milfoil=(56., .96), Stonewort=(41., .74),
            Pondweed=(59., 1.), LakeMoss=(12., .31))


def shoot(mesh, points, width, colors, side=0.):
    """Tubular rachis up close, then a bent, tapered silhouette."""
    n = len(points)
    if not mesh.lod:
        mesh.tube(points, [width*(.58-.27*i/(n-1)) for i in range(n)], colors, 4)
    else:
        mesh.ribbon(points, [1.32*width]*(n-1)+[.71*width],
                    [radial(side+i*.27) for i in range(n)], colors, upright=.12)


def nap(mesh, a, b, side, width, tint, end):
    """One tapering leaflet, with an explicit root edge and tip."""
    mesh.ribbon([a, b], [width, 0.], [side]*2, [tint, end], upright=.19)


def stipe(root, rise, spread, phase, lean, t):
    # A younger growing tip curls back into the light after a long arc.
    x = spread*t*(.21+.79*t)+lean*sin(pi*t)
    return (root[0]+x, root[1]+.31*spread*sin(phase+2.7*t)*t,
            root[2]+rise*t+.04*rise*t*sin(phase+3.1*t))


def broad_blade(mesh, base, angle, reach, height, width, curl, root, tip, damaged, quill=False):
    """Keel a leaf and let the two margins terminate at different heights."""
    n = (5 if quill else 8, 3 if quill else 4, 2)[mesh.lod]
    bend = radial(angle)
    tangent = radial(angle+pi*.5)
    rows = []
    for i in range(n+1):
        t = i/n
        extend = reach*t*(.34+.66*t) if quill else reach*t
        z = height*t + (.07 if quill else .26)*height*sin(pi*t)
        p = move(move(base, bend, extend), UP, z)
        p = move(p, tangent, width*.38*sin(t*pi)*curl)
        axis = radial(angle+pi*.5+curl*(.74*t*t-.14))
        normal = unit(cross(add(mul(bend, reach), mul(UP, height)), axis))
        tint = mix(root, tip, t**.71)
        if i == n and not damaged:
            row = [mesh.vertex(p, normal, tint, (.5, 1.))]
        else:
            profile = (1.-.78*t**1.6) if quill else .129+.92*sin(pi*t*.977)**.78
            if damaged:
                profile = (1.-.50*t**1.6) if quill else .16+.91*sin(pi*t*.77)**.79
            columns = (-1., 0., 1.) if not mesh.lod else (-1., 1.)
            row = []
            for side in columns:
                ripple = .09*side*sin(13.*t+angle) if not quill else .018*side
                q = move(p, axis, .5*profile*width*side)
                q = move(q, normal, width*profile*(ripple+(.124 if side == 0. else 0.)))
                color = mul(tint, 1.22 if side == 0. else 1.+.081*side)
                if damaged and i == n:
                    loss = (1.-abs(side))*.87+max(0., side*curl)*.45
                    q = move(q, unit(add(mul(bend, reach), mul(UP, height))), -loss*min(1.13, width*.79))
                    color = mix(color, rgb("d3b270"), .72 if side else .36)
                row.append(mesh.vertex(q, move(normal, axis, .29*side), color, ((side+1.)*.5, t)))
        if rows:
            last = rows[-1]
            for j, (a, b) in enumerate(zip(last, last[1:])):
                if len(row) == 1:
                    mesh.triangles.append((a, b, row[0]))
                else:
                    c, d = row[j:j+2]
                    mesh.triangles.extend(((a, b, d), (a, d, c)))
        rows.append(row)


def quillwort(mesh, seed, variant):
    for j in range(2+variant):
        centre = (0., 0., -3.4) if j == 0 else move((0., 0., -3.4), radial(j*3.1), 9.+j)
        size = (1., .86, .65)[j]
        for i in range(23-j*4):
            if mesh.lod == 1 and i%3 == 1 or mesh.lod == 2 and i%4:
                continue
            rng = Random(seed+157*j+43*i)
            a = i*GOLDEN+j*.85+rng.uniform(-.13, .13)
            old = (i+.65)/(23.-j*4)
            browsed = old > .27 and rng.random() < .175
            root = move(centre, radial(a), 1.7*old)
            length = rng.uniform(19., 29.)*size*(.72 if browsed else 1.)
            reach = length*(.07+.62*old)
            height = length*(1.-.71*old*old)
            tone = mix(rgb("9ebd61"), rgb("476325"), old)
            if old > .81 and i%2:
                tone = rgb("998540")
            broad_blade(mesh, root, a, reach, height, rng.uniform(.53, .88)*(1., 1.27, 1.77)[mesh.lod],
                        rng.uniform(-.96, .96), rgb("76663d"), mul(tone, rng.uniform(.67, 1.12)),
                        browsed, True)


def segmented(mesh, seed, variant, kind):
    """Open nodes on mature stems and short, closely packed terminal whorls."""
    pond = kind == "Pondweed"
    stone = kind == "Stonewort"
    stems = 2 if not stone else 3
    for j in range(stems):
        rng = Random(seed+j*113)
        start = move((0., 0., -4.5), radial(1.7+j*3.), j*4.5)
        phase = rng.uniform(0., tau)
        height = rng.uniform(.84, 1.19)*FLEX[kind][0]*(1.-.145*j)*(1. if not variant else 1.13)
        spread = rng.uniform(.14, .31)*height
        lean = rng.uniform(-.16, .08)*height
        n = (8 if pond else 7 if stone else 9)+variant-j
        points = [stipe(start, height, spread, phase, lean, 1.-(1.-i/n)**1.39) for i in range(n+1)]
        lower = rgb("955138" if kind == "Milfoil" else "695632")
        upper = rgb("a0b559" if pond else "89ac4e" if stone else "b3c062")
        head = [mix(lower, upper, i/n) for i in range(n+1)]
        keep = [i for i in range(n+1) if mesh.lod < 2 or i in (0, n//2, n)]
        shoot(mesh, [points[i] for i in keep], (.39 if pond else .29 if stone else .31)*(1., 1.6, 2.4)[mesh.lod],
              [head[i] for i in keep], phase)
        for i, p in enumerate(points[1:], 1):
            if mesh.lod == 2 and (i < n-2 or j > 1):
                continue
            if mesh.lod == 2 and i < n:
                p = mix(points[n//2], points[-1], (i-n//2)/(n-n//2))
            if mesh.lod == 1 and not pond and i%3 == 1 and i != n:
                continue
            rng = Random(seed+671*j+47*i)
            scale = (.54+.58*sin(.84*pi*i/n))*(.67 if i == n else 1.)
            angle = phase+GOLDEN*i
            base = mix(rgb("3b4e23"), rgb("52823f"), i/n)
            tip = mix(rgb("92713c"), upper, i/n)
            if pond:
                damaged = i != n and rng.random() < .23
                span = rng.uniform(10., 17.5)*scale*(.67 if damaged else 1.)
                broad_blade(mesh, p, angle, span*(.96-.32*i/n), span*(.24+.56*i/n),
                            rng.uniform(2.2, 4.1)*scale, rng.uniform(-1.3, 1.3),
                            base, mul(tip, rng.uniform(.71, 1.13)), damaged)
                continue
            count = 6 if stone else 4
            for k in range(count):
                a = angle+tau*k/count+rng.uniform(-.11, .11)
                reach = rng.uniform(4.5, 8.)*scale*(1.12 if stone else 1.)
                rise = reach*(.29+.56*i/n+.16*cos(a))
                browsed = i != n and rng.random() < .083
                if browsed:
                    reach *= .61
                    rise *= .68
                if mesh.lod == 2 and k%2:
                    continue
                axis, side = radial(a), radial(a+pi*.5)
                end = move(move(p, axis, reach), UP, rise)
                pigment = rgb("98763a") if browsed else mul(tip, .9+.18*sin(a))
                if mesh.lod == 2:
                    nap(mesh, p, end, side, 1.73, base, pigment)
                    continue
                if stone:
                    joint = mix(p, end, .59)
                    width = .35 if not mesh.lod else .63
                    mesh.ribbon([p, joint, end], [width, width*.83, 0.], [side]*3,
                                [base, mix(base, pigment, .5), pigment])
                    if not browsed and not mesh.lod:
                        limb = move(move(end, side, reach*.24), UP, .73)
                        nap(mesh, joint, limb, side, width*.76, base, pigment)
                        if (i+k)%3 == 1:
                            nap(mesh, joint, move(end, side, -.22*reach), side, width*.57, base, pigment)
                    if not mesh.lod and k == 1 and i%3 == 2:
                        mesh.disc(joint, unit(add(UP, axis)), .21, rgb("745133"), rgb("bd7e3d"), 5, .15)
                else:
                    mid = move(mix(p, end, .54), UP, -.41)
                    mesh.ribbon([p, mid, end], [.29, .21, 0.], [side]*3,
                                [base, mix(base, pigment, .5), pigment])
                    # Individual pinnae are rooted on the two exact rachis segments.
                    for t in ((.22, .39, .54, .69, .83) if not mesh.lod else (.43,)):
                        node = mix(p, mid, t/.54) if t <= .54 else mix(mid, end, (t-.54)/.46)
                        for sign in (-1., 1.):
                            tooth = move(move(node, axis, .24*reach), side, sign*(.41-.19*t)*reach)
                            tooth = move(tooth, UP, .36+rise*.17)
                            nap(mesh, node, tooth, axis, .31 if not mesh.lod else .79, base, pigment)


def bryophytes(mesh, seed, variant):
    """Trailing submerged moss with sickle leaves climbing short upturned tips."""
    for j in range(10+variant*3):
        if mesh.lod == 2 and j%2:
            continue
        rng = Random(seed+357*j)
        a = j*GOLDEN+variant*.4
        axis = radial(a)
        root = move((0., 0., -3.9), axis, rng.uniform(0., 8.))
        height = rng.uniform(8.7, 17.3)
        reach = rng.uniform(7., 13.)
        n = 7
        points = []
        tones = []
        for i in range(n+1):
            t = i/n
            p = move(root, axis, reach*sin(1.71*t))
            p = move(p, UP, height*(.69*t+.31*t*t))
            points.append((p[0]+3.*t*t, p[1]+2.*sin(pi*t), p[2]))
            tones.append(mix(rgb("364325"), rgb("91a647" if not variant else "799950"), t))
        idx = range(n+1) if not mesh.lod else (0, 3, 5, 7) if mesh.lod == 1 else (0, 4, 7)
        mesh.ribbon([points[i] for i in idx], [(1.26, 1.68, 3.44)[mesh.lod]]*(len(idx)-1)+[0.],
                    [radial(a+1.57+i*.17) for i in idx], [tones[i] for i in idx])
        if mesh.lod == 2:
            continue
        for i in range(2, n+1):
            if mesh.lod and i%2:
                continue
            for k in range(3 if not mesh.lod else 2):
                b = a+i*.91+k*tau/(3. if not mesh.lod else 2.)
                side = radial(b+1.57)
                tip = move(move(points[i], radial(b), rng.uniform(1.1, 2.34)), UP, rng.uniform(1.53, 2.94))
                if mesh.lod:
                    nap(mesh, points[i], tip, side, 1.54, tones[i], mul(tones[i], 1.3))
                else:
                    curl = move(mix(points[i], tip, .56), side, .39)
                    mesh.ribbon([points[i], curl, tip], [.74, 1.23, 0.], [side]*3,
                                [tones[i], mul(tones[i], .94), mul(tones[i], 1.34)], fold=.13)


def model(kind, variant, lod):
    if kind not in SPECIES or variant not in VARIANTS or len(variant) != 1 or lod not in (0, 1, 2):
        raise ValueError(f"Unknown aquatic specimen {kind} {variant} LOD {lod}")
    m = Mesh(lod)
    v = int(variant == "B")
    seed = 12091+SPECIES.index(kind)*2711+v*173
    if kind == "Quillwort":
        quillwort(m, seed, v)
    elif kind == "LakeMoss":
        bryophytes(m, seed, v)
    else:
        segmented(m, seed, v, kind)
    height, softness = FLEX[kind]
    for i, (p, col) in enumerate(zip(m.positions, m.colors)):
        alpha = min(1., max(0., p[2]/height))**1.46*softness
        m.colors[i] = (*col[:3], alpha)
    # Geometry Script consumes clockwise front faces. The material flips
    # back-face normals, so collapsed leaf edges still need a consistent top.
    for i, (a, b, c) in enumerate(m.triangles):
        p, q, r = m.positions[a], m.positions[b], m.positions[c]
        face = cross(sub(q, p), sub(r, p))
        if length(face) < .00001:
            raise ValueError(f"Collapsed {kind} leaf {i}")
        if sum(x*(u+v+w) for x, u, v, w in zip(face, m.normals[a], m.normals[b], m.normals[c])) > 0.:
            m.triangles[i] = a, c, b
    return m
