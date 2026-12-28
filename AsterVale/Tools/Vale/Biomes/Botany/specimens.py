"""Parametric meadow, fen and crop species. All dimensions are centimetres."""
from math import cos, sin, sqrt, tau
from random import Random

from .forms import Mesh, GOLDEN, UP, add, cross, frame, mix, move, mul, radial, rgb, sub, unit


def anchor(rng, radius, depth=4.5):
    return (*mul(radial(rng.random()*tau), radius*rng.random()**.5)[:2], -depth)


def on_stem(root, mid, tip, t):
    return mix(root, mid, t*2.) if t <= .5 else mix(mid, tip, t*2.-1.)


def spike(mesh, base, tip, width, bottom, top, angle, lobes=5):
    """Fold a pair of opposed hulls around a raceme's axis."""
    p = mix(base, tip, .47)
    for i in range(lobes):
        d = radial(angle + tau*i/lobes)
        side = cross(UP, d)
        centerline = [base, move(p, d, .41*width), tip]
        mesh.ribbon(centerline, [width*.18, width*.76, 0.], [side]*3,
                    [bottom, mix(bottom, top, .5), top], .13 if mesh.lod == 0 else 0.)


def panicle(mesh, base, angle, height, spread, color, count):
    """Open silver heads on meadow grass, pendulous plumes on common reeds."""
    lod = mesh.lod
    axis = radial(angle)
    tip = move(move(base, axis, spread*.72), UP, height)
    if lod == 2:
        mesh.ribbon([base, mix(base, tip, .59), tip], [.8, spread*1.1, 0.],
                    [cross(UP, axis)]*3, [mul(color, .55), color, mul(color, 1.18)])
        return
    mesh.ribbon([base, tip], [.34, .15], [cross(UP, axis)]*2, [mul(color, .65), color])
    for i in range(count):
        if lod and i%2:
            continue
        a = angle+i*GOLDEN
        t = i/count
        start = mix(base, tip, t*.9)
        end = move(move(start, radial(a), spread*(1.-t*.78)), UP, height*(.29-.18*t))
        end = move(end, axis, .24*spread)
        mid = move(mix(start, end, .59), UP, height*.088)
        width = spread*(.21 if not lod else .35)
        cols = [mul(color, .42), mul(color, .81+.17*sin(a)), mul(color, 1.21)]
        mesh.ribbon([start, mid, end], [.1, width, 0.], [radial(a+1.27)]*3, cols)
        if lod == 0 and spread >= 3.:
            end2 = move(move(end, radial(a+.8), spread*.33), UP, height*.13)
            mesh.ribbon([mix(start, mid, .56), end2], [width*.74, 0.], [radial(a+2.)]*2, cols[1:])


def tillers(mesh, seed, variant):
    # A shorter, grazed layer between the taller flowering clumps. Spread
    # low shoots around an irregular oval so repeated patches interlock.
    lod = mesh.lod
    groups = 19 if variant else 22
    for i in range(groups):
        rng = Random(seed*11+i*149)
        a = i*GOLDEN + rng.uniform(-.35, .35)
        reach = 51.*sqrt((i+rng.random())/groups)
        center = (reach*cos(a), reach*sin(a)*(.77 if variant else .89), -6.1)
        height = rng.uniform(20., 32.)+3.*variant
        end = rgb(rng.choice(("899849", "7c913f", "788944", "64743a", "97a05a")))
        start = rgb(rng.choice(("2b361b", "30351c", "343c19")))
        for j in range(7):
            angle = a+j*GOLDEN+rng.uniform(-.36, .36)
            offset = rng.uniform(.7, 4.)
            root = move(center, radial(angle), offset)
            h = height*rng.uniform(.78, 1.24)
            leaf = h*rng.uniform(.23, .79)
            droop = min(.67*h, leaf*rng.uniform(.32, .91))
            twist = rng.uniform(-.94, .94)
            width = rng.uniform(.93, 1.51)
            pigment = mul(end, rng.uniform(.59, 1.16))
            if (i+3*j)%16 == 3:
                pigment = rgb("b2a46d")
            if (lod == 1 and j%2 == 1) or (lod == 2 and (j != 2 or i%3 == 0)):
                continue
            mesh.blade(root, angle, leaf, h, droop, width*(1., 1.58, 3.74)[lod],
                       start, pigment, steps=(2, 1, 1)[lod], twist=twist,
                       fold=.086 if lod == 0 and j%3 == 0 else 0.)


def fringe(mesh, seed, variant):
    """Optional low shoots between neighbouring meadow patches."""
    for i in range(24 if variant else 21):
        rng = Random(seed*213+i*139)
        theta = i*GOLDEN + rng.uniform(-.135, .135)
        radius = rng.uniform(43., 61.)
        center = radius*cos(theta), .94*radius*sin(theta), -8.7
        top = rgb(rng.choice(("879b47", "869340", "6e8943", "7c9842", "9e9a59")))
        root = rgb("27351d" if variant else "253319")
        for j in range(5):
            angle = theta+j*GOLDEN+rng.uniform(-.31, .31)
            foot = move(center, radial(angle), rng.uniform(.15, 2.24))
            height, width = rng.uniform(19., 30.), rng.uniform(.81, 1.52)
            reach, bend = rng.uniform(5.2, 9.1), rng.uniform(1.3, 5.2)
            color = mul(top, rng.uniform(.65, 1.13))
            if (mesh.lod == 1 and j%2) or (mesh.lod == 2 and (j != 3 or i%3)):
                continue
            mesh.blade(foot, angle, reach, height, bend, width*(1., 1.75, 3.2)[mesh.lod],
                       root, color, steps=(2, 1, 1)[mesh.lod], twist=.79*cos(theta+j*2.7))
        if mesh.lod != 0 or i%6:
            continue
        # A few trifoliate leaves on the short, well-lit edge.
        joint = move(center, UP, rng.uniform(14., 19.))
        mesh.stalk(center, joint, .12, rgb("557537"), theta, detail=False)
        for j in range(3):
            angle = theta+tau*j/3.
            side = radial(angle+.25*tau)
            tip = move(move(joint, radial(angle), rng.uniform(2.5, 3.7)), UP, rng.uniform(.3, 1.3))
            mid = move(mix(joint, tip, .63), UP, .38)
            mesh.ribbon([joint, mid, tip], [.22, 2.16, 1.13], [side]*3,
                        [rgb("36572a"), rgb("789249"), rgb("4e752d")], fold=.12)


def verge(mesh, seed, variant):
    """Grazed fescue with white clover or ribwort beside worn tracks."""
    lod = mesh.lod
    dark = rgb("293a1b")
    for i in range(10):
        rng = Random(seed*73+i*197)
        theta = i*GOLDEN + rng.uniform(-.35, .35)
        radius = 15.*sqrt((i+rng.random())/10.)
        center = radius*cos(theta), .82*radius*sin(theta), -3.4
        top = rgb(rng.choice(("87974c", "749442", "657937", "7f9542", "7b8548")))
        for j in range(6):
            angle = theta+j*GOLDEN+rng.uniform(-.43, .43)
            foot = move(center, radial(angle), rng.uniform(.14, 1.32))
            height, width = rng.uniform(11., 20.), rng.uniform(.61, 1.21)
            reach, bend = rng.uniform(3.2, 8.6), rng.uniform(1.3, 5.2)
            color = mul(top, rng.uniform(.65, 1.13))
            if (lod == 1 and j%2) or (lod == 2 and (j != 3 or i%3 == 0)):
                continue
            mesh.blade(foot, angle, reach, height, bend, width*(1., 1.69, 3.21)[lod],
                       dark, color, steps=(2, 1, 1)[lod], twist=.79*cos(theta+j*2.7))
    center = (1.7, -1.3, -3.1)
    if variant:
        # A spreading rosette and dusted brown seed spikes.
        for i in range(12):
            rng = Random(seed*37 + i)
            angle = i*GOLDEN+rng.uniform(-.19, .19)
            if lod == 2 and i%3:
                continue
            mesh.blade(center, angle, rng.uniform(10., 16.), rng.uniform(13., 17.),
                       rng.uniform(4.5, 9.2), (3.3, 4.2, 5.4)[lod],
                       rgb("304c23"), mul(rgb("749246"), rng.uniform(.75, 1.12)),
                       steps=(6, 3, 1)[lod], twist=.4*sin(angle),
                       fold=.113 if not lod else 0., pattern="lance")
        for i in range(3 if lod < 2 else 1):
            theta = i*GOLDEN
            tip = move(move(center, radial(theta), 4.+i*1.1), UP, 23.-1.4*i)
            mesh.stalk(center, tip, .108, rgb("7d874d"), theta, detail=False)
            end = move(tip, unit(sub(tip, center)), 3.6)
            if lod:
                mesh.ribbon([tip, end], [1.01, .7], [radial(theta+.77)]*2,
                            [rgb("655035"), rgb("c6ad75")])
            else:
                spike(mesh, tip, end, .90, rgb("59412a"), rgb("af9862"), theta, 4)
                mesh.disc(mix(tip, end, .72), UP, .58, rgb("dec997"), rgb("826741"), 8, .26)
    else:
        # Trifoliate leaves on stalks with a pale chevron and a pencil-thin rib.
        for i in range(11):
            angle = i*GOLDEN
            rng = Random(seed*181 + i)
            base = move(center, radial(angle), rng.uniform(.3, 8.3))
            joint = move(move(base, radial(angle), 3.), UP, rng.uniform(9.4, 15.8))
            if lod == 2 and i%3:
                continue
            if lod < 2:
                mesh.stalk(base, joint, .107, rgb("5b713b"), angle, detail=False)
            for j in range(3):
                theta = angle+j*tau/3.
                side = radial(theta+.25*tau)
                tip = move(move(joint, radial(theta), rng.uniform(2.7, 4.2)), UP, rng.uniform(.4, 1.7))
                mid = move(mix(joint, tip, .63), UP, .44)
                if lod == 0:
                    mesh.ribbon([joint, mix(joint, mid, .66), mid, mix(mid, tip, .45), tip],
                                [.21, 2.19, 2.57, 2.41, 1.14], [side]*5,
                                [rgb(c) for c in ("315629", "537737", "98ad69", "577d3e", "426c35")],
                                fold=.14)
                elif lod == 1:
                    mesh.ribbon([joint, mid, tip], [.22, 2.61, 1.4], [side]*3,
                                [rgb("315629"), rgb("789249"), rgb("426c35")])
                else:
                    mesh.ribbon([joint, tip], [3.7, 0.], [side]*2, [rgb("315629"), rgb("72954b")])
        tip = (1., -.4, 19.5)
        mesh.stalk(center, tip, .12, rgb("6c8147"), 1.3, detail=False)
        if lod == 0:
            for i in range(23):
                t = (i+.5)/23.
                top = move(move(tip, radial(i*GOLDEN), 1.21*sqrt(1.-t*t)), UP, -1.04+2.32*t)
                mesh.ribbon([tip, top], [.47, .32], [radial(i*GOLDEN+.7)]*2,
                            [rgb("9d8b63"), rgb("d9d4af")])
        else:
            mesh.disc(tip, UP, 1.3, rgb("98916a"), rgb("dbd4b0"), 5, 1.24)


def grass(mesh, seed, variant):
    lod = mesh.lod
    tillers(mesh, seed, variant)
    for i in range(5 if not variant else 6):
        rng = Random(seed+i*293)
        center = anchor(rng, 23., 5.)
        growth = rng.uniform(.79, 1.16) * (.93 if not variant else 1.08)
        start = rgb(rng.choice(("303d1a", "34431b", "363e1f")))
        tip = rgb(rng.choice(("839947", "7d9342", "8ca651", "667e37", "96a555")))
        for j in range(11):
            a = j*GOLDEN + i*2.7 + rng.random()*.52
            base = move(center, radial(a), rng.uniform(.35, 3.6))
            height = growth*rng.uniform(29., 55.)
            width = rng.uniform(.53, 1.13)
            reach = height*rng.uniform(.14, .72)
            droop = reach*rng.uniform(.21, 1.03)
            twist = rng.uniform(-.88, .88)
            color = mul(tip, rng.uniform(.59, 1.26))
            if (j+2*i)%7 == 0:
                color = rgb("b5ab65" if variant else "aca260")
                height *= .78
                droop *= 1.36
            if (lod == 1 and j%3 == 2) or (lod == 2 and j%3):
                continue
            mesh.blade(base, a, reach, height, min(droop, .79*height),
                       width*(1., 1.42, 2.65)[lod], start, color,
                       steps=(4, 2, 1)[lod], twist=twist)
        if variant and i%2 == 0:
            end = move(move(center, radial(i), rng.uniform(2., 9.)), UP, rng.uniform(46., 64.))
            mesh.stalk(center, end, .092, rgb("8a9651"), i, detail=False)
            panicle(mesh, end, i+.4, rng.uniform(6., 12.), 1.7, rgb("c9be82"), 7)


def wetland(mesh, seed, variant, cattail):
    lod = mesh.lod
    base_color = rgb("384724" if cattail else "4b532a")
    tips = ("89944e", "617c39", "6e8433", "839346") if cattail else (
        "718844", "90a055", "90a34d", "abb06a")
    count = (2 if not variant else 3) if cattail else (4 if not variant else 5)
    for i in range(count):
        rng = Random(seed+i*71)
        root = anchor(rng, 15. if cattail else 18., 11.)
        a = rng.random()*tau
        h = rng.uniform(113., 162.) * (1. if not variant else .88)
        reach = rng.uniform(7., 28.)
        tip = move(move(root, radial(a), reach), UP, h)
        stem_color = rgb("88964b" if cattail else "8a8e4e")
        mid = mesh.stalk(root, tip, .53 if cattail else .36, stem_color, a)

        for j in range(8 if cattail else 7):
            phi = a+j*(GOLDEN if cattail else 3.05)+rng.uniform(-.4, .4)
            end = rgb(rng.choice(tips))
            width = rng.uniform(1.37, 2.57)
            if cattail:
                start = move(root, radial(phi), rng.uniform(1., 4.))
                height = h*rng.uniform(.64, 1.17)
                spread = height*rng.uniform(.11, .38)
                droop = spread*rng.uniform(.42, 1.32)
            else:
                start = on_stem(root, mid, tip, .12+.105*j)
                spread = rng.uniform(17., 42.)
                height = spread*rng.uniform(.5, 1.12)
                droop = height*rng.uniform(.36, 1.52)
            twist = rng.uniform(-.75, .85)
            shade = rng.uniform(.67, 1.06)
            if j == 0 and i%2:
                end = rgb("a69355")
                droop *= 1.27
            if (lod == 1 and j%4 == 2) or (lod == 2 and j%3):
                continue
            mesh.blade(start, phi, spread, height, min(droop, height*1.2),
                       width*(1., 1.25, 2.1)[lod], base_color, mul(end, shade),
                       steps=(5, 3, 2)[lod], twist=twist,
                       fold=.115 if lod == 0 else 0., pattern="strap" if cattail else "blade")
        if cattail:
            axis = unit(sub(tip, mid))
            length = rng.uniform(14., 24.)
            width = rng.uniform(1.02, 1.66)
            brown = rgb("62402c" if (variant+i)%2 == 0 else "77543b")
            if lod == 0:
                pts = [move(tip, axis, t*length) for t in (0., .07, .27, .87, .97, 1.)]
                radii = [width*t for t in (.46, .94, 1., .97, .81, .39)]
                colors = [rgb("8a7246"), mul(brown, .67), brown, mul(brown, 1.12),
                          rgb("886344"), rgb("ab8852")]
                mesh.tube(pts, radii, colors, 7)
            elif lod == 1:
                pts = [move(tip, axis, t*length) for t in (0., .14, .94, 1.)]
                mesh.tube(pts, [width*.5, width, width, width*.5],
                          [mul(brown, .55), brown, brown, rgb("956f4a")], 4)
            else:
                mesh.ribbon([tip, move(tip, axis, length)], [width*2.3]*2,
                            [radial(a)]*2, [brown, rgb("896749")])
            if lod != 2:
                start = move(tip, axis, length*.97)
                mesh.stalk(start, move(start, axis, 4.7), .13, rgb("b99c57"), a, False)
        else:
            plume = rgb("b1a073" if variant else "9d885b")
            panicle(mesh, tip, a, rng.uniform(15., 26.), rng.uniform(4.5, 8.), plume, 20)


def rosette(mesh, seed, center, num, scale):
    rng = Random(seed)
    for i in range(num):
        a = i*GOLDEN + rng.random()
        reach = rng.uniform(9., 19.)*scale
        rise = rng.uniform(10., 28.)*scale
        droop = reach*rng.uniform(.25, .71)
        tint = rgb(rng.choice(("78953e", "6e963e", "799248", "677c35")))
        if mesh.lod == 2 and i%2:
            continue
        mesh.blade(center, a, reach, rise, droop, scale*(2.15+mesh.lod*.65),
                   rgb("344d25"), tint, steps=(8, 3, 2)[mesh.lod],
                   pattern="toothed", fold=.13 if mesh.lod == 0 else 0.)


def oxeye(mesh, seed, variant):
    lod = mesh.lod
    count = 5 if variant else 7
    rosette(mesh, seed, (0., 0., -3.), 11, 1.21)
    for i in range(count):
        rng = Random(seed+i*117)
        # Disperse heads around the rosette with independent lean and tilt.
        a = i*GOLDEN+rng.uniform(-.31, .31)
        root = move((0., 0., -4.), radial(a), rng.uniform(5., 12.))
        lift = rng.uniform(37., 72.)*(.92 if variant else 1.)
        p = move(move(root, radial(a), rng.uniform(6., 18.)), UP, lift)
        sun = unit(move(UP, radial(a+.2), rng.uniform(.14, .82)))
        r, f = frame(sun)
        mid = mesh.stalk(root, p, .14, rgb("728140"), a)
        for j in range(3 if lod == 0 else 1):
            t = .23+.164*j
            mesh.blade(on_stem(root, mid, p, t), a+j*2.83, 6.-j, 6.-j, 1.4,
                       1.45-j*.27, rgb("435d23"), rgb("799346"),
                       steps=6 if lod == 0 else 2, pattern="toothed")
        if i == count-1:
            spike(mesh, p, move(p, sun, 1.75), 1.59, rgb("557231"), rgb("d8d694"), a, 4)
            continue
        radius = rng.uniform(2.42, 3.42)
        yellow = rgb("e7a024" if variant else "dd9117")
        white = rgb("f4f2df" if not variant else "f1edde")
        center = radius*.318
        if lod < 2:
            n = 18+i%3 if lod == 0 else 10
            for j in range(n):
                theta = tau*j/n + rng.uniform(-.059, .059)
                direction = add(mul(r, cos(theta)), mul(f, sin(theta)))
                side = cross(sun, direction)
                reach = rng.uniform(.86, 1.07)*radius
                width = tau*radius/n*rng.uniform(.62, .92)
                tilt = rng.uniform(-.54, .35)*radius*.33
                stem = move(p, direction, .63*center)
                middle = move(move(p, direction, reach*.72), sun, .24+tilt*.45)
                end = move(move(p, direction, reach), sun, tilt)
                colors = [rgb("e2be69"), mul(white, .94), white]
                if lod == 0:
                    shoulder = move(move(p, direction, reach*.93), sun, .125+tilt)
                    mesh.ribbon([stem, middle, shoulder, end], [width*.28, width, width*.91, width*.66],
                                [side]*4, [*colors, mul(white, .97)], fold=.105, upright=0.)
                else:
                    mesh.ribbon([stem, middle, end], [width*.47, width*1.28, width*.82],
                                [side]*3, colors, upright=0.)
            foot = move(p, sun, -.32)
            mesh.tube([foot, p], [.29, center*.77], [rgb("4c6228"), rgb("769235")], 5, False)
        else:
            mesh.disc(p, sun, radius*.86, white, rgb("d9cd87"), 8, .13)
        cone = move(p, sun, .18)
        mesh.disc(cone, sun, center*1.1, yellow, rgb("ffd65a"), (14, 8, 5)[lod], .43)
        if lod == 0:
            # Small orange disc florets sit just above the centre dome.
            for j in range(18):
                t = (j/18.)**.5
                d = add(mul(r, cos(j*GOLDEN)), mul(f, sin(j*GOLDEN)))
                center_floret = move(move(cone, d, t*center), sun, .48-.37*t)
                mesh.disc(center_floret, sun, .14, rgb("ebaf23"), rgb("ffdd61"), 3, .06)


def lupin(mesh, seed, variant):
    lod = mesh.lod
    base = rgb("433177" if variant else "243986")
    fresh = rgb("9467bb" if variant else "638bc9")
    pale = rgb("decae7" if variant else "b6c6e2")
    for i in range(3 if not variant else 2):
        rng = Random(seed+83*i)
        a = GOLDEN*i + seed*.51
        root = move((0., 0., -4.), radial(a), rng.uniform(3., 9.))
        rise = rng.uniform(42., 67.)
        neck = move(move(root, radial(a), rng.uniform(8., 16.)), UP, rise)
        length = rng.uniform(22., 34.)
        axis = unit(move(UP, radial(a), rng.uniform(.07, .37)))
        tip = move(neck, axis, length)
        mid = mesh.stalk(root, neck, .245, rgb("617835"), a)
        mesh.stalk(neck, tip, .16, rgb("879b54"), a, False)

        for j in range(4):
            t = .15+j*.195
            angle = a+j*GOLDEN+.38
            outward = rng.uniform(10., 15.)*(1.-t*.39)
            base_leaf = on_stem(root, mid, neck, t)
            center = move(move(base_leaf, radial(angle), outward), UP, rng.uniform(4., 7.))
            tint = rgb(("649342", "507f43", "698c49", "769047")[j])
            if lod == 2 and j%2:
                continue
            mesh.stalk(base_leaf, center, .13, rgb("668045"), angle, False)
            for k in range((8, 6, 4)[lod]):
                theta = angle + k*tau/(8, 6, 4)[lod]
                leaflet = (9.1+1.6*cos(theta-angle))*(1.-.48*t)
                mesh.blade(center, theta, leaflet, 3.7+.95*cos(theta-angle), 2.8+1.32*sin(theta),
                           (2.24, 2.51, 3.11)[lod]*(1.-.35*t), rgb("405f31"), tint,
                           steps=(3, 2, 1)[lod], twist=.25*sin(theta),
                           fold=.10 if lod == 0 else 0., pattern="lance")

        if lod == 2:
            spike(mesh, neck, tip, 6.4, base, pale, a, 4)
            continue
        # A widening spiral of open pea flowers grades into pale, closed buds.
        r, f = frame(axis)
        n = 53 if lod == 0 else 26
        for j in range(n):
            t = j/n
            angle = a+GOLDEN*j+rng.uniform(-.16, .16)
            d = add(mul(r, cos(angle)), mul(f, sin(angle)))
            side = unit(move(cross(axis, d), axis, rng.uniform(-.29, .29)))
            flower = move(neck, axis, t*length + rng.uniform(-.15, .15))
            width = (2.08 if lod == 0 else 2.55)*(1.-.66*t*t)*rng.uniform(.88, 1.13)
            radius = (2.87-.65*t-1.42*t*t)*rng.uniform(.86, 1.12)
            keel = move(move(flower, d, radius), axis, rng.uniform(-.22, .39)+.94*t)
            standard = move(move(flower, d, radius*.77), axis, rng.uniform(1.71, 2.26)-.65*t)
            bright = mul(mix(fresh, pale, t*t), rng.uniform(.72, 1.12))
            shade = mix(base, bright, .56*t*t+rng.uniform(.02, .25))
            if lod == 0:
                waist = move(mix(flower, keel, .64), axis, -.21)
                lip = move(mix(flower, keel, .91), axis, -.09)
                mesh.ribbon([flower, waist, lip, keel], [width*.17, width, width*.81, width*.29],
                            [side]*4, [mul(base, .65), shade, shade, mix(shade, bright, .46)], upright=0.)
                throat = move(mix(keel, standard, .28), d, .08)
                center = mix(bright, rgb("f2dd9b") if t < .32 else pale, .38-.25*t)
                curl = move(mix(throat, standard, .56), d, .13)
                shoulder = move(mix(throat, standard, .86), d, .085)
                mesh.ribbon([mix(flower, keel, .55), throat, curl, shoulder, standard],
                            [width*.37, width*.45, width*.83, width*.69, width*.27],
                            [side]*5, [shade, center, bright, bright, mix(bright, pale, .13)], upright=0.)
            else:
                mesh.ribbon([flower, keel, standard], [width*.53, width*1.08, width*.94],
                            [side]*3, [shade, bright, mix(bright, pale, .61)], upright=0.)
        spike(mesh, move(tip, axis, -2.), move(tip, axis, 1.25), 1.26,
              pale, rgb("b4bd91"), a, 4)


def oats(mesh, seed, variant):
    lod = mesh.lod
    stem = rgb("ac9c54" if variant else "899741")
    ripe = rgb("d1b16e" if variant else "b7ad61")
    hull = rgb("ead18d" if variant else "ddc678")
    for i in range(12):
        rng = Random(seed+i*127)
        a = i*GOLDEN + rng.random()*.38
        root = anchor(rng, 22., 5.)
        end = move(move(root, radial(a), rng.uniform(3., 14.)), UP,
                   rng.uniform(64., 91.)*(.94 if variant else 1.))
        head = move(move(end, radial(a), rng.uniform(3., 8.)), UP, rng.uniform(12., 22.))
        if lod == 2 and i%3 == 2:
            continue
        mid = mesh.stalk(root, end, .19, stem, a, detail=i%2 == 0)
        for j in range((3, 2, 1)[lod]):
            p = on_stem(root, mid, end, .27+j*.22)
            width = rng.uniform(.95, 1.7)
            length = rng.uniform(14., 30.)
            reach = length*rng.uniform(.39, .87)
            dry = rgb("a48e46" if variant else "7e903f")
            mesh.blade(p, a+j*3.1, reach, length, length*rng.uniform(.7, 1.36),
                       width*(1., 1.5, 2.2)[lod], mul(stem, .7), dry,
                       steps=(4, 3, 2)[lod], fold=.085 if lod == 0 else 0.)
        if lod == 2:
            panicle(mesh, end, a, head[2]-end[2], 4.5, ripe, 5)
            continue
        mesh.stalk(end, head, .1, stem, a, False)
        for j in range(9 if lod == 0 else 5):
            phi = a+j*GOLDEN
            t = j/(9. if lod == 0 else 5.)
            direction = radial(phi)
            side = cross(UP, direction)
            p = mix(end, head, t)
            tip = move(move(p, direction, (1.-.68*t)*rng.uniform(3., 6.)), UP, rng.uniform(.9, 3.3))
            arch = move(mix(p, tip, .64), UP, 1.13)
            mesh.ribbon([p, arch, tip], [.13, .18, .16], [side]*3, [stem, ripe, ripe])
            grain = move(move(tip, direction, .75), UP, -rng.uniform(1.43, 2.94))
            waist = move(mix(tip, grain, .5), direction, .14)
            width = .77 if lod == 0 else 1.22
            mesh.ribbon([tip, waist, grain], [.18, width, 0.], [side]*3,
                        [ripe, hull, mul(ripe, .85)], .22 if lod == 0 else 0.)
            if lod == 0:
                awn = move(move(grain, UP, -1.32), direction, .21)
                mesh.ribbon([mix(tip, waist, .58), awn], [.13, 0.],
                            [direction]*2, [ripe, mul(hull, 1.1)])


def bracket(mesh, seed, variant):
    """Concentric, scalloped shelves growing outward from wood along local +Y."""
    rng = Random(seed)
    colors = ("493226", "836043", "6b4537", "aa7550", "7c5039", "b78856",
              "936545", "dac492", "edd9ae", "dac39f", "b59877", "85664e")
    if variant:
        colors = ("423127", "634e46", "543b32", "8e6658", "683e2a", "94593f",
                  "9f6b4e", "c39d78", "e5cab1", "c5a180", "a48669", "805d49")
    # Cross section from the upper attachment through the thin light rim and
    # down the porous underside. Mid and far details keep the cream silhouette.
    section = ((.06, .52), (.24, .69), (.42, .61), (.51, .52), (.63, .43),
               (.72, .42), (.86, .24), (.94, .17), (1., .07), (.97, -.06),
               (.71, -.22), (.1, -.51))
    rings = (range(len(section)), (0, 3, 5, 7, 8, 10, 11), (0, 6, 8, 11))[mesh.lod]
    segments = (21, 11, 6)[mesh.lod]
    for i in range(3 if variant else 4):
        x = (-5.1, 3.2, -.8, -8.7)[i] + rng.uniform(-1.3, 1.3)
        z = (-4.2, -1.6, 3.1, 5.2)[i] + rng.uniform(-.75, .75)
        breadth = rng.uniform(5.3, 9.5)*(1.-i*.074)
        reach = breadth*rng.uniform(.78, 1.26)
        thick = rng.uniform(1.7, 2.71)
        tilt = rng.uniform(-.17, .13)
        turn = rng.uniform(-.34, .34)
        previous = []
        for ring in rings:
            r, height = section[ring]
            row = []
            for j in range(segments+1):
                t = j/segments
                a = (t-.5)*3.49+turn
                radial_wave = sin(a*8.+i*.7)*.053 + cos(a*13.-i)*.028
                wave = 1.+radial_wave*r
                width = breadth*wave*r*sin(a)
                outward = reach*wave*r*cos(a)
                curl = .46*sin(a*4.+i)+.21*cos(a*8.-i)
                depth = height*thick + width*tilt + r*curl
                point = x+width, outward-1.42, z+depth
                angle = (.12, .17, .24, .31, .35, .43, .49, .85, 1.52, 2.64, 3.08, 3.15)[ring]
                normal = (sin(a)*sin(angle)-tilt, cos(a)*sin(angle), cos(angle))
                tint = mul(rgb(colors[ring]), .93+.13*sin(a*6.+r*3.1+i)+.09*radial_wave)
                row.append(mesh.vertex(point, normal, tint, (t, r)))
            for j in range(segments if previous else 0):
                a, b = previous[j:j+2]
                c, d = row[j:j+2]
                mesh.triangles.extend(((a, b, d), (a, d, c)))
            previous = row
    mesh.colors = [(*c[:3], 0.) for c in mesh.colors]


SPECIES = ("Grass", "Lupin", "Oxeye", "Reed", "Cattail", "Oat")
ALL_SPECIES = SPECIES + ("Bracket", "Verge")


def model(species, variant, lod, *, with_fringe=False):
    if species not in ALL_SPECIES or variant not in ("A", "B") or lod not in (0, 1, 2):
        raise ValueError(f"Unknown plant {species} {variant} LOD {lod}")
    seed = 997+ALL_SPECIES.index(species)*2179+int(variant == "B")*8191
    mesh = Mesh(lod)
    if species in ("Reed", "Cattail"):
        wetland(mesh, seed, variant == "B", species == "Cattail")
    else:
        {"Grass": grass, "Lupin": lupin, "Oxeye": oxeye, "Oat": oats, "Bracket": bracket,
         "Verge": verge}[species](mesh, seed, variant == "B")
    if with_fringe and species == "Grass":
        fringe(mesh, seed, variant == "B")
    return mesh


