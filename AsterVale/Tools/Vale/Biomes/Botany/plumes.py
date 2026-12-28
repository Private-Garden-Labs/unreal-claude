"""Reed beds with drooping silver seed heads. Local dimensions are cm."""
from math import sin, tau
from random import Random

from . import plants, specimens
from .forms import GOLDEN, UP, Mesh, cross, mix, move, mul, radial, rgb


VARIANTS = "A", "B"
SCREENS = 1., .16, .049


def path(variant):
    if variant not in VARIANTS:
        raise ValueError(f"Unknown reed {variant}")
    return plants.path("FeatherReed", variant)


def palette(existing):
    """Keep weights, sink depths, collision, margin and all cattail perches."""
    mapped = {plants.path("Reed", v): path(v) for v in VARIANTS}
    return dict(existing, reed=[dict(row, mesh=mapped.get(row["mesh"], row["mesh"]))
                                for row in existing["reed"]])


def _panicle(mesh, base, angle, height, spread, seed):
    """Alternate airy pairs of secondary sprays around a bowed rachis."""
    rng = Random(seed)
    wind = radial(angle+rng.uniform(-.72, .6))
    side = cross(UP, wind)
    bend = rng.uniform(.26, .79)
    rachis = rgb("75673f")
    straw = rgb(rng.choice(("bb9b69", "b19c71", "aa8b65", "b6997d")))
    silk = rgb(rng.choice(("dfd0ac", "d2be9c", "dbcaa2")))

    def centre(t):
        lean = height*bend*t*(.24+.61*t)
        return move(move(base, wind, lean), UP, height*t*(1.-bend*.29*t))

    if mesh.lod == 2:
        mesh.ribbon([base, centre(.4), centre(.78), centre(1.)],
                    [.52, spread*1.04, spread*.62, 0.],
                    [side, radial(angle+.9), radial(angle+1.94), side],
                    [rachis, mul(straw, .92), straw, silk])
        return
    axis = [centre(i/4.) for i in range(5)]
    mesh.ribbon(axis, [.42, .38, .32, .25, .15], [side]*5, [rachis, rachis, straw, straw, silk])
    for i in range(13):
        t = (i+rng.uniform(.14, .75))/14.
        phi = angle+i*GOLDEN+rng.uniform(-.3, .3)
        radius = spread*(.38+.58*sin(.53+t*2.7))*(1.-t*.32)*rng.uniform(.8, 1.17)
        direction = radial(phi)
        start = centre(t)
        lift = height*(.24-.107*t)*rng.uniform(.78, 1.19)
        tip = move(move(move(start, direction, radius), wind, .17*spread), UP, lift)
        knee = move(mix(start, tip, .51), UP, (.091-.061*t)*height)
        across = radial(phi+1.51)
        colour = mix(straw, silk, rng.uniform(.04, .63))
        if mesh.lod == 1:
            if i%2 == 0:
                mesh.ribbon([start, knee, tip], [.18, .79, 0.], [across]*3, [rachis, colour, silk])
                whisker = move(move(tip, side, 1.38 if i%4 else -1.32), UP, .57)
                mesh.ribbon([knee, whisker], [.59, 0.], [direction]*2, [colour, silk])
            continue
        # A fine curved branch supports a pair of opposed spikelets. The
        # last awn continues the near tangent instead of a broad triangle.
        mesh.ribbon([start, knee, tip], [.24, .35, .154], [across]*3,
                    [mul(rachis, .68), straw, colour])
        for j in range(2):
            root = mix(knee, tip, .48*j+.055)
            arc = radial(phi+(.79 if j else -.89))
            awn = move(move(root, arc, rng.uniform(1.35, 2.45)), UP, rng.uniform(.51, 1.42))
            shoulder = move(mix(root, awn, .38), UP, .33)
            brush = radial(phi+(2.18 if j else .82))
            mesh.ribbon([root, shoulder, awn], [.215, rng.uniform(.51, .71), 0.],
                        [across, brush, brush], [straw, colour, silk], upright=.53)
            terminal = move(move(awn, arc, .52), UP, rng.uniform(-.36, .64))
            mesh.ribbon([shoulder, terminal], [.217, 0.], [arc, brush], [colour, silk])


def model(variant, lod):
    """Preserve the planted roots and blade poses of the original Reed A/B."""
    if variant not in VARIANTS or lod not in (0, 1, 2):
        raise ValueError(f"Unknown plume specimen {variant}, LOD {lod}")
    mesh = Mesh(lod)
    second = variant == "B"
    seed = 997+specimens.ALL_SPECIES.index("Reed")*2179+int(second)*8191
    for i in range(5 if second else 4):
        rng = Random(seed+i*71)
        foot = specimens.anchor(rng, 18., 11.)
        azimuth = rng.random()*tau
        height = rng.uniform(113., 162.)*(.88 if second else 1.)
        top = move(move(foot, radial(azimuth), rng.uniform(7., 28.)), UP, height)
        knee = mesh.stalk(foot, top, .36, rgb("87884e"), azimuth)
        for j in range(7):
            phi = azimuth+j*3.05+rng.uniform(-.4, .4)
            end = rgb(rng.choice(("66804a", "87924b", "899953", "a49d69")))
            width = rng.uniform(1.37, 2.57)
            root = specimens.on_stem(foot, knee, top, .12+.105*j)
            span = rng.uniform(17., 42.)
            rise = span*rng.uniform(.5, 1.12)
            fall = rise*rng.uniform(.36, 1.52)
            twist, hue = rng.uniform(-.75, .85), rng.uniform(.67, 1.06)
            if j == 0 and i%2:
                end, fall = rgb("9c8855"), fall*1.27
            if (lod == 1 and j%4 == 2) or (lod == 2 and j%3):
                continue
            mesh.blade(root, phi, span, rise, min(fall, rise*1.2), width*(1., 1.25, 2.1)[lod],
                       rgb("434d27"), mul(end, hue), steps=(5, 3, 2)[lod], twist=twist,
                       fold=.115 if lod == 0 and j in (2, 4) else 0.)
        _panicle(mesh, top, azimuth, rng.uniform(15., 26.), rng.uniform(4.5, 8.), seed+113*i)
    return mesh
