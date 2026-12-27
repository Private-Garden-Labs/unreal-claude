"""Replay the Aster inventory in ordinary Python after a -ValeInventory build.

Run this after the editor has exited. All reports use the same terrain,
water and PCG survey. For a selective Low Water rebuild use audit_bend.py.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic


HERE = Path(__file__).resolve().parent
SAVED = HERE.parents[2]/"Saved"
ROOT = SAVED/"ValeBiome"
INPUTS = (SAVED/"Vale"/"Region.json", ROOT/"Aster.json", ROOT/"AsterSupport.json")
sys.path.insert(0, str(HERE.parent))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def inputs():
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in INPUTS}


def placement_groups(source, data, *, feather=False):
    """Compare exact packed poses per owner, layer and mesh regardless of component order."""
    from Biomes.Botany import plants, plumes
    from Biomes.inventory import POINT

    reeds = {plants.path("Reed", v): plumes.path(v) for v in plumes.VARIANTS} if feather else {}
    records = defaultdict(list)
    for row in source["batches"]:
        group, owner, layer, mesh = (row[k] for k in ("group", "owner", "layer", "mesh"))
        if group == "strata":
            continue  # Geological ribs are authored separately from the PCG pass.
        if group == "biome" and layer == "reed":
            mesh = reeds.get(mesh, mesh)
        first = row["offset"]
        end = first+row["instances"]*POINT.size
        records[group, owner, layer, mesh].extend(
            bytes(data[i:i+POINT.size]) for i in range(first, end, POINT.size))
    return {key: (len(values), sha256(b"".join(sorted(values))).digest())
            for key, values in records.items()}


def compare_placements(earlier, current):
    """Only permit new heath and bracken. All established owner groups must survive."""
    additions = set(current)-set(earlier)
    if {key[2] for key in additions} != {"heath", "bracken"} or any(
            key[0] != "biome" for key in additions):
        raise ValueError(f"Unexpected set of new groups {sorted({(k[0], k[2]) for k in additions})}")
    changed = [key for key, digest in earlier.items() if current.get(key) != digest]
    if changed:
        raise ValueError(f"{len(changed)} established placement groups changed, including {changed[0]}")
    return sum(row[0] for row in earlier.values())


def compare_moor(baseline, source):
    from Biomes import support
    from Biomes.Botany import plumes

    def groups(path, prefix, **options):
        survey, data, _ = support.load(path)
        support.verify_tiles(survey, data)
        if not survey["sha256"].startswith(prefix) or survey["region"] != source["region"]:
            raise ValueError("Placement comparison uses a different survey or region")
        return placement_groups(survey, data, **options)

    feather = any(row["mesh"] in {plumes.path(v) for v in plumes.VARIANTS}
                  for row in source["batches"] if row["layer"] == "reed")
    before = groups(ROOT/"Prior"/baseline/INPUTS[2].name, baseline, feather=feather)
    after = groups(INPUTS[2], source["sha256"])
    return compare_placements(before, after)


def studies(region, bake, prior):
    """Run optional checks only for layers present in this particular survey."""
    scope = ("--scope", "Aster")
    yield "support.py", *scope
    if any("trimmed_source" in row for row in region["assemblies"].values()):
        yield "Dreams/audit_ivy.py",
    if "flight" in region:
        yield "Flight/audit_hosts.py", *scope
    yield "ledges.py", *scope
    if bake.get("pasture"):
        yield "Botany/audit_cover.py", *scope
    if prior:
        yield "contacts.py", "-ContactScope=Aster", "-ContactReplay="+prior
    if "shallows" in region:
        yield "Botany/audit_aquatic.py", *scope
    yield "Dreams/audit_footings.py", "--readback"
    if bake.get("updated_grazing"):
        yield "Botany/audit_grazing.py",
    if "regrowth" in region:
        yield "Botany/audit_pasture.py",
    if "yard" in region:
        yield "Botany/audit_yard.py",
    if "shoulders" in region:
        yield "Botany/audit_shoulders.py",
    if "turf" in region:
        yield "Botany/audit_turf.py",
    if bake.get("hills"):
        yield "survey_hills.py", "--readback"
    if bake.get("moor"):
        yield "survey_moor.py", "--readback"
    yield "Dreams/audit_region.py",


def original_leaves(region, catalog, assemblies):
    """Recount the two retained Electric Dreams leaf variants from their sources."""
    from Biomes.Seasons import foliage

    # Each authored Escarpment has its own stamp. A dispersed Coppice also
    # has six vine meshes that never appear independently in the sapling
    # layer. Count them separately so ordinary Hornbeams cannot hide a lost
    # material override. A change to that assembly needs a new attribution.
    actual = region["biomes"]["meshes"].get("sapling", {})
    markers = {path.split(".")[0]: n for path, n in catalog["Coppice"]["meshes"].items()
               if "_Forest_09_PP_Vine_" in path}
    draws = [divmod(actual.get(mesh, {}).get("instances", 0), n) for mesh, n in markers.items()]
    if len(draws) != 6 or len(set(draws)) != 1 or draws[0][1]:
        raise ValueError("The Coppice vine markers disagree on the number of placements")
    counts = Counter(row["kind"] for row in region["assemblies"].values())
    counts["Coppice"] = draws[0][0]
    keep = Counter()
    for kind in ("Coppice", "Escarpment"):
        recipe = catalog[kind]
        owner = "ValeBiome" if recipe["layer"] else "ValeDreams"
        for point in assemblies[recipe["source"]]["Points"]:
            mesh = point["Mesh"].split(".")[0]
            mat = point["Material"].split(".")[0]
            if (point["Mesh"] in recipe["meshes"] and mat == foliage.PRESERVE.get((owner, mesh, 0))
                    and counts[kind]):
                keep[mat] += counts[kind]
    return dict(keep)


def check(region, bake, source, report, prior):
    support = report["support"]
    if (source["sha256"] != support["sha256"] or source["tiles"] != region["biomes"]["tiles"]
            or report["static_tiles"] != len(source["tiles"]) or report["live_pcg_components"]):
        raise ValueError("The region audit and placement survey differ")
    for key in ("ledges", "footings"):
        if not support.get(key):
            raise ValueError(f"No {key} evidence matched the survey")
    if prior and not support.get("contact_replay", {}).get("prior_sha256", "").startswith(prior):
        raise ValueError("Triangle contact results differ from the requested baseline")
    if any("trimmed_source" in row for row in region["assemblies"].values()) and "ivy" not in support:
        raise ValueError("No matching ivy attachment evidence")
    for flag, key in (("hills", "hills"), ("moor", "moor"),
                      ("updated_grazing", "grazing"), ("pasture", "ground_cover")):
        if bake.get(flag) and key not in report:
            raise ValueError(f"No {key} evidence matched the survey")
    if bake.get("moor"):
        measured = report["hills"]["measured"]
        if report["hills"]["focal_scale"] != report["moor"]["focal_scale"]:
            raise ValueError("The two hillside camera surveys use different projection scales")
        if ("T_Vale_Moor" not in measured["replayed_masks"] or
                any(measured["counts"][key] != report["moor"]["measured"][key]
                    for key in ("heath", "bracken"))):
            raise ValueError("The heath survey differs from the independently replayed PCG masks")
    if "canopy" in region and report.get("canopy") != region["canopy"]:
        raise ValueError("No matching canopy survey")
    if "turf" in region and report.get("turf", {}).get("turf") != region["turf"]:
        raise ValueError("The terrain material does not match the planted turf")
    if "rapids" in bake and report.get("hills", {}).get("measured", {}).get("rapids") != bake["rapids"]["rivers"]:
        raise ValueError("The reed mask does not match the surveyed water current")
    if "retained_variants" in region.get("canopy", {}):
        expected = original_leaves(region, read(ROOT/"Dreams.json"), read(ROOT/"EDData.json"))
        if expected != region["canopy"]["retained_variants"]:
            raise ValueError(f"Expected retained leaf materials {expected}")
    for field, proof in (("flight", "perches"), ("shallows", "submerged"),
                         ("regrowth", "short_herbs"), ("yard", "yard_edges"),
                         ("shoulders", "track_edges")):
        if field in region and (report.get(field) != region[field] or
                               report.get(proof, {}).get("pose_sha256") != region[field]["sha256"]):
            raise ValueError(f"The independent {field} pose digest differs from the reopened level")


def run(prior, moor_baseline=None):
    if not __debug__ or "unreal" in sys.modules:
        raise RuntimeError("Run with ordinary Python 3.13 and assertions enabled")
    start = monotonic()
    before = inputs()
    region, bake, source = map(read, INPUTS)
    if source["tiles"] != region["biomes"]["tiles"] or source["tiles"] != bake["tiles"]:
        raise ValueError("Wait for a complete -ValeInventory build and readback")
    if moor_baseline:
        preserved = compare_moor(moor_baseline, source)
        print(f"Matched {preserved} earlier placements against {moor_baseline}", flush=True)
    for script, *args in studies(region, bake, prior):
        print(f"Checking {script}", flush=True)
        subprocess.run([sys.executable, "-B", str(HERE/script), *args], check=True)
    report = read(ROOT/"AsterInventory.json")
    check(region, bake, source, report, prior)
    if before != inputs():
        raise ValueError("The regional inputs changed during verification. Repeat after the editor closes.")
    print(f"Verified Aster {source['sha256'][:12]} in {monotonic()-start:.1f} s")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--prior", help="Replay unchanged contact pairs from this archived 12-character digest")
    cli.add_argument("--moor-baseline", help="Compare PCG poses to a pre-moor 12-character survey digest")
    args = cli.parse_args()
    if any(v is not None and not re.fullmatch("[0-9a-f]{12}", v) for v in (args.prior, args.moor_baseline)):
        cli.error("Supply the first 12 hexadecimal characters of each requested baseline hash")
    run(args.prior, args.moor_baseline)
