"""Reconstruct every assigned perch from the level's quantized PCG transforms."""
import argparse
from collections import Counter
import json
from math import dist
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import pose_replay, support
from Biomes.Botany import plants
from Biomes.Flight import insects


def verify(source, data, flight):
    support.verify_tiles(source, data)
    if source["region"] != flight["region"]:
        raise ValueError("Host and pollinator regions differ")
    hosts = {}
    lookup = {plants.path(k, v): (k, v) for k in insects.HOSTS for v in ("A", "B")}
    for row in source["batches"]:
        if row["group"] != "biome" or row["mesh"] not in lookup:
            continue
        for transform in support.instances(data, row):
            root = tuple(round(v*1000.) for v in transform[:3])
            hosts[row["mesh"], row["owner"], root] = transform
    counts = Counter()
    worst = 0.
    by_plant = Counter()
    selected = flight["placements"]
    if insects.select(selected, flight["density"]) != selected:
        raise ValueError("Persisted placement violates spacing or density conditions")
    for item in selected:
        mesh = item["host"]
        key = mesh, item["tile"], tuple(round(v*10.) for v in item["root_cm"])
        if key not in hosts:
            raise ValueError(f"No corresponding host at {key}")
        tf = hosts.pop(key)
        plant, variation = lookup[mesh]
        layout = flight.get("layout", 1)
        choice = insects.choose(plant, variation, item["root_cm"], source["seed"], layout,
                                insects.azimuth(tf[3:7]), tf[7])
        for field in ("species", "flex", "phase", "yaw", "scale", "rank"):
            if layout == 2 and plant == "Cattail":
                if field == "yaw" and abs((choice[field]-item[field]+180.)%360.-180.) < .025:
                    continue
                if field == "scale" and abs(choice[field]-item[field]) <= .00012:
                    continue
            if choice[field] != item[field]:
                raise ValueError(f"Incorrect {field} at {key}")
        local = choice["local"]
        point = support.bounds(tf, (local, local))[:3]
        error = dist([v*100. for v in point], item["cm"])
        # Sidecar quantization is 1 mm for root position and 1e-4 for
        # rotation and scale. The full-precision editor test is tighter.
        if error > .2:
            raise ValueError(f"Perch differs by {error:.4f} cm at {key}")
        worst = max(worst, error)
        counts[choice["species"]] += 1
        by_plant[plant+"_"+variation] += 1
    if counts != flight["groups"]["counts"]:
        raise ValueError("Host count differs from the reopened flight groups")
    return dict(region=source["region"], layout=flight.get("layout", 1), hosts=by_plant, maximum_error_cm=round(worst, 6),
                groups=flight["groups"], support_sha256=source["sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default="Aster")
    name = parser.parse_args().scope
    if not name.isidentifier():
        parser.error("Expected a single region name")
    root = support.SAVED
    source, data, grids = support.load(root/(name+"Support.json"))
    flight = json.loads((root/(name+"Flight.json")).read_text(encoding="utf-8-sig"))
    report = verify(source, data, flight)
    report["pose_sha256"] = pose_replay.verify(flight, pose_replay.flight)
    file = root/(name+"Perches.json")
    file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(file)
    print(dict(report["hosts"]), f"maximum error {report['maximum_error_cm']} cm")


if __name__ == "__main__":
    main()
