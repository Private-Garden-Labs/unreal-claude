"""Replant dry eaves and compare near-detail turf cover inside each margin."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from math import dist, floor, hypot
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import contacts, pose_replay, support
from Biomes.Botany import regrowth, sward, yard
from Biomes.Botany.survey_sward import geometry


def region(source, grids):
    survey = source["survey"]
    routes = dict(paths=survey["paths"], fields=survey["fields"])
    stream = json.dumps(routes, separators=(",", ":"), allow_nan=False).encode()
    if sha256(stream).hexdigest() != survey["sha256"]:
        raise ValueError("Site and road inventory disagree")
    return dict(id=source["region"], seed=source["seed"], height=grids["height"],
                water=support.HydroField(**source["water"]), **routes)


@lru_cache(maxsize=4)
def specimen(kind):
    return (regrowth if kind in regrowth.SPECIES else sward).model(kind, 0)


def cover(source, data, site, plan, rows):
    """Same dry 20cm cells for existing PCG grass and the new understorey."""
    zones, probes = {}, set()
    terrain, water = site["height"], site["water"]
    for pad in plan.sites:
        masks = plan.local(pad)
        bands = [set(), set(), set()]
        for i in range(-65, 66):
            for j in range(-65, 66):
                cell = floor(5.*pad.cx)+i, floor(5.*pad.cy)+j
                x, y = ((v+.5)*.2 for v in cell)
                gap = pad.margin(x, y)
                if not 0. <= gap < 3. or min(masks(x, y)) <= 0.:
                    continue
                if pad.kind == "bridge" and abs(y-pad.cy) < pad.half_y-1.6:
                    continue
                bank, level = water(x, y)
                if bank <= .44 or (bank < 3. and terrain(x, y) < level+.38):
                    continue
                bands[int(gap)].add(cell)
                probes.add(cell)
        zones[pad.name] = bands

    def tips(mesh, tf, occupied):
        x, y, z = tf[:3]
        sx, sy, sz = tf[7:]
        _, axes, _ = contacts.oriented(tf, mesh.bounds())
        for u, v, w in mesh.positions:
            if w <= 0.:
                continue
            px = x+.01*(axes[0][0]*u*sx+axes[1][0]*v*sy+axes[2][0]*w*sz)
            py = y+.01*(axes[0][1]*u*sx+axes[1][1]*v*sy+axes[2][1]*w*sz)
            key = floor(px*5.), floor(py*5.)
            if key not in probes or key in occupied:
                continue
            lift = 100.*(z-terrain(px, py))+axes[0][2]*u*sx+axes[1][2]*v*sy+axes[2][2]*w*sz
            if lift >= 4.:
                occupied.add(key)

    coarse = {(i//20+u, j//20+v) for i, j in probes for u in (-1, 0, 1) for v in (-1, 0, 1)}
    before = set()
    for batch in source["batches"]:
        if batch["group"] != "biome" or batch["layer"] not in ("grass", "verge"):
            continue
        mesh = geometry(batch["mesh"], 0)
        for tf in support.instances(data, batch):
            if (floor(tf[0]/4.), floor(tf[1]/4.)) in coarse:
                tips(mesh, tf, before)
    after = before.copy()
    for row in rows:
        tips(specimen(row["kind"]), (*row["p"], *row["q"], *row["scale"]), after)
    return {key: [dict(cells=len(area), before=len(before & area), after=len(after & area))
                  for area in bands] for key, bands in zones.items()}


def verify(source, data, grids, *, record=None, restored=None):
    support.verify_tiles(source, data)
    site = region(source, grids)
    plan = yard.aster(site)
    rows = yard.sample(site, plan)
    digest = None
    expected = Counter(yard.group_name(row) for row in rows)
    if record is not None:
        if restored is not None and record["groups"] != restored:
            raise ValueError("The live yard groups differ from the authoring pass")
        if record["groups"]["counts"] != expected:
            raise ValueError("Unexpected species count at the yard margins")
        for a, b in zip(rows, record["placements"], strict=True):
            if (a["plot"], a["kind"]) != (b["plot"], b["kind"]) or any(
                    dist(a[k], b[k]) > .0002 for k in ("p", "q", "scale")):
                raise ValueError(f"Different yard planting at {a['plot']} {a['p']}")
        digest = pose_replay.verify(record, yard.fingerprint)
    masks = {p.name: plan.local(p) for p in plan.sites}
    quantities = Counter()
    least = [1.e6]*4
    for r in rows:
        x, y, z = r["p"]
        if abs(z+.006-site["height"](x, y)) > .002:
            raise ValueError("Floating yard roots")
        _, axes, _ = contacts.oriented((*r["p"], *r["q"], *r["scale"]), ((0., 0., 0.),)*2)
        radius = yard.reach(r["kind"], max(r["scale"][:2]), r["scale"][2], hypot(*axes[2][:2]))
        for i, distance in enumerate((*masks[r["plot"]](x, y), site["water"](x, y)[0])):
            least[i] = min(least[i], distance-radius)
        quantities[r["plot"]] += 1
    if min(least) <= 0.:
        raise ValueError(f"Yard verge entered an exclusion {least}")
    return dict(sha256=source["sha256"], readback=restored is not None, pose_sha256=digest,
                groups=record["groups"] if record is not None else None,
                total=len(rows), sites=quantities, species=Counter(r["kind"] for r in rows),
                components=len(expected), clearance_m=dict(zip(("structure", "track", "field", "water"),
                                                            (round(v, 4) for v in least))),
                occupied_20cm_cells=cover(source, data, site, plan, rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    opts = cli.add_mutually_exclusive_group()
    opts.add_argument("--project", action="store_true", help="Estimate against the current terrain inventory.")
    opts.add_argument("--fixture", action="store_true", help="Inspect the ephemeral in-editor installation.")
    mode = cli.parse_args()
    root = support.SAVED
    source, data, grids = support.load(root/"AsterSupport.json")
    key = "Verandah" if mode.fixture else "Aster"
    record = restored = None
    if not mode.project:
        record = json.loads((root/(key+"Yard.json")).read_text(encoding="utf-8-sig"))
        if not mode.fixture:
            survey = json.loads((root.parent/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
            if survey["biomes"]["tiles"] != source["tiles"]:
                raise ValueError("Yard and PCG inventories are from different bakes")
            restored = survey["yard"]
    results = verify(source, data, grids, record=record, restored=restored)
    output = root/(key+("YardStudy" if mode.project else "YardCheck")+".json")
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(output, results["total"], "clumps", results["components"], "groups", results["clearance_m"])
    for plot, bands in results["occupied_20cm_cells"].items():
        print(plot, results["sites"].get(plot, 0), [tuple(round(r[k]/max(r["cells"], 1), 2)
                                                      for k in ("before", "after")) for r in bands])
