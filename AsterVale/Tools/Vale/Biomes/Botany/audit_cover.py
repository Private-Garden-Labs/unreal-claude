"""Reproject loaded grass and verge leaves in the reopened Aster survey.

Run under ordinary Python with the -ValeInventory sidecar from the selected
scope. The occupancy bins are physical ground plots, independent of screen
resolution, antialiasing and view angle. No density mask is resampled.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from math import floor, hypot
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import margins, support
from Biomes.Botany import sward
from Biomes.Botany.survey_sward import geometry, samples
from landform import Terrain
import basin


@lru_cache(maxsize=32)
def appearance(mesh):
    model = geometry(mesh, 0)
    tips = [rgb for (_, _, z), rgb in zip(model.positions, model.colors) if z > 7.]
    pigment = sum(.2126*r+.7152*g+.0722*b for r, g, b, _ in tips)/len(tips)
    return max(p[2] for p in model.positions), pigment


def axes(tf):
    """Local X/Y/Z basis projected onto the horizontal world plane."""
    a, b, c, d, sx, sy, sz = tf[3:]
    w = 2./(a*a+b*b+c*c+d*d)
    return ((1.-w*(b*b+c*c))*sx, w*(a*b+c*d)*sx, w*(a*b-c*d)*sy,
            (1.-w*(a*a+c*c))*sy, w*(a*c+b*d)*sz*.01, w*(b*c-a*d)*sz*.01)


def report(source, data, grids):
    if "height" not in grids or not source["water"]:
        raise ValueError("Aster terrain, water and path data are required")
    support.verify_tiles(source, data)
    ground = grids["height"]
    water = support.HydroField(**source["water"])
    if "survey" in source:
        saved = source["survey"]
        rows = dict(paths=saved["paths"], fields=saved["fields"])
        packed = json.dumps(rows, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if sha256(packed).hexdigest() != saved["sha256"]:
            raise ValueError("The captured road survey has changed")
        drift = None
        site = margins.verges(dict(palette={}), **rows)
    else:
        terrain = Terrain(water, seed=source["seed"])
        drift = round(max(abs(a-b) for a, b in zip(terrain.ground.data, ground.data, strict=True)), 4)
        site = margins.verges(terrain.region({}), terrain.paths, terrain.parcels.fields)
    survey = site["margins"]
    x0, y0, x1, y1 = source["bounds"]
    stations = {key: (cx, cy) for i, (key, cx, cy, *_rest) in enumerate(basin.STOPS, 1)
                if i in (3, 5, 6, 7) and x0+8. <= cx <= x1-8. and y0+8. <= cy <= y1-8.}
    occupied = {key: (set(), set()) for key in stations}
    members = Counter()
    groups = defaultdict(list)
    observations = []
    closest = (1.e6, None)
    short = {sward.path(k) for k in sward.FRINGE}
    frayed = bool(short.intersection(source["meshes_cm"]))
    for row in source["batches"]:
        layer = row["layer"]
        if layer not in ("grass", "verge") or row["group"] != "biome":
            continue
        mesh = row["mesh"]
        members[mesh] += row["instances"]
        points = samples(mesh)
        height, tint = appearance(mesh)
        for tf in support.instances(data, row):
            x, y = tf[:2]
            sx, sy, sz = tf[7:]
            near = [key for key, (cx, cy) in stations.items() if abs(cx-x) < 10. and abs(cy-y) < 10.]
            road, field = survey(x, y)
            if layer == "verge":
                bank, stage = water(x, y)
                key = "track" if road < field else "headland"
                if frayed and bank < min(road, field, 3.4) and ground(x, y)-stage < 2.15:
                    key = "bank"
                elif key == "track":
                    key = "track_first_metre" if road < 1. else "track_outer"
                groups[key].append((height*sz, tint, int(mesh in short)))
            # A lower bound rejects all plants too far to reach the closest
            # blade so far, even if they rotated toward the road.
            span = (.30 if mesh in short else .76 if layer == "verge" else 1.14)*max(sx, sy, sz)
            inspect = road-span < closest[0] and road < 1.82
            if not near and not inspect:
                continue
            ix, iy, jx, jy, kx, ky = axes(tf)
            for u, v, z in points:
                px, py = x+ix*u+jx*v+kx*z, y+iy*u+jy*v+ky*z
                if inspect and road-hypot(px-x, py-y) < closest[0]+.001:
                    gap = survey(px, py)[0]
                    if gap < closest[0]:
                        closest = gap, dict(mesh=mesh, tip_m=(round(px, 4), round(py, 4)), pivot_m=(x, y))
                    if gap < -.002 and len(observations) < 20:
                        observations.append(dict(mesh=mesh, tip_m=(px, py), gap_m=gap))
                if z*sz < 4.:
                    continue
                for key in near:
                    cx, cy = stations[key]
                    cell = floor((px-cx)*5.), floor((py-cy)*5.)
                    occupied[key][0].add(cell)
                    if z*sz >= 7.:
                        occupied[key][1].add(cell)
    coverage = {}
    for key, (cx, cy) in stations.items():
        plots = defaultdict(set)
        for j in range(-40, 40):
            for i in range(-40, 40):
                x, y = cx+(i+.5)/5., cy+(j+.5)/5.
                road, field = survey(x, y)
                if min(road, field) <= 0. or water(x, y)[0] < 0.:
                    continue
                band = "path_0_to_80cm" if road < .8 else "shoulder_to_3m" if road < 3. else "beyond"
                plots[band].add((i, j))
                if hypot(x-cx, y-cy) <= 3.:
                    plots["stop_3m"].add((i, j))
        short_tips, tall_tips = occupied[key]
        coverage[key] = {band: dict(cells=len(area), above_4cm=round(len(area & short_tips)/len(area), 4),
                                     above_7cm=round(len(area & tall_tips)/len(area), 4))
                         for band, area in plots.items()}
    profiles = {}
    for key, group in groups.items():
        h, t, low = zip(*group)
        rows = sorted(h)
        profiles[key] = dict(patches=len(group), short_tufts=sum(low), tip_luminance=round(sum(t)/len(t), 4),
                             height_percentiles_cm=[round(rows[int(f*(len(rows)-1))], 2) for f in (.1, .5, .9)])
    return dict(sha256=source["sha256"], terrain_drift_m=drift, survey_sha256=source.get("survey", {}).get("sha256"),
                meshes=members,
                nearest_tip_m=round(closest[0], 4), nearest_plant=closest[1], crossings=observations,
                verge=profiles, coverage=coverage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default="Aster")
    options = parser.parse_args()
    if not options.scope.isidentifier():
        parser.error("Expected a scope name")
    info = report(*support.load(support.SAVED / (options.scope+"Support.json")))
    (support.SAVED / (options.scope+"Cover.json")).write_text(json.dumps(info, indent=2), encoding="utf-8")
    print("Nearest sampled blade to tread", info["nearest_tip_m"], "m")
    if info["survey_sha256"]:
        print("Verified saved road survey", info["survey_sha256"])
    else:
        print("Maximum terrain drift", info["terrain_drift_m"], "m")
    print(info["verge"])
    for key, result in info["coverage"].items():
        print(key, {k: v["above_7cm"] for k, v in result.items()})


if __name__ == "__main__":
    main()
