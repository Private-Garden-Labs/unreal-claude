"""Cross the newest stamped assembly survey with the walking routes.

Compare static bounds against the probes before spending time in a game
session. A box can span a perfectly good hole or arch. Only actual capsule
casts and walking tests can accept or reject a route. The optional gate
checks the margin of specifically corrected *whole* assemblies, where even
their bounds should now lie outside the walking corridor.
"""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import floor, hypot
from pathlib import Path

from Biomes import support
from landform import OUT

# Corrections to the first Greywash survey, measured from the nearest
# footprint of the 30 cm capsule. Margins include an extra steering reserve.
MARGINS={"GreenGate":1.5, "Greywash_North69":.65}
CELL=9.


def cells(x,y,u,v):
    for i in range(floor(x/CELL),floor(u/CELL)+1):
        for j in range(floor(y/CELL),floor(v/CELL)+1):
            yield i,j


def review(data,inventory,probes,*,r=.30,head=1.88,watch=5.):
    if not (0.<r<=1. and 2*r<=head<=4. and 0.<watch<=25.):
        raise ValueError("Invalid probe dimensions")
    grid=defaultdict(list)
    for i,(_,x,y,z) in enumerate(probes):
        grid[next(cells(x,y,x,y))].append((i,x,y,z))
    near={}
    overlaps=defaultdict(set)
    checked=Counter()
    for b in inventory["batches"]:
        if b["group"]!="assembly":
            continue
        name=b["owner"]
        checked[name]+=b["instances"]
        box=inventory["meshes_cm"][b["mesh"]]
        for j,tf in enumerate(support.instances(data,b)):
            x,y,z,u,v,w=support.bounds(tf,box)
            reach=watch+r
            for key in cells(x-reach,y-reach,u+reach,v+reach):
                for i,a,h,k in grid.get(key,()):
                    if k+head<z or k+.015>w:
                        continue
                    gap=hypot(max(0.,x-a,a-u),max(0.,y-h,h-v))-r
                    if gap>watch:
                        continue
                    if gap<near.get(name,(watch+.01,))[0]:
                        near[name]=(gap,i,b["mesh"].rsplit("/",1)[1],j)
                    if gap<0.:
                        overlaps[name].add(i)
    output={}
    for name in sorted(checked):
        row={"instances":checked[name],"min_gap_m":watch,"overlapping_probes":len(overlaps[name])}
        if name in near:
            gap,i,key,j=near[name]
            row.update(min_gap_m=round(gap,4),mesh=key,instance=j,nearest=probes[i])
        output[name]=row
    return output


def audit(file,index,require):
    inventory,data,_=support.load(index)
    with file.open(encoding="ascii") as f:
        probes=[(int(row["group"]),*(float(row[k])*.01 for k in "xyz"))
                for row in csv.DictReader(f) if int(row["group"])>0]
    if not probes:
        raise ValueError("The route has no floor samples")
    groups=review(data,inventory,probes)
    failed={name:groups.get(name) for name,threshold in require.items()
            if name not in groups or groups[name]["min_gap_m"]<threshold}
    report=dict(file=file.name,sha256=sha256(file.read_bytes()).hexdigest(),
                survey=inventory["sha256"],probes=len(probes),assemblies=groups,
                limits_m=require,below_margin=sorted(failed))
    target=OUT/(file.stem+"Clearance.json")
    target.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"{file.stem} · {len(probes)} probes. {len(groups)} assemblies. {target}")
    for name in require:
        print(name,groups.get(name))
    if failed:
        raise ValueError(f"Check clearance before walking. {sorted(failed)}")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route",default=OUT/"Greywash.csv",type=Path)
    parser.add_argument("--inventory",default=support.SAVED/"AsterSupport.json",type=Path)
    parser.add_argument("--require-greywash",action="store_true",help="Gate the two relocated rock groups")
    args=parser.parse_args()
    audit(args.route,args.inventory,MARGINS if args.require_greywash else {})
