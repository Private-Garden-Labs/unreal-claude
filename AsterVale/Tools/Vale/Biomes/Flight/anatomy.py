"""Small copper and azure damselfly geometry, in centimetres.

The six tarsi meet local Z=0. Local +X is the flight direction. Alpha codes
are reserved for the two bodies and the four independently moving wing pairs.
"""
from math import cos, sin, pi

from ..Botany.forms import Mesh, UP, add, mix, move, mul, radial, rgb


SPECIES = ("Copper", "Damselfly")
PARTS = {"Copper": (0., 1., .82), "Damselfly": (.25, .55, .68)}
EYES = {"Copper": "30241e", "Damselfly": "1e6177"}


class Insect(Mesh):
    part = 0.

    def vertex(self, point, normal, color, uv):
        i = super().vertex(point, normal, color, uv)
        self.colors[i] = (*self.colors[i][:3], self.part)
        return i


def spindle(mesh, center, radii, color, segments):
    x, y, z = center
    r, cross_section = radii
    pts = [(x+v*r, y, z) for v in (-1., -.57, .15, .76, 1.)]
    widths = [v*cross_section for v in (.23, .86, 1., .73, .13)]
    colors = [mul(color, shade) for shade in (.59, .87, 1., 1.17, .8)]
    mesh.tube(pts, widths, colors, segments)


def filament(mesh, sites, width, tint, sides=3):
    if mesh.lod == 0:
        mesh.tube(sites, [width]*(len(sites)-1)+[width*.62], [tint]*len(sites), sides, cap=False)
    else:
        mesh.ribbon(sites, [3.*width]*len(sites), [radial(1.)]*len(sites), [tint]*len(sites))


def body(mesh, blue):
    species = SPECIES[int(blue)]
    mesh.part = PARTS[species][0]
    tint = rgb("253443" if blue else "513829")
    coat = rgb("3999cd" if blue else "92643c")
    if mesh.lod == 2:
        mesh.ribbon([(-3.29 if blue else -.87, 0., .39), (0., 0., .33), (.49, 0., .4)],
                    [.092, .27, .19], [(0., 1., 0.)]*3, [coat, coat, tint])
        return
    shell = 7 if not mesh.lod else 4
    # Rounded head and a larger, darker flight thorax under the wing hinges.
    spindle(mesh, (0., 0., .34), (.26, .114 if blue else .145), coat if blue else tint, shell)
    spindle(mesh, (.318, 0., .39), (.137, .111), tint, shell)
    if blue:
        # Slender, jointed abdomen, blue saddle and dark terminal claspers.
        pts, widths, colors = [], [], []
        for i in range(10):
            length = .317 if i < 8 else .283
            x = -.16-.317*min(i, 8)-.283*max(0, i-8)
            for f in ((0., .24, .69, .88) if not mesh.lod else (0., .79)):
                p = (i+f)/10.
                pts.append((x-length*f, 0., .326+.154*p-.082*sin(p*pi)))
                widths.append((.054 if i < 8 else .069)*(.75 if f == 0. else 1.))
                colors.append(rgb("192532") if f == 0. or (4 <= i < 8 and f > .41) else rgb("47afdc"))
        mesh.tube(pts, widths, colors, 5 if not mesh.lod else 3)
    else:
        pts = [(-.12-.105*i, 0., .32-.041*sin(i*.42)) for i in range(8)]
        mesh.tube(pts, [.108, .104, .101, .093, .082, .071, .052, .024],
                  [mul(tint, .88 if i%2 else 1.35) for i in range(8)], shell)
    for sign in (-1., 1.):
        if not mesh.lod:
            eye = (.351, sign*(.124 if blue else .092), .43)
            spindle(mesh, eye, (.105, .092 if blue else .077), rgb(EYES[species]), 6)
            glint = add(eye, (.037, .039*sign, .061))
            mesh.disc(glint, (.34, .41*sign, .82), .019, rgb("7c9088"), rgb("c6cec4"), 5, .012)
            if blue:
                # Paired narrow antehumeral stripes.
                points = [(x, sign*(.083-.018*abs(x)), .425-.21*x*x) for x in (-.17, -.041, .1, .19)]
                filament(mesh, points, .019, rgb("16232d"), 4)
        for j in range(3):
            a = (.16-.14*j, .046*sign, .29)
            hip = (.19-.17*j, .12*sign, .226)
            knee = (.36-.326*j, (.23+.022*j)*sign, .249-.03*j)
            foot = (.408-.373*j, (.317+.032*j)*sign, .017)
            toes = (foot[0]+.071, foot[1]-.02*sign, .0)
            filament(mesh, [a, hip, knee, foot, toes], .016, tint)
        start = (.384, .051*sign, .478)
        if blue:
            filament(mesh, [start, (.535, .096*sign, .54)], .009, tint)
        else:
            tip = (.891, .329*sign, .731)
            filament(mesh, [start, (.56, .139*sign, .627), (.735, .236*sign, .723), tip], .012, tint)
            if not mesh.lod:
                spindle(mesh, tip, (.071, .026), tint, 4)


# Cross sections run from the thorax to the outer margin, trailing to leading.
COPPER = (
    ((-.07, .16), (-.046, .42), (-.08, .74), (.055, 1.02), (.271, 1.126),
     (.485, 1.174), (.711, 1.15), (.932, 1.074)),
    ((-.206, -.01), (-.542, .091), (-.838, .143), (-1.006, .109), (-1.071, .013),
     (-.983, -.139), (-.871, -.305), (-.692, -.461)),
)
AZURE = (
    ((.023, .149), (-.001, .196), (-.056, .244), (-.088, .293), (-.082, .302),
     (-.037, .278), (.006, .242), (.085, .179)),
    ((-.171, -.072), (-.302, -.067), (-.467, -.089), (-.596, -.146), (-.655, -.211),
     (-.661, -.301), (-.627, -.383), (-.56, -.481)),
)


def wing(mesh, blue, rear, sign):
    lod = mesh.lod
    mesh.part = PARTS[SPECIES[int(blue)]][1+int(rear)]
    reach = (2.21 if rear else 2.31) if blue else (1.42 if rear else 1.79)
    control = (AZURE if blue else COPPER)[int(rear)]
    span = (0., .17, .36, .57, .745, .863, .948, 1.)
    rows = (range(8), (0, 2, 4, 6, 7), (0, 3, 5, 7))[lod]
    columns = ((0., .055, .18, .34, .52, .69, .854, .94, 1.),
               (0., .22, .58, .92, 1.), (0., .71, 1.))[lod]
    previous = []
    for i in rows:
        v = span[i]
        start, end = control[i]
        row = []
        for u in columns:
            x = start+(end-start)*u
            y = sign*(.06+reach*v)
            z = .425 - .027*rear + (.012 if blue else .04)*sin(u*pi)*v
            normal = (-.11*cos(u*pi)*v, -.026*sign, 1.)
            if blue:
                pigment = rgb("82adbc" if rear else "8db8c1")
            elif rear:
                pigment = rgb("d15b16" if (.14 < u < .22 and v > .34) or v > .86 else "522e22")
            else:
                pigment = mix(rgb("9c3311"), rgb("f5771e"), max(0., min(1., v*1.94)))
            row.append(mesh.vertex((x, y, z), normal, pigment, (u, v)))
        for j in range(len(previous)-1):
            a, b = previous[j:j+2]
            c, d = row[j:j+2]
            mesh.triangles.extend(((a, b, d), (a, d, c)) if sign > 0 else ((a, d, b), (a, c, d)))
        previous = row


def model(species, lod):
    if species not in SPECIES or lod not in (0, 1, 2):
        raise ValueError(f"Unknown insect {species} LOD {lod}")
    mesh = Insect(lod)
    blue = species == "Damselfly"
    body(mesh, blue)
    for side in (-1., 1.):
        wing(mesh, blue, True, side)
        wing(mesh, blue, False, side)
    # The parametric patches above use right-handed cross products. Geometry
    # Script passes through UE's clockwise front faces. Respect the authored
    # outward normals when the two-sided material flips its back faces.
    mesh.triangles[:] = [(a, c, b) for a, b, c in mesh.triangles]
    return mesh
