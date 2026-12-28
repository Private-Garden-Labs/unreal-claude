"""Join the UE source readback with the two verified site plans.

Coordinates below are expected transforms in the recipe. Physical placement
checks still run in fixture.py, dressing.verify and the regional map reopen.
"""
from collections import Counter
import json
from pathlib import Path
import sys
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import daylight, dressing, lightworks, millwright, survey, weirfold


def vec(p):
    return [round(x,5) for x in p]


def placements(sites,details,recipes):
    """Expand named placements with their expected transform in world metres."""
    output=[]
    checked={(p["site"],p["detail"]):p for p in details}
    if len(checked)!=len(details):
        raise ValueError("Duplicate fitting in the survey")
    for s in weirfold.validate(sites):
        name=s["name"]
        plan=recipes[s["variant"]]
        hand=millwright.hand(s)
        for part in weirfold.parts(s,plan):
            output.append(dict(site=name,mesh=part.name,group="building",
                xyz_m=vec(weirfold.position(s,part.position)),yaw=s["yaw"]+hand*part.yaw,
                scale=[1.,hand,1.],movable=part.movable))
        for p,lumens,radius in weirfold.lamps(s,plan):
            output.append(dict(site=name,light="Vale.Lamp",group="window",
                xyz_m=vec(weirfold.position(s,p)),lumens=lumens,radius_m=radius))
        for piece in dressing.details(s):
            record=checked.pop((name,piece.key),None)
            if not record:
                continue
            p=weirfold.position(s,piece.pivot)
            if any(abs(a-b)>.001 for a,b in zip(p[:2],record["base_m"][:2])):
                raise ValueError(f"{name} moved. Regenerate survey.py and lower_weir.py.")
            output.append(dict(site=name,mesh=piece.key,group="yard",
                xyz_m=vec(record["base_m"]),yaw=s["yaw"]+hand*piece.yaw,
                scale=[1.,hand,1.],cull_m=piece.distance,lane_margin_m=round(record["minimum_gap_m"],4)))
    if checked:
        raise ValueError(f"The survey no longer matches the plot settings {sorted(checked)}")
    return output


def tally(actors):
    keys=Counter(row["mesh"] for row in actors if "mesh" in row)
    return dict(count=len(actors),unique_meshes=len(keys),groups=dict(Counter(row["group"] for row in actors)),
                placements=actors,usage=dict(sorted(keys.items())))


def trade(work,library):
    """Match the independent outdoor library to its own surveyed placements."""
    from Hamlet import outwork
    records=library["meshes"]
    if set(records)!=set(outwork.STOCK) or set(work["meshes"])!=set(outwork.ALL):
        raise ValueError("Regenerate the current WorkReadback and WorkSurvey")
    count=sum(row["triangles"] for row in records.values())
    if count!=library["source_triangles"] or count!=work["new_source_triangles"]:
        raise ValueError("The outdoor source totals differ from the survey")
    for key,item in records.items():
        current=work["meshes"][key]
        if (item["triangles"]!=current["triangles"] or
                item["bounds_m"]!=[vec(axis) for axis in current["bounds_m"]] or
                item["collision"]!=outwork.STOCK[key][2]):
            raise ValueError(f"{key} changed after the outdoor readback")
    for key,item in work["actors"].items():
        mesh=item["mesh"]
        row=dict(site=key,tag=outwork.PREFIX+key,group="work",mesh=mesh,
                 xyz_m=vec(item["point"]),yaw=item["yaw"],cull_m=outwork.ALL[mesh][3],
                 lane_margin_m=round(item["path_margin_m"],4))
        if "bed_margin_m" in item:
            row["bed_margin_m"]=round(item["bed_margin_m"],4)
        yield row


def pastures(checked,library):
    """Combine the independent cold readback with the 3D terrain sockets."""
    from types import SimpleNamespace
    from math import cos,radians
    from Hamlet import drystone,folds
    rows=checked["actors"]
    pieces=library["meshes"]
    level=folds.aster(SimpleNamespace(ground=lambda x,y:0.))
    if (set(pieces)!=set(drystone.CATALOG) or set(checked["meshes"])!=set(pieces) or
        set(rows)!={part.name for part in level} or
        library["source_triangles"]!=sum(checked["meshes"].values()) or
        library["source_triangles"]!=checked["source_triangles"]):
        raise ValueError("Regenerate the current FoldReadback and FoldSurvey")
    for key,p in pieces.items():
        if (p["triangles"]!=checked["meshes"][key] or not p["collision"] or
            p["bounds_m"]!=[vec(axis) for axis in folds.dimensions()[key]]):
            raise ValueError(f"{key} changed after the pasture readback")
    for part in level:
        item=rows[part.name]
        x,y=item["xyz"][:2]
        projected=item["stretch"]*cos(radians(item["pitch"]))
        if (item["mesh"]!=part.mesh or abs(x-part.xyz[0])>.001 or abs(y-part.xyz[1])>.001 or
            abs(part.yaw-item["yaw"])>.001 or abs(projected-part.stretch)>.001):
            raise ValueError(f"{part.name} moved. Regenerate fold_study.py")
        yield dict(site=part.name,tag=part.tag,group="fold",mesh=part.mesh,xyz_m=vec(item["xyz"]),
                   yaw=item["yaw"],pitch=item["pitch"],scale=[item["stretch"],1.,1.],cull_m=part.reach,
                   lane_margin_m=round(item["path"],4),grazing_margin_m=round(item["grazing"],4),
                   approach_margin_m=round(item["approach"],4))


def report(source,primary,second,work=None,library=None,*,fold=None,stone=None):
    import basin
    recipes={kind:weirfold.design(kind) for kind in weirfold.FOOTPRINT}
    if set(primary["sites"])!={s["name"] for s in basin.SITES}:
        raise ValueError("Regenerate survey.py for the current site plan")
    first=placements(basin.SITES,primary["details"],recipes)
    for b in daylight.plan(basin.SITES)[1]:
        first.append(dict(site=b.home,light=daylight.TAG,group="daylight",slot=b.slot,
            xyz_m=vec(b.point),peak_cd=b.cd,radius_m=round(b.radius,5),
            cull_m=daylight.LIMIT_CM/100.,fade_m=daylight.FADE_CM/100.))
    for i,seat in enumerate(primary["waterfowl"]):
        first.append(dict(site=seat["name"],group="waterfowl",mesh="Drake" if i%3==0 else "Duck",
            xyz_m=vec((seat["x"],seat["y"],seat["z"])),yaw=seat["yaw"],cull_m=59.))
    for part in lightworks.plan():
        item=dict(site="Bell Bridge",group="bridge",xyz_m=vec(part.point),yaw=part.yaw)
        if part.light:
            item.update(light=lightworks.LIGHT)
        else:
            item.update(mesh="Lantern",scale=vec(lightworks.SCALE))
        first.append(item)
    entries=source["meshes"].copy()
    if work is not None or library is not None:
        if work is None or library is None or set(library["meshes"]) & set(entries):
            raise ValueError("Expected an independent work library and its survey")
        first.extend(trade(work,library))
        entries.update(library["meshes"])
    if fold is not None or stone is not None:
        if fold is None or stone is None or set(stone["meshes"]) & set(entries):
            raise ValueError("Expected the independent pasture library and its survey")
        first.extend(pastures(fold,stone))
        entries.update(stone["meshes"])
    first=tally(first)
    other=tally(placements(second["sites"],second["clearances"],recipes))
    for row in (first,other):
        missing=row["usage"].keys()-entries.keys()
        if missing:
            raise ValueError(f"Run -HamletDress -HamletReadback to include {sorted(missing)}")
    shared=sorted(first["usage"].keys() & other["usage"].keys())
    return dict(units="World metres. Yaw in degrees. Source triangles before LOD selection.",
                evidence="UE source readback plus expected site transforms. Use the reopened map for final actor checks.",
                source_triangles=sum(row["triangles"] for row in entries.values()),meshes=entries,
                nanite_count=sum(row["nanite"] for row in entries.values()),outfit_finishes=source["finishes"],
                headwear=dict(iona="FieldHat",tom="MillCap",nell="KeeperBonnet"),
                aster_vale=first,lower_weir=other,shared=shared)


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",action="store_true",help="Include the independently verified outdoor work kit")
    parser.add_argument("--folds",action="store_true",help="Include pasture walls, gates and troughs")
    args=parser.parse_args()
    def read(name):
        return json.loads((survey.OUT/(name+".json")).read_text(encoding="utf-8"))
    extra=(read("WorkSurvey"),read("WorkReadback")) if args.work else ()
    options=dict(fold=read("FoldSurvey"),stone=read("FoldReadback")) if args.folds else {}
    data=report(read("Readback"),read("Survey"),read("LowerWeir"),*extra,**options)
    label="Inventory"+("Work" if args.work else "")+("Folds" if args.folds else "")
    out=survey.OUT/(label+".json")
    out.write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(f"{len(data['meshes'])} verified meshes, {data['nanite_count']} Nanite, "
          f"{data['source_triangles']:,} source triangles")
    for plan in ("aster_vale","lower_weir"):
        section=data[plan]
        print(plan,section["count"],"actors,",section["unique_meshes"],"unique meshes",section["groups"])
    print(len(data["shared"]),"shared meshes.",out)


if __name__=="__main__":
    main()
