"""Compare Epic's raw GPU WaterInfo heights with a measured spline survey.

Generate the .csv/.rgba16f pair with -ValeWaterAudit -ValeWaterPixels.
This tool reads a game capture without running Unreal, rendering images
or changing any project assets. Positive X increases along columns, positive
Y down the rows. Distances and decoded elevations below are in metres.
"""

import argparse
from collections import deque
import csv
import heapq
import json
import math
from pathlib import Path
from statistics import median
import struct

if __package__:
    from .field import HydroField
else:
    from field import HydroField


class WaterInfo:
    pixel = struct.Struct("<eeee")

    def __init__(self, path, max_flow=10.24):
        path = Path(path)
        if not math.isfinite(max_flow) or max_flow <= 0.:
            raise ValueError("Positive finite flow encoding range required")
        # UE 5.9 WaterUtils.cpp defines r.Water.MaxFlowVelocity in cm/s.
        self.max_flow = max_flow
        with path.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
            row = next(csv.DictReader(stream))
        self.width, self.height = int(row["width"]), int(row["height"])
        self.left = float(row["xmin_cm"]) * .01
        self.top = float(row["ymin_cm"]) * .01
        self.dx = (float(row["xmax_cm"]) * .01 - self.left) / self.width
        self.dy = (float(row["ymax_cm"]) * .01 - self.top) / self.height
        self.low = float(row["stage_min_cm"]) * .01
        self.high = float(row["stage_max_cm"]) * .01
        self.base = float(row["ground_min_cm"]) * .01
        self.data = path.with_suffix(".rgba16f").read_bytes()
        if len(self.data) != self.width * self.height * self.pixel.size or min(self.dx, self.dy) <= 0.:
            raise ValueError(f"{path} has inconsistent bounds or buffer size")

    def at(self, i, j):
        """Return flow RG, water and ground, matching WaterDataFunctions.ush."""
        if not (0 <= i < self.width and 0 <= j < self.height):
            raise IndexError((i, j))
        u, v, b, a = self.pixel.unpack_from(self.data, (j*self.width + i) * self.pixel.size)
        ground = self.base + (self.high-self.base) * a
        water = self.low + (self.high-self.low) * b if b > 0. else ground - 2.56
        return u, v, water, ground, b

    def world(self, i, j):
        return self.left+(i+.5)*self.dx, self.top+(j+.5)*self.dy

    def texel(self, x, y):
        return math.floor((x-self.left)/self.dx), math.floor((y-self.top)/self.dy)

    def velocity(self, u, v):
        """DecodeWaterInfoVelocity returns horizontal components, in m/s here.

        A neighbourhood without wet samples writes (0, 0), while still
        water writes (.5, .5). Keep missing velocity distinct from zero.
        """
        if not (math.isfinite(u) and math.isfinite(v)):
            raise ValueError("Nonfinite encoded water velocity")
        if u == v == 0.:
            return None
        return [(q - .5) * 2. * self.max_flow for q in (u, v)]

    def probe(self, x, y, field):
        i, j = self.texel(x, y)
        x, y = self.world(i, j)
        u, v, water, ground, b = self.at(i, j)
        bank, level = field(x, y)
        return dict(xy=[x, y], texel=[i, j], bank=bank, survey=level, surface=water,
                    ground=ground, depth=water-ground, velocity_rg=[u, v], normalized_b=b,
                    velocity_xy_m_s=self.velocity(u, v) if b > 0. and water > ground else None)


def regions(grid, points, step):
    remaining = set(points)
    offsets = [(step, 0), (-step, 0), (0, step), (0, -step)]
    result = []
    while remaining:
        frontier = [remaining.pop()]
        left, top = right, bottom = frontier[0]
        count = 0
        while frontier:
            i, j = frontier.pop()
            left, right, top, bottom = min(left, i), max(right, i), min(top, j), max(bottom, j)
            count += 1
            for dx, dy in offsets:
                q = i+dx, j+dy
                if q in remaining:
                    frontier.append(q)
                    remaining.remove(q)
        xy = (*grid.world(left, top), *grid.world(right, bottom))
        result.append(dict(bounds=[round(v, 3) for v in xy], samples=count,
                           area_m2=round(count*grid.dx*grid.dy*step*step, 2)))
    return sorted(result, key=lambda a: -a["samples"])


def transect(grid, field, x0, y0, x1, y1):
    """Measure exposed bank, rendered water depth and the largest bed step."""
    metres = math.hypot(x1-x0, y1-y0)
    if not metres:
        raise ValueError("A transect needs two distinct points")
    count = math.ceil(2*metres/min(grid.dx, grid.dy))
    line = []
    for k in range(count+1):
        x, y = x0+(x1-x0)*k/count, y0+(y1-y0)*k/count
        point = grid.probe(x, y, field)
        if line and point["texel"] == line[-1]["texel"]:
            continue
        if not all(math.isfinite(point[key]) for key in ("surface", "ground", "normalized_b")):
            raise ValueError(f"Nonfinite transect sample at {x:g}, {y:g}")
        line.append(point)
    if len(line) < 2:
        raise ValueError("Transect fits inside a single pixel")
    wet = [p for p in line if p["normalized_b"] > 0. and p["depth"] > 0.]
    largest = max(zip(line, line[1:]), key=lambda pair: abs(pair[1]["ground"] - pair[0]["ground"]))
    a, b = largest
    change = b["ground"] - a["ground"]
    return dict(start=[x0, y0], end=[x1, y1], length_m=metres, texels=len(line), wet=len(wet),
                missing=sum(p["normalized_b"] <= 0. for p in line),
                maximum_depth_m=max((p["depth"] for p in wet), default=None),
                steepest_step_m=change, step_grade=change/math.dist(a["xy"], b["xy"]),
                from_point=a, to_point=b)


def error_summary(values):
    if not values:
        return None
    ordered = sorted(values)
    return dict(median=median(ordered), p95=ordered[math.ceil(.95 * len(values)) - 1], maximum=ordered[-1])


def bottleneck(grid, wet, stride, i0, j0, starts, ends):
    """Find the greatest signed depth maintained along a masked path.

    Start at every inlet pixel. Always enter the deepest available neighbour.
    Before the first visit to an outlet, each new minimum is a cut that no
    deeper path could have crossed. The shallowest such cut is a useful
    place to inspect a stone or a narrow wet channel during a dry season.
    """
    available = wet.copy()
    targets = set(ends)
    frontier = []

    def offer(index):
        if available[index]:
            available[index] = 0
            i,j = i0+index%stride-1, j0+index//stride-1
            _,_,water,ground,_ = grid.at(i,j)
            heapq.heappush(frontier, (ground-water,index))

    for index in starts:
        offer(index)
    shallow, limit = None, math.inf
    while frontier:
        negative,index = heapq.heappop(frontier)
        if -negative < limit:
            shallow,limit = index,-negative
        if index in targets:
            pixel = i0+shallow%stride-1, j0+shallow//stride-1
            return dict(depth_m=limit, xy=grid.world(*pixel), pixel=pixel)
        for neighbour in (index-1,index+1,index-stride,index+stride):
            offer(neighbour)
    return None


def station_gate(grid, row, neighbour):
    """Yield the shared river and lake aperture at an end station.

    The centre half of the section stays off the banks. A cap can fall
    between texel centres, so allow one projected pixel along the channel.
    """
    x,y = row[:2]
    dx,dy = neighbour[0]-x,neighbour[1]-y
    length = math.hypot(dx,dy)
    if length <= 1.e-6:
        raise ValueError(f"No channel direction at ({x}, {y})")
    dx,dy = dx/length,dy/length
    pixel = math.hypot(dx*grid.dx,dy*grid.dy)
    radius = max(.5*row[3],math.hypot(grid.dx,grid.dy)*.5)
    extent = radius+pixel
    a,b = grid.texel(x-extent,y-extent)
    c,d = grid.texel(x+extent,y+extent)
    for j in range(max(b,0),min(d+1,grid.height)):
        for i in range(max(a,0),min(c+1,grid.width)):
            wx,wy = grid.world(i,j)
            u,v = wx-x,wy-y
            if abs(u*dx + v*dy) < pixel and abs(u*dy - v*dx) <= radius:
                yield i,j


def wet_path(grid, stations, first, last, minimum, *, clearance=False):
    """Flood native depth texels inside one continuous run of river stations.

    Start and end inside the central half of the two end sections. Require
    shared edges between all neighbouring wet pixels, so touching corners
    do not join isolated pockets. This checks rendered depth connectivity.
    """
    rows = stations[first:last + 1]
    result = dict(first=first, last=last, connected=False, wet_pixels=0, reached_pixels=0,
                  start_pixels=0, end_pixels=0)
    if len(rows) < 2:
        return dict(result, reason="single station")
    field = HydroField({"Reach": rows}, {}, band=2., cell=2.)
    lo = [min(p[axis]-p[3] for p in rows) for axis in (0, 1)]
    hi = [max(p[axis]+p[3] for p in rows) for axis in (0, 1)]
    i0, j0 = [max(0, v) for v in grid.texel(*lo)]
    i1, j1 = grid.texel(*hi)
    i1, j1 = min(i1, grid.width-1), min(j1, grid.height-1)
    if i0 > i1 or j0 > j1:
        return dict(result, reason="outside capture")
    # One dry guard pixel around the raster allows constant neighbour offsets.
    stride = i1-i0+3
    wet = bytearray(stride * (j1-j0+3))
    surveyed = bytearray(len(wet)) if clearance else None
    for j in range(j0, j1+1):
        for i in range(i0, i1+1):
            x, y = grid.world(i, j)
            if field(x, y)[0] > 0.:
                continue
            _, _, water, ground, encoded = grid.at(i, j)
            if encoded > 0.:
                index = (j-j0+1)*stride+i-i0+1
                if surveyed is not None:
                    surveyed[index] = 1
                if water > ground and water-ground >= minimum:
                    wet[index] = 1
    result["wet_pixels"] = wet.count(1)

    def endpoint(row, neighbour, mask=wet):
        for i,j in station_gate(grid,row,neighbour):
            if i0 <= i <= i1 and j0 <= j <= j1:
                index = (j-j0+1)*stride+i-i0+1
                if mask[index]:
                    yield index

    frontier = deque(endpoint(rows[0], rows[1]))
    ends = list(endpoint(rows[-1], rows[-2]))
    result.update(start_pixels=len(frontier), end_pixels=len(ends))
    if clearance:
        result["bottleneck"] = bottleneck(grid,wet,stride,i0,j0,frontier,ends)
        if result["bottleneck"] is None:
            # Keep the requested minimum strict. Diagnose a failure using all
            # texels that actually encode a stage. A thin wet sheet has a
            # positive depth here, while a dry sill is zero or negative.
            result["below_minimum"] = bottleneck(
                grid, surveyed, stride, i0, j0, endpoint(rows[0],rows[1],surveyed),
                endpoint(rows[-1],rows[-2],surveyed))
    for index in frontier:
        wet[index] = 2
    while frontier:
        index = frontier.popleft()
        for neighbour in (index-1, index+1, index-stride, index+stride):
            if wet[neighbour] == 1:
                wet[neighbour] = 2
                frontier.append(neighbour)
    result["connected"] = any(wet[index] == 2 for index in ends)
    result["reached_pixels"] = wet.count(2)
    if not result["connected"] and result["reached_pixels"]:
        goal = rows[-1][:2]
        positions = (grid.world(i0+n%stride-1, j0+n//stride-1) for n, state in enumerate(wet) if state == 2)
        result["nearest_reached_xy"] = min(positions, key=lambda p: math.dist(p, goal))
    return result


def channels(grid, field, bounds=None, minimum=.08, columns=25, *, clearance=False):
    """Cross each surveyed river at right angles to distinguish boulders from dams.

    This tests the captured surface and terrain in the WaterInfo buffer.
    Bridges, cascades or a late-streaming mesh can affect individual points.
    The route inspection is independent of the width of the survey mask.
    """
    if columns < 3 or columns % 2 == 0 or not math.isfinite(minimum) or minimum < 0:
        raise ValueError("Use odd sample counts of three or more and a nonnegative minimum depth")
    if bounds and (bounds[2] <= bounds[0] or bounds[3] <= bounds[1]):
        raise ValueError("Invalid channel survey bounds")
    lakes, oceans = field.stations["lakes"], field.stations.get("oceans")
    shore = HydroField({}, lakes, oceans=oceans) if lakes or oceans else None
    result = {}
    for name, stations in field.stations["rivers"].items():
        counts = dict(stations=0, dry_centre=0, no_centre_data=0, blocked=0, missed_zone=0)
        flow = dict(wet=0, missing=0, still=0, still_in_lake_or_sea=0, moving=0, reversed=0, review=[])
        direction_errors, speed_errors = [], []
        runs = []
        shallow = []
        worst = None
        for index, row in enumerate(stations):
            x, y, level, half_width = row[:4]
            if bounds and not (bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]):
                continue
            if not runs or runs[-1][1] + 1 != index:
                runs.append([index, index])
            else:
                runs[-1][1] = index
            a, b = stations[max(0, index-1)], stations[min(len(stations)-1, index+1)]
            length = math.hypot(b[0]-a[0], b[1]-a[1])
            if length <= 1.e-6:
                raise ValueError(f"{name} has no tangent at station {index}")
            dx, dy = -(b[1]-a[1])/length, (b[0]-a[0])/length
            depths = []
            missed = False
            velocity = None
            for col in range(columns):
                offset = half_width * (2*col/(columns-1) - 1.)
                i, j = grid.texel(x + offset*dx, y + offset*dy)
                if not (0 <= i < grid.width and 0 <= j < grid.height):
                    missed = True
                    depths.append(None)
                    continue
                u, v, water, ground, encoded = grid.at(i, j)
                if not (math.isfinite(water) and math.isfinite(ground)):
                    raise ValueError(f"Nonfinite {name} station {index}, column {col}")
                depths.append(water-ground if encoded > 0 else None)
                if col == columns//2:
                    velocity = grid.velocity(u, v)
            counts["stations"] += 1
            counts["missed_zone"] += int(missed)
            centre = depths[columns//2]
            counts["no_centre_data"] += int(centre is None)
            counts["dry_centre"] += int(centre is not None and centre <= 0.)
            if centre is not None and centre > 0. and centre >= minimum:
                flow["wet"] += 1
                if velocity is None:
                    flow["missing"] += 1
                    flow["review"].append(dict(index=index, xy=[x, y], reason="missing velocity"))
                elif math.hypot(*velocity) < .02:
                    flow["still"] += 1
                    if shore and shore(x, y)[0] <= 0.:
                        flow["still_in_lake_or_sea"] += 1
                    elif len(row) >= 5 and row[4] >= .02:
                        flow["review"].append(dict(index=index, xy=[x, y], reason="still centre"))
                else:
                    speed = math.hypot(*velocity)
                    # (dy, -dx) is the central difference downstream tangent.
                    dot = (velocity[0]*dy - velocity[1]*dx) / speed
                    angle = math.degrees(math.acos(max(-1., min(1., dot))))
                    direction_errors.append(angle)
                    if len(row) >= 5:
                        speed_errors.append(abs(speed - row[4]))
                    flow["moving"] += 1
                    flow["reversed"] += int(dot < 0.)
                    if angle > 30.:
                        flow["review"].append(dict(index=index, xy=[x, y], direction_error_deg=angle))
            best = max((d for d in depths if d is not None), default=None)
            sample = dict(index=index, xy=[round(x, 3), round(y, 3)], stage_m=level,
                          width_m=2*half_width, best_depth_m=best)
            if worst is None or (worst["best_depth_m"] is not None and
                                 (best is None or best < worst["best_depth_m"])):
                worst = sample
            if best is None or best < minimum:
                counts["blocked"] += 1
                shallow.append(sample)
        flow["direction_error_deg"] = error_summary(direction_errors)
        flow["speed_error_m_s"] = error_summary(speed_errors)
        paths = [wet_path(grid, stations, first, last, minimum, clearance=clearance) for first, last in runs]
        result[name] = dict(counts, shallowest=worst, review=shallow, flow=flow, wet_paths=paths)
    return dict(columns=columns, minimum_m=minimum, max_flow_m_s=grid.max_flow, bounds=bounds, reaches=result)


def inspect(grid, field, step=3, margin=2., lift=0., tolerance=.32):
    """Scan wetted interiors only. A dry island or a rock can be intentional."""
    if step < 1 or margin < 0. or tolerance < 0.:
        raise ValueError("Invalid sample stride, interior margin or tolerance")
    masks = {kind: set() for kind in ("missing", "low", "high", "ground", "nonfinite")}
    count = 0
    for j in range(0, grid.height, step):
        for i in range(0, grid.width, step):
            bank, survey = field(*grid.world(i, j))
            if bank > -margin:
                continue
            count += 1
            u, v, water, ground, b = grid.at(i, j)
            if not all(map(math.isfinite, (u, v, water, ground, b))):
                masks["nonfinite"].add((i, j))
            elif b <= 0.:
                masks["missing"].add((i, j))
            elif water < survey + lift - tolerance:
                masks["low"].add((i, j))
            elif water > survey + lift + tolerance:
                masks["high"].add((i, j))
            elif ground > water:
                masks["ground"].add((i, j))
    return dict(samples=count, pixel_m=(grid.dx, grid.dy), stride=step,
                totals={k: len(v) for k, v in masks.items()},
                largest={k: regions(grid, v, step)[:6] for k, v in masks.items() if v})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("survey", type=Path)
    parser.add_argument("--probe", nargs=2, action="append", type=float, default=[])
    parser.add_argument("--transect", nargs=4, action="append", type=float, default=[],
                        metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--channels", action="store_true", help="Check all sampled river cross sections")
    parser.add_argument("--clearance", action="store_true", help="Locate the shallowest point of the deepest wet path")
    parser.add_argument("--bounds", nargs=4, type=float, metavar=("XMIN", "YMIN", "XMAX", "YMAX"),
                        help="Limit channel checks to stations within these world metres")
    parser.add_argument("--minimum", type=float, default=.08, help="Minimum open channel depth in metres")
    parser.add_argument("--max-flow", type=float, default=10.24,
                        help="Value of r.Water.MaxFlowVelocity converted from cm/s to m/s")
    parser.add_argument("--local", action="store_true", help="Only probe points, transects and channels")
    parser.add_argument("--output", type=Path, help="Override the report path to keep the capture read-only")
    parser.add_argument("--step", type=int, default=3)
    parser.add_argument("--margin", type=float, default=2.)
    parser.add_argument("--lift", type=float, default=0.)
    args = parser.parse_args()
    grid = WaterInfo(args.capture, args.max_flow)
    field = HydroField.load(args.survey)
    if args.local and not (args.probe or args.transect or args.channels or args.clearance):
        parser.error("--local needs --probe, --transect, --channels or --clearance")
    result = {} if args.local else inspect(grid, field, args.step, args.margin, args.lift)
    result["probes"] = [grid.probe(x, y, field) for x, y in args.probe]
    result["transects"] = [transect(grid, field, *points) for points in args.transect]
    if args.channels or args.clearance:
        result["channels"] = channels(grid, field, args.bounds, args.minimum, clearance=args.clearance)
    output = json.dumps(result, indent=2)
    (args.output or args.capture.with_suffix(".audit.json")).write_text(output, encoding="utf-8")
    print(output)
