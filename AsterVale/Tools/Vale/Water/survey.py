"""Metric survey validation shared by Unreal authoring and offline regression checks."""

import hashlib
import json
import math
import re


SURFACES = {
    "River": ("River", "Torrent", "Spring", "Creek"),
    "Lake": ("Lake", "Marsh", "Pond", "Tarn"),
    "Ocean": ("Ocean", "Shelf"),
}


def key(name):
    """Names are used as persistent actor tags, never as engine object paths."""
    result = re.sub(r"[^a-zA-Z0-9]+", "_", str(name)).strip("_")
    if not result:
        raise ValueError(f"Empty water feature name {name!r}")
    return result


def digest(record):
    data = json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:16]


def _point(values, size, name):
    if len(values) != size or not all(math.isfinite(v) for v in values):
        raise ValueError(f"{name} requires {size} finite numbers per point, got {values!r}")
    return tuple(float(v) for v in values)


def _area2(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


def _intersects(a, b, c, d):
    """Include T junctions and collinear overlaps in shoreline validation."""
    for axis in (0, 1):
        if (max(a[axis], b[axis]) < min(c[axis], d[axis]) or
                max(c[axis], d[axis]) < min(a[axis], b[axis])):
            return False
    return (_area2(a, b, c) * _area2(a, b, d) <= 0. and
            _area2(c, d, a) * _area2(c, d, b) <= 0.)


def river_tangent(points, i):
    """Monotonic stage and finite horizontal span at every station, including the lip."""
    p = points[i]
    if i == 0:
        return tuple(v - u for u, v in zip(points[i][:3], points[i+1][:3]))
    if i == len(points) - 1:
        return tuple(v - u for u, v in zip(points[i-1][:3], points[i][:3]))
    a, b = points[i-1], points[i+1]
    x, y = (b[0] - a[0]) * .5, (b[1] - a[1]) * .5
    norm = math.hypot(x, y)
    if norm < .005:
        raise ValueError(f"River doubles back on itself at {p[:2]}")
    # Limit handles where the survey uses very different station spacing.
    # Z uses a monotone Hermite slope so a flat pool remains flat.
    scale = min(1., 1.35 * min(math.dist(a[:2], p[:2]), math.dist(p[:2], b[:2])) / norm)
    u, v = p[2] - a[2], b[2] - p[2]
    z = 2. * u * v / (u + v) if u * v > 0 else 0.
    return x * scale, y * scale, z


def normalize(kind, source):
    """Check all records before touching a level. Use CCW contours for lakes and coasts."""
    item = dict(source)
    name = item["name"]
    key(name)
    if kind == "Falls":
        lip = item["lip"] = _point(item["lip"], 3, name)
        pool = item["pool"] = _point(item["pool"], 3, name)
        width = item["width"]
        if not math.isfinite(width) or width <= 0 or pool[2] >= lip[2] or math.dist(lip[:2], pool[:2]) < .02:
            raise ValueError(f"{name} requires a positive width, drop and horizontal throw")
        return item
    if kind == "Float":
        item["location"] = _point(item["location"], 3, name)
        if not math.isfinite(item.setdefault("yaw", 0.)):
            raise ValueError(f"{name} requires a finite yaw")
        if not math.isfinite(item.get("release", .12)):
            raise ValueError(f"{name} requires a finite release height")
        return item
    if kind not in ("Lake", "River", "Ocean"):
        raise ValueError(kind)
    lake = kind != "River"
    if item.get("style", kind) not in SURFACES[kind]:
        raise ValueError(f"{name} has an incompatible {kind} surface")
    if kind == "Ocean":
        margin = item.setdefault("offshore", 256.)
        if not math.isfinite(margin) or margin < 32.:
            raise ValueError(f"{name} requires at least 32 metres of offshore coverage")
    if not math.isfinite(item.get("dilation", 2.4)) or item.get("dilation", 2.4) < 0:
        raise ValueError(f"{name} has invalid dilation")
    points = [_point(p, 2 if lake else 6, name) for p in item["points"]]
    if lake and len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < (3 if lake else 2):
        raise ValueError(f"{name} spline has too few control points")
    edges = list(zip(points, points[1:] + (points[:1] if lake else [])))
    if any(math.dist(a[:2], b[:2]) < .01 for a, b in edges):
        raise ValueError(f"{name} has a vertical or duplicate edge")
    if lake:
        if not math.isfinite(item["level"]) or not math.isfinite(item["depth"]) or item["depth"] <= 0:
            raise ValueError(f"{name} requires a finite level and positive depth")
        area = sum(_area2((0., 0.), a, b) for a, b in edges)
        if abs(area) < 1.e-4 or len(set(points)) != len(points):
            raise ValueError(f"{name} must be a simple shoreline")
        for i, (a, b) in enumerate(edges):
            for c, d in edges[i + 2:]:
                if d != a and _intersects(a, b, c, d):
                    raise ValueError(f"{name} shoreline crosses itself")
        if area < 0:
            points.reverse()
    else:
        if any(width <= 0 or depth <= 0 for x, y, z, width, depth, speed in points):
            raise ValueError(f"{name} must have positive full widths and depths")
        if any(b[2] > a[2] + .001 for a, b in edges) and not item.get("allow_backflow"):
            raise ValueError(f"{name} flows uphill. Order stations upstream to downstream")
        for i in range(len(points)):
            river_tangent(points, i)
    item["points"] = points
    return item


def prepare(rivers, lakes, falls=(), floats=(), ocean=None):
    records = {}
    seen = set()
    for kind, sources in (("River", rivers), ("Lake", lakes), ("Ocean", [ocean] if ocean else []),
                          ("Falls", falls), ("Float", floats)):
        for source in sources:
            item = normalize(kind, source)
            ident = f"{kind}_{key(item['name'])}"
            if ident.lower() in seen:
                raise ValueError(f"Water feature name collision {ident}")
            seen.add(ident.lower())
            records[ident] = (kind, item)
    if not rivers and not lakes and not ocean:
        raise ValueError("A water region needs at least one body")
    return records


def zone_plan(records):
    """Size a single shared WaterInfo target using power-of-two dimensions and an inlet margin."""
    bounds = []
    levels = []
    for kind, item in records.values():
        if kind == "River":
            for x, y, z, width, depth, speed in item["points"]:
                bounds.extend(((x - width / 2, y - width / 2), (x + width / 2, y + width / 2)))
                levels.append(z)
        elif kind in ("Lake", "Ocean"):
            bounds.extend(item["points"])
            levels.append(item["level"])
            if kind == "Ocean":
                # The ocean fills the exterior of this closed island contour.
                # Leave room for the visible shelf and its collision volume.
                pad = item["offshore"]
                for x, y in item["points"]:
                    bounds.extend(((x-pad, y-pad), (x+pad, y+pad)))
    lo, hi = [tuple(f(axis) for axis in zip(*bounds)) for f in (min, max)]
    tile = 8.
    center = tuple(round((a + b) / (tile * 2)) * tile for a, b in zip(lo, hi))
    extent = tuple(math.ceil((b - a + 96) / (2 * tile)) * (2 * tile) for a, b in zip(lo, hi))
    # Aim for 30 cm pixels. Limit memory on larger surveys (RGBA16F, up to 128 MiB).
    resolution = tuple(2 ** max(9, min(12, math.ceil(math.log2(length / .30)))) for length in extent)
    return {"location": (*center, (min(levels) + max(levels)) * .5),
            "extent": extent, "resolution": resolution, "tile": tile}
