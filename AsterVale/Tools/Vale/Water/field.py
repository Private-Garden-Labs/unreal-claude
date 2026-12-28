"""Sparse, metre-space proximity adapter for PCG Biome and terrain masks.

The editor samples actual Water spline segments once. Habitat texels and PCG
points then query a small XY bin with no Unreal calls or third-party packages.
"""

from collections import namedtuple
import json
from math import floor, hypot
from pathlib import Path

Channel = namedtuple("Channel", "name stage width depth speed velocity bank")


def _segment(a, b):
    x, y, z, r = a[:4]
    dx, dy, dz, dr = (b[i] - a[i] for i in range(4))
    length = hypot(dx, dy)
    if length <= .0001:
        raise ValueError(f"Zero-length water segment at {a}")
    return x, y, z, r, dx, dy, dz, dr, 1. / (length * length)


def _bins(segments, scale, band):
    """Keep only edges which can win a nearest-distance test inside each cell."""
    cells = {}
    diagonal = scale * .707107
    for edge in segments:
        x, y, _z, r, dx, dy, _dz, dr, inv = edge
        pad = band + max(r, r + dr)
        err = diagonal * (1. + abs(dr) * inv ** .5)
        for iy in range(floor((min(y, y + dy) - pad) / scale), floor((max(y, y + dy) + pad) / scale) + 1):
            v = (iy + .5) * scale - y
            for ix in range(floor((min(x, x + dx) - pad) / scale), floor((max(x, x + dx) + pad) / scale) + 1):
                u = (ix + .5) * scale - x
                t = (u * dx + v * dy) * inv
                t = 0. if t < 0. else 1. if t > 1. else t
                d = hypot(u - dx * t, v - dy * t) - (r + dr * t)
                if d - err <= band:
                    cells.setdefault((ix, iy), []).append((d - err, d + err, edge))
    for cell, candidates in cells.items():
        limit = min(high for low, high, edge in candidates)
        cells[cell] = tuple(edge for low, high, edge in candidates if low <= limit)
    return cells


def _closest(x, y, edges, band, level):
    best = band
    for a, b, z, r, dx, dy, dz, dr, inv in edges:
        u, v = x - a, y - b
        t = (u * dx + v * dy) * inv
        t = 0. if t < 0. else 1. if t > 1. else t
        distance = hypot(u - t * dx, v - t * dy) - (r + dr * t)
        if distance < best:
            best, level = distance, z + dz * t
    return best, level


class HydroField:
    """Callable returning signed distance from water and local stage in metres.

    Negative distance indicates the wetted footprint. Farther than band metres,
    distances saturate and outside stages use the lowest survey level. This
    deliberately avoids a per-texel global nearest-neighbour search in uplands.
    """

    def __init__(self, rivers, lakes, *, oceans=None, band=56., cell=6.):
        if not (0 < cell <= band):
            raise ValueError("Expected 0 < cell <= band")
        self.band = float(band)
        self.cell = float(cell)
        self.segments = set()
        self.lakes = {}
        self._channels = None
        self.stations = {"rivers": rivers, "lakes": lakes}
        oceans = oceans or {}
        if oceans:
            self.stations["oceans"] = oceans
        levels = []
        streams = []
        for name, points in rivers.items():
            levels.extend(point[2] for point in points)
            for a, b in zip(points, points[1:]):
                streams.append(_segment(a, b))
                self.segments.add((name, tuple(a), tuple(b)))
        self.rivers = _bins(streams, cell, band)
        for name, coast in (*lakes.items(), *oceans.items()):
            level, contour = coast[:2]
            extent = coast[2] if len(coast) == 3 else None
            levels.append(level)
            polygon = [(x, y, level, 0.) for x, y in contour]
            edges, rows = [], {}
            for a, b in zip(polygon, polygon[1:] + polygon[:1]):
                self.segments.add((name, a, b))
                edges.append(_segment(a, b))
                if a[1] == b[1]:
                    continue
                low, high = (a, b) if a[1] < b[1] else (b, a)
                slope = (high[0] - low[0]) / (high[1] - low[1])
                for iy in range(floor(low[1] / cell), floor(high[1] / cell) + 1):
                    rows.setdefault(iy, []).append((low[0], low[1], high[1], slope))
            lake = level, _bins(edges, cell, band), rows, extent
            xx, yy = zip(*contour)
            left, bottom, right, top = extent or (min(xx)-band, min(yy)-band, max(xx)+band, max(yy)+band)
            if extent:
                # Resizing the WaterZone changes the ocean footprint too.
                self.segments.add((name, (left, bottom, level, 0.), (right, top, level, 0.)))
            for iy in range(floor(bottom / cell), floor(top / cell) + 1):
                for ix in range(floor(left / cell), floor(right / cell) + 1):
                    self.lakes.setdefault((ix, iy), []).append(lake)
        if not levels:
            raise ValueError("No Water spline samples found")
        self.dry = (self.band, min(levels))

    def __call__(self, x, y):
        cell = floor(x / self.cell), floor(y / self.cell)
        rivers = self.rivers.get(cell)
        lakes = self.lakes.get(cell)
        if not rivers and not lakes:
            return self.dry
        distance, stage = _closest(x, y, rivers, *self.dry) if rivers else self.dry
        if lakes:
            for level, edges, rows, extent in lakes:
                if extent and not (extent[0] <= x <= extent[2] and extent[1] <= y <= extent[3]):
                    continue
                shore, _ = _closest(x, y, edges.get(cell, ()), self.band, level)
                inside = False
                for bx, by, top, slope in rows.get(cell[1], ()):
                    if by <= y < top and x < bx + (y - by) * slope:
                        inside = not inside
                if inside != bool(extent):
                    shore = -shore
                if shore < distance:
                    distance, stage = shore, level
        return max(-self.band, distance), stage

    def channel(self, x, y):
        """Approximate the registered river current, or None off the river.

        The centreline is interpolated between native spline samples. Values
        use metres and seconds. Depth is nominal channel metadata. Subtract
        the actual Landscape elevation from stage for a habitat depth. This
        index is built only when needed and does not slow the raster pass.
        """
        if self._channels is None:
            index = {}
            for name, points in self.stations["rivers"].items():
                for i, (a, b) in enumerate(zip(points, points[1:])):
                    if min(len(a), len(b)) < 6:
                        continue
                    segment = _segment(a, b)
                    row = (name, segment, a[4], b[4]-a[4], a[5], b[5]-a[5], i == 0, i == len(points)-2)
                    r = max(a[3], b[3])
                    def cells(k):
                        return range(floor((min(a[k], b[k])-r)/self.cell), floor((max(a[k], b[k])+r)/self.cell)+1)
                    for j in cells(1):
                        for k in cells(0):
                            index.setdefault((k, j), []).append(row)
            self._channels = index

        best = {}
        cell = floor(x/self.cell), floor(y/self.cell)
        for row in self._channels.get(cell, ()):
            name, segment, speed, ds, depth, dd, first, last = row
            a, b, z, r, dx, dy, dz, dr, inv = segment
            raw = ((x-a)*dx+(y-b)*dy)*inv
            t = max(0., min(1., raw))
            distance = hypot(x-a-dx*t, y-b-dy*t)
            if name in best and distance >= best[name][0]:
                continue
            best[name] = (distance, None)
            radius = r+dr*t
            if distance > radius or (first and raw < -.01*inv**.5) or (last and raw > 1.+.01*inv**.5):
                continue
            magnitude = speed + ds*t
            factor = magnitude / hypot(dx, dy, dz)
            velocity = (factor*dx, factor*dy, factor*dz)
            sample = Channel(name, z+dz*t, 2.*radius, depth+dd*t, magnitude, velocity, distance-radius)
            best[name] = (distance, sample)
        return max((c for _, c in best.values() if c), key=lambda c: c.stage, default=None)

    def dump(self, path):
        """Store only sampled knots and index settings. Bins can be rebuilt in ordinary Python."""
        target = Path(path)
        target.parent.mkdir(exist_ok=True, parents=True)
        data = dict(format=1, band=self.band, cell=self.cell, **self.stations)
        target.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
                          encoding="utf-8")
        return target

    @classmethod
    def load(cls, path, *, band=None, cell=None):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("format") != 1:
            raise ValueError(f"Unknown water survey format in {path}")
        return cls(data["rivers"], data["lakes"], oceans=data.get("oceans"), band=data["band"] if band is None else band,
                   cell=data["cell"] if cell is None else cell)

    def changed_bounds(self, previous, margin=None):
        """Bounds of the old and new reaches plus habitat falloff, or None for an identical survey."""
        changed = self.segments ^ previous.segments
        if not changed:
            return None
        if margin is None:
            margin = max(self.band, previous.band)
        if margin < 0:
            raise ValueError("Invalid change margin")
        points = [p for _, a, b in changed for p in (a, b)]
        return (min(p[0] - p[3] for p in points) - margin,
                min(p[1] - p[3] for p in points) - margin,
                max(p[0] + p[3] for p in points) + margin,
                max(p[1] + p[3] for p in points) + margin)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Query a saved Epic Water survey in metres and seconds.")
    parser.add_argument("survey", type=Path)
    parser.add_argument("--point", nargs=2, type=float, action="append", required=True, metavar=("X", "Y"))
    args = parser.parse_args()
    field = HydroField.load(args.survey)
    results = []
    for x, y in args.point:
        distance, stage = field(x, y)
        channel = field.channel(x, y)
        results.append(dict(xy_m=[x, y], bank_m=distance, stage_m=stage,
                            channel=channel._asdict() if channel else None))
    print(json.dumps(results, indent=2, allow_nan=False))
