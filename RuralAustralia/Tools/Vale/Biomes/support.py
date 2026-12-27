"""Screen stamped instances for terrain gaps, overhangs and repeated silhouettes.

Use ordinary Python on the sidecar written during a -ValeInventory inspection.
This is a broad-phase audit. Bounds alone cannot prove mesh-to-mesh contact.
Coordinates in reports are world metres. Mesh extents in the input are cm.
"""
import argparse
from array import array
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from math import atan2, degrees, floor, hypot
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[3]
SAVED = PROJECT / "Saved" / "ValeBiome"
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes.inventory import POINT
from Biomes.Botany import sward
from Water.field import HydroField


class Grid:
    def __init__(self, data, half):
        self.data, self.half, self.width = data, half, 2*half+1
        if len(data) != self.width**2:
            raise ValueError("Invalid grid dimensions")

    def __call__(self, x, y):
        edge, w = self.width-1.-1.e-6, self.width
        x, y = min(edge, max(0., x+self.half)), min(edge, max(0., y+self.half))
        i, j, d = int(x), int(y), self.data
        u, v, k = x-i, y-j, j*w+i
        return (d[k]*(1.-u)+d[k+1]*u)*(1.-v)+(d[k+w]*(1.-u)+d[k+w+1]*u)*v

    def highest(self, box):
        # A triangulated heightfield over this footprint cannot exceed its
        # highest surrounding vertex, even if its triangle split is unknown.
        h, w = self.half, self.width
        i0, i1 = max(0, floor(box[0])+h), min(w, floor(box[3])+h+2)
        j0, j1 = max(0, floor(box[1])+h), min(w, floor(box[4])+h+2)
        if i0 >= i1 or j0 >= j1:
            return None
        return max(max(self.data[j*w+i0:j*w+i1]) for j in range(j0, j1))


def load(index):
    source = json.loads(index.read_text(encoding="utf-8-sig"))
    data = index.with_suffix(".bin").read_bytes()
    if source["format"] != 1 or sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Incomplete or unsupported inventory")
    grids = {}
    offset = 0
    for row in source["batches"]:
        if offset != row["offset"]:
            raise ValueError("Noncontiguous instance batches")
        offset += row["instances"]*POINT.size
    for key, grid in source["grids"].items():
        if offset != grid["offset"]:
            raise ValueError("Invalid raster offset")
        values = array("f")
        values.frombytes(data[offset:offset+4*grid["count"]])
        if sys.byteorder == "big":
            values.byteswap()
        grids[key] = Grid(values, grid["half"])
        offset += 4*grid["count"]
    if offset != len(data):
        raise ValueError("Truncated or extended inventory")
    return source, memoryview(data), grids


def instances(data, row):
    first = row["offset"]
    for tf in POINT.iter_unpack(data[first:first+row["instances"]*POINT.size]):
        yield (tf[0]*.001, tf[1]*.001, tf[2]*.001, *(v*.0001 for v in tf[3:]))


def bounds(tf, mesh):
    """Transform the eight corners, including arbitrary orientation and signed scales."""
    x, y, z, a, b, c, d, sx, sy, sz = tf
    w = 2./(a*a+b*b+c*c+d*d)
    m = (((1.-w*(b*b+c*c))*sx, w*(a*b-c*d)*sy, w*(a*c+b*d)*sz),
         (w*(a*b+c*d)*sx, (1.-w*(a*a+c*c))*sy, w*(b*c-a*d)*sz),
         (w*(a*c-b*d)*sx, w*(b*c+a*d)*sy, (1.-w*(a*a+b*b))*sz))
    bottom, top = [], []
    for origin, (u, v, s) in zip((x, y, z), m):
        i, j, k = int(u < 0.), int(v < 0.), int(s < 0.)
        bottom.append(origin+.01*(u*mesh[i][0]+v*mesh[j][1]+s*mesh[k][2]))
        top.append(origin+.01*(u*mesh[1-i][0]+v*mesh[1-j][1]+s*mesh[1-k][2]))
    return (*bottom, *top)


# The three children of the selected young hornbeam share parent ActorIndex
# 3 in ASM_HornBeamJungle_04_PCG. Their anchor offsets are measured in
# centimetres relative to that source tree, before owner scale and rotation.
HORNBEAM_MOUNTS = {
    "SM_EuropeanHornbeam_01": (0., 0., 0.),
    "SM_BeechFern_03": (4.86887, .44310, 104.79743),
    "SM_BeechFern_01": (-.27527, 1.97109, 118.28114),
}


def mounted_plants(source, data):
    sites = defaultdict(list)
    for row in source["batches"]:
        if row["layer"] != "sapling" or not row["mesh"].endswith("/SM_EuropeanHornbeam_Forest_10"):
            continue
        for tf in instances(data, row):
            for name, anchor in HORNBEAM_MOUNTS.items():
                position = bounds(tf, (anchor, anchor))[:3]
                sites[name, floor(position[0]), floor(position[1])].append(position)
    matches = set()
    counts = Counter()
    worst = 0.
    for row in source["batches"]:
        name = row["mesh"].rsplit("/", 1)[-1]
        if row["layer"] != "sapling" or name not in HORNBEAM_MOUNTS:
            continue
        for i, tf in enumerate(instances(data, row)):
            x, y, z = tf[:3]
            gap = min((hypot(x-u, y-v, z-w)
                       for col in range(floor(x)-1, floor(x)+2) for line in range(floor(y)-1, floor(y)+2)
                       for u, v, w in sites.get((name, col, line), ())), default=1.)
            if gap < .02:
                matches.add(row["offset"]+i*POINT.size)
                counts[name] += 1
                worst = max(worst, gap)
    return matches, dict(by_mesh=counts, max_error_cm=round(worst*100., 4))


def cells(box, pad=0.):
    for y in range(floor((box[1]-pad)/5.), floor((box[4]+pad)/5.)+1):
        for x in range(floor((box[0]-pad)/5.), floor((box[3]+pad)/5.)+1):
            yield x, y


def touch(base, item, tolerance=.08):
    return (base[2] <= item[2] and base[5]+tolerance >= item[2]
            and base[0] <= item[3]+tolerance and base[3]+tolerance >= item[0]
            and base[1] <= item[4]+tolerance and base[4]+tolerance >= item[1])


def ledge_samples(tf, box_cm, ground, water, *, submerged=False):
    """Find a thin ledge projecting into a river despite its inland support.

    Check 7 by 7 samples on the lower face of the scaled, oriented bounds.
    Inset each boundary by 14 percent to discount unoccupied corner space.
    This flags a composition for inspection, not necessarily a loose object.
    """
    lo, hi = box_cm
    a, b, c, d = tf[3:7]
    vertical = 1.-2.*(a*a+b*b)/(a*a+b*b+c*c+d*d)
    span_x, span_y, height = ((v-u)*abs(s)*.01 for u, v, s in zip(lo, hi, tf[7:]))
    span = min(span_x, span_y)
    if span < (1.15 if submerged else 1.55) or height > (.49 if submerged else .44)*span or abs(vertical) < .82:
        return []
    z0 = lo[2] if tf[9]*vertical > 0 else hi[2]
    open_water = []
    for i in range(7):
        x0 = lo[0]+(hi[0]-lo[0])*(.14+.12*i)
        for j in range(7):
            local = (x0, lo[1]+(hi[1]-lo[1])*(.14+.12*j), z0)
            x, y, z = bounds(tf, (local, local))[:3]
            distance, stage = water(x, y)
            floor_z = ground(x, y)
            gap = z-(floor_z if submerged else max(stage, floor_z))
            if distance >= 0. or (submerged and (z > stage+.8 or stage-floor_z < .4)):
                continue
            if gap > (.23 if submerged else .8):
                open_water.append((gap, (x, y, z)))
    return open_water


def water_ledge(tf, box_cm, ground, water):
    open_water = ledge_samples(tf, box_cm, ground, water)
    if len(open_water) < 5:
        return None
    peak, position = max(open_water)
    return dict(suspended_samples=len(open_water), maximum_gap_m=round(peak, 3),
                high_sample_m=[round(v, 3) for v in position])


def trunk_mesh(mesh):
    return ("/SM_EuropeanHornbeam_" in mesh and "_PP_Vine_" not in mesh) or "/SM_FellSpruce" in mesh


@dataclass(slots=True)
class Placement:
    row: dict
    position: tuple
    yaw: float
    scale: float
    box: tuple
    gap: float

    def describe(self):
        return dict(owner=self.row["owner"], layer=self.row["layer"], mesh=self.row["mesh"].rsplit("/", 1)[1],
                    package=self.row["mesh"],
                    group=self.row["group"], xyz_m=[round(v, 3) for v in self.position],
                    yaw=round(self.yaw, 1), scale=round(self.scale, 3))

    def climber(self):
        return "_PP_Vine_" in self.row["mesh"] or "/SM_IvyForTrees_" in self.row["mesh"]

    def trunk(self):
        return trunk_mesh(self.row["mesh"])


class Incidents:
    """Keep only the highest-severity review positions per layer."""
    def __init__(self):
        self.by_layer = Counter()
        self.by_group = Counter()
        self.by_mesh = Counter()
        self.worst = defaultdict(list)

    def record(self, item, score, **details):
        layer = item.row["layer"]
        self.by_layer[layer] += 1
        self.by_group[item.row["group"]] += 1
        self.by_mesh[item.row["mesh"].rsplit("/", 1)[1]] += 1
        entries = self.worst[layer]
        if len(entries) >= 24 and score <= entries[-1][0]:
            return
        entries.append((score, dict(item.describe(), **details)))
        entries.sort(key=lambda pair: pair[0], reverse=True)
        del entries[24:]

    def report(self):
        return dict(count=sum(self.by_layer.values()), by_layer=self.by_layer, by_group=self.by_group,
                    by_mesh=dict(self.by_mesh.most_common(12)),
                    examples={layer: [v for _, v in values] for layer, values in self.worst.items()})


class Repetition:
    def __init__(self):
        self.bins = defaultdict(list)
        self.trunks = defaultdict(list)
        self.close_trunks = Incidents()
        self.similar = Incidents()

    def add(self, item):
        """Find a nearby matching silhouette, yaw and scale, excluding tiny litter."""
        x, y, z = item.position
        layer = item.row["layer"]
        height = item.box[5]-item.box[2]
        if item.climber():
            return
        if item.trunk():
            ix, iy = floor(x), floor(y)
            for j in range(iy-1, iy+2):
                for i in range(ix-1, ix+2):
                    for other in self.trunks.get((i, j), ()):
                        ox, oy, oz = other.position
                        distance = hypot(x-ox, y-oy)
                        if distance < .43 and abs(z-oz) < .75:
                            self.close_trunks.record(item, .43-distance, neighbour=other.describe(),
                                                     distance_m=round(distance, 3))
            self.trunks[ix, iy].append(item)
        if layer in ("canopy", "conifer"):
            reach = min(12., max(3., height*.62))
        elif layer in ("shrub", "scrub", "thicket", "sapling", "rock", "fallen", "fern", "scree") and height >= .72:
            reach = min(7., max(1.3, height*1.14))
        else:
            return
        mesh = item.row["mesh"]
        ix, iy = floor(x/6.), floor(y/6.)
        width = 2 if reach > 6. else 1
        best, pair = 0., None
        for j in range(iy-width, iy+width+1):
            for i in range(ix-width, ix+width+1):
                for other in self.bins.get((mesh, i, j), ()):
                    if layer != other.row["layer"] or item.scale*other.scale <= 0.:
                        continue
                    angle = abs((item.yaw-other.yaw+180.) % 360. - 180.)
                    if angle > 11.:
                        continue
                    size = abs(item.scale/other.scale-1.)
                    if size > .056:
                        continue
                    ox, oy, oz = other.position
                    distance = hypot(x-ox, y-oy, z-oz)
                    if distance >= reach:
                        continue
                    confidence = (1.-distance/reach)*(1.-angle/15.)*(1.-size/.08)
                    if confidence > best:
                        best, pair = confidence, (other, distance, angle, size)
        self.bins[mesh, ix, iy].append(item)
        if pair:
            other, distance, angle, size = pair
            self.similar.record(item, best, neighbour=other.describe(), distance_m=round(distance, 3),
                                angle_deg=round(angle, 2), relative_scale_difference=round(size, 3))


def audit(source, data, grids):
    ground, clearance = grids["height"], grids.get("clearance")
    pasture = {sward.path(k) for k in sward.ALL}
    herb_space = grids.get("herb_space")
    water = HydroField(**source["water"]) if source["water"] else None
    anchored, mount_check = mounted_plants(source, data)
    total, groups, meshes = Counter(), Counter(), defaultdict(Counter)
    hosts, trunks = defaultdict(list), defaultdict(list)
    vines, bare_vines = [], Incidents()
    unknown, overhang, unsupported, attached = Incidents(), Incidents(), Incidents(), Incidents()
    crowd, submerged, repetitions = Incidents(), Incidents(), Repetition()
    ledges, wet_trunks = Incidents(), Incidents()
    pending = []
    biggest = {}
    for row in source["batches"]:
        group, layer, mesh = row["group"], row["layer"], row["mesh"]
        count = row["instances"]
        total[layer] += count
        groups[group] += count
        meshes[layer][mesh] += count
        if "/SM_Vale_Bracket_" in mesh:
            continue  # Checked against the corresponding log by decay.check_shelves.
        box_cm = source["meshes_cm"][mesh]
        for index, tf in enumerate(instances(data, row)):
            if layer == "sapling" and row["offset"]+index*POINT.size in anchored:
                continue
            x, y, z, a, b, c, d, sx, sy, sz = tf
            box = bounds(tf, box_cm)
            yaw = degrees(atan2(2.*(d*c+a*b), 1.-2.*(b*b+c*c)))
            item = Placement(row, (x, y, z), yaw, (sx+sy+sz)/3., box, 0.)
            if max(abs(x), abs(y)) > ground.half:
                unknown.record(item, 1.)
                continue
            if item.climber():
                vines.append(item)
            floor_z = ground(x, y)
            if z-floor_z > biggest.get(layer, (-1.e9,))[0]:
                biggest[layer] = z-floor_z, item
            # The fast path tests whether the pivot already witnesses a high
            # enough terrain sample inside the projected mesh bounds.
            if not (box[0] <= x <= box[3] and box[1] <= y <= box[4] and box[2] <= floor_z+.08):
                highest = ground.highest(box)
                if highest is None:
                    unknown.record(item, 1.)
                    continue
                item.gap = box[2]-highest
            if item.gap > .08:
                pending.append(item)
            elif item.trunk():
                for cell in cells(box):
                    trunks[cell].append(box)
            elif layer in ("rock", "fallen", "scree") or group == "assembly":
                for cell in cells(box):
                    hosts[cell].append(box)
            if layer in ("canopy", "conifer", "sapling", "thicket", "scrub", "moss", "heath", "bracken", "rock", "fallen",
                         "scree") or group == "assembly":
                # The authored standards deliberately reserve ground at their
                # own roots. Their clearance should exclude competing stamps.
                if clearance and group != "landmark" and box[2] < floor_z+2.10 and box[5] > floor_z+.15:
                    mask = herb_space if herb_space and group == "biome" and row["mesh"] in pasture else clearance
                    reserved = mask(x, y)
                    if reserved < -.15 and box[5]-box[2] > .45:
                        crowd.record(item, -reserved, excluded_by_m=round(-reserved, 3))
                if box[2]-floor_z > .60 and item.gap <= .08 and box[5]-box[2] > .65:
                    overhang.record(item, box[2]-floor_z, bottom_above_pivot_ground_m=round(box[2]-floor_z, 3))
            if water and group == "biome" and layer in ("canopy", "conifer", "sapling", "thicket", "scrub",
                                                       "moss", "heath", "bracken", "grass", "flower", "verge"):
                bank, stage = water(x, y)
                if bank < -.01 and z < stage-.04:
                    submerged.record(item, stage-z, depth_m=round(stage-z, 3))
            if water and group == "assembly":
                if layer == "rock":
                    risk = water_ledge(tf, box_cm, ground, water)
                    if risk:
                        score = risk["suspended_samples"]*risk["maximum_gap_m"]
                        ledges.record(item, score, component_index=index, **risk)
                elif item.trunk():
                    bank, stage = water(x, y)
                    if bank < -.25:
                        wet_trunks.record(item, -bank*max(.5, z-stage), component_index=index,
                                          bank_m=round(bank, 3), height_over_water_m=round(z-stage, 3))
            repetitions.add(item)
    for item in sorted(pending, key=lambda p: p.box[2]):
        keys = tuple(cells(item.box, .08))
        bases = trunks if item.climber() else hosts
        connected = any(touch(host, item.box) for cell in keys for host in bases.get(cell, ()))
        bucket = attached if connected else unsupported
        bucket.record(item, item.gap, clear_air_m=round(item.gap, 3),
                      bounds_m=[round(v, 3) for v in item.box])
        if connected and item.trunk():
            for key in cells(item.box):
                trunks[key].append(item.box)
        elif connected and (item.row["layer"] in ("rock", "scree", "fallen") or item.row["group"] == "assembly"):
            for key in cells(item.box):
                hosts[key].append(item.box)
    for vine in vines:
        # Both selected Electric Dreams hornbeam assemblies give their vine
        # meshes the tree's exact pivot. Coarse canopy overlap is insufficient.
        x, y, z = vine.position
        stem = vine.row["mesh"].rsplit("/", 1)[-1].split("_PP_Vine_")[0]
        if stem.startswith("SM_IvyForTrees_"):
            stem = "SM_EuropeanHornbeam_Forest_04"
        distance = min((hypot(x-u, y-v, z-w)
                        for i in range(floor(x)-1, floor(x)+2) for j in range(floor(y)-1, floor(y)+2)
                        for tree in repetitions.trunks.get((i, j), ())
                        if tree.row["mesh"].endswith("/"+stem)
                        for u, v, w in (tree.position,)), default=3.)
        if distance > .02:
            bare_vines.record(vine, distance, expected_stem=stem)
    gaps = unsupported.report()
    gaps["priority"] = sorted((entry for items in gaps["examples"].values() for entry in items),
                              key=lambda row: -row["clear_air_m"])[:20]
    return dict(region=source["region"], instances=sum(total.values()), groups=groups, layers=total,
                notes=source["notes"], floating_candidates=gaps, registered_mounts=mount_check,
                possible_mesh_support=attached.report(), overhangs=overhang.report(),
                protected_pivots=crowd.report(), underwater_roots=submerged.report(),
                river_ledges=ledges.report(), overwater_trunks=wet_trunks.report(),
                similar_neighbours=repetitions.similar.report(), close_trunks=repetitions.close_trunks.report(),
                checked_climbers=len(vines), orphaned_climbers=bare_vines.report(),
                outside_grid=unknown.report(),
                highest_pivot={k: dict(item.describe(), above_ground_m=round(d, 3))
                               for k, (d, item) in biggest.items()},
                dominant_mesh={k: dict(path=v.most_common(1)[0][0], fraction=round(max(v.values())/total[k], 4))
                               for k, v in meshes.items()})


def _signatures(source, data, group):
    """Rebuild the order-independent placement hashes from raw instance batches."""
    grouped, counts = defaultdict(list), defaultdict(Counter)
    for row in source["batches"]:
        if row["group"] != group:
            continue
        owner, mesh = row["owner"], row["mesh"]
        key = owner.removesuffix("_Deadwood") if group == "biome" else owner
        counts[key][row["layer"]] += row["instances"]
        path = mesh+"."+mesh.rsplit("/", 1)[-1]
        start = row["offset"]
        end = start+POINT.size*row["instances"]
        points = sorted(bytes(data[i:i+POINT.size]) for i in range(start, end, POINT.size))
        grouped[owner].append((row["layer"], path, sha256(b"".join(points)).digest()))
    signatures = {}
    for owner, rows in grouped.items():
        digest = sha256()
        for layer, mesh, point_hash in sorted(rows):
            digest.update((layer+"|"+mesh).encode())
            digest.update(point_hash)
        signatures[owner] = digest.digest()
    return signatures, counts


def verify_assemblies(source, data, assemblies):
    """A repositioned manual assembly can leave every PCG tile hash intact."""
    signatures, counts = _signatures(source, data, "assembly")
    if set(signatures) != set(assemblies):
        raise ValueError("The sidecar and reopened assembly sets differ")
    for owner, record in assemblies.items():
        if (counts[owner] != record["layers"] or sum(counts[owner].values()) != record["instances"]
                or signatures[owner].hex() != record["sha256"]):
            raise ValueError(f"Sidecar fingerprint differs from the reopened assembly at {owner}")


def verify_tiles(source, data):
    """Verify one- and two-pass biome stamps, including their measured trunks."""
    signatures, counts = _signatures(source, data, "biome")
    empty = sha256().digest()
    if set(counts).difference(source["tiles"]):
        raise ValueError("Unexpected tiles in the support inventory")
    for tile, stored in source["tiles"].items():
        # A retained zero-instance timber actor has no rows. Its contribution
        # to a two-pass fingerprint is still SHA256(empty).
        entries = [signatures.get(key) for key in (tile, tile+"_Deadwood")]
        combined = sha256(b"".join(value or empty for value in entries)).digest()
        choices = {combined}
        if not all(entries):
            choices.add(entries[0] or entries[1] or empty)
        if (counts[tile] != stored["layers"] or sum(counts[tile].values()) != stored["instances"]
                or bytes.fromhex(stored["sha256"]) not in choices):
            raise ValueError(f"Sidecar fingerprint differs from the reopened level at {tile}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", "--region", dest="scope", default="Aster")
    opts = parser.parse_args()
    if not opts.scope.isidentifier():
        parser.error("Expected a single region name")
    source, data, grids = load(SAVED/(opts.scope+"Support.json"))
    if "height" not in grids:
        parser.error("This region was exported without a height grid")
    verify_tiles(source, data)
    bake = SAVED/(opts.scope+".json")
    if bake.exists():
        previous = json.loads(bake.read_text(encoding="utf-8-sig"))
        if previous["tiles"] != source["tiles"] or previous["seed"] != source["seed"]:
            raise ValueError(f"Sidecar does not match the bake in {bake.name}")
    report = audit(source, data, grids)
    report.update(sha256=source["sha256"], tiles=source["tiles"], asset_scope=opts.scope)
    if report["groups"]["biome"] != sum(v["instances"] for v in source["tiles"].values()):
        raise ValueError("Point count differs from the reopened level")
    output = SAVED/(opts.scope+"SupportAudit.json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output)
    print(report["instances"], dict(report["groups"]))
    for category in ("floating_candidates", "possible_mesh_support", "overhangs", "protected_pivots",
                     "underwater_roots", "similar_neighbours", "close_trunks", "orphaned_climbers",
                     "outside_grid", "river_ledges", "overwater_trunks"):
        print(category, report[category]["count"], dict(report[category]["by_layer"]))


if __name__ == "__main__":
    main()
