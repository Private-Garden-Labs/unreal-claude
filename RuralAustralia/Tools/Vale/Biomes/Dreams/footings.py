"""Fit rocks between a river bed and an Electric Dreams ledge.

The anchors use the same local frame and units as ed.place. Only fit
existing scans below the water at the current stage. Reuse the caller's
stone instancer, material treatment, collision and ownership.
"""
from collections import Counter
from hashlib import sha256
from math import cos, radians, sin
from random import Random


# Local X, Y, lower ledge Z and footprint half-widths in metres. The Rapids
# last two seats bridge a narrow gully if the outer shoulders sit on land.
SEATS = {
    "Rapids": ((-1.85, -2.10, .42, 2.20, 3.00),
               (-1.71, 2.59, .05, 2.00, 3.26),
               (1.24, -2.06, .31, 1.58, 2.90),
               (1.10, 2.68, .06, 1.72, 3.13),
               (-4.03, -1.27, -.55, 1.87, 3.10),
               (0., -2., .25, 1.58, 2.91),
               (-.08, 2.66, .08, 1.72, 3.13)),
    "IvyBank": ((1.40, 6.75, -.10, 1.87, 1.57),
                (-1.68, 6.75, -.07, 2., 1.68)),
    "RootBank": ((-3., 3.55, -.29, .87, .96),),
}

# Metre bounds read back from Unreal for the weathered stone kit.
SCANS = {
    "MossyForestBoulder_04": ((-1.61772, -1.59427, -.02205), (1.63597, 1.52383, 1.97063)),
    "NordicBoulder_01": ((-3.27257, -4.45256, -.05656), (3.31343, 4.45226, 4.01314)),
    "NordicBoulder_02": ((-2.64526, -4.00273, .00474), (3.30308, 4.03140, 3.99082)),
    "MossyForestBoulder_03": ((-.57334, -.97203, -.06408), (1.41071, 1.01848, 1.23941)),
    "MossyForestBoulder_07": ((-.56149, -.47961, -.08358), (.56104, .48038, .85529)),
    "TundraMossyBoulder_01": ((-3.76758, -2.22565, -.08745), (3.60199, 1.48750, 1.70450)),
    "MossyRockFace_02": ((-1.20735, -.60615, -.03475), (1.19509, .62851, .94941)),
}


def choose(a, b, rise, used, rng):
    """Prefer a scan whose natural proportions already fit the seat."""
    choices = []
    for key, (lo, hi) in SCANS.items():
        for turn, width, depth in ((0., a, b), (90., b, a)):
            scale = (2.*width/(hi[0]-lo[0]), 2.*depth/(hi[1]-lo[1]), rise/hi[2])
            least, most = min(scale), max(scale)
            stretch = most/least
            penalty = max(0., most-1.5)+max(0., .28-least)
            score = stretch+penalty+.26*used[key]+rng.uniform(0., .11)
            if .14 < least and most < 2.1 and stretch < 2.05:
                choices.append((score, key, turn, scale))
    return min(choices) if choices else None


def fit(t, patch):
    """Yield zero or more (mesh, position, yaw, pitch, roll, scale) tuples."""
    size = patch["scale"]
    angle = radians(patch["yaw"])
    dx, dy = cos(angle)*size, sin(angle)*size
    fitted, used = set(), Counter()
    for i, (u, v, w, a, b) in enumerate(SEATS.get(patch["kind"], ())):
        if i >= 5:
            left, right = i-5 in fitted, i-3 in fitted
            if left and right:
                continue
            if left or right:
                u = -.4 if right else .6
                a *= .75
        x, y = patch["x"]+u*dx-v*dy, patch["y"]+v*dx+u*dy
        bank, stage = t.water(x, y)
        floor = t.ground(x, y)
        cap = min(stage-.04, patch["z"]+w*size+.18)
        if bank > -.10 or stage-floor < .61 or cap-floor < (.58 if i >= 5 else .48):
            continue
        code = f"{t.seed}:{patch['name']}:{i}".encode()
        rng = Random(int.from_bytes(sha256(code).digest()[:8], "big"))
        yaw = patch["yaw"]+rng.choice((0., 180.))+rng.uniform(-13., 13.)
        c, s = cos(radians(yaw)), sin(radians(yaw))
        a *= size*rng.uniform(.96, 1.05)
        b *= size*rng.uniform(.96, 1.07)
        # Seat the low edge into the channel. The five-point footprint
        # catches changes of slope hidden by a single pivot measurement.
        feet = ((0., 0.), (.65*a, 0.), (-.65*a, 0.), (0., .7*b), (0., -.7*b))
        base = min(t.ground(x+i*c-j*s, y+i*s+j*c) for i, j in feet)-.13
        match = choose(a, b, cap-base, used, rng)
        if not match:
            continue
        _, key, turn, scale = match
        yaw += turn
        c, s = cos(radians(yaw)), sin(radians(yaw))
        lo, hi = SCANS[key]
        u, v = .5*(lo[0]+hi[0])*scale[0], .5*(lo[1]+hi[1])*scale[1]
        fitted.add(i)
        used[key] += 1
        yield key, (x-u*c+v*s, y-u*s-v*c, base), yaw, 0., 0., scale


def placements(t, patches=None):
    """Use the live survey to move footings with each bank or rapid."""
    if patches is None:
        import outcrops
        patches = outcrops.compositions(t)[1]
    for patch in patches:
        yield from fit(t, patch)
