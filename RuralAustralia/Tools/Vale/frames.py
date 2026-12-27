"""Summarise the Development game's measured CSV and match it to its log.

Example: python -B frames.py Preview4k --profile --check-defaults
Review.ps1 preserves screenshots and timings by session name in Saved/Vale/Review.
"""
from pathlib import Path
from statistics import mean,median
from math import ceil
import argparse
import csv
import json
import re
import sys

sys.dont_write_bytecode=True
import basin

ROOT=Path(__file__).resolve().parents[2]/"Saved"/"Vale"/"Review"


def session(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",name):
        raise ValueError(f"Unknown session {name}")
    return ROOT/name


def metrics(values):
    values=sorted(values)
    def p(q):
        return round(values[ceil(len(values)*q)-1],3)
    return dict(mean=round(mean(values),3),median=round(median(values),3),
                p95=p(.95),p99=p(.99),peak=p(1.))


def measure(rows):
    if not rows:
        raise ValueError("No frame records")
    result={k:metrics([r[k] for r in rows]) for k in ("frameMs","gameMs","renderMs","gpuMs","draws","primitives")
            if k in rows[0]}
    result.update(samples=len(rows),fps=round(1000/mean(r["frameMs"] for r in rows),2),
                  over20ms=sum(r["frameMs"]>20 for r in rows),over33ms=sum(r["frameMs"]>1000/30 for r in rows))
    return result


def analyse(folder,profile=False,check_defaults=False):
    with (folder/"ValeFrames.csv").open("r",encoding="utf-8-sig") as file:
        rows=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(file)]
    log=(folder/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    matches=re.findall(r"Creating\s+NGX DLSS Feature\s+SrcRect=\[0x0->(\d+x\d+)\], DestRect=\[0x0->(\d+x\d+)\], ScaleX=([\d.]+), .*?NGXPerfQuality=(\w+\(\d+\))",log)
    cap=re.findall(r't.MaxFPS = "([^"]+)"',log)
    latency=re.findall(r"Took ([\d.]+) seconds to LoadMap\(/Game/Vale/Regions/L_AsterVale",log)
    runtime=folder/"Run.json"
    run=json.loads(runtime.read_text(encoding="utf-8-sig")) if runtime.is_file() else {}
    result=dict(run=run,pass_marker="VALE_RUN PASS" in log,dlss=matches[-1] if matches else None,
                cap=float(cap[-1]) if cap else None,load_seconds=float(latency[-1]) if latency else None,
                overall=measure(rows),stops={})
    if not result["pass_marker"]:
        raise RuntimeError("The capture did not complete successfully")
    for n in sorted({int(row["stop"]) for row in rows}):
        section=[r for r in rows if r["stop"]==n]
        if profile and section[-1]["seconds"]<6.9:
            raise ValueError("Use -Test '-ValeProfile' for a 7-second sample per location")
        m=measure(section)
        m["name"]=basin.STOPS[n-1][0]
        m["duration"]=section[-1]["seconds"]
        hit=re.search(rf"VALE_STREAM stop {n} (.*) MiB",log)
        if hit:
            m["memory_mib"]={k:float(v) for k,v in re.findall(r"(\w+) ([-\d.]+)",hit.group(1))}
        result["stops"][n]=m
    if profile and set(result["stops"])!=set(range(1,9)):
        raise ValueError("Incomplete tour")
    # UE rounds each input extent up to an integer pixel. The actual scale in
    # the NGX message is 2228/3840, while the requested screen fraction is .58.
    width,height=ceil(3840*.58),ceil(2160*.58)
    expected=(f"{width}x{height}","3840x2160",f"{width/3840:.6f}","Balanced(1)")
    if check_defaults and (not matches or matches[-1]!=expected or result["cap"]!=60):
        raise ValueError("The running game did not report 4K Balanced at 58% and a 60 FPS limit")
    (folder/"Metrics.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(folder.name,run.get("backend","unlabelled"),"DLSS",result["dlss"],"cap",result["cap"],"load",result["load_seconds"])
    print("place           frames     FPS     wall P95    game   render    GPU   GPU P95   draws   >33ms")
    for m in [*result["stops"].values(),result["overall"]]:
        print(f"{m.get('name','All frames'):16} {m['samples']:5d}   {m['fps']:6.2f} {m['frameMs']['p95']:10.2f} "
              f"{m['gameMs']['median']:7.2f} {m['renderMs']['median']:7.2f} {m['gpuMs']['median']:7.2f} "
              f"{m['gpuMs']['p95']:8.2f} {m.get('draws',{}).get('median',0):7.0f} {m['over33ms']:7d}")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names",nargs="+")
    parser.add_argument("--profile",action="store_true")
    parser.add_argument("--check-defaults",action="store_true")
    args=parser.parse_args()
    for name in args.names:
        analyse(session(name),args.profile,args.check_defaults)
