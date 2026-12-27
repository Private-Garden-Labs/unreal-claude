"""Compare existing and proposed stone bounds below submerged ED ledges."""
import argparse
from collections import Counter, defaultdict
import json
from math import cos, dist, radians, sin
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import contacts, ledges, support
from Biomes.Dreams import footings
import outcrops


def matches(a, b):
    # UE may store either sign of the same unit quaternion.
    return (dist(a[:3], b[:3]) < .002 and dist(a[7:], b[7:]) < .0002 and
            min(dist(a[3:7], b[3:7]), dist(a[3:7], [-x for x in b[3:7]])) < .0002)


def compare(source, data, grids, *, require_readback=False):
    support.verify_tiles(source, data)
    terrain = SimpleNamespace(ground=grids["height"], water=support.HydroField(**source["water"]),
                              seed=source["seed"])
    patches = outcrops.compositions(terrain)[1]
    extents = {m.split("/")[-1].removeprefix("SM_"): box for m, box in source["meshes_cm"].items()}
    for key, survey in footings.SCANS.items():
        if any(dist(p, [x*.01 for x in q]) > .00002 for p, q in zip(survey, extents[key])):
            raise ValueError(f"{key} has changed shape since the original measurement")
    installed = defaultdict(list)
    for batch in source["batches"]:
        if batch["group"] == "strata":
            key = batch["mesh"].split("/")[-1].removeprefix("SM_")
            if key in footings.SCANS:
                for i, tf in enumerate(support.instances(data, batch)):
                    installed[key].append(((batch["offset"], i), tf))
    boxes = defaultdict(list)
    stones = []
    seen = set()
    for patch in patches:
        owner = patch["name"]
        for key, p, yaw, _, _, scale in footings.fit(terrain, patch):
            angle = radians(yaw)*.5
            tf = (*p, 0., 0., sin(angle), cos(angle), *scale)
            actual = [(idx, v) for idx, v in installed[key] if matches(v, tf)]
            if actual:
                if len(actual) != 1 or actual[0][0] in seen:
                    raise ValueError(f"Duplicated footing for {owner} at {p}")
                [(idx, tf)] = actual
                seen.add(idx)
            box = contacts.oriented(tf, extents[key])
            boxes[owner].append((len(stones), box))
            (x, y, z), _, reach = box
            h = terrain.ground(x, y)
            bank, level = terrain.water(x, y)
            if bank >= 0. or z+reach[2] > level-.037 or z-reach[2] > h-.10:
                raise ValueError(f"Check bed contact or water level at {owner} {p}")
            stones.append(dict(owner=owner, path=key, point_m=tf[:3], depth_m=round(level-h, 3),
                               seat_m=round(h-z+reach[2], 4), free_m=round(level-z-reach[2], 4)))
    if (require_readback or seen) and len(seen) != len(stones):
        raise ValueError(f"Found {len(seen)}/{len(stones)} submerged footings")
    bare = []
    ledges.inspect(source, data, grids, submerged=[], gaps=bare, exclude=seen)
    owners = {p["name"] for p in patches}
    screen = Counter()
    by_site = defaultdict(Counter)
    for owner, gap, p in bare:
        x, y, z = p
        _, stage = terrain.water(x, y)
        if owner not in owners or gap <= .52 or stage-z+gap <= .68 or z > stage+.15:
            continue
        covered = ledges.supported(p, z-gap, boxes[owner], None)
        for stats in (screen, by_site[owner]):
            stats["before"] += 1
            stats["remaining"] += int(not covered)
            stats["deep_before"] += int(gap > 1.)
            stats["deep_remaining"] += int(gap > 1. and not covered)
    return dict(sha256=source["sha256"], readback=len(seen), stones=stones, screened=screen,
                by_site=dict(by_site))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readback", action="store_true", help="Require every predicted stone in the saved map")
    args = parser.parse_args()
    report = compare(*support.load(support.SAVED / "AsterSupport.json"), require_readback=args.readback)
    path = support.SAVED / "AsterFootings.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(path, len(report["stones"]), "proposed", report["readback"], "measured")
    print(dict(report["screened"]))
