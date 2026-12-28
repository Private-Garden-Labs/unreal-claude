"""Screen thin rock projections using continuous vertical support over water.

This second broad-phase test casts down through the oriented mesh bounds.
Empty space excludes local support. Occupied bounds can overestimate the
contact area. Inspect views and run triangle checks before removing a part.
"""
import argparse
from collections import defaultdict
import json
from math import floor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import contacts, support


def interval(ray, box):
    """Return world Z limits of the intersection of one upright line and OBB."""
    origin, axes, reach = box
    dx, dy = ray[0]-origin[0], ray[1]-origin[1]
    low, high = -1.e6, 1.e6
    for (a, b, c), radius in zip(axes, reach):
        fixed = dx*a+dy*b
        if abs(c) < 1.e-7:
            if abs(fixed) > radius:
                return None
        else:
            u, v = (-radius-fixed)/c, (radius-fixed)/c
            low, high = max(low, min(u, v)), min(high, max(u, v))
            if low > high:
                return None
    return low+origin[2], high+origin[2]


def supported(point, base, boxes, target):
    """Bridge overlapping intervals up from terrain or stage to the ledge."""
    intervals = sorted(v for key, box in boxes if key != target and (v := interval(point, box)))
    level = base
    for bottom, top in intervals:
        if bottom > level+.12:
            break
        level = max(level, top)
    return level >= point[2]-.12


def root_support(point, terrain, boxes):
    """Conservative contact at the trunk pivot. Rocks may cantilever inland."""
    if point[2] <= terrain+.08:
        return "terrain", None
    for key, box in boxes:
        hit = interval(point, box)
        if hit and hit[0]-.08 <= point[2] <= hit[1]+.08:
            return "rock_bounds", key
    return "unresolved", None


def inspect(source, data, grids, moves=None, *, roots=None, submerged=None, gaps=None, exclude=()):
    moves = moves or {}
    ground, water = grids["height"], support.HydroField(**source["water"])
    rocks, cells = [], defaultdict(list)
    for batch in source["batches"]:
        if batch["layer"] != "rock":
            continue
        mesh, owner = batch["mesh"], batch["owner"]
        lohi = source["meshes_cm"][mesh]
        for i, tf in enumerate(support.instances(data, batch)):
            k = batch["offset"], i
            if k in exclude:
                continue
            if owner in moves:
                tf = (*(x+dx for x, dx in zip(tf, moves[owner])), *tf[3:])
            limits = support.bounds(tf, lohi)
            if min(limits[3]-limits[0], limits[4]-limits[1]) < .3:
                continue
            box = contacts.oriented(tf, lohi)
            for tile in support.cells(limits):
                cells[tile].append((k, box))
            if batch["group"] == "assembly":
                rocks.append((k, owner, mesh, tf, lohi))
    records = []
    for below, cases in ((False, records), (True, submerged)):
        if cases is None:
            continue
        for key, owner, mesh, tf, box in rocks:
            samples = support.ledge_samples(tf, box, ground, water, submerged=below)
            if len(samples) < 5:
                continue
            bare = [(gap, p) for gap, p in samples if not supported(
                p, p[2]-gap, cells[floor(p[0]/5.), floor(p[1]/5.)], key)]
            if below and gaps is not None:
                gaps.extend((owner, gap, p) for gap, p in bare)
            peak, point = max(bare or [(0., tf[:3])])
            cases.append(dict(owner=owner, path=mesh, component_index=key[1], pivot_m=tf[:3],
                              suspended=len(samples), without_vertical_support=len(bare),
                              highest_free_m=round(peak, 3), sample_m=[round(v, 3) for v in point]))
        cases.sort(key=lambda r: -r["without_vertical_support"]*r["highest_free_m"])
    if roots is not None:
        owners = {batch["offset"]: (batch["owner"], batch["mesh"]) for batch in source["batches"]}
        for batch in source["batches"]:
            if batch["group"] != "assembly" or not support.trunk_mesh(batch["mesh"]):
                continue
            owner = batch["owner"]
            for i, tf in enumerate(support.instances(data, batch)):
                p = tuple(x+delta for x, delta in zip(tf, moves.get(owner, (0., 0., 0.))))
                x, y, z = p
                bank, stage = water(x, y)
                if bank >= -.25:
                    continue
                h = ground(x, y)
                column = cells[floor(x/5.), floor(y/5.)]
                status, key = root_support(p, h, column)
                connected = supported(p, h, column, None)
                match = None
                if key:
                    name, mesh = owners[key[0]]
                    match = dict(owner=name, path=mesh, component_index=key[1])
                roots.append(dict(owner=owner, path=batch["mesh"], component_index=i, pivot_m=p,
                                  ground_gap_m=round(z-h, 3), height_over_water_m=round(z-stage, 3),
                                  status=status, rock=match, continuous_to_bed=connected))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default="Aster")
    parser.add_argument("--move", action="append", nargs=4, metavar=("OWNER", "DX", "DY", "DZ"))
    args = parser.parse_args()
    if not args.scope.isidentifier():
        parser.error("Expected a single region name")
    src, data, grids = support.load(support.SAVED / (args.scope+"Support.json"))
    support.verify_tiles(src, data)
    moves = {owner: tuple(map(float, delta)) for owner, *delta in (args.move or ())}
    roots, submerged = [], []
    results = inspect(src, data, grids, moves, roots=roots, submerged=submerged)
    output = support.SAVED / (args.scope+("LedgeTrial" if moves else "Ledges")+".json")
    output.write_text(json.dumps(dict(sha256=src["sha256"], moves=moves, records=results, roots=roots,
                                      underwater=submerged), indent=2),
                      encoding="utf-8")
    print("Overwater roots", {key: sum(r["status"] == key for r in roots)
                              for key in ("terrain", "rock_bounds", "unresolved")})
    for item in roots:
        if not item["continuous_to_bed"]:
            print("Inspect under root", item["owner"], item["pivot_m"], item["rock"])
    for row in results:
        print(row["owner"], row["path"].split("/")[-1], row["component_index"],
              row["without_vertical_support"], "of", row["suspended"], row["highest_free_m"])


if __name__ == "__main__":
    main()
