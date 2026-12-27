"""Reusable high-gradient spill connecting two Water spline endpoints.

The ribbon positions follow ballistic trajectories. Texture Y is flight time
so streaks accelerate with gravity. Air entrainment, back spray and foam
are visual approximations and do not simulate displacement of the lake.
"""

import math
import random
import unreal as u

from . import assets, spill, spill_materials, survey


def _material(refresh):
    m = assets.Material("M_BrokenWater", refresh)
    if m.edit:
        spill_materials.curtain(m)
    return m.save()


def cascade(item, refresh=False, material=None):
    """Return one local-space mesh. Matching dimensions reuse it at any altitude or bearing."""
    fall = spill.Fall.from_site(item)
    throw, drop, width = fall.throw, fall.drop, fall.width
    stamp = survey.digest(fall.parameters())
    name = "SM_Cascade_" + stamp
    material = material or _material(refresh)
    if not refresh and assets.LIB.does_asset_exist(assets.ROOT + name):
        return assets.load(assets.ROOT + name)

    verts, normals, triangles, uv, colors = [], [], [], [], []

    def grid(columns, rows, sample):
        base = len(verts)
        stride = columns + 1
        for j in range(rows + 1):
            for i in range(columns + 1):
                p, n, tex, tint = sample(i / columns, j / rows)
                k = len(verts)
                verts.append(u.Vector(*(v * 100. for v in p)))
                normals.append(u.Vector(*n))
                uv.append(u.Vector2D(*tex))
                colors.append(u.LinearColor(*tint, 1.))
                if i and j:
                    triangles.extend((u.IntVector(k - stride - 1, k - stride, k - 1),
                                      u.IntVector(k - 1, k - stride, k)))
        return base

    rng = random.Random(fall.seed)
    fall.sheets(grid)
    fall.air(grid)

    grid(*spill.IMPACT_GRID, fall.impact)

    # Receding banks of fine spray. Each card rises, drifts, then fades before
    # recycling. Place a thinner, wider trail over the receiving stream.
    for i in range(13):
        azimuth = rng.uniform(-.86, .86)
        s, c = math.sin(azimuth), math.cos(azimuth)
        distant = i >= 9
        length = min(9., width * rng.uniform(.56, 1.13)) * (1.21 if distant else 1.)
        x = throw * rng.uniform(.94, 1.21) + (rng.uniform(1.7, 4.) if distant else 0.)
        y = width * rng.uniform(-.51, .51)
        z = -drop + length * rng.uniform(.05, .13)
        intensity = rng.uniform(.19, .36) * (.52 if distant else 1.)
        phase = (i + rng.random()) / 13.

        def plume(u, v):
            h = (u - .5) * length
            return ((x - s * h, y + c * h, z + (v - .5) * length * .72), (c, s, 0.),
                    (u, v - 36.), (intensity, phase, 1.))
        grid(1, 1, plume)

    # Larger drops leave the impact in a ballistic fan. Their launch phase,
    # radius and direction are local to this reusable mesh.
    count = max(48, min(236, round(width * 31.)))
    for i in range(count):
        azimuth = rng.uniform(-1.04, 1.04)
        s, c = math.sin(azimuth), math.cos(azimuth)
        x = throw * rng.uniform(.96, 1.17) + .16
        y = width * rng.uniform(-.54, .54)
        z = -drop + rng.uniform(.03, .19)
        radius = .008 + .024*rng.random()**1.5
        length = radius * rng.uniform(1.15, 2.55)
        intensity = rng.uniform(.52, .98)
        phase = (i + rng.random()) / count

        def spray(u, v):
            h = (u - .5) * radius * 2.
            return ((x - s*h, y + c*h, z + (v-.5)*length*2.), (c, s, 0.),
                    (u, v - 52.), (intensity, phase, 1.))
        grid(1, 1, spray)
    return assets.mesh(name, material, verts, normals, triangles, uv, colors, refresh)
