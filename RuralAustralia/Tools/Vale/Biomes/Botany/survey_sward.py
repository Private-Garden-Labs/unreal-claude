"""Compare Aster grass budgets and approximate walking-height cover offline.

The mask integral is a relative candidate budget. The seeded local probes below
use a common random sequence, exact road masks and actual plant vertices. They
are a design check, not an Unreal render, gameplay FPS or a final PCG count.
"""
from functools import lru_cache
import json
import math
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import habitat, support, woodland
from Biomes.Botany import plants, specimens, sward
from Biomes.Dreams import palette as ed
from landform import Terrain
import basin

RATE = {"grass": .91, "verge": 6.6}
SCALE = {"grass": (.66, 1.25), "verge": (.79, 1.25)}


@lru_cache(maxsize=36)
def geometry(mesh, lod):
    leaf = mesh.rsplit("/SM_Vale_", 1)[1]
    return sward.model(leaf, lod) if leaf in sward.ALL else specimens.model(*leaf.split("_"), lod)


@lru_cache(maxsize=12)
def samples(mesh):
    # One upper vertex per 2 cm square keeps detailed seed heads from
    # dominating the count. The coordinate system is the plant's local plane.
    points = {}
    for x, y, z in geometry(mesh, 0).positions:
        if z > 5.:
            cell = int(x//2), int(y//2)
            if cell not in points or points[cell][2] < z:
                points[cell] = (x*.01, y*.01, z)
    return tuple(points.values())


@lru_cache(maxsize=12)
def height_m(mesh):
    return max(q[2] for lod in range(3) for q in geometry(mesh, lod).positions)*.01


def budget(field, region, layer):
    density = RATE[layer]*region["density"].get(layer, 1.)
    weights = region["palette"][layer]
    means = {k: [] for k in ("triangles", "positions")}
    for lod in range(3):
        for key in means:
            avg = sum(len(getattr(geometry(item["mesh"], lod), key))*item["weight"] for item in weights)
            means[key].append(round(avg, 2))
    return dict(candidates=round(sum(field.channel(layer))*density/255.), **means)


def probe(t, region, field, cx, cy, seed):
    """Dry 20 cm cells beside a trail. Count cells with at least one tip."""
    zones = {"path_0_to_80cm": set(), "shoulder_to_3m": set(), "beyond": set(), "stop_3m": set()}
    occupied = set()
    survey = region["margins"]
    footprint = region.get("pasture_clearance", region["clearance"])
    strip = region.get("pasture_strip")
    shape = region.get("pasture_shape")
    grazing = region.get("grazing")
    for j in range(-50, 50):
        for i in range(-50, 50):
            x, y = cx+(i+.5)/5., cy+(j+.5)/5.
            road, farm = survey(x, y)
            if min(road, farm) <= 0. or t.water(x, y)[0] < 0. or t.parcels.crop(x, y) > 0.:
                continue
            group = "path_0_to_80cm" if road < .8 else "shoulder_to_3m" if road < 3. else "beyond"
            zones[group].add((i, j))
            if math.hypot(x-cx, y-cy) <= 3.:
                zones["stop_3m"].add((i, j))
    plants_near = {}
    for layer in ("grass", "verge"):
        rng = Random(seed+(12379 if layer == "verge" else 0))
        raster, w = field.channel(layer), field.width
        rate = RATE[layer]*region["density"].get(layer, 1.)
        options = region["palette"][layer]
        plants_near[layer] = 0
        for _ in range(round(22*22*rate)):
            x, y = cx+rng.uniform(-11., 11.), cy+rng.uniform(-11., 11.)
            survival, size, pick, angle = rng.random(), rng.uniform(*SCALE[layer]), rng.random(), rng.random()*math.tau
            ix, iy = x+t.half-.5, y+t.half-.5
            k, u, v = int(ix)+w*int(iy), ix-int(ix), iy-int(iy)
            value = (raster[k]*(1.-u)+raster[k+1]*u)*(1.-v)+(raster[k+w]*(1.-u)+raster[k+w+1]*u)*v
            if survival*255. >= value:
                continue
            for item in options:
                pick -= item["weight"]
                if pick <= 0.:
                    break
            if footprint(x, y) <= item["clearance_radius"]*max(1., size):
                continue
            d, stage = t.water(x, y)
            if d < 0. or (d < 3. and t.ground(x, y) < stage) or t.parcels.crop(x, y) >= 1.:
                continue
            lift = size
            if layer == "verge" and shape:
                gx, gy = t.ground.gradient(x, y)
                z = math.hypot(gx, gy, 1.)
                pose = shape(item["mesh"], x, y, size, (-gx/z, -gy/z))
                if not pose:
                    continue
                tx, ty, shorten, vertical, free, band = pose
                assert free > 0.
                angle = math.atan2(ty, tx)+(math.pi if angle > math.pi else 0.)
                lift = size*vertical
                size *= shorten
            elif layer == "verge" and strip:
                gx, gy = t.ground.gradient(x, y)
                tx, ty, shorten, _ = strip(x, y, size, (gx, gy))
                if not shorten:
                    continue
                angle = math.atan2(ty, tx)+(math.pi if angle > math.pi else 0.)
                size *= shorten
                lift = size
            if grazing:
                span = .82 if layer == "verge" else item["clearance_radius"]
                lift = grazing.clip(x, y, span, height_m(item["mesh"]), (size, size, lift))
            plants_near[layer] += 1
            c, s = size*math.cos(angle), size*math.sin(angle)
            for u, v, z in samples(item["mesh"]):
                if lift*z < 7.:
                    continue
                i = math.floor((x-cx+c*u-s*v)*5.)
                j = math.floor((y-cy+s*u+c*v)*5.)
                occupied.add((i, j))
    return dict(instances=plants_near, cells={k: len(v) for k, v in zones.items()},
                cover={k: round(len(v & occupied)/max(1, len(v)), 4) for k, v in zones.items()})


def survey():
    source, _, _ = support.load(support.SAVED / "AsterSupport.json")
    t = Terrain(support.HydroField(**source["water"]))
    original = t.region(plants.palette(), windthrow=ed.windthrow())
    report = dict(sha256=source["sha256"], units="Local cover estimates use dry 20 cm cells and leaf tips over 7 cm.")
    base = None
    for trial, name in ((False, "existing"), (True, "pasture"), ("frayed", "frayed")):
        region = woodland.greywood(original, paths=t.paths, fields=t.parcels.fields, pasture=trial)
        field = habitat.sample(region)
        if not base:
            base = field
        else:
            for lane in ("scree", "fallen", "fern", "canopy", "conifer", "flower", "reed",
                         "sapling", "shrub", "rock", "crop"):
                assert base.channel(lane) == field.channel(lane), lane
        cost = {k: budget(field, region, k) for k in RATE}
        stations = {place: probe(t, region, field, x, y, t.seed+ix)
                    for ix, (place, x, y, *_rest) in enumerate(basin.STOPS, 1) if ix in (3, 5, 6, 7)}
        report[name] = dict(budget=cost, stations=stations)
        print(name, cost, flush=True)
        for key, station in stations.items():
            print(key, station["cover"], flush=True)
    for name in ("pasture", "frayed"):
        records = [report[label]["budget"] for label in ("existing", name)]
        ratios = {}
        for metric in ("candidates", "triangles", "positions"):
            ratios[metric] = []
            for lod in range(1 if metric == "candidates" else 3):
                before, after = [sum(r["candidates"]*(1 if metric == "candidates" else r[metric][lod])
                                     for r in record.values()) for record in records]
                ratios[metric].append(round(after/before, 4))
        report[name]["ratios"] = ratios
        print("Estimated work ratios", name, ratios)
    return report


if __name__ == "__main__":
    results = survey()
    (support.SAVED / "SwardSurvey.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
