"""Frame costs of changing one part of the vegetation at a fixed view.

Use with Review.ps1 -Preview -Native -Test '-ValeShelter=5'. Results are
paired differences from nearby control frames. They include changes to
shadows, occlusion and light transport, so they should never be added up.
"""
from pathlib import Path
from statistics import median
import csv
import json
import re
import sys
import argparse
from frames import session,measure


def study(folder):
    run=json.loads((folder/"Run.json").read_text(encoding="utf-8-sig"))
    log=(folder/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    if "VALE_RUN PASS" not in log or "VALE_RUN FAIL" in log:
        raise ValueError(f"Incomplete layer test at {folder}")
    phases={}
    for step,kind,groups,instances in re.findall(
            r"VALE_LAYER step (\d+) variant (\w+) groups (\d+) count (\d+)",log):
        k=int(step)
        if k in phases:
            raise ValueError(f"Duplicated step {k}")
        phases[k]=dict(variant=kind,groups=int(groups),instances=int(instances))
    if len(phases)!=29 or set(phases)!=set(range(1,30)):
        raise ValueError(f"Incomplete steps {list(phases)}")
    assert all(phases[i]["variant"]==phases[30-i]["variant"] for i in phases)
    controls=[k for k,v in phases.items() if v["variant"]=="All"]
    assert controls==[1,8,15,22,29]
    with (folder/"ValeFrames.csv").open("r",encoding="utf-8-sig") as file:
        rows=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(file)]
    for axis in ("x","y","z"):
        values=[r[axis] for r in rows]
        if max(values)-min(values)>3.:
            raise ValueError(f"Player shifted on axis {axis} by {max(values)-min(values):.1f} cm")
    for step,v in phases.items():
        subset=[r for r in rows if r["stop"]==step]
        if not subset or subset[-1]["seconds"]<2.74 or min(r["gpuMs"] for r in subset)<=0:
            raise ValueError(f"Missing GPU data at {step}")
        v["metrics"]=measure(subset)
    reference=median(phases[k]["metrics"]["gpuMs"]["median"] for k in controls)
    result=[]
    print(f"{folder.name}   {len(rows):,} frames. Median control GPU {reference:.3f} ms")
    print("change             groups instances    GPU time saved (ms)   spread  draws saved")
    for k in range(2,15):
        if k in controls:
            continue
        def sample(i,metric):
            j=max(c for c in controls if c<i)
            u=(i-j)/7.
            def value(t):
                return phases[t]["metrics"][metric]["median"]
            return value(j)*(1.-u)+value(j+7)*u-value(i)
        forward,reverse=sample(k,"gpuMs"),sample(30-k,"gpuMs")
        row=phases[k]
        other=phases[30-k]
        assert row["groups"]==other["groups"] and row["instances"]==other["instances"]
        gain=(forward+reverse)*.5
        drift=abs(forward-reverse)
        calls=median([sample(k,"draws"),sample(30-k,"draws")])
        delta=dict(variant=row["variant"],groups=row["groups"],instances=row["instances"],
            control_ms=reference,saving_ms=round(gain,3),spread_ms=round(drift,3),
            pair_ms=[round(forward,3),round(reverse,3)],draws_saved=round(calls,1))
        if not row["groups"]:
            delta["skipped"]=True
        result.append(delta)
        print(f"{row['variant']:18} {row['groups']:6d} {row['instances']:9d}   {gain:>+9.3f}          "
              f"{drift:7.3f}  {calls:>+8.1f}"+("  no matching components" if not row["groups"] else ""))
    report=dict(run=run,steps=phases,differences=result)
    (folder/"Layers.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session")
    study(session(parser.parse_args().session))
