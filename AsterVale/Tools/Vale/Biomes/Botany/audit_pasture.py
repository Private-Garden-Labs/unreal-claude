"""Verify recruited patches against the source grass and the saved height grid."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from math import ceil, dist, floor, hypot
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import contacts, pose_replay, support
from Biomes.Botany import pasture, regrowth
from Biomes.Botany.survey_sward import geometry
import basin
from landform import Parcels


def cover(s, data, ground, plots, recruited):
    """Local gaps before and after the short herbs, at the same grazing height."""
    cells = {}
    for label, x, y, a, b, animals in plots:
        if not animals:
            continue
        # 10 cm cells avoid letting dense clover veins dominate the measure.
        cells[label] = {(i, j) for i in range(floor(10.*(x-a)), ceil(10.*(x+a)))
                        for j in range(floor(10.*(y-b)), ceil(10.*(y+b)))
                        if hypot(((i+.5)*.1-x)/a, ((j+.5)*.1-y)/b) <= 1.}
    old = set()
    for row in s["batches"]:
        if row["group"] != "biome" or row["layer"] not in ("grass", "verge"):
            continue
        path = row["mesh"]
        for tf in support.instances(data, row):
            x, y, z = tf[:3]
            sx, sy, sz = tf[7:]
            margin = 1.13*max(sx, sy, sz)
            if not any(n and abs(x-u) < a+margin and abs(y-v) < b+margin
                       for _, u, v, a, b, n in plots):
                continue
            _, axes, _ = contacts.oriented(tf, s["meshes_cm"][path])
            for u, v, w in geometry(path, 0).positions:
                px = x+.01*(axes[0][0]*u*sx+axes[1][0]*v*sy+axes[2][0]*w*sz)
                py = y+.01*(axes[0][1]*u*sx+axes[1][1]*v*sy+axes[2][1]*w*sz)
                cell = floor(10.*px), floor(10.*py)
                if cell in old:
                    continue
                lift = 100.*(z-ground(px, py))+axes[0][2]*u*sx+axes[1][2]*v*sy+axes[2][2]*w*sz
                if lift >= 4.:
                    old.add(cell)
    return {key: dict(cells=len(area), before=len(area & old), after=len(area & (old | recruited)))
            for key, area in cells.items()}


def verify(s, data, grids, report, *, readback=None, crop=None):
    support.verify_tiles(s, data)
    if readback is not None and readback != report["groups"]:
        raise ValueError("Grazing groups do not match the reopened region")
    plots = report["plots"]
    ground, free = grids["height"], grids["herb_space"]
    site = dict(seed=s["seed"], height=ground, pastures=plots, herb_space=free,
                water=support.HydroField(**s["water"]), crop=crop)
    hosts = [tf[:2] for row in s["batches"] if row["group"] == "biome" and row["layer"] == "grass"
             for tf in support.instances(data, row)]
    expected = pasture.sample(site, hosts)
    if len(expected) != len(report["placements"]):
        raise ValueError("Paddock host or clearance change since planting")
    tally = Counter()
    clearance, heights = 1.e6, defaultdict(list)
    recruited = set()
    meshes = {k: regrowth.model(k, 0) for k in regrowth.SPECIES}
    for row, test in zip(report["placements"], expected, strict=True):
        kind, label = row["kind"], row["plot"]
        if (kind != test["kind"] or label != test["plot"] or dist(row["host"], test["host"]) > .001 or
                any(dist(row[k], test[k]) > .0002 for k in ("p", "q", "scale"))):
            raise ValueError(f"Different planting at {label} {row['p']}")
        x, y, z = row["p"]
        sx, sy, sz = row["scale"]
        clearance = min(clearance, free(x, y)-regrowth.RADIUS[kind]*max(sx, sy))
        pose = x, y, z, *row["q"], sx, sy, sz
        mesh = meshes[kind]
        _, axes, _ = contacts.oriented(pose, mesh.bounds())
        tally[label+"."+kind] += 1
        for u, v, w in mesh.positions:
            px = x+.01*(axes[0][0]*u*sx+axes[1][0]*v*sy+axes[2][0]*w*sz)
            py = y+.01*(axes[0][1]*u*sx+axes[1][1]*v*sy+axes[2][1]*w*sz)
            rise = 100.*(z-ground(px, py))+axes[0][2]*u*sx+axes[1][2]*v*sy+axes[2][2]*w*sz
            if w >= 4.:
                heights[label].append(rise)
            if rise >= 4.:
                recruited.add((floor(10.*px), floor(10.*py)))
    if clearance < 0. or tally != report["groups"]["counts"]:
        raise ValueError(f"Incorrect cluster counts or free margin {clearance:.3f}")
    quantiles = {}
    for name, measured in heights.items():
        measured.sort()
        quantiles[name] = [round(measured[round((len(measured)-1)*q)], 2) for q in (.5, .9, .99, 1.)]
        if quantiles[name][2] > 15. or quantiles[name][-1] > 18.:
            raise ValueError(f"High leaves at {name}: {quantiles[name]}")
    return dict(sha256=s["sha256"], readback=readback is not None, groups=report["groups"],
                parents=len({tuple(p["host"]) for p in expected}), heights_cm=quantiles,
                occupied_10cm_cells=cover(s, data, ground, plots, recruited),
                minimum_clearance_m=round(clearance, 4))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Check the isolated Paddock run")
    parser.add_argument("--scope", default="Aster")
    opts = parser.parse_args()
    if not opts.scope.isidentifier():
        parser.error("Expected one identifier")
    name = "Paddock" if opts.fixture else opts.scope
    root = support.SAVED
    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    s, data, grids = support.load(root/(opts.scope+"Support.json"))
    readback = None
    if not opts.fixture:
        region = read(root.parent/"Vale"/"Region.json")
        readback = region["regrowth"]
        if s["tiles"] != region["biomes"]["tiles"]:
            raise ValueError("Paddock survey is stale")
    crop = Parcels((), basin.FIELDS).crop if s["region"] == basin.REGION else None
    plants = read(root/(name+"Pasture.json"))
    results = verify(s, data, grids, plants, readback=readback, crop=crop)
    results["pose_sha256"] = pose_replay.verify(plants, pose_replay.pasture)
    output = root/(name+"Regrowth.json")
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(output.name, results["parents"], "hosts", results["heights_cm"])


if __name__ == "__main__":
    main()
