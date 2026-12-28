"""Cross-check each baked pressure crest with an independent GPU WaterInfo capture.

Run outside Unreal after the per-level inspect(..., samples=...) and a matching
-ValeWaterAudit -ValeWaterPixels game. Position and stage are world metres.
"""

import argparse
import hashlib
import json
from math import hypot, isfinite
from pathlib import Path
from statistics import median

if __package__:
    from .check_waterinfo import WaterInfo
else:
    from check_waterinfo import WaterInfo


def interpolate(grid, x, y):
    """Match bilinear height sampling, including half-texel centring."""
    i,j = grid.texel(x-.5*grid.dx, y-.5*grid.dy)
    xp,yp = grid.world(i,j)
    a,b = (x-xp)/grid.dx, (y-yp)/grid.dy
    return sum((a if c else 1.-a)*(b if d else 1.-b)*grid.at(i+c,j+d)[2]
               for c in (0,1) for d in (0,1))


def measure(record, grid, lift=0.):
    if not isfinite(lift):
        raise ValueError("Non-finite gauge lift")
    plan = record["plan"]
    sites = plan["sites"]
    if not sites or sites.keys() != record["samples"].keys() or plan["patches"] != len(sites):
        raise ValueError("Missing or orphaned riffles in the exported survey")
    if plan["total_triangles"] != sum(site["triangles"] for site in sites.values()):
        raise ValueError("Invalid riffle triangle census")
    summaries, findings, all_errors = {}, [], []
    for key, site in sorted(sites.items()):
        samples = record["samples"][key]
        if len(samples) < 10:
            raise ValueError(f"No usable crest vertices at {key}")
        errors, speeds, depths = [], [], []
        for x,y,z in samples:
            if not all(isfinite(q) for q in (x,y,z)):
                raise ValueError(f"Non-finite position on {key}")
            i,j = grid.texel(x,y)
            u,v,stage,ground,cover = grid.at(i,j)
            if not (cover > 0. and stage > ground):
                continue
            velocity = grid.velocity(u,v)
            depths.append(stage-ground-lift)
            speeds.append(hypot(*velocity) if velocity else 0.)
            err = z+lift-interpolate(grid,x,y)
            if not isfinite(err):
                raise ValueError(f"Non-finite water height under {key}")
            errors.append(abs(err)*100.)
        all_errors.extend(errors)
        dry = len(samples)-len(errors)
        if dry:
            findings.append(f"{key} dry or missing water at {dry} vertices")
        minimum = min(depths, default=0.)
        worst = max(errors, default=0.)
        speed = median(speeds) if speeds else 0.
        if minimum <= .22:
            findings.append(f"{key} may strand at the gauge minimum")
        if worst > 8.:
            findings.append(f"{key} surface mismatch exceeds 8 cm")
        if speed < .45*site["speed"]:
            findings.append(f"{key} insufficient measured flow")
        summaries[key] = dict(samples=len(samples), dry=dry, nominal_min_depth_m=round(minimum,4),
                              worst_error_cm=round(worst,3), median_velocity_m_s=round(speed,3))
    return dict(checked=sum(len(v) for v in record["samples"].values()), wet=len(all_errors),
                worst_error_cm=round(max(all_errors,default=0.),3),
                p95_error_cm=round(sorted(all_errors)[int(.95*(len(all_errors)-1))],3) if all_errors else 0.,
                lift_m=lift, sites=summaries, findings=findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--lift", type=float, default=0.)
    parser.add_argument("--region", type=Path, help="Match the reopened Region.json plan")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    record = json.loads(args.samples.read_text(encoding="utf-8-sig"))
    if args.region and record["plan"] != json.loads(args.region.read_text(encoding="utf-8-sig"))["riffles"]:
        raise ValueError("Different survey in the reopened region")
    grid = WaterInfo(args.capture)
    result = measure(record, grid, args.lift)
    result["samples_sha256"] = hashlib.sha256(args.samples.read_bytes()).hexdigest()
    result["waterinfo_sha256"] = hashlib.sha256(grid.data).hexdigest()
    text = json.dumps(result, indent=2, allow_nan=False)
    if args.report:
        args.report.write_text(text+"\n", encoding="utf-8")
    print(text)
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
