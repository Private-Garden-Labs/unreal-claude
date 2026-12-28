"""Compare hillside habitat, floor maps and selected ValeScenery views offline.

The projected counts integrate Epic sampler densities against their masks.
They exclude final point competition and are not measurements of frame cost.
Use --readback to add actual PCG instance counts from a reopened region.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import atan, cos, degrees, dist, floor, hypot, radians, sin, tan
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, hillside, moor, support, woodland
from Biomes.Dreams import palette as ed
from landform import Terrain
import outcrops
import survey_maps


# Cameras and sample pixels normalized to a 910 x 512 preview of Vale_Land.
# These rays select the bare slopes in the earlier Tide survey. They test
# the Landscape surface behind any intervening rock, building or tree.
CAMERAS = {
    1: ((1.5, 8.8, 12.3), -13, -2, 76, ((83,25), (155,55), (804,98), (740,149), (737,111))),
    4: ((114, 2.5, 14.31), -30, 9, 78, ((245,239), (231,269), (288,305), (713,272), (765,248))),
    5: ((28, -33.5, 10.75), -137, -3, 75, ((527,225), (523,157), (730,53), (296,150))),
    6: ((38, 19, 11.65), 46, -1, 88, ((213,142), (305,123), (360,80), (419,130), (510,32))),
    7: ((14, -130, 22.45), 141, -4, 82, ((782,266), (819,219), (869,254), (730,301))),
}


# The ValeCheck survey inherits a 4:3 view with MaintainYFOV at 16:9.
# Dedicated cameras with horizontal FOV use 1 instead. Only the landscape
# survey images above and in survey_moor.py use this correction.
SURVEY_FOCAL = (4./3.)/(16./9.)


def calibrated(camera, focal_scale=SURVEY_FOCAL):
    eye, yaw, pitch, fov, pixels = camera
    if not (0. < fov < 180. and focal_scale > 0.):
        raise ValueError("Invalid survey field of view or focal scale")
    horizontal = degrees(2.*atan(tan(radians(fov)*.5)/focal_scale))
    return eye, yaw, pitch, horizontal, pixels


def lens_option(parser):
    parser.add_argument("--focal-scale", type=float, choices=(SURVEY_FOCAL, 1.), default=SURVEY_FOCAL,
                        help="Horizontal focal multiplier for a 16:9 survey. Use 1 for a native horizontal FOV.")


def targets(t, eye, yaw, pitch, fov, pixels):
    a, b = radians(yaw), radians(pitch)
    c, s, h, v = cos(a), sin(a), cos(b), sin(b)
    forward, right, up = (c*h, s*h, v), (-s, c, 0.), (-c*v, -s*v, h)
    focus = 455./tan(radians(fov)*.5)
    for i, j in pixels:
        ray = [f+(r*(i-455.)+u*(256.-j))/focus for f, r, u in zip(forward, right, up)]
        for n in range(6000):
            x, y, z = (p+.1*n*q for p, q in zip(eye, ray))
            if max(abs(x), abs(y)) > t.half:
                break
            if z <= t.ground(x, y):
                yield x, y, max(5., min(15., .072*dist((x, y, z), eye)))
                break


def cameras(t, field, before, after, focal_scale=SURVEY_FOCAL):
    channels = {k: field.channel(k) for k in hillside.NAMES}
    out = {}
    for key, original in CAMERAS.items():
        camera = calibrated(original, focal_scale)
        sites = list(targets(t, *camera))
        assert len(sites) == len(camera[-1]), f"Check the probe camera at {key}"
        cells = {(x, y) for a, b, r in sites for x, y, _ in t.ground.rect(a-r, b-r, a+r, b+r)
                 if hypot(x-a, y-b) < r}
        visible = Counter()
        stone = [0, 0]
        for x, y in cells:
            i = (y+t.half)*field.width+(x+t.half)
            distance = dist(camera[0], (x, y, t.ground(x, y)))
            for name in channels:
                draw = hillside.DRAW[name]
                fade = habitat.ramp(draw, draw*.84, distance)
                visible[name] += fade*hillside.RATES[name]*channels[name][i]/255.
            side = survey_maps.SIDE
            p = 18+4*((y+side//2)*side+x+side//2)
            stone[0] += before[p]
            stone[1] += after[p]
        out[key] = dict(cells=len(cells), horizontal_fov_deg=round(camera[3], 4),
                        targets=[[round(v, 2) for v in q] for q in sites],
                        exposed_fraction=[round(a/(255.*len(cells)), 4) for a in stone],
                        projected_in_draw_range={k: round(v, 1) for k, v in visible.items()})
    return out


def floor_maps(t):
    # Redirect both synthetic texture outputs. The project's normal material
    # inputs and all Unreal packages stay untouched by this study.
    with patch.object(survey_maps, "OUT", support.SAVED/"HillsTest"):
        with patch.object(hillside.Hillside, "surface", lambda *args: args[-2:]), \
                patch.object(moor.Moorland, "surface", lambda *args: args[-2:]):
            before = survey_maps.materials(t, "Bare")
        after = survey_maps.materials(t, "Sheltered")
    maps = [Path(rec["file"]).read_bytes() for rec in (before, after)]
    assert maps[0][:18] == maps[1][:18]
    return maps


def verify(source, data, grids, region, with_moor=False):
    """Measure the new PCG components against the reopened habitat survey."""
    counts = Counter()
    clearance, water = grids["clearance"], support.HydroField(**source["water"])
    patches = hillside.palette()
    draws = dict(hillside.DRAW)
    if with_moor:
        patches.update(moor.palette())
        draws.update(moor.DRAW)
    nearest = {k: 1.e6 for k in patches}
    expected = {(k, r["mesh"]): r for k, choices in patches.items() for r in choices}
    groups = region["biomes"]
    if groups["tiles"] != source["tiles"]:
        raise ValueError("Stale regional inventory")
    for row in source["batches"]:
        key = row["layer"]
        if key not in patches or row["group"] != "biome":
            continue
        path = row["mesh"]
        asset = expected[key, path]
        actual = groups["meshes"][key][path]
        if actual["collision_enabled"] or any(end != 100*draws[key] for _, end in actual["cull_cm"]):
            raise ValueError(f"Incorrect hillside collision or cull range for {path}")
        for pose in support.instances(data, row):
            x, y = pose[:2]
            free = clearance(x, y)-asset["clearance_radius"]*max(1., *map(abs, pose[7:]))
            if free < -.002 or water(x, y)[0] < 0.:
                raise ValueError(f"Check clearance of {key} at {x},{y}")
            nearest[key] = min(nearest[key], free)
            counts[key] += 1
    if set(counts) != set(patches) or any(groups["layers"][k] != v for k, v in counts.items()):
        raise ValueError("No matching complete hillside stamp. Reopen the level with -ValeInventory.")
    return dict(counts=counts, closest_clearance_m={k: round(v, 4) for k, v in nearest.items()})


def replay_masks(field, bake, windthrow):
    """Recreate texture bytes in bake order, including the measured trunk pass."""
    catalog = {row["path"]: row for row in bake["assets"] if "rgb" in row}
    root = "/Game/Vale/Biomes/"+bake.get("asset_scope", bake["region"])+"/"
    checked = {}

    def measure(key, branch=""):
        stem = branch+"T_Vale_"+key
        record = catalog[root+stem]
        digest = sha256(field.tga(key)).hexdigest()
        if digest != record["sha256"] or tuple(record["rgb"]) != habitat.CHANNELS[key]:
            raise ValueError(f"Replayed habitat differs on {stem}")
        checked[stem] = digest

    timber = bake.get("windthrow")
    if timber:
        measure("Ground", "Deadwood/")
        changed = habitat.windthrow(field, timber["segments"], windthrow["radius"])
        if changed != timber["affected_texels"]:
            raise ValueError("Measured windthrow footprint differs from the bake")
    for key in field.pixels:
        measure(key)
    if len(checked) != len(catalog):
        raise ValueError("Unrecognised biome texture on this stamp")
    return checked


def survey(*, readback=False, focal_scale=SURVEY_FOCAL):
    source, data, grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(source, data)
    bake = json.loads((support.SAVED/"Aster.json").read_text(encoding="utf-8-sig")) if readback else {}
    with_moor = bool(bake.get("moor"))
    t = Terrain(support.HydroField(**source["water"]))
    original = t.region(outcrops.ecosystem(), windthrow=ed.windthrow())
    if bake.get("rapids"):
        from Biomes import rapids
        original = rapids.apply(original)
    options = dict(paths=t.paths, fields=t.parcels.fields, pasture="frayed")
    baseline = habitat.sample(woodland.greywood(original, **options))
    site = woodland.greywood(original, **options, hills=True)
    patches, densities = hillside.palette(), dict(hillside.RATES)
    if with_moor:
        site = moor.apply(site)
        patches.update(moor.palette())
        densities.update(moor.RATES)
    field = habitat.sample(site)
    for name in baseline.pixels:
        assert baseline.pixels[name] == field.pixels[name], f"Unexpected change to {name}"
    assert set(field.pixels)-set(baseline.pixels) == ({"Hills", "Moor"} if with_moor else {"Hills"})
    delta = max(abs(a-b) for a, b in zip(t.ground.data, grids["height"].data))
    packages = [item["mesh"] for group in patches.values() for item in group]
    for mesh in packages:
        file = support.PROJECT/"Content"/(mesh.removeprefix("/Game/")+".uasset")
        assert file.is_file() and file.stat().st_size, mesh
    rates = {k: round(sum(field.channel(k))*density/255.) for k, density in densities.items()}
    print("Projected candidates", rates, flush=True)
    before, after = floor_maps(t)
    changed = {k: sum(x != y for x, y in zip(before[18+i::4], after[18+i::4]))
               for i, k in enumerate(("stone", "litter", "tread", "wetness"))}
    assert changed["stone"] and changed["litter"] and not changed["tread"] and not changed["wetness"]
    report = dict(sha256=source["sha256"], terrain_drift_m=round(delta, 5), projected=rates,
                  unmodified_masks=list(baseline.pixels), packages=packages, changed_texels=changed,
                  mask_sha256=sha256(field.tga("Hills")).hexdigest(), focal_scale=focal_scale,
                  cameras=cameras(t, field, before, after, focal_scale))
    if readback:
        region = json.loads((support.PROJECT/"Saved"/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
        if delta > .004:
            raise ValueError(f"Current terrain differs from saved survey by {delta:.3f} m")
        report["readback"] = verify(source, data, grids, region, with_moor)
        if bake["tiles"] != source["tiles"]:
            raise ValueError("The mask report and support inventory are from different bakes")
        report["readback"]["replayed_masks"] = replay_masks(field, bake, site["windthrow"])
        if bake.get("rapids"):
            current = site["rapids"]
            if current.tally != bake["rapids"]["rivers"]:
                raise ValueError("The surveyed fast-water mask differs from its regional stamp")
            for row in source["batches"]:
                if row["layer"] != "reed":
                    continue
                for x, y, *_ in support.instances(data, row):
                    if current.weight(x, y) <= 0.:
                        raise ValueError(f"Reed inside a fully scoured channel at {x},{y}")
            report["readback"]["rapids"] = current.tally
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    lens_option(parser)
    parser.add_argument("--readback", action="store_true", help="Require all new PCG layers in the reopened map")
    args = parser.parse_args()
    report = survey(readback=args.readback, focal_scale=args.focal_scale)
    destination = support.SAVED/"AsterHills.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(destination, report["changed_texels"])
    for name, row in report["cameras"].items():
        print(name, row["exposed_fraction"], row["projected_in_draw_range"])
