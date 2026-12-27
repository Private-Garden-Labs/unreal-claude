"""The five verified, isolated leaves on Aster's root-bank stamps.

The source is EmbankmentRoots_01_PCG, point 149, actor 151, parent 0.
No other points have this parent. The source pivot is in centimetres.
These world pivots in metres were screened against the terrain and tested
against the surrounding high-resolution mesh triangles by contacts.py.
"""
import math

from . import catalog

MESH = "/Game/Megascans/3D_Plants/EnglishIvy/SM_EnglishIvy_07"
SOURCE = 149
PIVOT = (101.35171949, -806.76621306, 422.28921299)
TAG = "ValeDetachedIvy.Source149"
OBSERVED = {
    "Low_Water_South351": (-347.078, 32.360, 7.171),
    "Fell_Beck_North179": (178.807, -26.315, 34.865),
    "Aster_North104": (104.260, -4.582, 11.961),
    "Aster_South46": (-51.791, -2.791, 8.110),
    "Aster_North52": (52.746, -11.116, 10.170),
}


def pivot(item, local=PIVOT):
    spec = catalog.RECIPES["RootBank"]
    x, y, z = (offset+cm*.01 for offset, cm in zip(spec.move, local))
    bx, by, bz = item["xyz"]
    t = math.radians(item["yaw"])
    c, s = math.cos(t)*item["scale"], math.sin(t)*item["scale"]
    return bx+c*x-s*y, by+s*x+c*y, bz+item["scale"]*z


def verified(region, name, item):
    # Never carry a correction to a different region or apply it after a
    # station has moved. The next contact survey can approve a changed site.
    if region != "Aster" or item["kind"] != "RootBank" or name not in OBSERVED:
        return None
    target = pivot(item)
    return target if math.dist(target, OBSERVED[name]) < .002 else None


def remove(stamp, components, target):
    """Edit only one verified instance on a new, uncommitted static stamp."""
    matches = []
    for ism in components:
        if ism.static_mesh.get_path_name().split(".")[0] != MESH:
            continue
        for i in range(ism.get_instance_count()):
            p = ism.get_instance_transform(i, True).translation.to_tuple()
            if math.dist([n*.01 for n in p], target) < .002:
                matches.append((ism, i))
    if len(matches) != 1:
        raise RuntimeError(f"Expected one ivy leaf at {target}, found {len(matches)}")
    ism, index = matches[0]
    ism.modify()
    if not ism.remove_instance(index):
        raise RuntimeError(f"Could not trim the confirmed ivy leaf at {target}")
    stamp.set_editor_property("tags", [*stamp.tags, TAG])
