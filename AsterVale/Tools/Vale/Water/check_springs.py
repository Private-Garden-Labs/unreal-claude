"""Verify the two falling sources against rendered WaterInfo in world metres.

The inputs come from two separate operations. springs.inspect() uses the
reopened editor level. Review.ps1 captures WaterInfo in a running game.
check_reaches.py also calls measure() for a region that declares springs.
"""

import argparse
from bisect import bisect_right
import hashlib
import json
import math
from pathlib import Path

if __package__:
    from .check_riffles import interpolate
    from .check_spring_geometry import replay
    from .check_waterinfo import WaterInfo
else:
    from check_riffles import interpolate
    from check_spring_geometry import replay
    from check_waterinfo import WaterInfo


def measure(record,grid,lift=0.):
    plan = record["plan"]
    sites = plan["sites"]
    low,high = plan["low"],plan["high"]
    if not (math.isfinite(lift) and low-.001<=lift<=high+.001 and low<0.<high):
        raise ValueError(f"Outside the baked spring gauge range at {lift} m")
    if (not sites or sites.keys()!=record["samples"].keys()
            or len(sites)!=plan["instances"] or len(sites)!=plan["sections"]
            or sum(row["triangles"] for row in sites.values())!=plan["triangles"]):
        raise ValueError("Missing or orphaned springs in the editor survey")
    findings,results = [],{}
    depths_at_datum = []
    checked = wet = 0
    for key,site in sorted(sites.items()):
        axis = site["axis"]
        if (len(axis)!=2 or not abs(math.hypot(*axis)-1.)<.0001
                or not math.isfinite(site["speed"]) or site["speed"]<=0.
                or not 0.<site["envelope_m"]<site["half_open"]):
            raise ValueError(f"Invalid source opening or flow at {key}")
        samples = record["samples"][key]
        if site["swept"]!=24*site["landings"] or not site["contacts"] or site["landings"]<20:
            raise ValueError(f"Incomplete source survey at {key}")
        results[key] = {}
        for kind in ("landings","swept","contacts"):
            points = samples[kind]
            if len(points)!=site[kind]:
                raise ValueError(f"Missing {kind} at {key}")
            errors,depths,flows,pixels = [],[],[],set()
            for x,y,z in points:
                if not all(math.isfinite(a) for a in (x,y,z)):
                    raise ValueError(f"Invalid position at {key}")
                ij = grid.texel(x,y)
                u,v,stage,ground,cover = grid.at(*ij)
                if not (cover>0. and stage>ground):
                    continue
                pixels.add(ij)
                current = grid.velocity(u,v)
                speed = sum(a*b for a,b in zip(axis,current)) if current else 0.
                error = abs(z+lift-interpolate(grid,x,y))
                if not all(math.isfinite(a) for a in (speed,error,stage,ground)):
                    raise ValueError(f"Nonfinite WaterInfo under {key}")
                flows.append(speed)
                depths.append(stage-ground-lift+low)
                depths_at_datum.append(stage-ground-lift)
                errors.append(error)
            checked += len(points)
            wet += len(depths)
            dry = len(points)-len(depths)
            minimum = min(depths,default=0.)
            worst = max(errors,default=0.)
            slowest = min(flows,default=0.)
            if dry:
                findings.append(f"{key} {kind} dry at {dry} points")
            if minimum<=0.:
                findings.append(f"{key} {kind} may strand at low gauge")
            if worst>.08:
                findings.append(f"{key} {kind} surface error exceeds 8 cm")
            if slowest<site["speed"]*.45:
                findings.append(f"{key} {kind} missing or reversed channel flow")
            results[key][kind] = dict(samples=len(points),dry=dry,wet_texels=len(pixels),
                                      min_depth_at_low_m=round(minimum,4),
                                      min_downstream_m_s=round(slowest,3),
                                      worst_error_cm=round(worst*100.,3))
    # The gauge translates the jets and the native body together. Project
    # all 2 cm steps against the independent, captured static bed. Report
    # the observed wet count separately from these calculated depths.
    depths_at_datum.sort()
    gauges = []
    for cm in range(round(100*low),round(100*high)+1,2):
        dry = checked-wet+bisect_right(depths_at_datum,-cm*.01)
        depth = depths_at_datum[0]+cm*.01 if depths_at_datum else None
        gauges.append(dict(lift_cm=cm,wet=checked-dry,dry=dry,
                           min_depth_m=round(depth,4) if depth is not None else None))
    return dict(checked=checked,wet=wet,sites=results,lift_m=lift,projected=gauges,findings=findings)


def read(path,plan,grid,lift,runtime=None):
    data = path.read_bytes()
    record = json.loads(data.decode("utf-8-sig"))
    if plan is not None and record["plan"]!=plan:
        raise ValueError("Spring survey differs from the reopened level")
    if runtime is not None:
        record,geometry = replay(runtime,record,lift)
    else:
        geometry = None
    return dict(measure(record,grid,lift),samples_sha256=hashlib.sha256(data).hexdigest(),geometry=geometry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples",type=Path,required=True)
    parser.add_argument("--capture",type=Path,required=True)
    parser.add_argument("--lift",type=float,default=0.)
    parser.add_argument("--region",type=Path)
    parser.add_argument("--runtime",type=Path,help="Defaults to the .springs.csv next to the captured WaterZone")
    parser.add_argument("--baked-only",action="store_true",help="Forecast from editor vertices without a game export")
    parser.add_argument("--report",type=Path)
    args = parser.parse_args()
    plan = json.loads(args.region.read_text(encoding="utf-8-sig"))["springs"] if args.region else None
    grid = WaterInfo(args.capture)
    if args.runtime and args.baked_only:
        parser.error("Choose either runtime or baked-only geometry")
    runtime = None if args.baked_only else (args.runtime or args.capture.with_suffix(".springs.csv"))
    result = read(args.samples,plan,grid,args.lift,runtime)
    result["waterinfo_sha256"] = hashlib.sha256(grid.data).hexdigest()
    text = json.dumps(result,indent=2,allow_nan=False)
    if args.report:
        args.report.write_text(text+"\n",encoding="utf-8")
    print(text)
    return 1 if result["findings"] else 0


if __name__=="__main__":
    raise SystemExit(main())
