"""Verify a Review.ps1 -ValeRiverCheck run without starting UE.

Use a separate label per run. Pass its review directory to read the log,
RiverSamples.csv, eight gameplay screenshots and two matched wake views.
The optional -ValeSiltCheck
adds six paired underwater images. -ValeSunBudget adds eight fixed-camera
lake and pool exposures, plus four toggles when the optional entrained-air
layer is present. No asset writes are made.
"""

import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import struct

CHECKS = ("WaterInfo", "Footing", "Wade", "Ripples", "Swim", "Buoyancy", "Current",
          "Mere", "LakeSwim", "Dive", "Fish", "Surface", "Recovery", "RockContacts",
          "Eddies", "Plunge", "Return")
FRAMES = ("Wade", "Drift", "Swim", "Dive", "Bank", "Eddy_01", "Eddy_02", "Plunge")
DETAILS = ("Silt_Packway", "Silt_Fen", "Silt_Air")
DETAIL_MESHES = {"Silt_Packway": "SM_Silt_Packway_", "Silt_Fen": "SM_Silt_Snipe_",
                 "Silt_Air": "SM_Cascade_"}
PROJECT = Path(__file__).resolve().parents[3]
SUN_SITES = ("Sun_Lake", "Sun_Pool")


def observations(line):
    fields = {}
    vector = r"([-+.\deE]+)"
    point = rf"(\w+)=X={vector} Y={vector} Z={vector}"
    for key, x, y, z in re.findall(point, line):
        fields[key + "_cm"] = [float(x), float(y), float(z)]
    line = re.sub(point, "", line)
    for key, value in re.findall(r"(\w+)=([^\s]+)", line):
        try:
            fields[key] = int(value) if re.fullmatch(r"-?\d+", value) else float(value)
        except ValueError:
            fields[key] = value
    return fields


def bank_findings(record):
    """Recheck the native bend measurements and the 64-query timing sample."""
    names = ("samples", "bounded", "grade_rms_cm", "curved_rms_cm", "p95_cm", "worst_cm",
             "batches", "p95_64_us")
    if not all(isinstance(record.get(k), (int, float)) and math.isfinite(record[k]) for k in names):
        return ["incomplete or nonfinite bank readings"]
    issues = []
    if (record["samples"] < 500 or record["bounded"] != 1 or record["grade_rms_cm"] < 0
            or not 0 <= record["curved_rms_cm"] <= record["worst_cm"]
            or not 0 <= record["p95_cm"] <= record["worst_cm"] or record["p95_cm"] >= 3):
        issues.append("sloping bank samples exceed the surface tolerance")
    if record["batches"] < record["samples"] // 64 or not 0 < record["p95_64_us"] < 2000:
        issues.append("incomplete or over-budget 64-query bank timing")
    return issues


def wake_findings(record, decay):
    """Validate independent active-stroke, free-drift and submerged readings."""
    names = ("passive", "vertices", "active", "aligned", "worst_cm", "reach_cm",
             "samples", "p50_us", "p95_us")
    if not all(isinstance(record.get(k), (int, float)) and math.isfinite(record[k]) for k in names):
        return ["incomplete or nonfinite swimmer wake readings"]
    issues = []
    if (not 15 < record["active"] <= record["vertices"] <= 440
            or not .9*record["active"] <= record["aligned"] <= record["active"]
            or record["worst_cm"] < 0. or not 55. < record["reach_cm"] < 340.):
        issues.append("invalid or unaligned swimmer wake")
    if record["passive"] or decay.get("submerged") != 0:
        issues.append("propulsive wake survived free drift or a dive")
    if record["samples"] < 12 or not 0. < record["p50_us"] <= record["p95_us"] < 1500.:
        issues.append("swimmer wake timing incomplete or over budget")
    if decay.get("matched") != 1:
        issues.append("wake cameras were not matched")
    return issues


def wake_pair(source, frames, started):
    """Check the on/off states, actual lens transforms and distinct frame files."""
    result, issues = [], []
    for index in (1, 2):
        name = f"Vale_River_Wake_{index:02d}.png"
        lines = re.findall(rf"VALE_SHOT {re.escape(name)} ([^\r\n]+)", source)
        path = frames/name
        if len(lines) != 1 or not path.is_file() or path.stat().st_mtime+1. < started:
            issues.append(f"missing fresh wake frame {name}")
            continue
        info = observations(lines[0])
        if (info.get("enabled") != index-1 or not info.get("position_cm") or
                any(not math.isfinite(info.get(k, math.nan)) for k in ("pitch", "yaw", "roll", "fov"))):
            issues.append(f"invalid wake exposure {name}")
            continue
        data = path.read_bytes()
        if len(data)<16000 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[-8:-4]!=b"IEND":
            issues.append(f"invalid wake frame {name}")
            continue
        result.append(dict(info, size=struct.unpack(">II",data[16:24]), sha256=hashlib.sha256(data).hexdigest()))
    if len(result) == 2:
        a,b = result
        if a["size"]!=b["size"] or a["sha256"]==b["sha256"]:
            issues.append("wake pair has identical images or inconsistent resolution")
        # Position is logged to three decimal places by the game.
        if (math.dist(a["position_cm"], b["position_cm"])>1.505 or abs(a["fov"]-b["fov"])>.021
                or any(abs(math.remainder(a[k]-b[k],360.))>.151 for k in ("pitch", "yaw", "roll"))):
            issues.append("wake lens moved between exposures")
    return result, issues


def detail_findings(label, detail, frames):
    """Confirm both cameras stayed on the named feature throughout the pair."""
    issues = []
    lens = detail.get("lens_cm", 0.)
    if not (lens > 27. and abs(lens-detail.get("water_cm", 0.)) < 22.):
        issues.append(f"{label} camera outside expected water volume")
    if not 0. <= detail.get("error_cm", 10.) < .1:
        issues.append(f"{label} did not follow gauge")
    if not str(detail.get("mesh", "")).startswith(DETAIL_MESHES[label]):
        issues.append(f"{label} wrong asset")
    eye = detail.get("eye_cm")
    a, b = (frames.get(label + suffix, {}) for suffix in ("_01", "_02"))
    if not eye or any(row.get("position_cm") != eye for row in (a, b)):
        issues.append(f"{label} camera shifted or position missing")
    if (a.get("width"), a.get("height")) != (b.get("width"), b.get("height")):
        issues.append(f"{label} camera changed resolution")
    if a.get("camera_depth_cm", 0.) <= 27. or b.get("camera_depth_cm") != lens:
        issues.append(f"{label} frame immersion differs from the native check")
    return issues


def sunlight(source, frames, started=0):
    """Validate actual toggles and whole-frame GPU times in the matched views."""
    issues, records, seen = [], {}, set()
    has_air = "VALE_RIVER aeration_budget=1" in source
    if not has_air and ("VALE_RIVER Sun_Air " in source or "VALE_SHOT Vale_River_Sun_Air_" in source):
        issues.append("Unregistered entrained-air timing sequence")
    for site in SUN_SITES + (("Sun_Air",) if has_air else ()):
        rows = [observations(row) for row in re.findall(rf"VALE_RIVER {site} ([^\r\n]+)", source)]
        if len(rows) != 1 or rows[0].get("aligned") != 1:
            issues.append(f"{site} has no aligned camera measurements")
            continue
        record = records[site] = rows[0]
        for state in ("on", "off"):
            n = record.get(state + "_samples", 0)
            median_ms = record.get(state + "_p50_ms", 0.)
            high_ms = record.get(state + "_p95_ms", 0.)
            if not (48 <= n <= 96 and 0 < median_ms <= high_ms and math.isfinite(high_ms)):
                issues.append(f"{site} invalid {state} timing window")
        observed = record.get("on_p50_ms", 0.) - record.get("off_p50_ms", 0.)
        if not math.isclose(record.get("delta_ms", math.nan), observed, abs_tol=.0002):
            issues.append(f"{site} inconsistent GPU delta")
        images = record["frames"] = []
        for index, state in enumerate((0, 1, 1, 0), 1):
            shot = f"Vale_River_{site}_{index:02d}.png"
            logs = re.findall(rf"VALE_SHOT {re.escape(shot)} ([^\r\n]+)", source)
            if len(logs) != 1:
                issues.append(f"{site} expected one log record for {shot}")
                continue
            row = observations(logs[0])
            lit = 1 if site=="Sun_Air" else state
            if site=="Sun_Air" and row.get("air")!=state:
                issues.append(f"{site} incorrect entrained-air toggle on {shot}")
            if (not row.get("position_cm") or row.get("light") != lit or row.get("camera_depth_cm", 0.) <= 45.
                    or (lit and not 0. < row.get("focus", 0.) <= 1.)):
                issues.append(f"{site} wrong lens depth or directional lighting on {shot}")
            path = frames / shot
            if not path.is_file() or path.stat().st_mtime + 1 < started:
                issues.append(f"missing fresh image {shot}")
                continue
            data = path.read_bytes()
            if len(data) < 16000 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[-8:-4] != b"IEND":
                issues.append(f"invalid {shot}")
                continue
            digest = hashlib.sha256(data).hexdigest()
            if state and digest in seen:
                issues.append(f"frozen lighting on {shot}")
            seen.add(digest)
            size = struct.unpack(">II", data[16:24])
            if images and (images[0]["size"] != size or images[0].get("position_cm") != row.get("position_cm")):
                issues.append(f"{site} camera moved during timing")
            images.append(dict(row, size=size, sha256=digest))
    return records, issues


def bed_table(path):
    """Repeat the GPU/collision comparisons on physically wet Landscape points."""
    with path.open(newline="", encoding="utf-8-sig") as stream:
        samples = [{key: float(value) for key, value in row.items()} for row in csv.DictReader(stream)]
    if not samples or not all(all(map(math.isfinite, row.values())) for row in samples):
        raise ValueError("empty or nonfinite WaterInfo samples")
    texels = set()
    for row in samples:
        x, y = row["x_cm"], row["y_cm"]
        if not (-620 <= x <= 620 and -620 <= y <= -280 and
                abs(round(x / 100) * 100 - x) <= 20 and abs(round(y / 75) * 75 - y) <= 20):
            raise ValueError(f"{x:g}, {y:g} outside the Millrace regression grid")
        if row["survey_cm"] - row["bed_cm"] < 48.999:
            raise ValueError("sample is shallower than 49 cm")
        if row["masked"] not in (0, 1) or (row["ground_cm"] - row["surface_cm"] > 18.001 and not row["masked"]):
            raise ValueError("invalid or unreported dry pixel")
        texels.add((row["i"], row["j"]))
    if len(texels) != len(samples):
        raise ValueError("duplicate WaterInfo sample")
    return {
        "wet": len(samples),
        "heights": len({math.floor(p["ground_cm"] + .5) for p in samples}),
        "masked": sum(int(p["masked"]) for p in samples),
        "stagnant": sum(p["r"] == p["g"] == 0 for p in samples),
        "mismatch": sum(abs(p["survey_cm"] - p["surface_cm"]) > 18 for p in samples),
        "water_depth_min_cm": round(min(p["surface_cm"] - p["ground_cm"] for p in samples), 2),
        "bed_depth_min_cm": round(min(p["survey_cm"] - p["bed_cm"] for p in samples), 2),
        "stage_error_max_cm": round(max(abs(p["survey_cm"] - p["surface_cm"]) for p in samples), 2),
        "landscape_error_median_cm": round(median(abs(p["ground_cm"] - p["bed_cm"]) for p in samples), 2),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def collect(session, samples=None, frames=None):
    findings = []

    def require(ok, text):
        if not ok:
            findings.append(text)

    metadata = session / "Run.json"
    run = json.loads(metadata.read_text(encoding="utf-8-sig")) if metadata.is_file() else {}
    started = datetime.fromisoformat(run["started"].replace("Z", "+00:00")).timestamp() if "started" in run else 0
    source = (session / "Game.log").read_text(encoding="utf-8-sig", errors="replace")
    checks = re.findall(r"\bVALE_CHECK (PASS|FAIL) River_(\w+)", source)
    silt = "-valesiltcheck" in source.lower() or "-valesiltcheck" in str(run.get("tests", "")).lower()
    sun = "-valesunbudget" in source.lower() or "-valesunbudget" in str(run.get("tests", "")).lower()
    extras = DETAILS if (silt or any(name in DETAILS for _, name in checks)) else ()
    required = CHECKS + extras + (("Caustics",) if sun else ())
    # Pre-wake development builds have no extra check, frames or readings.
    wake = any(name=="SwimWake" for _,name in checks) or "VALE_RIVER wake " in source or "Vale_River_Wake_" in source
    if wake:
        i = required.index("Dive")
        required = required[:i] + ("SwimWake",) + required[i:]
    require([name for status, name in checks if status == "PASS"] == list(required),
            "incomplete gameplay sequence")
    require("VALE_RUN PASS" in source and "VALE_RUN FAIL" not in source, "gameplay run failed")
    for status, name in checks:
        require(status == "PASS", f"failed River_{name}")
    for issue in ("Fatal error", "Ensure condition failed", ": Error: ", "Failed to compile Material"):
        require(issue not in source, f"engine log contains {issue!r}")
    events = re.findall(r"VALE_RIVER (.+)", source)
    labels = {"dive_cm": "submersion", "drift_cm": "drift"}
    numbers = {}
    for row in events:
        if not row.startswith("timber="):
            name = row.split()[0].split("=")[0]
            numbers[labels.get(name, name)] = observations(row)
    logs = [observations(row) for row in events if row.startswith("timber=")]
    require(any(p.get("floating") and p.get("stream") and p.get("moved_cm", 0) > 185 for p in logs),
            "no downstream log")
    require(any(p.get("floating") and p.get("stream") == 0 and p.get("moved_cm", 99) < 65 for p in logs),
            "no sheltered float")
    require(numbers.get("shallows", {}).get("impulses", 0) >= 2, "fewer than two footstep impulses")
    require(numbers.get("rocks", {}).get("displacement_cm", 0) > .05, "stationary obstacle wake")
    if "response" in numbers:
        response = numbers["response"]
        require(response.get("bounded") == 1 and response.get("samples", 0) >= 4
                and .02 <= response.get("fast", 0) <= .26 and -.26 <= response.get("slow", 0) <= -.02
                and 0 <= response.get("lateral", -1) <= .12, "invalid response around nearby rocks")
        alignment = numbers.get("alignment", {})
        visible = alignment.get("visible", 0)
        require(visible > 12 and alignment.get("aligned", 0)*10 >= visible*9 and alignment.get("clipped") == 1
                and alignment.get("flat_cm", 0) > 10 and alignment.get("tilted_cm", 99) < 5,
                "ring or pressure wake misses the sloping water surface")
        findings.extend(bank_findings(numbers.get("banks", {})))
    require(numbers.get("submersion", {}).get("lens_cm", 0) > 55, "camera never submerged")
    require(numbers.get("plume", {}).get("impulses", 0) > 0, "inactive waterfall impact")
    if not samples:
        samples = session / "RiverSamples.csv"
        if not samples.is_file():
            samples = session / "Saved" / "ValeWater" / "RiverSamples.csv"
    bed = {}
    try:
        bed = bed_table(samples)
        require(samples.stat().st_mtime + 1 >= started, "stale sample table")
        require(24 <= bed["wet"] <= 65 and bed["heights"] > 14, "flat or undersampled terrain")
        seam = numbers.get("seam", {})
        for key in ("masked", "stagnant", "mismatch"):
            require(bed[key] * 10 <= bed["wet"], f"too many {key} samples")
        for key in ("wet", "masked", "stagnant", "mismatch", "heights"):
            require(seam.get(key) == bed[key], f"{key} count differs from the game log")
    except (OSError, ValueError, TypeError, KeyError) as error:
        findings.append(f"invalid RiverSamples.csv, {error}")
    if not frames:
        frames = session if (session / "Vale_River_Wade.png").is_file() else session / "Saved/Screenshots/WindowsEditor"
    images = {}
    expected = FRAMES + tuple(f"{name}_{index:02d}" for name in extras for index in (1, 2))
    for name in expected:
        shot = f"Vale_River_{name}.png"
        match = re.search(rf"VALE_SHOT {re.escape(shot)} camera_depth_cm=([-.0-9]+)([^\r\n]*)", source)
        path = frames / shot
        require(match and path.is_file(), f"missing {shot}")
        if not match or not path.is_file():
            continue
        data = path.read_bytes()
        require(path.stat().st_mtime + 1 >= started, f"stale {shot}")
        if len(data) < 16000 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[-8:-4] != b"IEND":
            findings.append(f"incomplete {shot}")
            continue
        width, height = struct.unpack(">II", data[16:24])
        require(width >= 640 and height >= 360, f"invalid resolution for {shot}")
        images[name] = dict(width=width, height=height, camera_depth_cm=float(match[1]),
                            sha256=hashlib.sha256(data).hexdigest())
        if name.startswith("Silt_"):
            images[name]["position_cm"] = observations(match[2]).get("position_cm")
    for label in extras:
        findings.extend(detail_findings(label, numbers.get(label, {}), images))
    if wake:
        findings.extend(wake_findings(numbers.get("wake",{}), numbers.get("wake_decay",{})))
        numbers["wake_pair"], issues = wake_pair(source,frames,started)
        findings.extend(issues)
    if sun:
        illumination, issues = sunlight(source, frames, started)
        numbers.update(illumination)
        findings.extend(issues)
    require(len({record["sha256"] for record in images.values()}) == len(expected), "duplicate or missing frames")
    return dict(session=session.name, run=run, checks=dict((name, status) for status, name in checks),
                gameplay=numbers, buoyancy=logs, terrain=bed, frames=images, findings=findings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--samples", type=Path)
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = collect(args.session, args.samples, args.frames)
    report = json.dumps(result, indent=2)
    output = args.output or PROJECT / "Saved/ValeWater" / f"{args.session.name}.river.json"
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(report + "\n", encoding="utf-8")
    print(report)
    raise SystemExit(1 if result["findings"] else 0)
