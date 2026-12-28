"""Regional change tracking for Epic Water, PCG Biome and Electric Dreams.

The previous water fingerprint and the actual merged Landscape are independent
signals. Comparing both catches a spline saved by hand before the authoring pass.
The ordinary authoring graph still owns each tile and bank composition.
"""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from Water.field import HydroField
from landform import OUT
import basin


def span(bounds):
    present=[b for b in bounds if b]
    if not present:
        return None
    return (min(b[0] for b in present),min(b[1] for b in present),
            max(b[2] for b in present),max(b[3] for b in present))


def changes(height,merged_cm,tolerance=.017):
    """Conservative bounds in metres, including road grading and nearby canopy responses."""
    if len(merged_cm)!=len(height.data):
        raise ValueError("Current and proposed landscapes have different survey dimensions")
    n=0
    xlo=ylo=height.w
    xhi=yhi=0
    maximum=0.
    for i,(z,old) in enumerate(zip(height.data,merged_cm)):
        dz=abs(.01*old-z)
        if dz>tolerance:
            n+=1
            j,k=divmod(i,height.w)
            xlo=min(xlo,k)
            ylo=min(ylo,j)
            xhi=max(xhi,k)
            yhi=max(yhi,j)
            maximum=max(maximum,dz)
    h,r=height.half,24.
    return dict(count=n,max_m=maximum,footprint=(xlo-h-r,ylo-h-r,xhi-h+r,yhi-h+r) if n else None)


def digest(x):
    return hashlib.sha256(json.dumps(x,separators=(",",":"),sort_keys=True).encode()).hexdigest()


def export(spec):
    """Copy the saved editor controls into an authoring review folder. Never rewrite basin.py."""
    from Water import vale_water
    from common import log
    after=vale_water.capture_controls(spec)
    dest=OUT/"Edits"/datetime.now().strftime("Survey-%Y%m%d-%H%M%S-%f")
    dest.mkdir(parents=True,exist_ok=False)
    for name,obj in (("Plan",spec),("Editor",after)):
        (dest/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False),encoding="utf-8")
    field=vale_water.read_field(basin.REGION,spacing=1.)
    field.dump(dest/"Curve.json")
    previous=OUT/"Aster.json"
    if previous.is_file():
        last=HydroField.load(previous)
        log(f"Changed survey bounds with habitat margin {field.changed_bounds(last)}")
    log(f"Saved authoring proposals and sampled tangents at {dest}")


def landmarks(world):
    """Check identity, orientation and position of working places and authored monuments."""
    import unreal as u
    selected={}
    tags=("Vale.Node.","Vale.Stop.","Vale.Bike.","Vale.Signal.","Vale.Pack.","Vale.Crossing.",
          "Vale.Hamlet.","Vale.Stock.","Vale.Bridge.","Vale.Manual","Vale.Protect","Vale.Work.",
          "Vale.Perry.","Vale.Graze.","Vale.Flyway.","Vale.Fold.")
    for actor in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        if not (isinstance(actor,u.PlayerStart) or any(str(tag).startswith(tags) for tag in actor.tags)):
            continue
        key=actor.get_path_name()
        assert key not in selected
        tr=actor.get_actor_transform()
        selected[key]=dict(tags=sorted(map(str,actor.tags)),label=actor.get_actor_label(),
                           xyz=[round(v,3) for v in tr.translation.to_tuple()],
                           scale=[round(v,6) for v in tr.scale3d.to_tuple()],
                           rotation=[round(v,6) for v in (tr.rotation.x,tr.rotation.y,tr.rotation.z,tr.rotation.w)])
    return selected


def before_after(old,new):
    a=set(old)
    b=set(new)
    return dict(added=sorted(b-a),missing=sorted(a-b),
                moved=sorted(k for k in a&b if old[k]!=new[k]))


class Change:
    def __init__(self,world,t,start,merged_cm):
        from Biomes import vale_biomes as vb
        from Biomes.Dreams import palette as ed
        from common import log
        self.landmarks=landmarks(world)
        region=t.region({})
        self.tiles=vb.inspect(world,region)["tiles"]
        self.assemblies=ed.inspect(world)
        if not self.assemblies or not self.tiles:
            raise RuntimeError("Run -ValePass=all to create the first set of stamps")
        old=OUT/"Aster.json"
        self.last=HydroField.load(old) if old.is_file() else None
        self.pair=[t.water.changed_bounds(start), t.water.changed_bounds(self.last) if self.last else None]
        self.elevation=changes(t.ground,merged_cm)
        self.bounds=span([*self.pair,self.elevation["footprint"]])
        self.selected={k for k,b in vb._tiles(region) if self.bounds and vb._selected(b,self.bounds)}
        self.named=set()
        self.plots={}
        for key,item in self.landmarks.items():
            x,y,z=item["xyz"]
            x*=.01
            y*=.01
            h=t.ground(x,y)
            d,l=t.water(x,y)
            if (self.bounds and self.bounds[0]<=x<=self.bounds[2] and self.bounds[1]<=y<=self.bounds[3]):
                self.plots[key]=dict(label=item["label"],grade_m=h,water_m=l,bank_m=d)
        log(f"Local edit {self.bounds}. {len(self.selected)} of {len(self.tiles)} tiles, {len(self.landmarks)} fixed anchors")

    def impacted(self,rows):
        if not self.bounds:
            return []
        a,b,c,d=self.bounds
        to_bake=[row for row in rows if a<=row["x"]<=c and b<=row["y"]<=d]
        self.named.update(p["name"] for p in to_bake)
        return to_bake

    def prove(self,world,report):
        from common import log
        marks=landmarks(world)
        tiles=report["biomes"]["tiles"]
        assemblies=report["assemblies"]
        tile_change=before_after(self.tiles,tiles)
        composition_change=before_after(self.assemblies,assemblies)
        landmark_change=before_after(self.landmarks,marks)
        results=dict(level=basin.LEVEL,metres=self.bounds,splines=self.pair,elevation=self.elevation,
                     selected=sorted(self.selected),stations=sorted(self.named),
                     ecosystems=tile_change,compositions=composition_change,landmarks=landmark_change,
                     protected=len(marks),prior_anchors_sha256=digest(self.landmarks),
                     final_anchors_sha256=digest(marks),plots_for_review=self.plots,
                     before={k:v["sha256"] for k,v in self.tiles.items()},
                     after={k:v["sha256"] for k,v in tiles.items()})
        dest=OUT/"Edits"/datetime.now().strftime("Regeneration-%Y%m%d-%H%M%S-%f.json")
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(results,indent=2,allow_nan=False),encoding="utf-8")
        log(f"Regeneration report at {dest}")
        if any(landmark_change.values()):
            raise RuntimeError("Authored landmarks changed during water-only regeneration")
        for diff,allowed,kind in ((tile_change,self.selected,"PCG tile"),(composition_change,self.named,"assembly")):
            if diff["missing"] or diff["added"] or not set(diff["moved"]).issubset(allowed):
                raise RuntimeError(f"Unexpected {kind} changes {diff}")
        log(f"Verified {len(marks)} fixed anchors, {len(tiles)-len(self.selected)} untouched tiles "
            f"and {len(assemblies)-len(self.named)} unaffected compositions")


if __name__=="__main__":
    from landform import Grid
    g=Grid(504)
    assert changes(g,[.5]*len(g.data))["footprint"] is None
    g.data[135*g.w+34]=.3
    q=changes(g,[.5]*len(g.data))
    assert q["count"]==1 and q["footprint"]==(-494.,-393.,-446.,-345.)
    assert span([None,(-1.,0.,1.,1.),(-5.,8.,12.,44.)])==(-5.,0.,12.,44.)
    assert before_after(dict(a=1,b=2),dict(b=3,c=4))==dict(added=["c"],missing=["a"],moved=["b"])
    assert digest(dict(a=1,b=2))==digest(dict(b=2,a=1))
    print("Regional bounds and fingerprint tests passed")
