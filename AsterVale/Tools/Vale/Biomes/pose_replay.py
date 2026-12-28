"""Rebuild UE 5.9 instance fingerprints offline from unquantized planting rows.

The editor reads each transform back from the actual ISM, and the level
inspection checks the same fingerprint after loading. This module starts
from the poses and shader inputs requested at authoring time. It catches
offset, rotation or custom-data errors that survive a map save.
"""
from collections import defaultdict
from hashlib import sha256
from math import cos, hypot, radians, sin, sqrt
from struct import Struct


_FLOAT = Struct("<f")
_FLIGHT = Struct("<8i")
_PASTURE = Struct("<10i")
_AQUATIC = Struct("<11i")


def f32(x):
    return _FLOAT.unpack(_FLOAT.pack(x))[0]


def ism_rotation(q):
    """Return UE's canonical quaternion and the length of each transformed axis.

    UKismetMathLibrary.MakeQuat accepts floats. An instance stores its
    scaled world axes as doubles. Reading the matrix back extracts axis
    lengths before rotation, so float roundoff affects both orientation
    and scale. The pass is for positive scales and world-aligned groups.
    """
    x, y, z, w = map(f32, q)
    m = ((1.-2.*(y*y+z*z), 2.*(x*y+w*z), 2.*(x*z-w*y)),
         (2.*(x*y-w*z), 1.-2.*(x*x+z*z), 2.*(y*z+w*x)),
         (2.*(x*z+w*y), 2.*(y*z-w*x), 1.-2.*(x*x+y*y)))
    lengths = tuple(hypot(*axis) for axis in m)
    m = [[v/d for v in axis] for d, axis in zip(lengths, m)]
    trace = sum(m[i][i] for i in range(3))
    if trace > 0.:
        s = sqrt(trace+1.)
        rot = [.5*(m[i][j]-m[j][i])/s for i, j in ((1, 2), (2, 0), (0, 1))]+[.5*s]
    else:
        i = max(range(3), key=lambda k: m[k][k])
        j, k = (i+1)%3, (i+2)%3
        s = sqrt(1.+m[i][i]-m[j][j]-m[k][k])
        rot = [0.]*4
        rot[i] = .5*s
        rot[j] = .5*(m[i][j]+m[j][i])/s
        rot[k] = .5*(m[i][k]+m[k][i])/s
        rot[3] = .5*(m[j][k]-m[k][j])/s
    length = hypot(*rot)
    return tuple(v/length for v in rot), lengths


def _pack(layout, cm, unit, values):
    return layout.pack(*(round(v*unit) for v in cm), *(round(v*10000.) for v in values))


def pasture(row):
    q, axes = ism_rotation(row["q"])
    size = tuple(d*v for d, v in zip(axes, row["scale"], strict=True))
    key = row["plot"]+"."+row["kind"]
    return key, _pack(_PASTURE, (100.*v for v in row["p"]), 10., (*q, *size))


def aquatic(row):
    q, axes = ism_rotation(row["q"])
    custom = (f32(row["depth_m"]), *map(f32, row["speed_xy"]))
    key = row["kind"]+"_"+row["variant"]
    return key, _pack(_AQUATIC, (100.*v for v in row["p"]), 10., (*q, axes[0]*row["scale"], *custom))


def flight(row):
    # Insect poses originate in a rotator with yaw only. Positive trace
    # chooses W >= 0. The remaining sector chooses Z >= 0.
    angle = .5*radians(row["yaw"])
    z, w = sin(angle), cos(angle)
    if (w if abs(w) > .5 else z) < 0.:
        z, w = -z, -w
    values = z, w, row["scale"], f32(row["phase"]), f32(row["flex"])
    return row["species"], _pack(_FLIGHT, row["cm"], 100., values)


def verify(report, pack):
    rows = defaultdict(list)
    for row in report["placements"]:
        key, record = pack(row)
        rows[key].append(record)
    digest = sha256()
    for key, records in sorted(rows.items()):
        digest.update(key.encode())
        digest.update(b"".join(sorted(records)))
    if digest.hexdigest() != report["groups"]["sha256"]:
        raise ValueError(f"{pack.__name__} placements differ from the measured Unreal instance data")
    return digest.hexdigest()
