"""Verify that upwind water-contact rays start above the rock chambers.

The proof uses the headwater mesh triangles, five samples across each
station in the first 34 m and the same wind slope as FValeShelter. It
does not replace the in-game -RoofAudit test of rain streaks at the eye.
"""

import argparse
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(PROJECT/"Tools"/"Vale"))
from Headwaters import jumble,section
from Water import springs,suspension
from Water.field import HydroField


def inspect(source,wind,reach=21.5,lift=0.):
    """Project roof triangles along rainfall into the chamber's local frame."""
    if not (0.<=wind<=1. and math.isfinite(reach) and reach>0.
            and suspension.LOW<=lift<=suspension.HIGH):
        raise ValueError("Check wind, ray reach and river stage")
    world_x,world_y = 31./1190.,(42.+190.*wind)/1190.
    c,s = source.axis
    slope_u,slope_v = world_x*c+world_y*s,world_y*c-world_x*s
    probes = []
    for x,y,z,r,_,_ in source.water.stations["rivers"]["River_"+source.name]:
        u,v = source.uv(x,y)
        if u>34.:
            break
        h = z-source.origin[2]+lift
        probes.extend((u,v+offset*r,h) for offset in (-.6,-.3,0.,.3,.6))
    # Every point on the wind ray has the same U+Z*slope and V+Z*slope.
    # Find the topmost triangle even if the ray would start inside stone.
    rays = [(u+slope_u*h,v+slope_v*h) for u,v,h in probes]
    top = [-math.inf]*len(rays)
    for piece in jumble.arch(source):
        def transformed():
            return ((z,u+slope_u*z,v+slope_v*z) for u,v,z in piece.points())
        roof = section.section(SimpleNamespace(key=piece.key,points=transformed),rays)
        for i,ray in enumerate(rays):
            top[i] = max(top[i],roof[ray]-probes[i][2])
    if not top or max(top)<=0.:
        raise ValueError(f"No roof registered over {source.name}")
    u,v,h = probes[top.index(max(top))]
    return dict(samples=len(top),covered=sum(h>0. for h in top),too_short=sum(h>=reach for h in top),
                highest_m=round(max(top),4),clearance_m=round(reach-max(top),4),
                least_clearance_xy_m=[round(q,3) for q in source.xy(u,v)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stations",type=Path,default=PROJECT/"Saved"/"Vale"/"Aster.json")
    parser.add_argument("--wind",type=float,default=.9)
    parser.add_argument("--reach",type=float,default=21.5,help="Vertical ray reach in metres")
    parser.add_argument("--lift",type=float,default=0.,help="River gauge offset in metres")
    args = parser.parse_args()
    sites = springs.sockets(HydroField.load(args.stations))
    result = {k:inspect(s,args.wind,args.reach,args.lift) for k,s in sites.items()}
    print(json.dumps(dict(wind=args.wind,lift_m=args.lift,reach_m=args.reach,roofs=result),indent=2))
    return int(any(r["too_short"] for r in result.values()))


if __name__=="__main__":
    raise SystemExit(main())
