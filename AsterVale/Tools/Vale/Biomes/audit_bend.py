"""Verify the Low Water edit in ordinary Python, without opening either level."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import pose_replay, support
from Biomes.Botany import pasture, shoulders, turf, yard
from Biomes.Flight import audit_hosts


ROOT = support.SAVED
VALE = ROOT.parent/"Vale"
STUDY = "LowWaterStudy"


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def changes(a, b):
    if set(a) != set(b):
        raise ValueError("The reach edit introduced or removed an owner")
    return sorted(k for k in a if a[k] != b[k])


def poses(report, key, title, pack):
    record = read(ROOT/(STUDY+title+".json"))
    if record["groups"] != report[key]:
        raise ValueError(f"{title} group differs from the reopened study")
    return record, pose_replay.verify(record, pack)


def repeat(record, planted, pack):
    if len(record["placements"]) != len(planted):
        raise ValueError("The vegetation count differs from the repeated placement")
    for row, expected in zip(record["placements"], planted, strict=True):
        if (row["kind"] != expected["kind"] or row["plot"] != expected["plot"] or
                any(dist(row[k], expected[k]) > .0002 for k in ("p", "q", "scale"))):
            raise ValueError(f"Different planting at {row['plot']} {row['p']}")
    pose_replay.verify(dict(record, placements=planted), pack)
    return len(planted)


def turf_edit(study, baseline, data, folder):
    """Bound the edited optical footprint to the study area plus filter support."""
    from Biomes import margins
    active = study["turf"]
    expected = "/Game/Vale/Studies/T_"+STUDY+"Turf"
    if active["texture"] != expected or active != read(ROOT/(STUDY+"Turf.json")):
        raise ValueError("Check the turf overlay and material scope on the map copy")
    layers = study["revised_layers"]
    counts = dict(grass=layers["grass"], flower=layers["flower"], verge=layers["verge"],
                  regrowth=study["regrowth"]["instances"], yard=study["yard"]["instances"])
    if study.get("shoulders",{}).get("instances"):
        counts["shoulders"] = study["shoulders"]["instances"]
    if counts != active["counts"]:
        raise ValueError("Changed optical footprint uses stale plant counts")
    tex = (ROOT/(active["name"]+".tga")).read_bytes()
    if sha256(tex).hexdigest() != active["sha256"]:
        raise ValueError("Cached bend turf differs from the reopened texture")
    survey = baseline["survey"]
    limit = margins.verges(dict(palette={}),survey["paths"],survey["fields"])["margins"]
    primary = read(folder/"AsterTurf.json")
    edge = read(folder/"AsterShoulders.json") if primary["counts"].get("shoulders") else None
    stamp = turf.stored(baseline,data,read(folder/"AsterPasture.json"),read(folder/"AsterYard.json"),edge)
    side = active["side"]
    original, _ = turf.raster(stamp,limit,side)
    if sha256(original).hexdigest() != primary["sha256"] or original[:18] != tex[:18]:
        raise ValueError("The original grass tone could not be reproduced")
    x0,y0,x1,y1 = study["affected"]
    points = []
    for k in range(side*side):
        i = k*4+18
        if original[i:i+4] != tex[i:i+4]:
            j, n = divmod(k, side)
            x,y = n-side//2,j-side//2
            if not (x0-3. <= x <= x1+3. and y0-3. <= y <= y1+3.):
                raise ValueError(f"Ground cover changed beyond the water edit near {x,y}")
            points.append((x,y))
    if not points:
        raise ValueError("The revised route did not affect the stamped grass")
    xx,yy = zip(*points)
    return dict(original=primary["sha256"], updated=active["sha256"], changed_texels=len(points),
                bounds=(min(xx),min(yy),max(xx),max(yy)))


def shoulder_edit(study, folder):
    """Verify all poses and protect the roots outside the edited reach."""
    initial = read(folder/"AsterShoulders.json")
    pose_replay.verify(initial,shoulders.fingerprint)
    edited,digest = poses(study,"shoulders","Shoulders",shoulders.fingerprint)
    x0,y0,x1,y1 = study["affected"]
    def fixed(stamp):
        # A plant can compete with grass on the other side of a study
        # boundary. Allow two metres for a footprint and its neighbours.
        return Counter(shoulders.fingerprint(p) for p in stamp["placements"]
                       if not (x0-2. <= p["p"][0] <= x1+2. and y0-2. <= p["p"][1] <= y1+2.))
    before = fixed(initial)
    if before != fixed(edited):
        raise ValueError("A shoulder moved outside the edited reach")
    return dict(sha256=digest,unchanged_outside=before.total(),instances=len(edited["placements"]))


def verify(folder):
    baseline, data, _ = support.load(folder/"AsterSupport.json")
    study = read(VALE/(STUDY+".json"))
    saved = read(ROOT/(STUDY+".json"))
    if (study["seed"] != baseline["seed"] or baseline["tiles"] != study["original_tiles"] or
            saved["asset_scope"] != STUDY or saved["tiles"] != study["edited_tiles"] or
            saved["layers"] != study["revised_layers"] or not study["same_local_reload_full"]):
        raise ValueError("The baseline, edited level and full repeat do not describe the same Low Water study")
    support.verify_tiles(baseline, data)
    support.verify_assemblies(baseline, data, study["old_assemblies"])
    changed = changes(study["original_tiles"], study["edited_tiles"])
    banks = changes(study["old_assemblies"], study["new_assemblies"])
    if (not banks or banks != study["changed_assemblies"] or changed != study["changed_tiles"]
            or not changed or not set(changed) <= set(study["selected"])):
        raise ValueError("Unexpected change outside the selected reach")
    initial = support.HydroField(**baseline["water"])
    final = support.HydroField.load(VALE/"LowWaterField.json")
    cross = []
    for sample in study["checks"]:
        x, y = sample["xy_m"]
        a, b = initial(x, y)[0], final(x, y)[0]
        if a*b >= 0. or dist((a, b), (sample["prior_bank_m"], sample["revised_bank_m"])) > .002:
            raise ValueError(f"Different bank crossing at {x, y}")
        cross.append(dict(xy_m=(x, y), before_m=a, after_m=b))
    result = dict(baseline_sha256=baseline["sha256"], changed_tiles=changed, changed_banks=banks,
                  unaffected_tiles=len(baseline["tiles"])-len(changed), crossings=cross,
                  shift_m=dist(study["before_station"][:2], study["after_station"][:2]))
    swarm, result["pollinator_sha256"] = poses(study, "pollinators", "Flight", pose_replay.flight)
    unaltered = [p for p in swarm["placements"] if p["tile"] not in changed]
    portion = dict(swarm, placements=unaltered, groups=dict(counts=Counter(p["species"] for p in unaltered)))
    perches = audit_hosts.verify(baseline, data, portion)
    result.update(fixed_hosts=len(unaltered), max_error_cm=perches["maximum_error_cm"])
    if "regrowth" in study or "yard" in study:
        from landform import Terrain
        terrain = Terrain(final, seed=study["seed"])
        region = terrain.region({}, asset_scope=STUDY)
        if "yard" in study:
            rows, result["yard_sha256"] = poses(study, "yard", "Yard", yard.fingerprint)
            result["yard_count"] = repeat(rows, yard.sample(region), yard.fingerprint)
        if "regrowth" in study:
            rows, result["regrowth_sha256"] = poses(study, "regrowth", "Pasture", pose_replay.pasture)
            # Low Water is outside the farm tiles. Only use unchanged grass
            # as a reference. A future study moving a paddock needs its own
            # surveyed grass transforms to repeat that part of the planting.
            eligible = [r for r in baseline["batches"] if r["group"] == "biome" and r["layer"] == "grass"]
            hosts = [p[:2] for r in eligible if r["owner"] not in changed for p in support.instances(data, r)]
            current = pasture.sample(region, hosts)
            result["regrowth_count"] = repeat(rows, current, pose_replay.pasture)
    if "shoulders" in study:
        result["shoulders"] = shoulder_edit(study,folder)
    if "turf" in study:
        result["turf"] = turf_edit(study, baseline, data, folder)
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--prior", help="Archived 12-character baseline hash for a historical study")
    args = cli.parse_args()
    if args.prior and not re.fullmatch("[0-9a-f]{12}", args.prior):
        cli.error("Supply the first 12 hexadecimal characters of the baseline hash")
    result = verify(ROOT/"Prior"/args.prior if args.prior else ROOT)
    if args.prior and not result["baseline_sha256"].startswith(args.prior):
        raise ValueError("Archive name differs from the baseline digest")
    filename = "LowWaterAudit"+("_"+args.prior if args.prior else "")+".json"
    (ROOT/filename).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(filename, result)
