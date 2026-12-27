"""Audit one Aster Vale river session, including its whole rendered watershed.

Run with ordinary Python after Proof.ps1 -Group Riverbed. Both editor
and packaged runs are supported. Pass --capture and --survey to use an
archived readback and matching survey files from the same world build.
"""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0,str(HERE.parent))
import basin
from Water import check_riffles, check_suspension, check_waterinfo
from Water.field import HydroField

# Authoring intent for this region. A river end edited off the lake should
# fail the regional topology check even if every remaining mouth is open.
MOUTHS = (
    ("Lake_Glass_Tarn","inlet","River_Snowmelt"),
    ("Lake_Glass_Tarn","outlet","River_Fell_Beck"),
    ("Lake_Snipe_Fen","outlet","River_Snipe_Run"),
    ("Lake_Mere","inlet","River_Snipe_Run"),
    ("Lake_Mere","inlet","River_Aster"),
    ("Lake_Mere","inlet","River_Greywash"),
    ("Lake_Mere","outlet","River_Low_Water"),
)


def captured(session, capture=None):
    """Match the logged WaterZone to this run, even on a reused preview path."""
    run = json.loads((session/"Run.json").read_text(encoding="utf-8-sig"))
    begin = datetime.fromisoformat(run["started"].replace("Z","+00:00")).timestamp()
    log = session/"Game.log"
    source = log.read_text(encoding="utf-8-sig",errors="replace")
    hits = re.findall(r"ValeWater pixels saved=1 count=(\d+) path=([^\r\n]+)",source)
    if len(hits) != 1:
        raise ValueError(f"{session.name} requires one WaterInfo capture")
    total, path = hits[0]
    name = Path(path.strip().replace("\\","/")).name
    if not re.fullmatch(r"WaterZone[_\w]*",name):
        raise ValueError(f"Unexpected WaterInfo name {name}")
    if not capture:
        folder = session/"Saved"/"ValeWater"
        # A later Preview run can replace the two GPU files. Prefer an
        # archived pair under the review session when present. A partial
        # archive should fail visibly instead of mixing runs.
        pair = [folder/(name+suffix) for suffix in (".csv",".rgba16f")]
        if run["backend"] == "Win64 Development" and not any(p.exists() for p in pair):
            folder = PROJECT.parent/"Builds"/"Preview"/"RuralAustralia"/"Saved"/"ValeWater"
        capture = folder/(name+".csv")
    if capture.suffix.lower() != ".csv" or not capture.is_file():
        raise ValueError(f"Missing WaterInfo metadata {capture}")
    for path in (capture, capture.with_suffix(".rgba16f")):
        if not begin-1. <= path.stat().st_mtime <= log.stat().st_mtime+1.:
            raise ValueError(f"{path} does not match {session.name} run time")
    grid = check_waterinfo.WaterInfo(capture)
    if grid.width*grid.height != int(total):
        raise ValueError(f"Unexpected WaterInfo dimensions in {capture}")
    records = source.split("ValeWater pixels saved=1",1)[0]
    gauges = re.findall(r"ValeWater audit time=[^\n]*?lift_cm=([-\d.]+)",records)
    if not gauges:
        raise ValueError(f"No gauge associated with {capture}")
    return capture,grid,float(gauges[-1])*.01


def census(channels, details):
    findings, review = [], []
    counts = dict(streams=0,sections=0,moving=0,still=0,blocked=0,linked=0,reversed=0)
    for name,row in channels["reaches"].items():
        flow = row["flow"]
        counts["streams"] += 1
        counts["sections"] += row["stations"]
        counts["blocked"] += row["blocked"]
        for key in ("moving","still","reversed"):
            counts[key] += flow[key]
        for field in ("missed_zone","blocked"):
            if row[field]:
                findings.append(f"{name} {field} at {row[field]} sections")
        if flow["reversed"] or flow["missing"]:
            findings.append(f"{name} has missing or reversed centre flow")
        if flow["review"]:
            review.append(f"{name} has {len(flow['review'])} unusual velocity samples")
        if row["wet_paths"] and all(p["connected"] for p in row["wet_paths"]):
            counts["linked"] += 1
        else:
            findings.append(f"{name} has no edge-connected path at the sampled minimum depth")
            for path in row["wet_paths"]:
                sill = path.get("below_minimum")
                if sill:
                    x,y = sill["xy"]
                    review.append(f"{name} limiting depth {sill['depth_m']:.3f} m at ({x:.3f}, {y:.3f})")
    if not counts["streams"] or not counts["moving"]:
        findings.append("No flowing reaches in the captured survey")
    for name,apron in details["apron"].items():
        for key in ("submerged_dilation","elevated_dilation"):
            if apron[key]:
                review.append(f"{name} {apron[key]} {key} texels")
        for row in details["links"][name]:
            dry = [i+1 for i,n in enumerate(row["feeds"]) if not n]
            if dry:
                review.append(f"{name} dry main streams {dry} at {row['stage_m']} m")
            if row["misses"]:
                findings.append(f"{name} unsupported landing samples at {row['stage_m']} m")
    return counts, findings, review


def inspect(session, survey, capture=None, *, surface_only=False, minimum=.08, lakes=False):
    region = survey/"Region.json"
    stations = survey/"Aster.json"
    path,grid,lift = captured(session,capture)
    source_geometry = path.with_suffix(".springs.csv")
    if surface_only:
        # A detached aerial camera has no deliberate dive or swimming.
        # Check that it reached its own pass marker. Keep terrain sampling
        # independent of the suspended matter and underwater camera suite.
        source = (session/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
        if "VALE_RUN PASS" not in source or "VALE_RUN FAIL" in source:
            raise ValueError(f"{session.name} is missing the gameplay confirmation")
        falls = basin.hydrology()["falls"]
        details = dict(capture_sha256=hashlib.sha256(grid.data).hexdigest(),
                       capture_lift_m=lift, grid=[grid.width,grid.height],
                       apron={s["name"]:check_suspension.check_apron(s,grid,lift) for s in falls},
                       links={s["name"]:check_suspension.check_links(s,grid,lift) for s in falls})
    else:
        details = check_suspension.proof(stations,path,lift,region=region,session=session)
    if hashlib.sha256(grid.data).hexdigest() != details["capture_sha256"]:
        raise ValueError("The WaterInfo buffer changed during this audit")
    scene = json.loads(region.read_text(encoding="utf-8-sig"))
    if scene["level"] != basin.LEVEL:
        raise ValueError(f"Unexpected regional level {scene['level']}")
    n = basin.HALF
    field = HydroField.load(stations)
    if surface_only and scene.get("talus"):
        from landform import Terrain
        from Water import talus
        contact = scene["talus"]
        details["talus"] = dict(contact,capture=talus.measure(Terrain(field),grid,lift,record=contact))
    channels = check_waterinfo.channels(grid,field,(-n,-n,n,n),
                                        minimum=minimum,clearance=True)
    counts,findings,review = census(channels,details)
    if "talus" in details:
        scarp = details["talus"]["capture"]
        counts["scarp_texels"] = scarp["submerged"]
        if not scarp["submerged"]:
            findings.append("No registered submerged relief within the fitted scarp")
        # ADistrictSwim::Advance requires more than 138 cm to start diving.
        if scarp["lane_depth_m"] <= 1.38:
            findings.append("Seven Veils central swim lane lacks diving clearance")
    result = dict(session=session.name,surface_only=surface_only,summary=counts,details=details,channels=channels,
                  findings=findings,review=review)
    if lakes:
        from Water import check_lakes
        network = check_lakes.measure(grid,field,lift,minimum=minimum,expected=MOUTHS)
        result["lakes"] = network
        counts["linked_mouths"] = network["summary"]["connected"]
        counts["linked_mouth_pixels"] = network["summary"]["linked_gate_pixels"]
        findings.extend(network["findings"])
    if scene.get("riffles"):
        path = survey/"Riffles.samples.json"
        record = json.loads(path.read_text(encoding="utf-8-sig"))
        if record["plan"] != scene["riffles"]:
            raise ValueError("Riffle samples differ from the reopened level")
        checks = check_riffles.measure(record,grid,lift)
        result["riffles"] = dict(checks,samples_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        counts["crest_samples"] = checks["checked"]
        counts["wet_crests"] = checks["wet"]
        findings.extend(checks["findings"])
    if scene.get("springs"):
        from Water import check_springs
        log = session/"Game.log"
        records = re.findall(r"ValeWater spring_geometry count=(\d+) valid=(\d+) saved=1 lift_cm=([-\d.]+)",
                             log.read_text(encoding="utf-8-sig",errors="replace"))
        start = json.loads((session/"Run.json").read_text(encoding="utf-8-sig"))["started"]
        when = datetime.fromisoformat(start.replace("Z","+00:00")).timestamp()
        if (len(records)!=1 or int(records[0][0])!=scene["springs"]["instances"]
                or records[0][0]!=records[0][1] or abs(float(records[0][2])-lift*100.)>.01
                or not source_geometry.is_file()
                or not when-1.<=source_geometry.stat().st_mtime<=log.stat().st_mtime+1.):
            raise ValueError(f"{session.name} missing fresh LOD0 spring geometry")
        checks = check_springs.read(survey/"Springs.samples.json",scene["springs"],grid,lift,source_geometry)
        result["springs"] = checks
        counts["spring_samples"] = checks["checked"]
        counts["wet_springs"] = checks["wet"]
        counts["spring_vertices"] = sum(s["matched"] for s in checks["geometry"]["sites"].values())
        counts["spring_gauges"] = sum(1 for q in checks["projected"] if not q["dry"])
        findings.extend(checks["findings"])
        if scene.get("cleft"):
            from Water import check_spring_geometry
            throats = check_spring_geometry.throats(checks["geometry"],scene["springs"],field,scene["cleft"])
            result["throats"] = throats
            counts["throat_rays"] = sum(q["rays"] for q in throats["sites"].values())
            findings.extend(throats["findings"])
    if scene.get("aeration"):
        from Water import plume
        checks = plume.measure(scene["aeration"],grid,lift)
        result["aeration"] = checks
        counts["entrained_cores"] = checks["volumes"]
        counts["entrained_samples"] = checks["checked"]
        counts["wet_entrained"] = checks["wet"]
        findings.extend(checks["findings"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session",type=Path,help="Directory from Review.ps1")
    parser.add_argument("--capture",type=Path,help="WaterZone*.csv with its matching .rgba16f")
    parser.add_argument("--surface-only",action="store_true",help="For another view such as -ValeAerial")
    parser.add_argument("--lakes",action="store_true",help="Check inflows and outlets against the lake interiors")
    parser.add_argument("--minimum",type=float,default=.08,help="Minimum measured path depth in metres")
    parser.add_argument("--survey",type=Path,default=PROJECT/"Saved"/"Vale",
                        help="Directory holding Aster.json, Region.json and the applicable *.samples.json files")
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    result = inspect(args.session,args.survey,args.capture,surface_only=args.surface_only,
                     minimum=args.minimum,lakes=args.lakes)
    target = args.output or PROJECT/"Saved"/"ValeWater"/(args.session.name+".reaches.json")
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({key:result[key] for key in ("session","summary","review","findings")},indent=2))
    print(target)
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
