"""Short clover and plantain at the edges of surveyed tracks and cropped fields."""
from collections import defaultdict
from functools import lru_cache
from math import floor, hypot, isfinite

from .Botany import plants
from .habitat import saturate


def verges(region, paths, fields=(), *, pasture=False):
    """Return a region copy with continuous road and parcel edge distances.

    Paths use (half_width, stations, elevated) in metres. Stations may contain
    Z. Elevated bridge decks do not create roadside plants on the river bed.
    Field rows are (cx, cy, cos(yaw), sin(yaw), half_length, half_width) in
    the same coordinate system as the terrain parcel survey.
    """
    if pasture not in (False, True, "frayed"):
        raise ValueError("Expected pasture=False, True or 'frayed'")
    frayed = pasture == "frayed"
    paths_by_cell = defaultdict(list)
    fields_by_cell = defaultdict(list)

    def insert(grid, item, x0, y0, x1, y1):
        # Include the entire vegetation transition and the PCG filter footprint.
        for iy in range(floor((y0-6.)/8.), floor((y1+6.)/8.)+1):
            for ix in range(floor((x0-6.)/8.), floor((x1+6.)/8.)+1):
                grid[ix, iy].append(item)

    for radius, stations, elevated in paths:
        if not isfinite(radius) or radius <= 0. or len(stations) < 2:
            raise ValueError("A verge needs a positive path radius and two stations")
        if elevated:
            continue
        for start, end in zip(stations, stations[1:]):
            x, y = start[:2]
            x1, y1 = end[:2]
            dx, dy = x1-x, y1-y
            length_sq = dx*dx+dy*dy
            if not isfinite(length_sq) or length_sq <= 1.e-10:
                raise ValueError("A verge segment needs distinct finite stations")
            segment = x, y, dx, dy, 1./length_sq, radius
            insert(paths_by_cell, segment, min(x, x1)-radius, min(y, y1)-radius,
                   max(x, x1)+radius, max(y, y1)+radius)

    for row in fields:
        x, y, c, s, a, b = row
        if not all(map(isfinite, row)) or min(a, b) <= 0. or abs(c*c+s*s-1.) > 1.e-5:
            raise ValueError("Invalid parcel size or orientation")
        dx, dy = abs(a*c)+abs(b*s), abs(a*s)+abs(b*c)
        insert(fields_by_cell, tuple(row), x-dx, y-dy, x+dx, y+dy)

    if not (paths_by_cell or fields_by_cell or frayed):
        return dict(region)

    @lru_cache(maxsize=2)
    def survey(x, y):
        # A mask sample asks for both the clearance and the ribbon profile.
        # Retain just the last pair of queries, avoiding a region-sized cache.
        cell = floor(x/8.), floor(y/8.)
        road = field = 1.e6
        for ax, ay, dx, dy, inverse, radius in paths_by_cell.get(cell, ()):
            u, v = x-ax, y-ay
            t = saturate((u*dx+v*dy)*inverse)
            road = min(road, hypot(u-t*dx, v-t*dy)-radius)
        for cx, cy, c, s, a, b in fields_by_cell.get(cell, ()):
            u, v = x-cx, y-cy
            p, q = abs(u*c+v*s)-a, abs(v*c-u*s)-b
            field = min(field, hypot(p, q) if min(p, q) > 0. else max(p, q))
        return road, field

    previous = region.get("clearance")
    marked_crop = callable(region.get("crop"))

    def clearance(x, y):
        road, field = survey(x, y)
        # A supplied crop mask controls its interior, including any succession
        # after cultivation ends. Do not turn the crop itself into a permanent
        # exclusion against the crops that the user is about to plant.
        open_space = road if marked_crop else min(road, field)
        return min(open_space, previous(x, y)) if previous else open_space

    palette = dict(region["palette"])
    palette.setdefault("verge", plants.roadside())
    if not pasture:
        return dict(region, margins=survey, clearance=clearance, palette=palette)

    from .Botany import sward
    soil_gap = region.get("herb_space", previous)

    def herb_space(x, y):
        track, plot = survey(x, y)
        gap = soil_gap(x, y) if soil_gap else 1.e6
        # Terrain grading includes a separate 25 cm margin for obstructions.
        # Replace that margin only where the actual track explains the survey.
        # The footprint will include the whole plant and its wind allowance.
        if soil_gap and "herb_space" in region and 0. < gap < 2. and abs(track-gap-.25) < .09:
            gap = track
        return min(gap, track, plot)

    def tangent(x, y):
        cell = floor(x/8.), floor(y/8.)
        d = 1.e6
        axis = (1., 0.)
        for ax, ay, dx, dy, inverse, radius in paths_by_cell.get(cell, ()):
            u, v = x-ax, y-ay
            k = saturate((u*dx+v*dy)*inverse)
            gap = hypot(u-k*dx, v-k*dy)-radius
            if gap < d:
                d = gap
                axis = dx*inverse**.5, dy*inverse**.5
        for cx, cy, c, s, a, b in fields_by_cell.get(cell, ()):
            u, v = x-cx, y-cy
            i, j = abs(u*c+v*s)-a, abs(v*c-u*s)-b
            gap = hypot(i, j) if min(i, j) > 0. else max(i, j)
            if gap < d:
                d = gap
                axis = (-s, c) if i > j else (c, s)
        return axis

    def strip(x, y, scale, normal=(0., 0.)):
        """Fit both strip ends on dry shoulders, shortening at sharp corners."""
        tx, ty = tangent(x, y)
        center = herb_space(x, y)
        tilt = sward.HEIGHT*abs(ty*normal[0]-tx*normal[1])*scale
        for length in (1., .57):
            step = (sward.HALF_LENGTH-.08)*length*scale+.08
            gap = min(center, *(herb_space(x+tx*k*step, y+ty*k*step) for k in (-1., -.5, .5, 1.)))-tilt
            if gap > sward.HALF_WIDTH*max(1., scale):
                return tx, ty, length, gap
        return tx, ty, 0., 0.

    palette.update(sward.palette(frayed))
    density = dict(region.get("density", {}))
    density.update(grass=density.get("grass", 1.)*.67, verge=density.get("verge", 1.)*(1.09 if frayed else .82))
    result = dict(region, margins=survey, clearance=clearance, structural_space=previous,
                  palette=palette, density=density, pasture_clearance=herb_space, pasture_strip=strip)
    if frayed:
        from .Botany import edges
        result["pasture_shape"] = edges.shape(region, survey, tangent, herb_space)
    return result
