"""Verify that the fixed-camera river pictures show the measured PCG changes.

Run with ordinary Python after the river proof and Reach/Bend game captures.
This only reads engine exports and game captures. It never edits an image.
"""
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean
import struct
import sys

PROJECT = Path(__file__).resolve().parents[4]
SAVED = PROJECT / "Saved" / "ValeBiome"
PICTURES = SAVED / "GameSession" / "Saved" / "Agent"
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Water.field import HydroField


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def mask(stage, phase, group):
    name = "/Game/Vale/Biomes/RiverProof/T_Vale_" + group
    [source] = [row for row in stage["assets"] if row["path"] == name]
    data = (SAVED / f"RiverProof_{phase}_{group}.tga").read_bytes()
    assert hashlib.sha256(data).hexdigest() == source["sha256"], f"Outdated mask {group}"
    width, height, bits, flags = struct.unpack_from("<HHBB", data, 12)
    assert (bits, flags) == (24, 32) and len(data) == 18+width*height*3
    return data[18:]


def verify_stage(stage, name):
    study = read(SAVED / f"Study_{name}.json")
    picture = PICTURES / f"Vale{name}.png"
    capture = read(picture.with_suffix(".json"))
    assert capture["map"] == "L_"+name and study["level"].endswith("/"+capture["map"])
    assert not study["baked"]["live_pcg_components"]
    for key in ("tiles", "instances", "layers"):
        assert study["baked"][key] == stage[key], f"{name} and the PCG check differ in {key}"
    for key in ("windthrow", "assemblies"):
        assert study[key] == stage[key], f"{name} and the PCG check differ in {key}"
    package = PROJECT / "Content" / (study["level"].removeprefix("/Game/")+".umap")
    assert picture.stat().st_mtime >= package.stat().st_mtime, f"Recapture {name}"
    data = picture.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert list(struct.unpack_from(">II", data, 16)) == capture["back_buffer"]
    assert math.dist(study["camera"]["eye_cm"], capture["camera"]["location"]) < .15
    survey = HydroField(**stage["water_stations"])
    # Both proof maps use a 6 m wide stream. Inspect a four-metre section
    # around the changed knot independently of point order or tree shadows.
    station_y = -139.
    [knot] = [p for p in survey.stations["rivers"]["River_Spring"] if abs(p[1]-station_y) < .001]
    reeds = stage["bank_points"]["reed"]
    residual = max(abs(survey(x, y)[0]-d) for x, y, _, d in reeds)
    assert residual < .002 and max(p[3] for p in reeds) <= 9.
    section = [x for x, y, _, d in reeds if abs(y-station_y) < 2.]
    assert section and abs(fmean(section)-knot[0]) < knot[3]
    result = dict(frame=picture.name, sha256=hashlib.sha256(data).hexdigest(), instances=stage["instances"],
                  station_m=knot[:3], cross_section_reeds=len(section), mean_reed_x_m=round(fmean(section), 3),
                  east_bank_reeds=sum(p[0] > 370. for p in reeds), max_distance_error_m=round(residual, 5),
                  timber=len(stage["windthrow"]["segments"]), fungi=stage["windthrow"]["shelves"]["attached"])
    return result, capture, study


def main():
    proof = read(SAVED / "RiverProofComparison.json")
    initial, moved = proof["before"], proof["moved"]
    for key in ("reload", "repeat", "full"):
        assert moved["tiles"] == proof[key]["tiles"], f"PCG differing at {key}"
    changed = [key for key, old in initial["tiles"].items() if old != moved["tiles"][key]]
    assert set(changed) == set(moved["updated"]) == {"00_01", "01_01"}
    samples = {}
    for group in ("Overstory", "Grassland", "Ground", "Geology"):
        old, new = mask(initial, "before", group), mask(moved, "after", group)
        assert len(old) == len(new) and old[:len(old)//2] == new[:len(new)//2]
        samples[group] = sum(old[i:i+3] != new[i:i+3] for i in range(0, len(old), 3))
        assert samples[group]
    a, left, original = verify_stage(initial, "Reach")
    b, right, shifted = verify_stage(moved, "Bend")
    for key in ("back_buffer", "camera", "rhi", "feature_level", "build", "scalability"):
        assert left[key] == right[key], f"Different {key} in game captures"
    assert original["camera"] == shifted["camera"] and a["sha256"] != b["sha256"]
    assert a["station_m"][1:] == b["station_m"][1:]
    shift = b["station_m"][0]-a["station_m"][0]
    assert shift == shifted["moved_m"]-original["moved_m"] == 16.
    assert a["east_bank_reeds"] == 0 and b["east_bank_reeds"] > 20
    report = dict(camera=left["camera"], size=left["back_buffer"], changed_tiles=changed,
                  shifted_m=shift, changed_mask_samples=samples, original=a, moved=b)
    output = SAVED / "RiverViewComparison.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output)
    print(f"Station moved {shift:g} m. Mean reed X in the cross section moved "
          f"from {a['mean_reed_x_m']} m to {b['mean_reed_x_m']} m.")


if __name__ == "__main__":
    main()
