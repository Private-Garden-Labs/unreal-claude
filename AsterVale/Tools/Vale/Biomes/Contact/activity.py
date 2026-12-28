"""Audit runtime meadow contacts and compare matching repeated camera sweeps."""
from argparse import ArgumentParser
import csv
import json
from pathlib import Path
import re
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from frames import session, measure
from basin import STOPS
from Biomes.support import SAVED


def numbers(line):
    return {k:float(v) if "." in v else int(v)
            for k,v in re.findall(r"([a-z0-9_]+)=([\d.]+)",line)}


def switches(meta):
    flags=meta["tests"]
    return flags.split() if isinstance(flags,str) else list(flags)


def rendering(log):
    features=re.findall(r"Creating\s+NGX DLSS Feature\s+SrcRect=\[0x0->(\d+x\d+)\], "
                        r"DestRect=\[0x0->(\d+x\d+)\], ScaleX=([\d.]+), .*?NGXPerfQuality=(\w+\(\d+\))",log)
    caps=re.findall(r't.MaxFPS = "([^"]+)"',log)
    return dict(dlss=features[-1] if features else None,cap=float(caps[-1]) if caps else None)


def read(label):
    folder = session(label)
    details = json.loads((folder/"Run.json").read_text(encoding="utf-8-sig"))
    log = (folder/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    if "VALE_RUN PASS" not in log or "VALE_RUN FAIL" in log:
        raise ValueError(f"{label} did not complete successfully")
    frames = [numbers(s) for s in log.splitlines() if "VALE_PRESSURE frames=" in s]
    if len(frames)!=1 or not frames[0]["frames"] or not frames[0]["active"]:
        raise ValueError(f"{label} contains no active pressure session")
    result = dict(label=label, run=details, field=frames[0],render=rendering(log))
    if "-ValePressureStudy" in switches(details):
        [swaps] = [numbers(s) for s in log.splitlines() if "VALE_PRESSURE_STUDY groups=" in s]
        if min(swaps.get(k,0) for k in ("groups","stems","blooms","insects"))<=0:
            raise ValueError(f"{label} lacks one or more displaced groups")
        result["study"] = swaps
    return result,log


def phases(meta, log):
    folder = session(meta["label"])
    sequence = re.findall(r"VALE_LAYER step (\d+) variant (\w+) groups (\d+) count (\d+)",log)
    controls = [int(i) for i,k,_,_ in sequence if k=="All"]
    if controls != [1,8,15,22,29] or [int(p[0]) for p in sequence]!=list(range(1,30)):
        raise ValueError(f"Missing regular control poses at {folder}")
    if any(a[1:]!=b[1:] for a,b in zip(sequence,reversed(sequence))):
        raise ValueError(f"Different return sequence at {folder}")
    with (folder/"ValeFrames.csv").open("r",encoding="utf-8-sig") as file:
        frames = [{k:float(v) for k,v in row.items()} for row in csv.DictReader(file)]
    result={}
    for phase in range(1,30):
        batch = [f for f in frames if f["stop"]==phase]
        if not batch or batch[-1]["seconds"]<2.74 or min(q["gpuMs"] for q in batch)<=0.:
            raise ValueError(f"Incomplete GPU samples at {folder} phase {phase}")
        result[phase]={k:median(f[k] for f in batch) for k in
                       ("gpuMs","renderMs","gameMs","draws","primitives","x","y","z")}
    if any(max(f[k] for f in frames)-min(f[k] for f in frames)>3. for k in ("x","y","z")):
        raise ValueError(f"Camera moved during {folder}")
    return result,sequence


def rows(meta, log):
    values,sequence=phases(meta,log)
    return [values[int(i)] for i,k,_,_ in sequence if k=="All"],sequence


def residuals(left,right,sequence):
    """Measure each visibility change against its two closest full-scene controls."""
    def relative(run,step):
        start=1+7*((step-1)//7)
        t=(step-start)/7.
        return (run[start]["gpuMs"]*(1.-t)+run[start+7]["gpuMs"]*t-run[step]["gpuMs"])
    result={}
    for step,kind,_,count in sequence[1:14]:
        if kind=="All":
            continue
        indices=(int(step),30-int(step))
        delta=[round(relative(right,j)-relative(left,j),4) for j in indices]
        result[kind]=dict(instances=int(count),paired_delta_ms=delta,
                          mean_delta_ms=round(sum(delta)*.5,4),spread_ms=round(abs(delta[0]-delta[1]),4))
    return result


def tour(meta, log):
    """Keep the seven one-second segments for each fixed profile view."""
    folder=session(meta["label"])
    poses=re.findall(r"VALE_SHOT (Vale_\d+) character (\d+) first (\d+) at .*? yaw ([-\d.]+)",log)
    if [q[0] for q in poses]!=[f"Vale_{i:02}" for i in range(1,len(STOPS)+1)]:
        raise ValueError(f"Incomplete camera log at {folder}")
    with (folder/"ValeFrames.csv").open("r",encoding="utf-8-sig") as file:
        frames=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(file)]
    if {r["stop"] for r in frames}!=set(range(1,len(STOPS)+1)):
        raise ValueError(f"Incomplete stops at {folder}")
    result={}
    for i, (name,*_) in enumerate(STOPS,1):
        batch=[r for r in frames if r["stop"]==i]
        if (batch[-1]["seconds"]<6.9 or min(r["gpuMs"] for r in batch)<=0. or
                any(max(f[k] for f in batch)-min(f[k] for f in batch)>3. for k in ("x","y","z"))):
            raise ValueError(f"Incomplete or moving profile at {folder}, {name}")
        periods=[[r["gpuMs"] for r in batch if s<=r["seconds"]<s+1] for s in range(7)]
        if not all(periods):
            raise ValueError(f"Missed a full second in profile at {folder}, {name}")
        result[name]=dict(measure(batch),gpu_seconds=[median(group) for group in periods],
                          xyz=[median(f[k] for f in batch) for k in ("x","y","z")])
    return result,poses


def paired(old,new):
    delta=[round(q-p,4) for p,q in zip(old,new,strict=True)]
    return dict(before=median(old),after=median(new),paired_delta=delta,
                median_delta=median(delta),spread=round(max(delta)-min(delta),4))


def profile(before,after):
    old,poses=tour(*before)
    new,other=tour(*after)
    if poses!=other or any(abs(x-y)>3. for key in old for x,y in zip(old[key]["xyz"],new[key]["xyz"])):
        raise ValueError("The camera or profile sequence changed")
    result=dict(stops={})
    for name in old:
        a,b=old[name],new[name]
        result["stops"][name]=dict(before=a,after=b,gpu_seconds=paired(a["gpu_seconds"],b["gpu_seconds"]))
    for key in ("gpuMs","renderMs","gameMs","draws","primitives","frameMs"):
        result[key]=paired(*([s[key]["median"] for s in samples.values()] for samples in (old,new)))
    result["gpu95"]=paired(*([s["gpuMs"]["p95"] for s in samples.values()] for samples in (old,new)))
    return result


def compare(before,after):
    a,b=before[0],after[0]
    def config(source):
        meta=source["run"]
        test=[p for p in switches(meta) if p not in ("-ValePressureStudy","-ValePressure")]
        return [meta.get(k) for k in ("backend","map","build","native","audio")]+[test]
    if "study" in a or "study" not in b or config(a)!=config(b) or a.get("render")!=b.get("render"):
        raise ValueError("Compare the original and study materials at matching camera and build settings")
    if "-ValeProfile" in switches(a["run"]):
        return profile(before,after)
    original,x=phases(*before)
    study,y=phases(*after)
    if x!=y or any(abs(original[i][k]-study[i][k])>3. for i in original for k in ("x","y","z")):
        raise ValueError("The camera or layer sequence changed")
    left,right=([p[i] for i in (1,8,15,22,29)] for p in (original,study))
    result = dict(layers=residuals(original,study,x))
    for key in ("gpuMs","renderMs","gameMs","draws","primitives"):
        old=[row[key] for row in left]
        new=[row[key] for row in right]
        result[key]=paired(old,new)
    return result


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("sessions",nargs="*",help="Names under Saved/Vale/Review")
    cli.add_argument("--pair",nargs=2,metavar=("CONTROL","STUDY"),help="Two matched ValeShelter or ValeProfile sessions")
    cli.add_argument("--require",nargs="+",choices=("trail","resident","jaw","hoof"))
    args=cli.parse_args()
    records = [read(label)[0] for label in args.sessions]
    report = dict(contacts=records)
    if args.pair:
        before,after = map(read,args.pair)
        records.extend((before[0],after[0]))
        report["comparison"] = compare(before,after)
    if not records:
        cli.error("Supply a motion session or a pair of profile sessions")
    for record in records:
        print(record["label"],record["field"],record.get("study",""))
    if "comparison" in report:
        print("GPU ms",report["comparison"]["gpuMs"])
    for key in args.require or []:
        if not any(r["field"].get(key) for r in records):
            raise ValueError(f"Missing {key} evidence")
    (SAVED/"PressureGame.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
