"""Broken gneiss at the foot of the Seven Veils scarp.

The sill sits behind the falling water. Embed each sawn base in both
possible Landscape triangulations. Check the full rotated scan bounds
against the swim lane, landing points, rising bubbles and lowest stage.
All authoring distances are metres. Supply the regional Terrain survey.
"""

from itertools import product
from math import ceil, dist, floor, hypot
from bedding import basis
import basin
from . import spill, suspension

TAG = "Vale.Rock.Scarp_"
# Original local scan boxes in metres from inspect_strata.py. Check them
# against the meshes again after each level write. This keeps assembly usable
# on a new checkout before the optional Saved/Vale/Strata.json inventory.
BOUNDS = {
    "MossyForestBoulder_03": ((-.573,-.972,-.064),(1.411,1.018,1.239)),
    "MossyForestBoulder_04": ((-1.618,-1.594,-.022),(1.636,1.524,1.971)),
    "MossyForestBoulder_07": ((-.561,-.480,-.084),(.561,.480,.855)),
    "MossyRockFace_01": ((-1.877,-.514,-.035),(1.865,.682,1.885)),
    "MossyRockFace_02": ((-1.207,-.606,-.035),(1.195,.629,.949)),
}
# Stagger joints along strike. A high broken rib descends to a rounder
# buttress and smaller angular debris on the pool floor.
# Mesh, x, y, yaw, pitch, roll, xyz scale.
LAYERS = (
    ("MossyRockFace_01",147.69,-18.04,76.,1.7,-5.1,(.93,1.13,1.81)),
    ("MossyForestBoulder_04",146.94,-16.59,8.,1.,-2.6,(.585,.709,1.58)),
    ("MossyRockFace_02",146.41,-15.57,81.,3.8,2.8,(.74,.81,1.868)),
    ("MossyForestBoulder_03",147.03,-18.91,138.,-2.2,-4.,(.81,.78,1.68)),
    ("MossyRockFace_02",146.58,-17.84,101.,5.4,-9.6,(.74,.84,1.42)),
    ("MossyForestBoulder_03",146.52,-15.05,74.,-3.1,-5.9,(.42,.58,1.23)),
    ("MossyForestBoulder_07",146.15,-18.41,86.,8.5,6.1,(.61,.64,.78)),
    ("MossyForestBoulder_07",146.14,-16.31,31.,-4.1,-9.7,(.66,.58,1.10)),
    ("MossyForestBoulder_07",145.69,-18.10,-13.,-5.,3.7,(.47,.56,.63)),
    ("MossyForestBoulder_07",145.88,-15.58,-72.,5.8,6.8,(.56,.63,.84)),
)
# The deep, aerated pocket can carry two ribs through the waterline.
# Replace the second submerged block, turn the shoulder along the cliff
# and embed a lower toe at its foot. All three reuse existing mesh batches.
SHOULDERS = (
    ("MossyForestBoulder_04",147.02,-16.51,8.,1.,-2.6,(.585,.709,1.93)),
    ("MossyRockFace_01",146.59,-14.94,83.,2.8,-1.5,(.43,.83,1.38)),
)
TOE = ("MossyRockFace_02",145.74,-15.37,90.,2.,-3.4,(.50,.62,1.26))


def recorded_site(site,record):
    """Unmarked surveys used ten submerged stones and downstream air only."""
    if site["name"]!="Seven Veils" or record is None:
        return site
    return dict(site,entrainment=record.get("entrainment",False))


def _transform(row):
    name,p,yaw,pitch,roll,scale = row
    axes = basis(yaw,pitch,roll)
    a,b,c = (tuple(d*k for d in v) for v,k in zip(axes,scale))
    def point(x,y,z):
        return tuple(p[i]+x*a[i]+y*b[i]+z*c[i] for i in range(3))
    return point


def _corners(row):
    point = _transform(row)
    return [point(*v) for v in product(*zip(*BOUNDS[row[0]]))]


def _box(row):
    return tuple((min(d),max(d)) for d in zip(*_corners(row)))


def _lower(ground,x,y):
    # The survey is bilinear. The rendered Landscape uses one of two
    # diagonals. At a steep ledge the lower plane can differ considerably.
    i,j = floor(x),floor(y)
    u,v = x-i,y-j
    a,b,c,d = ground(i,j),ground(i+1,j),ground(i,j+1),ground(i+1,j+1)
    return a+(b-a)*u+(c-a)*v+min((d+a-b-c)*min(u,v),(d+a-b-c)*max(0.,u+v-1.))


def _cover(ground,row,step=.095):
    point = _transform(row)
    lo,hi = BOUNDS[row[0]]
    nx,ny = (max(2,ceil((hi[k]-lo[k])*row[-1][k]/step)) for k in (0,1))
    # Sample through the shoulder of the scan, above the trimmed underside.
    shoulder = .046
    for i in range(nx+1):
        for j in range(ny+1):
            x,y,z = point(lo[0]+(hi[0]-lo[0])*i/nx,lo[1]+(hi[1]-lo[1])*j/ny,shoulder)
            yield _lower(ground,x,y)-z


def _site(t,record=None):
    [site] = [s for s in basin.hydrology()["falls"] if s["name"]=="Seven Veils"]
    px,py,level = site["pool"]
    lx,ly,h = site["lip"]
    if dist((px,py),(144.,-17.5))>.2 or dist((lx,ly),(149.,-18.))>.2:
        raise ValueError("Re-survey the talus after moving Seven Veils")
    if abs(t.water(px,py)[1]-level)>.12 or h-level<10.:
        raise ValueError("Survey does not match the receiving pool at Seven Veils")
    return recorded_site(site,record)


def placements(t,*,record=None):
    """Produce strata rows for a distinct, solid, WaterTerrain-tagged batch."""
    site = _site(t,record)
    lowest = site["pool"][2]+suspension.LOW
    layers = LAYERS
    if site.get("entrainment"):
        layers = (LAYERS[0],*SHOULDERS,*LAYERS[2:],TOE)
    for layer in layers:
        key,x,y,yaw,pitch,roll,scale = layer
        raw = (key,(x,y,0.),yaw,pitch,roll,scale)
        seat = min(_cover(t.ground,raw))-.108
        z = seat if layer in SHOULDERS else min(seat, lowest-.125-_box(raw)[2][1])
        yield key,(x,y,z),yaw,pitch,roll,scale


def _water_limits(site):
    lp,pp = site["lip"],site["pool"]
    k = dist(lp[:2],pp[:2])
    co,si = (pp[0]-lp[0])/k,(pp[1]-lp[1])/k
    fall = spill.Fall.from_site(site)
    def world(p):
        return lp[0]+co*p[0]-si*p[1],lp[1]+si*p[0]+co*p[1]
    # Check all streams from edge to edge, including the fine drops.
    hits = [world(fall.vertex(jet,i*.025,fall.flight)[0])
            for jet in spill.jets(fall.seed) for i in range(41)]
    air = []
    def add_air(nx,ny,point):
        p,n,_,_ = point(.5,.5)
        x,y = world(p)
        dx,dy = (co*n[0]-si*n[1])*.64,(si*n[0]+co*n[1])*.64
        air.append(((x+min(0.,dx)-.18,x+max(0.,dx)+.18),
                    (y+min(0.,dy)-.18,y+max(0.,dy)+.18)))
    fall.air(add_air)
    # A rectangle wider than the capsule follows the last six metres
    # of the central lane. Its upstream end reaches beyond the pool mark.
    lane = ((pp[0]-5.5,pp[0]+.55),(pp[1]-1.32,pp[1]+1.32))
    return hits,air,lane


def _swept_sheets(site,height):
    """Enclose both triangles of each lower quad for the whole motion cycle."""
    lip,pool = site["lip"],site["pool"]
    k = dist(lip[:2],pool[:2])
    co,si = ((a-b)/k for a,b in zip(pool[:2],lip[:2]))
    def world(p):
        return lip[0]+co*p[0]-si*p[1],lip[1]+si*p[0]+co*p[1],lip[2]+p[2]
    # MOTION uses a 1.4 multiplier and an x swing of at most 1.38.
    # Enclose world-axis motion in metres, including the full gauge offset.
    limits = ((.17,.17),(.112,.112),(.045-suspension.LOW,.045+suspension.HIGH))
    quads = []
    def sheet(nx,ny,point):
        previous = []
        for j in range(ny+1):
            line = [world(point(i/nx,j/ny)[0]) for i in range(nx+1)]
            if previous and min(p[2] for p in line+previous) < height+limits[2][0]:
                for i in range(nx):
                    quad = previous[i],previous[i+1],line[i],line[i+1]
                    quads.append(tuple((min(v)-lo,max(v)+hi)
                                       for v,(lo,hi) in zip(zip(*quad),limits)))
            previous = line
    spill.Fall.from_site(site).sheets(sheet)
    return quads


def _distance(a,b):
    # All XY projections use enclosing, axis-aligned bounds. Their distance
    # is a lower bound on the actual mesh clearance, even for an oblique slab.
    return hypot(*(max(0.,p-v,u-q) for (p,q),(u,v) in zip(a,b)))


def survey(t,rows=None,*,record=None):
    """Report vertical and horizontal margins using every rotated scan corner."""
    site = _site(t,record)
    hits,air,lane = _water_limits(site)
    rows = list(placements(t,record=record) if rows is None else rows)
    if not rows or len(set(rows))!=len(rows):
        raise ValueError("Missing or repeated wet-scarp placements")
    lowest = site["pool"][2]+suspension.LOW
    boxes = [_box(row) for row in rows]
    covers = [z for r in rows for z in _cover(t.ground,r,.046)]
    shoulders = {layer[:3] for layer in SHOULDERS} if site.get("entrainment") else set()
    ribs = [b for r,b in zip(rows,boxes) if (r[0],*r[1][:2]) in shoulders]
    if len(ribs)!=len(shoulders):
        raise ValueError("Missing or repeated waterline shoulder")
    wet = lowest-max(b[2][1] for b in boxes if b not in ribs)
    jets = min(_distance(b,((x,x),(y,y))) for b in boxes for x,y in hits)
    bubbles = min(_distance(b,volume) for b in boxes for volume in air)
    route = min(_distance(b,lane) for b in boxes)
    margins = dict(base=min(covers),surface=wet,jets=jets,bubbles=bubbles,lane=route)
    extras = {}
    if ribs:
        sheets = _swept_sheets(site,max(b[2][1] for b in boxes))
        margins["sheets"] = min(_distance(b,q) for b in boxes for q in sheets)
        margins["shoulder"] = min(b[2][1]-lowest for b in ribs)
        extras = dict(entrainment=True,swept_quads=len(sheets),shoulders=len(ribs))
    if any(v<.05 for v in margins.values()):
        raise ValueError(f"Re-seat the wet scarp {margins}")
    return dict(**extras,instances=len(rows),groups=len({r[0] for r in rows}),
                contacts=len(covers),landings=len(hits),bubbles=len(air),
                clearance_m={k:round(v,4) for k,v in margins.items()},
                lane=lane,bounds_m=[[round(min(b[i][0] for b in boxes),4),
                                     round(max(b[i][1] for b in boxes),4)] for i in range(3)])


def inspect(world,t):
    """Match the reopened WaterTerrain instances with the surveyed transforms."""
    import unreal as u
    import strata
    rows = list(placements(t))
    records = {key:[] for key in sorted({r[0] for r in rows})}
    for r in rows:
        records[r[0]].append(r)
    worst = 0.
    for actor in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        tags = [str(n)[len(TAG):] for n in actor.tags if str(n).startswith(TAG)]
        if not tags:
            continue
        [key] = tags
        if key not in records:
            raise ValueError(f"Unknown or duplicate wet scarp {key}")
        group_rows = records.pop(key)
        [g] = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        path = g.static_mesh.get_path_name().partition(".")[0]
        if (not actor.actor_has_tag("ValeWaterTerrain") or not actor.actor_has_tag("Vale.Generated.Strata")
                or not g.is_collision_enabled() or path!=strata.package(key)
                or g.get_instance_count()!=len(group_rows)):
            raise ValueError(f"Unexpected wet-scarp group settings for {key}")
        bb = g.static_mesh.get_bounding_box()
        for v,ref in zip((bb.min,bb.max),BOUNDS[key]):
            if dist((v*.01).to_tuple(),ref)>.001:
                raise ValueError(f"Source scan bounds changed for {key}")
        for i in range(g.get_instance_count()):
            tf = g.get_instance_transform(i,True)
            origin = (tf.translation*.01).to_tuple()
            r = min(group_rows,key=lambda q:dist(q[1],origin))
            group_rows.remove(r)
            for local,expected in zip(product(*zip(*BOUNDS[key])),_corners(r)):
                actual = u.MathLibrary.transform_location(tf,u.Vector(*local)*100.)
                worst = max(worst,dist((actual*.01).to_tuple(),expected))
    if records or worst>.003:
        raise ValueError(f"Wet-scarp instance mismatch {list(records)}, error {worst:.4f} m")
    return dict(survey(t,rows),worst_corner_mm=round(worst*1000.,3))


def measure(t,grid,lift=0.,*,record=None):
    """Measure exposed registered relief and usable water over the swim lane.

    A sample counts only if it lies within a rotated scan box and is higher
    than either possible Landscape interpolation by at least 10 cm. Overlap
    with other registered rocks is possible. Compare to the unbraced capture
    to distinguish new relief from an existing outcrop.
    """
    plan = list(placements(t,record=record))
    bounds = survey(t,plan,record=record)
    if record is not None:
        for key in ("instances","groups","contacts","landings","bubbles","bounds_m","clearance_m",
                    "entrainment","swept_quads","shoulders"):
            if bounds.get(key) != record.get(key):
                raise ValueError(f"Wet-scarp survey differs from reopened {key}")
    def cells(xlim,ylim):
        left,top = grid.texel(xlim[0],ylim[0])
        right,bottom = grid.texel(xlim[1],ylim[1])
        for j in range(top,bottom+1):
            for i in range(left,right+1):
                x,y = grid.world(i,j)
                if xlim[0] <= x <= xlim[1] and ylim[0] <= y <= ylim[1]:
                    _,_,h,z,encoded = grid.at(i,j)
                    yield x,y,z,h-z if encoded>0. else None
    def in_scan(row,p):
        key,q,yaw,pitch,roll,scale = row
        d = tuple(u-v for u,v in zip(p,q))
        for axis,k,(a,b) in zip(basis(yaw,pitch,roll),scale,zip(*BOUNDS[key])):
            value = sum(u*v for u,v in zip(d,axis))
            if value < a*k-.065 or value > b*k+.065:
                return False
        return True
    lane = list(cells(*bounds["lane"]))
    minimum = min(depth if depth is not None else -1. for x,y,z,depth in lane)
    supported = []
    relief = []
    plane = _site(t,record)["pool"][2]+lift
    for x,y,z,depth in cells(*bounds["bounds_m"][:2]):
        # A steep quad can have a large difference between diagonals.
        # Negating its corners lets us reuse the lower envelope for the upper.
        high = -_lower(lambda i,j:-t.ground(i,j),x,y)
        if z-high>.10 and any(in_scan(r,(x,y,z)) for r in plan):
            supported.append((z-high,depth))
            relief.append(z-plane)
    wet = [d for _,d in supported if d is not None and d>0.]
    contacts = {}
    if bounds.get("entrainment"):
        # Compare with the local pool gauge even when WaterInfo masks the
        # tops of the rocks. Keep encoded-water counts separate below.
        contacts = dict(above_pool_texels=sum(z>0. for z in relief),
                        highest_over_pool_m=round(max(relief),4) if relief else None,
                        waterline_texels=sum(abs(z)<=.12 for z in relief))
    return dict(**contacts,lift_m=lift,lane_texels=len(lane),lane_depth_m=round(minimum,4),
                relief_texels=len(supported),submerged=len(wet),
                relief_above_landscape_m=round(max((h for h,_ in supported),default=0.),4),
                min_wet_depth_m=round(min(wet),4) if wet else None)
