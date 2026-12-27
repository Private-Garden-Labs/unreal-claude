"""Audit shared river and lake transitions on the rendered WaterInfo surface.

Starting at the deepest wet pixel of each actual lake contour, reach
the same terminal pixels as check_waterinfo.wet_path. A flood visits the
deepest available edge neighbour first, so each newly reached mouth has
a lower bound on supported water depth all the way to the common basin.
Measurements describe static connectivity, not transported volume.
"""

from array import array
from heapq import heappop, heappush
from math import ceil, isfinite

from .check_waterinfo import station_gate
from .field import HydroField


def spans(grid,ring):
    """Yield (row, first column, exclusive end) at polygon pixel centres."""
    x0,y0 = grid.world(0,0)
    # Opposite sides of each half-open interval never double-count a vertex.
    edges = list(zip(ring,ring[1:]+ring[:1]))
    a = max(0,ceil((min(p[1] for p in ring)-y0)/grid.dy))
    b = min(grid.height,ceil((max(p[1] for p in ring)-y0)/grid.dy))
    for j in range(a,b):
        y = grid.world(0,j)[1]
        cut = sorted(p[0]+(y-p[1])*(q[0]-p[0])/(q[1]-p[1])
                     for p,q in edges if (p[1]>y)!=(q[1]>y))
        if len(cut)%2:
            raise ValueError(f"Unpaired ring edge at {y}")
        for lo,hi in zip(cut[::2],cut[1::2]):
            i0 = max(0,ceil((lo-x0)/grid.dx))
            i1 = min(grid.width,ceil((hi-x0)/grid.dx))
            if i0 < i1:
                yield j,i0,i1


def lake(grid,ring,level,gates,*,minimum=.08,tolerance=.12):
    """Prove which wet mouth pixels can reach a common lake interior."""
    if not isfinite(minimum) or minimum<0. or not isfinite(tolerance) or tolerance<0.:
        raise ValueError("Nonnegative finite minimum and tolerance required")
    rows = list(spans(grid,ring))
    if not rows:
        raise ValueError("Lake lies outside the capture")
    left = min(r[1] for r in rows)-1
    top = rows[0][0]-1
    stride = max(r[2] for r in rows)-left+1
    n = stride*(rows[-1][0]-top+2)
    depth = array("d",[0.])*n
    peak = source = wet = 0
    for j,start,end in rows:
        offset = (j-top)*stride-left
        for i in range(start,end):
            _,_,h,z,encoded = grid.at(i,j)
            if encoded > 0. and abs(h-level) <= tolerance and h>z and h-z>=minimum:
                wet += 1
                depth[offset+i] = h-z
                if h-z>peak:
                    peak,source = h-z,offset+i
    # Keep one positive lower bound for each visited cell. Stop when every
    # accessible wet pixel is reached to expose isolated pools and islands.
    reached = array("d",[0.])*n
    frontier = []
    def visit(k):
        if depth[k]:
            heappush(frontier,(-depth[k],k))
            depth[k] = 0.
    if wet:
        visit(source)
    limit,count = peak,0
    while frontier:
        negative,k = heappop(frontier)
        count += 1
        limit = min(limit,-negative)
        reached[k] = limit
        visit(k-stride)
        visit(k+stride)
        visit(k-1)
        visit(k+1)
    results = []
    for kind,name,row,neighbour in gates:
        samples = []
        expected = 0
        for i,j in station_gate(grid,row,neighbour):
            _,_,h,z,encoded = grid.at(i,j)
            if encoded<=0. or h<=z or h-z<minimum:
                continue
            expected += 1
            if left < i < left+stride-1 and top < j <= rows[-1][0]:
                d = reached[(j-top)*stride+i-left]
                if d>0.:
                    samples.append(d)
        results.append(dict(kind=kind,river=name,xy=row[:2],wet=expected,linked=len(samples),
                            all_linked=expected>0 and expected==len(samples),
                            best_depth_m=max(samples,default=None),least_depth_m=min(samples,default=None)))
    return dict(level_m=level,wet_texels=wet,reached_texels=count,
                anchor_xy=grid.world(left+source%stride,top+source//stride) if wet else None,
                depth_m=peak,mouths=results)


def measure(grid,field,lift=0.,*,minimum=.08,expected=()):
    """Infer a mouth when a surveyed river end is inside a lake contour."""
    lakes = {}
    coverage = dict(lakes=0,mouths=0,connected=0,wet_gate_pixels=0,linked_gate_pixels=0)
    findings = []
    linked = set()
    rivers = field.stations["rivers"]
    for key,(level,ring) in sorted(field.stations["lakes"].items()):
        shore = HydroField({}, {key:(level,ring)})
        gates = []
        for name,rows in sorted(rivers.items()):
            for role,index,near in (("inlet",-1,-2),("outlet",0,1)):
                row = rows[index]
                if shore(*row[:2])[0]>0.:
                    continue
                if abs(row[2]-level)>.12:
                    findings.append(f"{key} and {name} disagree on {role} level")
                gates.append((role,name,row,rows[near]))
        data = lake(grid,ring,level+lift,gates,minimum=minimum)
        lakes[key] = data
        coverage["lakes"] += 1
        if not data["reached_texels"]:
            findings.append(f"{key} has no water at the expected stage")
        for p in data["mouths"]:
            linked.add((key,p["kind"],p["river"]))
            coverage["mouths"] += 1
            coverage["connected"] += int(p["all_linked"])
            coverage["wet_gate_pixels"] += p["wet"]
            coverage["linked_gate_pixels"] += p["linked"]
            if not p["all_linked"]:
                findings.append(f"{key} {p['kind']} {p['river']} lacks a shared wet opening")
    for key,role,name in sorted(set(expected)-linked):
        findings.append(f"Missing {key} {role} {name} in the surveyed network")
    return dict(summary=coverage,lakes=lakes,findings=findings)
