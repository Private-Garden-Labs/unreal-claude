"""Evaluate the complete gauge and motion envelope for submerged details.

The default inputs are the native Aster station export and terrain. To also
check a real rendered WaterInfo surface, supply --capture path/to/WaterZone.csv.
Use --lift in metres if the capture was made away from the nominal datum.
Use --region and --session to check that the reopened editor scene and
the rendered camera run used these same meshes.
This runs in ordinary Python and never opens or changes an Unreal map.
"""

import argparse
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from landform import Terrain
import basin
from Water import check_river, spill, suspension, survey
from Water.check_waterinfo import WaterInfo
from Water.field import HydroField


def _placement(spec):
    lip, pool = spec["lip"], spec["pool"]
    dx, dy = pool[0]-lip[0], pool[1]-lip[1]
    span = math.hypot(dx, dy)
    return spill.Fall.from_site(spec), dx/span, dy/span


def check_apron(spec, grid, lift=0., start=.425):
    """Detect both kinds of unwanted WaterInfo dilation near a fall.

    WaterInfoMerge can replace an underlying pool sample with a point 64 cm
    below a rock cap. A neighbouring deep-water vertex can then form a
    vertical flash at the edge of that cap. Include masked cells here. The
    default inspection starts after 42.5% of the throw, at or just below
    the first lower station on the original reference falls. A narrow or
    short lower inlet can produce an inverse wall. Inspect the whole throw
    for 64 cm clamps where the actual bed is below the water plane.
    """
    drop, co, si = _placement(spec)
    if not 0. <= start < 1.:
        raise ValueError("Apron start must be a fraction of the throw")
    x, y, _ = spec["lip"]
    reach = math.hypot(drop.throw, .75*drop.width)
    a, b = grid.texel(x-reach, y-reach)
    c, d = grid.texel(x+reach, y+reach)
    nominal = spec["pool"][2] + lift
    n = 0
    raised = []
    submerged = []
    for i in range(a, c+1):
        for j in range(b, d+1):
            xx, yy = grid.world(i, j)
            along = co*(xx-x)+si*(yy-y)
            across = -si*(xx-x)+co*(yy-y)
            if not (0. <= along <= drop.throw and abs(across) <= .75*drop.width):
                continue
            _, _, water, ground, encoded = grid.at(i, j)
            clamped = encoded > 0. and abs(ground-water-.64) < .08
            if clamped and ground < nominal-.08:
                submerged.append((nominal-water, xx, yy))
            if along < start*drop.throw:
                continue
            n += 1
            if clamped and water > nominal+.5:
                raised.append((water-nominal, xx, yy))
    high = max(raised, default=(0., 0., 0.))
    low = max(submerged, default=(0., 0., 0.))
    return dict(texels=n, elevated_dilation=len(raised), highest_above_pool_m=round(high[0], 3),
                highest_xy=[round(q, 3) for q in high[1:]] if raised else None,
                submerged_dilation=len(submerged), lowest_below_pool_m=round(low[0], 3),
                lowest_xy=[round(q, 3) for q in low[1:]] if submerged else None)


def check_links(spec, grid, lift=0.):
    """Sample each stream where it overlaps the lip and enters the pool.

    The actual WaterInfo capture supplies the bed and both surface levels.
    Low and high stages project a uniform offset over this static terrain.
    The trajectories use the baked mesh before shader displacement.
    """
    fall, co, si = _placement(spec)
    x, y, z = spec["lip"]

    def support(jet, s, t):
        p, _, _, c = fall.vertex(jet, s, t)
        i, j = grid.texel(x+co*p[0]-si*p[1], y+si*p[0]+co*p[1])
        _, _, water, ground, encoded = grid.at(i, j)
        plane = water-lift
        hit = encoded > 0. and abs(plane-z-p[2]) <= .10
        return c[0], hit, plane-ground, z+p[2]-ground

    def wet(sample, stage):
        opacity, hit, depth, clearance = sample
        return opacity > .04 and hit and depth+stage >= .04 and clearance+stage >= .05

    reports = []
    for stage in dict.fromkeys((suspension.LOW, 0., suspension.HIGH)):
        report = dict(stage_m=stage, feeds=[], trials=0, linked=0,
                      hits_rock=0, misses=0, unfed=[])
        for index, jet in enumerate(spill.jets(fall.seed)):
            linked = rock = unsupported = 0
            for step in range(1, 20):
                s = step*.05
                source = (support(jet, s, fall.lead*j/12.) for j in range(12, 0, -1))
                if not any(wet(sample, stage) for sample in source):
                    continue
                landing = support(jet, s, fall.flight)
                if wet(landing, stage):
                    linked += 1
                elif landing[3]+stage <= .05:
                    rock += 1
                else:
                    unsupported += 1
            if not jet.fine:
                report["feeds"].append(linked)
            if not linked + rock:
                report["unfed"].append(index)
            report["trials"] += 19
            report["linked"] += linked
            report["hits_rock"] += rock
            report["misses"] += unsupported
        reports.append(report)
    return reports


def prove_air(spec, grid, lift=0.):
    """Prove that the rising air remains in the receiving channel.

    The centre follows its normal for at most 64 cm. The largest lateral
    phase displacement is 8.6*(1+.62) cm. Include the largest sprite radius
    of 2.7 cm plus a safety margin for packed normals. The resulting box
    covers all phases and the entire gauge range, including the reset.
    """
    lip = spec["lip"]
    fall, co, si = _placement(spec)
    bed, surface = float("inf"), float("inf")
    boxes = 0
    cells = set()

    def air(columns, rows, point):
        nonlocal bed, surface, boxes
        if (columns, rows) != (1, 1):
            raise RuntimeError("The submerged sprite geometry has changed")
        p, n, uv, _ = point(.5, .5)
        rise = .14 + .135*math.floor(uv[0]*.5)
        x, y = lip[0]+co*p[0]-si*p[1], lip[1]+si*p[0]+co*p[1]
        z = lip[2]+p[2]
        dx, dy = (co*n[0]-si*n[1])*.64, (si*n[0]+co*n[1])*.64
        a, b = grid.texel(x+min(0.,dx)-.18, y+min(0.,dy)-.18)
        c, d = grid.texel(x+max(0.,dx)+.18, y+max(0.,dy)+.18)
        boxes += 1
        for i in range(a, c+1):
            for j in range(b, d+1):
                _, _, water, ground, encoded = grid.at(i, j)
                bed = min(bed, z+suspension.LOW-ground-.026)
                surface = min(surface, water-lift-z-rise-.026)
                if encoded <= 0. or bed <= 0. or surface <= 0.:
                    raise ValueError(f"{spec['name']} bubble {boxes} crosses bed or surface near {i}, {j}")
                cells.add((i, j))

    fall.air(air)
    return dict(count=boxes, wet_texels=len(cells), min_gpu_bed_m=round(bed, 4),
                min_gpu_surface_m=round(surface, 4))


def prove_pressure(spec, grid, lift=0.):
    """Test where the impact mesh can carry the extra moving crests.

    The shader offsets Z alone. Include the whole XY box of any quad whose
    interpolated UVs can enter its support, with 1 cm for half-precision UV
    storage at V = -24. The footprint is the same at every wave phase.
    """
    drop, co, si = _placement(spec)
    nx, ny = spill.IMPACT_GRID
    x, y = spec["lip"][:2]
    centre, width, begin, end = spill.PRESSURE
    cells = set()
    quads = 0
    previous = []
    for j in range(ny+1):
        samples = []
        for i in range(nx+1):
            p, _, uv, _ = drop.impact(i/nx, j/ny)
            samples.append((uv[0], uv[1]+24., x+co*p[0]-si*p[1], y+si*p[0]+co*p[1]))
            if not (i and j):
                continue
            across, along, xx, yy = zip(previous[i-1], previous[i], samples[i-1], samples[i])
            if (max(across) < centre-width-.01 or min(across) > centre+width+.01
                    or max(along) < begin-.01 or min(along) > end+.01):
                continue
            quads += 1
            a, b = grid.texel(min(xx), min(yy))
            c, d = grid.texel(max(xx), max(yy))
            cells.update((u,v) for u in range(a,c+1) for v in range(b,d+1))
        previous = samples

    if not cells:
        raise ValueError(f"{spec['name']} has no impact coverage")
    bed, residual = math.inf, 0.
    for i, j in cells:
        _, _, water, ground, encoded = grid.at(i, j)
        bed = min(bed, water-lift+suspension.LOW-ground)
        residual = max(residual, abs(water-lift-spec["pool"][2]))
        if encoded <= 0. or bed < .08 or residual > .08:
            raise ValueError(f"{spec['name']} pressure arc loses water contact at {i}, {j}")
    return dict(quads=quads, wet_texels=len(cells), min_low_water_m=round(bed, 4),
                max_plane_error_m=round(residual, 4))


def compare_placements(placements, reopened, shots=None, *, spec=None):
    """Tie numerical placement proofs to saved actor references and gameplay."""
    for role, name in (("Silt_Packway", "Packway"), ("Silt_Fen", "Snipe")):
        expected = placements[name]
        found = reopened.get(name, {})
        mesh = check_river.DETAIL_MESHES[role] + expected["sha"]
        keys = ("sha", "count", "fibres", "within_arch")
        if (found.get("mesh") != mesh or found.get("triangles") != 2 * expected["count"]
                or any(found.get(key) != expected[key] for key in keys)):
            raise ValueError(f"{name} mesh or contents differ from the reopened region")
        if shots is not None and shots.get(role, {}).get("mesh") != mesh:
            raise ValueError(f"{name} mesh differs from the gameplay inspection")
    if shots is not None:
        fall = spill.Fall.from_site(spec or basin.hydrology()["falls"][0])
        parameters = fall.parameters()
        if shots.get("Silt_Air", {}).get("mesh") != "SM_Cascade_" + survey.digest(parameters):
            raise ValueError("The inspected fall differs from the current survey")


def proof(stations, capture=None, lift=0., *, region=None, session=None, pressure=False):
    if not suspension.LOW <= lift <= suspension.HIGH:
        raise ValueError("The capture offset must be inside the default gauge envelope")
    grid = WaterInfo(capture) if capture else None
    if pressure and not grid:
        raise ValueError("A pressure check requires the actual WaterInfo capture")
    field = HydroField.load(stations)
    t = Terrain(field)
    if session and not region:
        region = PROJECT/"Saved"/"Vale"/"Region.json"
    falls = basin.hydrology()["falls"]
    if region:
        reopened = json.loads(region.read_text(encoding="utf-8-sig"))
        # A previous build records the original scarp, or predates the
        # fitted scarp entirely. Audit the geometry present in that survey.
        from Water import talus
        falls = [talus.recorded_site(s, reopened.get("talus") or {}) for s in falls]
    result = dict(stations_sha256=sha256(stations.read_bytes()).hexdigest(),
                  gauge_m=[suspension.LOW, suspension.HIGH], wave_envelope_m=suspension.WAVES,
                  drift_each_side_m=[suspension.SIDE, suspension.SIDE, suspension.RISE],
                  cutoff_m=suspension.CUTOFF, placements={})
    if grid:
        result.update(capture_sha256=sha256(grid.data).hexdigest(),
                      capture_lift_m=lift, grid=[grid.width, grid.height])
        result["air"] = {s["name"]: prove_air(s, grid, lift) for s in falls}
        result["links"] = {s["name"]: check_links(s, grid, lift) for s in falls}
        result["apron"] = {s["name"]: check_apron(s, grid, lift) for s in falls}
        if pressure:
            result["pressure"] = {s["name"]: prove_pressure(s, grid, lift) for s in falls}
    for site in suspension.sites():
        particles, info = suspension.plan(site, field, t.ground)
        if (particles, info) != suspension.plan(site, field, t.ground):
            raise RuntimeError(f"Unstable geometry for {site.name}")
        info.update(origin=site.origin, yaw=site.yaw, triangles_visible=2*len(particles))
        if grid:
            info.update(suspension.check_capture(site, particles, grid, lift))
        if site.arch:
            info.update(suspension.check_masonry(site, particles))
        result["placements"][site.name] = info
    if region:
        if reopened.get("talus") and grid:
            contact = reopened["talus"]
            result["talus"] = dict(contact,capture=talus.measure(t,grid,lift,record=contact))
        shots = None
        if session:
            review = check_river.collect(session)
            if review["findings"]:
                raise ValueError(f"Gameplay inspection failed {review['findings']}")
            started = review["run"].get("started")
            if capture and started:
                first = datetime.fromisoformat(started.replace("Z", "+00:00")).timestamp()
                if min(capture.stat().st_mtime, capture.with_suffix(".rgba16f").stat().st_mtime) + 1 < first:
                    raise ValueError("WaterInfo readback predates the camera run")
            shots = review["gameplay"]
            result.update(session=session.name, camera_run=review["run"])
        compare_placements(result["placements"], reopened.get("suspension", {}), shots, spec=falls[0])
        result.update(region_sha256=sha256(region.read_bytes()).hexdigest())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stations", type=Path, default=PROJECT/"Saved"/"Vale"/"Aster.json")
    parser.add_argument("--capture", type=Path, help="WaterZone*.csv with matching .rgba16f")
    parser.add_argument("--region", type=Path, help="Match the reopened Region.json")
    parser.add_argument("--session", type=Path, help="Match a -ValeRiverCheck -ValeSiltCheck review directory")
    parser.add_argument("--pressure", action="store_true", help="test the full pressure wave footprint on WaterInfo")
    parser.add_argument("--lift", type=float, default=0.)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    text = json.dumps(proof(args.stations, args.capture, args.lift,
                            region=args.region, session=args.session, pressure=args.pressure), indent=2)
    if args.report:
        args.report.parent.mkdir(exist_ok=True, parents=True)
        args.report.write_text(text+"\n", encoding="utf-8")
    print(text)
