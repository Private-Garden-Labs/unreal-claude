"""Screen candidate heath and bracken masks on a saved survey, without Unreal.

The inexpensive study averages 2 m cells. It projects expected counts in
camera frusta before occlusion, overlaps, PCG thinning and distance fading.
Numbers here estimate placement and geometry pressure, never GPU time.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from math import cos, dist, floor, hypot, radians, sin, tan
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import hillside, moor, support
from Biomes.survey_hills import SURVEY_FOCAL, calibrated, lens_option, targets


# ValeScenery survey cameras and normalized 1040 x 585 probes. The nearest
# matching survey poses stand in for the moving third-person rig at 5 and 8.
CAMERAS = {
    "Land05": ((28., -33.5, 10.75), -137, -3, 75,
               ((642,249), (679,240), (566,189), (780,90), (817,57), (497,185), (397,168), (93,211))),
    "Land10": ((51., 163., 83.8), -107, -19, 84,
               ((515,208), (579,197), (630,187), (895,135), (887,93), (709,130), (295,186),
                (138,139), (840,234), (751,262))),
    "Land13": ((287., -29., 66.4), -60, 2, 84,
               ((721,181), (712,206), (714,226), (679,244), (653,257), (574,265), (731,161), (49,42), (89,66))),
    "Land14": ((-198., -67., 44.), -24, -19, 85,
               ((97,371), (176,297), (45,327), (313,131), (369,116), (402,151), (523,168), (907,116))),
    "Greywood": ((14., -130., 22.45), 141, -4, 82,
                 ((885,237), (878,260), (964,284), (799,287))),
    "BellCrag": ((51., 163., 83.8), -107, -19, 84,
                 ((493,227), (571,202), (734,134), (800,123), (907,82), (271,154), (235,191))),
    "Millrace": ((1.5, 8.8, 12.3), -13, -2, 76, ((772,120), (633,122))),
    "SevenVeils": ((114., 2.5, 14.31), -30, 9, 78, ((218,320), (843,325))),
}

# Conservative upper estimates from the three generated meshes. Use the
# larger heath form at the upper scale limit, including its wind bounds.
FORMS = dict(heath=((1214, 105, 14), 1.78, (.17, .061)),
             bracken=((1188, 108, 18), 1.59, (.152, .052)))


def points(t, camera):
    probes = ((x*.875, y*.875) for x, y in camera[-1])
    return list(targets(t, *camera[:4], probes))


def candidates(m, t, x, y):
    h = t.ground
    z = h(x, y)
    grade = .5*hypot(h(x+1., y)-h(x-1., y), h(x, y+1.)-h(x, y-1.))
    bank = t.water(x, y)[0]
    space = t.space(x, y)
    a, b, q = m.weights(x, y, z, grade, bank, space)
    return z, a*moor.RATES["heath"], b*moor.RATES["bracken"], q


def project(camera, cells):
    eye, yaw, pitch, fov = camera[:4]
    c, s, h, v = cos(radians(yaw)), sin(radians(yaw)), cos(radians(pitch)), sin(radians(pitch))
    half = tan(radians(fov)*.5)
    draws = {k: [0., 0., 0.] for k in moor.NAMES}
    for x, y, z, a, b in cells:
        x, y, z = x-eye[0], y-eye[1], z-eye[2]
        forward = c*x+s*y
        depth = h*forward+v*z
        if depth <= 0. or abs(c*y-s*x) > depth*half or abs(h*z-v*forward) > depth*half*9./16.:
            continue
        d = hypot(x, y, z)
        for key, count in zip(moor.NAMES, (a, b)):
            if count > 0. and d < moor.DRAW[key]:
                tris, radius, lod = FORMS[key]
                size = radius*16./(9.*half*max(.1, d))
                draws[key][0 if size >= lod[0] else 1 if size >= lod[1] else 2] += count
    expected = sum(n*tris for key, group in draws.items() for n, tris in zip(group, FORMS[key][0]))
    return dict(expected_lods={k: [round(q, 1) for q in values] for k, values in draws.items()},
                estimated_triangles=round(expected))


def patch(m, t, camera, planted):
    roots = points(t, camera)
    if not roots:
        raise ValueError(f"No slope at {camera[0]}")
    cells = {(x, y) for a, b, r in roots for y in range(floor(b-r), floor(b+r)+1)
             for x in range(floor(a-r), floor(a+r)+1) if hypot(x-a, y-b) < r}
    counts = Counter()
    organic = 0.
    for x, y in cells:
        h, a, b, q = candidates(m, t, x, y)
        distance = dist(camera[0], (x, y, h))
        for key, n in zip(moor.NAMES, (a, b)):
            if distance < moor.DRAW[key]:
                counts[key] += n
        organic += q
    result = dict(sites=len(cells), probes=len(camera[-1]), terrain_hits=len(roots),
                  targets=[[round(v, 2) for v in sample] for sample in roots],
                  draws={k: round(n, 1) for k, n in counts.items()}, humus=round(organic/len(cells), 4))
    if planted:
        visible = Counter()
        for x, y, z, a, b in planted:
            if (round(x), round(y)) in cells:
                for key, n in zip(moor.NAMES, (a, b)):
                    if n and dist(camera[0], (x, y, z)) < moor.DRAW[key]:
                        visible[key] += n
        result["measured_in_range"] = dict(visible)
    return result


def study(step, readback=False, focal_scale=SURVEY_FOCAL):
    source, data, grid = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(source, data)
    t = SimpleNamespace(ground=grid["height"], half=grid["height"].half, space=grid["clearance"],
                        water=support.HydroField(**source["water"]))
    params = dict(height=t.ground, bounds=source["bounds"], datum=4.8, seed=source["seed"],
                  tree_line=186., focus=(5., -12.), focus_radius=243., rainfall=.71)
    m = moor.Moorland(hillside.Hillside(params))
    planted, measured = [], {}
    if readback:
        from Biomes.survey_hills import verify
        region = json.loads((support.PROJECT/"Saved"/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
        measured = verify(source, data, grid, region, with_moor=True)
        for row in source["batches"]:
            key = row["layer"]
            if row["group"] == "biome" and key in moor.NAMES:
                for tf in support.instances(data, row):
                    planted.append((*tf[:3], int(key == "heath"), int(key == "bracken")))
    cells = []
    counts = Counter()
    for j in range(-t.half, t.half, step):
        y = j+.5*step
        for i in range(-t.half, t.half, step):
            x = i+.5*step
            z, a, b, _ = candidates(m, t, x, y)
            if a+b < .00015:
                continue
            a, b = a*step**2, b*step**2
            cells.append((x, y, z, a, b))
            counts["heath"] += a
            counts["bracken"] += b
    cameras = {}
    for label, original in CAMERAS.items():
        camera = calibrated(original, focal_scale)
        frame = project(camera, cells)
        frame["horizontal_fov_deg"] = round(camera[3], 4)
        frame["slopes"] = patch(m, t, camera, planted)
        if planted:
            frame["measured_locations"] = project(camera, planted)
        cameras[label] = frame
    return dict(sha256=source["sha256"], step_m=step, projected={k: round(v) for k, v in counts.items()},
                cameras=cameras, focal_scale=focal_scale, forms=FORMS, rates=moor.RATES,
                culls_m=moor.DRAW, readback=measured)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    lens_option(cli)
    cli.add_argument("--step", type=int, choices=(1, 2, 3, 4), default=2)
    cli.add_argument("--readback", action="store_true", help="Also project the reopened PCG transforms")
    opts = cli.parse_args()
    result = study(opts.step, opts.readback, opts.focal_scale)
    path = support.SAVED/("AsterMoor.json" if opts.readback else "AsterMoorStudy.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(path, result["projected"])
    for label, frame in result["cameras"].items():
        print(label, frame["estimated_triangles"], frame["expected_lods"],
              frame["slopes"]["draws"], frame["slopes"]["humus"],
              frame["slopes"].get("measured_in_range", {}))
