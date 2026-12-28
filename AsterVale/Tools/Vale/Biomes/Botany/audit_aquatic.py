"""Recheck nominal submerged poses against the reopened Water and terrain survey."""
import argparse
from collections import Counter
import json
from math import hypot, isclose
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import pose_replay, support
from Biomes.Botany import aquatic


def replay(source, grids, report, *, clearance=None, **options):
    """Replant from the Water contours and original seed without importing Unreal."""
    region = dict(id=source["region"], seed=source["seed"], bounds=source["bounds"],
                  water=support.HydroField(**source["water"]), height=grids["height"])
    # The stored list already includes any old road. Resolving the bridge
    # twice would make an audit of yesterday's survey depend on today's layout.
    rows = aquatic.sample(region, **report["protection"], clearance=clearance,
                          crossing=False, colonies=report.get("colonies", False), **options)
    if len(rows) != len(report["placements"]):
        raise ValueError(f"Expected {len(rows)} submerged clusters with this terrain and seed")
    for i, (live, recorded) in enumerate(zip(rows, report["placements"])):
        if tuple(live.get("parent_xy", ())) != tuple(recorded.get("parent_xy", ())):
            raise ValueError(f"Changed parent of submerged cluster {i}")
        for key in ("lake", "kind", "variant"):
            if live[key] != recorded[key]:
                raise ValueError(f"Changed {key} for submerged cluster {i}")
        for key in ("p", "q", "speed_xy", "depth_m", "surface_m", "reach_m", "free_m", "scale"):
            x, y = live[key], recorded[key]
            if not isinstance(x, tuple):
                x, y = [x], [y]
            if len(x) != len(y) or any(not isclose(a, b, rel_tol=0., abs_tol=1.e-7)
                                       for a, b in zip(x, y)):
                raise ValueError(f"Changed {key} for submerged cluster {i}")
    return len(rows)


def verify(source, data, grids, report, *, clearance=None, readback=None):
    support.verify_tiles(source, data)
    if report["region"] != source["region"]:
        raise ValueError("Host and submerged surveys describe different regions")
    if readback is not None and readback != report["groups"]:
        raise ValueError("The reopened instance groups differ from the planting pass")
    water = support.HydroField(**source["water"])
    height = grids["height"]
    lakes = {k: support.HydroField({}, {k: v}) for k, v in water.stations["lakes"].items()}
    protected = report["protection"]
    distance = aquatic.distance({}, protected, clearance)
    groups = Counter()
    visits = set()
    nearest = surface = 1.e6
    drift = 0.
    for row in report["placements"]:
        kind, v = row["kind"], row["variant"]
        x, y, z = row["p"]
        if (x, y) in visits:
            raise ValueError(f"Duplicate planted point {(x, y)}")
        visits.add((x, y))
        groups[kind+"_"+v] += 1
        scale = row["scale"]
        radius, top = aquatic.size(kind, v)
        q = row["q"]
        if abs(hypot(*q)-1.) > 1.e-6:
            raise ValueError(f"Invalid stem orientation at {(x, y)}")
        up = support.bounds((0., 0., 0., *q, 1., 1., 1.), ((0., 0., 100.),)*2)[:3]
        tilt = hypot(*up[:2])
        extent = (radius+top*tilt)*scale+aquatic.WPO
        if abs(extent-row["reach_m"]) > .0001:
            raise ValueError(f"Plant shape changed after planting {kind} {v}")
        bank, level = lakes[row["lake"]](x, y)
        outside = min(-bank, distance(x, y))-extent
        gap = level-z-scale*(top+radius*tilt)
        depth = level-aquatic._bed(height, x, y)
        if outside < 0. or gap < aquatic.WATER_MARGIN:
            raise ValueError(f"Plant reaches a lane, landmark or wave trough at {(x, y, z)}")
        if abs(depth-row["depth_m"]) > .004 or abs(level-depth-z-.014) > .004:
            raise ValueError(f"Height survey at {(x, y, z)} has changed")
        if abs(water(x, y)[1]-level) > .07 or abs(gap-row["surface_m"]) > .0001:
            raise ValueError(f"Water level at {(x, y, z)} has changed")
        nearest = min(nearest, outside)
        surface = min(surface, gap)
        drift = max(drift, abs(depth-row["depth_m"]))
    if groups != report["groups"]["counts"] or len(visits) != report["groups"]["instances"]:
        raise ValueError("Plant counts differ from the measured groups")
    return dict(region=source["region"], support_sha256=source["sha256"],
                readback=readback is not None, groups=report["groups"],
                beds=aquatic.describe(report["placements"]), lanes=len(protected["lanes"]),
                disks=len(protected["reserves"]), measured=len(visits),
                min_surface_m=round(surface, 5) if visits else None,
                min_free_m=round(nearest, 5) if visits else None, max_bed_drift_m=round(drift, 6))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default="Aster")
    parser.add_argument("--fixture", action="store_true", help="Check the separate ShelfStudy positions")
    args = parser.parse_args()
    if not args.scope.isidentifier():
        parser.error("Expected a single region name")
    root = support.SAVED
    source, data, grids = support.load(root/(args.scope+"Support.json"))
    key = "ShelfStudy" if args.fixture else args.scope
    plants = json.loads((root/(key+"Aquatic.json")).read_text(encoding="utf-8-sig"))
    free = grids["clearance"] if args.fixture else None
    readback = None
    if args.scope == "Aster" and not args.fixture:
        import presshouse
        free = presshouse.Presshouse().protection()[0]
        region = json.loads((PROJECT/"Saved"/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
        readback = region["shallows"]
    report = verify(source, data, grids, plants, clearance=free, readback=readback)
    report["pose_sha256"] = pose_replay.verify(plants, pose_replay.aquatic)
    if args.scope == "Aster":
        report["replayed"] = replay(source, grids, plants, clearance=free)
    output = root / (key+"BedCheck.json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output)
    print(report["measured"], "sites", report["min_surface_m"], "m below water",
          report["min_free_m"], "m nominal margin")


if __name__ == "__main__":
    main()
