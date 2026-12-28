"""Verify standalone L_Hydrology audit logs from a real game process.

Run check_runtime.py PATH/Run.log [--frames PATH/Screenshots/WindowsEditor].
Use --capture PATH/WaterZone_0.csv with the matching -ValeWaterPixels run.
This is deliberately scoped to the isolated fixture, not a game-map validator.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys


def collect(log, frames=None, capture=None, geometry=None):
    source = log.read_text(encoding="utf-8", errors="replace")
    if "L_Hydrology" not in source or "ValeWater audit" not in source:
        raise ValueError(f"{log.name} does not contain a hydrology audit")
    summary = {"level": "L_Hydrology", "initial": {}, "last": {}, "contacts": [], "zone": {}, "standing": {},
               "shots": {}, "swim": [], "resume": {}, "runoff": {}, "eddy_sounds": []}
    floats = {}
    for line in source.splitlines():
        if "ValeWater " not in line:
            continue
        record = line.split("ValeWater ", 1)[1]
        record = record.replace("position=", "").replace("pawn=", "")
        fields = dict(re.findall(r"(\w+)=([\w.\-]+)", record))
        if "float" in fields:
            floats.setdefault(fields["float"], []).append(fields)
        if "terrain" in fields:
            summary["standing"] = fields
        if "shot" in fields:
            summary["shots"][fields["shot"]] = float(fields["camera_depth_cm"])
        if "waterBodies" in fields:
            if not summary["initial"]:
                summary["initial"] = fields
            summary["last"] = fields
        if "surface" in fields and "info" in fields:
            summary["zone"] = fields
        if "impulses" in fields:
            summary["contacts"].append(fields)
        if "fish_vertices" in fields:
            summary["swim"].append(fields)
        if "capsule_cm" in fields:
            summary["resume"] = fields
        if "wet_line_cm" in fields:
            summary["runoff"][fields["stage"]] = fields
        if record.startswith("eddy "):
            summary["eddy_sounds"].append(fields)
        if record.startswith("spawned "):
            summary["spawned"] = fields
        if record.startswith("retired "):
            summary["retired"] = fields
    findings = []

    def require(ok, message):
        if not ok:
            findings.append(message)

    last = summary["last"]
    require("Fatal error" not in source and "Ensure condition failed" not in source, "engine error")
    require("Failed to compile Material" not in source, "material failed to compile")
    require(float(last.get("time", 0)) >= 8.45, "run too short for settling")
    require(int(last.get("waterBodies", 0)) == 5, "unexpected water body count")
    require(float(summary["initial"].get("lift_cm", 0)) == 20., "missing initial 20 cm test stage")
    require(int(summary["standing"].get("buoyant", 0)) == 2, "expected two floating test objects")
    require(int(summary["standing"].get("reaches", 0)) == 6, "missing a mobile reach")
    require(len(floats) == 2, "missing buoyancy audit")
    if "-valewaterspawntest" in source.lower():
        spawned = summary.get("spawned", {})
        retired = summary.get("retired", {})
        initial = int(spawned.get("initial", -2))
        require(initial > 0 and spawned.get("registered") == spawned.get("contact") == "1"
                and int(spawned.get("count", -2)) == initial + 1, "new bank component did not affect the current")
        require(retired.get("contact") == "0" and int(retired.get("count", -1)) == initial,
                "removed bank component persisted")
    shifts = {}
    for actor, history in floats.items():
        final = history[-1]
        require(final["wet"] == final["overlap"] == "1", f"{actor} left the water")
        require(abs(float(final["z_relative_cm"])) <= 12, f"{actor} surface mismatch")
        a = tuple(float(history[0][axis]) for axis in ("X", "Y"))
        b = tuple(float(final[axis]) for axis in ("X", "Y"))
        shifts[actor] = round(math.dist(a, b) * .01, 3)
    if shifts:
        require(max(shifts.values()) > 6., "no downstream transport")
        require(min(shifts.values()) < .50, "sheltered log moved implausibly far")
    summary["horizontal_travel_m"] = shifts
    if capture:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from Water.check_suspension import check_apron, check_links, prove_air
        from Water.check_waterinfo import WaterInfo
        geometry = geometry or log.with_name("Hydrology.json")
        authored = json.loads(geometry.read_text(encoding="utf-8-sig"))
        require(authored.get("fresh_reload") == authored.get("generated") and bool(authored.get("generated")),
                "fixture geometry has no independent reload confirmation")
        require("ValeWater pixels saved=1" in source, "run did not export WaterInfo")
        grid = WaterInfo(capture)
        summary["capture_sha256"] = hashlib.sha256(grid.data).hexdigest()
        summary["falls"] = {}
        lift = float(summary["initial"]["lift_cm"])*.01
        for item in authored["falls"]:
            links = check_links(item, grid, lift)
            summary["falls"][item["name"]] = dict(links=links, air=prove_air(item, grid, lift),
                                                  apron=check_apron(item, grid, lift))
            if "-valesunbudget" in source.lower():
                require(not summary["falls"][item["name"]]["apron"]["elevated_dilation"],
                        "dilated water surface rises above pool and overlaps the active impact patch")
            for record in links:
                require(min(record["feeds"]) >= 1, f"unconnected stream at {record['stage_m']} m")
                require(not record["misses"], f"impact outside the receiving pool at {record['stage_m']} m")
        require(bool(summary["falls"]), "no receiving pool tested")
    if frames:
        if "-valesunbudget" in source.lower():
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from Water.check_river import sunlight
            summary["caustics"], issues = sunlight(source, frames)
            findings.extend(issues)
            lens = {}
            for name, fines, fog in re.findall(r"ValeWater lens=(\w+) fines=([\d.]+) fog=([\d.]+)", source):
                lens.setdefault(name, {})[float(fines)] = float(fog)
            summary["underwater_fog"] = lens
            required = {"MI_Lake", "MI_Marsh", "MI_Torrent", "MI_River"}
            require(set(lens) == required, "missing hydrology lens profile")
            if "-valewaterrunofftest" in source.lower() and set(lens) == required:
                require(all(.0 < table.get(0., 1.) < table.get(1., .0) for table in lens.values()),
                        "runoff did not increase underwater extinction")
                require(lens["MI_Marsh"].get(.0, .0) > lens["MI_Lake"].get(.0, 1.),
                        "marsh and lake extinction not differentiated")
        zone = summary["zone"]
        require(zone.get("surface") == "5", "missing renderable surfaces")
        require(zone.get("mesh") == "1", "WaterMesh not rendering")
        require(zone.get("info") == "1", "WaterInfo target still unavailable")
        require("InitializeShallowWater() finished successfully" in source, "Niagara did not initialize")
        require(int(last.get("shallowTargets", 0)) == 5, "unbound material targets")
        require(int(last.get("steps", 0)) >= 2, "no wading demonstration")
        contacts = summary["contacts"]
        for field in ("obstacles", "impulses", "bodies", "marks"):
            require(any(int(c.get(field, 0)) > 0 for c in contacts), f"no active {field}")
        require(summary["shots"].get("Hydrology_Subsurface.png", 0.) > 15., "camera never submerged")
        digests = set()
        shots = ["Wade", "Spill", "Impact", "Snag", "Subsurface", "Channel"]
        if "-valewaterswimtest" in source.lower():
            shots.extend(("Swim", "Dive"))
            if any("plunges" in c for c in contacts):
                require(any(int(c.get("plunges", 0)) > 1 for c in contacts), "missing pool disturbances")
                require(any(int(c.get("plunge_impulses", 0)) > 0 for c in contacts), "no Niagara plunge impulses")
            swim = summary["swim"]
            require(any(int(m["fish_vertices"]) > 0 and float(m["depth_cm"]) > 90.
                        and int(m["diving"]) for m in swim), "no shoal during dive")
            require(summary["shots"].get("Hydrology_Dive.png", 0.) > 50., "swimming camera never submerged")
            require(bool(swim) and int(swim[-1]["diving"]) == 0, "swimmer did not return to surface")
            end = summary["resume"]
            require(end.get("floating") == end.get("ignore_move") == "0" and
                    abs(float(end.get("capsule_cm", 0)) - 94.) < 1., "standing movement not restored")
        if "-valewaterrunofftest" in source.lower():
            shots.extend(("Peak", "Receded"))
            if "ValeWater rain eye_cm=" in source:
                sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
                from Water.check_rain import measure
                summary["rain"] = measure(source, fixture=True)
                findings.extend(summary["rain"]["findings"])
            runoff = summary["runoff"]
            require(set(runoff) == {"Peak", "Receded", "Drying"}, "missing runoff observations")
            if float(last.get("time", 0)) >= 38.45:
                require(float(last["lift_cm"]) == -10., "post-runoff gauge did not hold")
            if len(runoff) == 3:
                peak, low, dry = runoff["Peak"], runoff["Receded"], runoff["Drying"]
                require(float(peak["rain"]) > .8 and float(low["rain"]) == 0., "rain inputs unchanged")
                require(float(peak["lift_cm"]) == 34. and float(low["lift_cm"]) == -10., "wrong gauge response")
                change = float(peak["level_cm"]) - float(low["level_cm"])
                require(abs(change-44.) < .1, "Epic Water surface did not follow the gauge")
                require(all(int(r["marks"]) > 0 for r in runoff.values()), "no rock marks after recession")
                if "aligned" in peak:
                    visible = sum(int(r["visible"]) for r in runoff.values())
                    aligned = sum(int(r["aligned"]) for r in runoff.values())
                    require(visible >= 12 and aligned * 10 >= visible * 9, "wake detached during a gauge change")
                require(float(dry["lift_cm"]) < float(dry["wet_line_cm"]) < float(low["wet_line_cm"]) <
                        float(peak["wet_line_cm"]), "wet margin did not linger and dry")
        for key in shots:
            name = "Hydrology_" + key + ".png"
            frame = frames / name
            require(name in summary["shots"] and frame.is_file(), f"missing {name}")
            if frame.is_file():
                data = frame.read_bytes()
                w, h = struct.unpack(">II", data[16:24])
                require(w >= 960 and h >= 540 and len(data) > 16000, f"invalid {name}")
                digests.add(hashlib.sha256(data).hexdigest())
        require(len(digests) == len(shots), "duplicate or missing evidence frames")
    summary["findings"] = findings
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--geometry", type=Path, help="Hydrology.json from the same fixture build")
    args = parser.parse_args()
    result = collect(args.log, args.frames, args.capture, args.geometry)
    text = json.dumps(result, indent=2)
    args.log.with_suffix(".audit.json").write_text(text, encoding="utf-8")
    print(text)
    raise SystemExit(1 if result["findings"] else 0)
