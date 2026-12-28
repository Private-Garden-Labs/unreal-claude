"""Validate original root-bank ivy placement or a selectively trimmed readback."""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import support
from Biomes.Dreams import ivy, palette
import outcrops


def read(name):
    return json.loads((support.SAVED / name).read_text(encoding="utf-8-sig"))


def audit():
    source, data, _ = support.load(support.SAVED / "AsterSupport.json")
    region = read("../Vale/Region.json")
    assert region["biomes"]["tiles"] == source["tiles"], "Stale level readback"
    catalog = read("Dreams.json")["RootBank"]
    raw = read("EDData.json")[catalog["source"]]["Points"]
    leaves = {i: p for i, p in enumerate(raw) if p["Mesh"].split(".")[0] == ivy.MESH}
    assert len(leaves) == 6 and math.dist(ivy.PIVOT, leaves[ivy.SOURCE]["t"]) < 1.e-6
    assert leaves[ivy.SOURCE]["ActorIndex"] == 151 and leaves[ivy.SOURCE]["ParentIndex"] == 0
    assert all(p["ParentIndex"] != 151 for p in raw)
    class Basin:
        water = support.HydroField(**source["water"])
    placements = [outcrops.attach(Basin, *s) for s in outcrops.BANKS if s[3] == "RootBank"]
    trimmed = {name for name, row in region["assemblies"].items() if row.get("trimmed_source") == ivy.SOURCE}
    if not trimmed:
        contacts = read("AsterContactsPlants.json")
        assert contacts["sha256"] == source["sha256"]
        screened = {item["owner"]: item for item in contacts["priority"]
                    if item["package"] == ivy.MESH and not item["external_contact"]}
        assert set(screened) == set(ivy.OBSERVED)
    result = {}
    for owner, item in palette._validate(placements).items():
        positions = [tf[:3] for row in source["batches"] if row["owner"] == owner
                     and row["mesh"] == ivy.MESH for tf in support.instances(data, row)]
        assert len(positions) == len(leaves)-(owner in trimmed)
        target = ivy.verified(source["region"], owner, item)
        if trimmed:
            assert (target is not None) == (owner in trimmed)
            assert region["assemblies"][owner]["instances"] == catalog["instances"]-(owner in trimmed)
            # Compare the five or six remaining source pivots independently.
            errors = []
            for index, leaf in leaves.items():
                desired = ivy.pivot(item, leaf["t"])
                if index == ivy.SOURCE and owner in trimmed:
                    assert all(math.dist(p, desired) > .02 for p in positions)
                    continue
                nearest = min(positions, key=lambda p: math.dist(p, desired))
                errors.append(math.dist(nearest, desired))
                positions.remove(nearest)
            assert not positions and max(errors) < .002, (owner, errors)
            result[owner] = dict(pivot_m=ivy.pivot(item), trim=bool(target),
                                 max_delta_mm=round(max(errors)*1000., 4))
            continue
        p = ivy.pivot(item)
        placed = min(positions, key=lambda a: math.dist(a, p))
        # A translation, yaw or uniform scale cannot change this signature.
        distances = sorted(math.dist(placed, q) for q in positions)
        matches = {}
        for i, leaf in leaves.items():
            spec = sorted(math.dist(leaf["t"], q["t"])*item["scale"]*.01 for q in leaves.values())
            error = max(abs(a-b) for a, b in zip(spec, distances))
            if error < .002:
                matches[i] = error
        assert list(matches) == [ivy.SOURCE] and math.dist(placed, p) < .002
        assert (target is not None) == (owner in screened)
        if target:
            assert math.dist(target, screened[owner]["xyz_m"]) < .002
            assert ivy.verified("AnotherRegion", owner, item) is None
            shifted = dict(item, xyz=[item["xyz"][0]+.1, *item["xyz"][1:]])
            assert ivy.verified(source["region"], owner, shifted) is None
        result[owner] = dict(pivot_m=placed, trim=bool(target), max_delta_mm=round(matches[ivy.SOURCE]*1000., 4))
    return dict(graph=catalog["graph"], asset=catalog["asset"], source=catalog["source"],
                placement_graph=catalog["placement_graph"], source_point=ivy.SOURCE,
                sha256=source["sha256"], placements=result, readback=bool(trimmed))


if __name__ == "__main__":
    report = audit()
    path = support.SAVED / ("AsterIvyReadback.json" if report["readback"] else "AsterIvy.json")
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Root-bank ivy checked", len(report["placements"]), "selected for trim",
          sum(row["trim"] for row in report["placements"].values()))
