"""Optional, baked submerged planting on surveyed Epic Water lake beds.

The sampler runs under ordinary Python. All distances and velocities in
the public API use metres. Protected widths and radii include a dry margin
chosen by the caller. The plant's own moving envelope is added separately.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from math import atan2, ceil, cos, exp, floor, hypot, isfinite, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import struct

from Water.field import HydroField
from ..habitat import ramp, saturate
from ..scope import asset_scope, profile_region
from . import plants, submerged
from .forms import on_slope


ROOT = plants.ROOT+"/Aquatic"
MATERIAL = ROOT+"/M_Vale_Submerged"
BEDS = {"Lake_Mere": "loch", "Lake_Snipe_Fen": "fen"}
KINDS = submerged.SPECIES
DRAW_CM = dict(Quillwort=2350, Milfoil=3030, Stonewort=2650, Pondweed=3340, LakeMoss=2310)
WATER_MARGIN = .43  # 22 cm seasonal drop, 16 cm local trough and 5 cm free.
WPO = .10


def path(kind, variant):
    return ROOT+f"/SM_Vale_{kind}_{variant}"


@lru_cache(maxsize=12)
def size(kind, variant):
    """Conservative local radius and height, covering all three LODs."""
    points = [p for lod in range(3) for p in submerged.model(kind, variant, lod).positions]
    return max(hypot(x, y) for x, y, z in points)*.01, max(p[2] for p in points)*.01


def protection(region, *, reserves=(), lanes=(), crossing=None):
    """Resolve protected discs and swim corridors, including Aster's old road."""
    discs = [tuple(row) for row in reserves]
    routes = [(width, [tuple(p[:2]) for p in points]) for width, points in lanes]
    lakes = region["water"].stations["lakes"]
    if crossing is None:
        crossing = profile_region(region) == "Aster" and "Lake_Mere" in lakes
    if crossing:
        import oldspan
        bridge = oldspan.MERE if crossing is True else crossing
        step = oldspan.STEP
        def xy(along, across):
            return bridge.point(along, across, 0.)[:2]
        # A four-metre channel along the paving, including the two ramps.
        routes.append((2., [xy(-16., 0.), xy(bridge.bays*step+11., 0.)]))
        for i in range(bridge.bays):
            x = (i+.5)*step
            routes.append((2., [xy(x, -8.), xy(x, 8.)]))
        for i in range(bridge.bays+1):
            # The downstream noses project beyond the barrel and kerbs.
            for side in (-1., 1.):
                discs.append((*xy(i*step, side*2.08), .96))
        for name, pos, yaw, scale, tag in oldspan.layout(region["height"], bridge):
            if name == "Pack_Vow":
                discs.append((*pos[:2], 1.15))
            elif name.startswith("/"):
                discs.append((*pos[:2], 1.06*scale))
    for row in discs:
        if len(row) != 3 or not all(map(isfinite, row)) or row[2] <= 0.:
            raise ValueError(f"Expected a protected disc (x, y, radius) in metres, got {row}")
    return dict(reserves=discs, lanes=routes)


def distance(region, masks, clearance=None):
    """Exact distance to the nearest protected disc or finite lane segment."""
    from ..margins import verges
    if clearance is None:
        clearance = region.get("structural_space", region.get("clearance"))
    lanes = [(width, points, False) for width, points in masks["lanes"]]
    lines = verges(dict(palette={}), lanes).get("margins")
    # Spatial bins need only cover the maximum moving plant radius and the
    # two-metre transition to untracked terrain.
    cells = defaultdict(list)
    for x, y, radius in masks["reserves"]:
        reach = radius+3.
        for j in range(floor((y-reach)/6.), floor((y+reach)/6.)+1):
            for i in range(floor((x-reach)/6.), floor((x+reach)/6.)+1):
                cells[i, j].append((x, y, radius))

    def query(x, y):
        gap = min(3., clearance(x, y)) if clearance is not None else 3.
        if lines:
            gap = min(gap, lines(x, y)[0])
        for a, b, radius in cells.get((floor(x/6.), floor(y/6.)), ()):
            gap = min(gap, hypot(x-a, y-b)-radius)
        return gap
    return query


def orientation(gx, gy, yaw, kind):
    """Quills and moss follow the bed. Long buoyant stems grow more upright."""
    amount = 1. if kind in ("Quillwort", "LakeMoss") else .51
    return on_slope(gx, gy, yaw, amount)


def habitat(depth, grade, speed, exposure, community, fen):
    """Relative light, substrate and local competition across the shelf."""
    light = exp(-(.72 if fen else .185)*depth)
    soft = ramp(.59, .08, grade)
    scour = ramp(.19, .94, speed)
    young = ramp(.64, 1.13, depth)
    red = ramp(-.62, .68, community)
    olive = 1.-red
    # The limits below are visual art controls. A deep shelf supports
    # broken moss fans long after the shallow quillwort lawns end.
    if fen:
        quill = .12*(1.-young)*soft
        feather = 1.82*young*(.21+red)*(.46+.54*soft)
        fork = .71*(.33+olive)*(.84+.16*soft)
        leaf = 1.03*young*(.36+olive)*soft
        moss = .41*(1.-.41*soft)*(.62+red)
    else:
        quill = 1.7*ramp(5.65, 1.83, depth)*(.47+red)*(.26+.74*soft)
        feather = 1.14*young*ramp(4.78, 2.1, depth)*(.18+olive)*(.42+.58*soft)
        fork = 1.18*ramp(.69, 2., depth)*ramp(10.3, 5., depth)*(.19+red)*(.51+.49*soft)
        leaf = 1.26*ramp(.74, 2.7, depth)*ramp(7.6, 4.3, depth)*(.13+olive)*(.34+.66*soft)
        moss = (.24+1.6*ramp(3.2, 8., depth))*(.49+olive)*(.97-.53*soft)
    weights = (quill, feather*(1.-.7*scour), fork, leaf*(1.-.86*scour), moss)
    available = ramp(.51, .85, depth)*ramp(14., 9., depth)*ramp(.82, .44, grade)
    chance = available*(1.-.82*scour)*(.41+.59*soft)*(.36+.64*light)
    chance *= (.12+.93*ramp(-.63, .49, exposure))*(.97 if fen else .71)
    return chance, weights


def _channel(water, x, y, depth, phase):
    ch = water.channel(x, y)
    if ch:
        return ch.velocity[:2]
    # Small, coherent horizontal drift in standing water. Keep its absolute
    # speed low at depth. The material adds wave orbital motion at runtime.
    turn = phase+1.09*sin(.073*x+.049*y)+.63*cos(.042*x-.08*y)
    speed = (.063+.029*sin(.12*x-.07*y+phase))*exp(-.094*depth)
    return speed*cos(turn), speed*sin(turn)


def _bed(ground, x, y):
    """Use the lower of both possible 1 m Landscape triangle splits."""
    z = ground(x, y)
    if hasattr(ground, "half"):
        i, j = floor(x), floor(y)
        u, v = x-i, y-j
        a, b, c, d = ground(i, j), ground(i+1, j), ground(i, j+1), ground(i+1, j+1)
        split = a+d-b-c
        z = min(z, a+(b-a)*u+(c-a)*v+min(split*min(u, v), split*max(0., u+v-1.)))
    return z


def _shoots(rows, region, requested, free):
    """Grow young shoots around established groups. Each colony has its own seed."""
    water, h = region["water"], region["height"]
    left, bottom, right, top = region["bounds"]
    lakes = {k: HydroField({}, {k: water.stations["lakes"][k]}) for k in requested}
    phases = {}
    for k in requested:
        seed = int.from_bytes(sha256(f'{region["seed"]}|{k}'.encode()).digest()[:8], "little")
        phases[k] = seed%104729*tau/104729.
    # A quillwort rosette spreads in a close ring. Pondweed and milfoil
    # trace short, bending runs. On a dim shelf, moss grows low in fans.
    habits = dict(Quillwort=(.17, .30, 3), Milfoil=(.22, .39, 3), Stonewort=(.20, .33, 3),
                  Pondweed=(.26, .44, 3), LakeMoss=(.145, .27, 4))
    for host in rows:
        kind, lake = host["kind"], host["lake"]
        fen = requested[lake] == "fen"
        origin = host["p"][:2]
        x0, y0 = origin
        if host["scale"] < .66:
            continue
        code = struct.pack("<dd", x0, y0)+str(region["seed"]).encode()+lake.encode()
        rng = Random(int.from_bytes(sha256(code).digest()[:8], "little"))
        phase = phases[lake]
        shade = (.44*sin(.49*x0+.36*y0+phase)+.36*cos(.31*x0-.71*y0)
                 +.25*cos(1.2*x0+.18*y0-phase)+.16*sin(.26*x0+1.14*y0))
        canopy = ramp(-.22, .52, shade)
        depth = host["depth_m"]
        vigorous = .75 if fen else (.69 if kind == "LakeMoss" else .28+.14*ramp(6., 1., depth))
        if rng.random() >= vigorous*(.13+.87*canopy)*ramp(.56, .12, hypot(*host["speed_xy"])):
            continue
        a, b, count = habits[kind]
        run = kind in ("Milfoil", "Pondweed")
        vx, vy = host["speed_xy"]
        bearing = atan2(vy, vx)+rng.uniform(-1.06, 1.06)
        turn = rng.uniform(-.72, .72)
        for i in range(rng.randint(2, count)):
            reach = rng.uniform(a, b)
            angle = bearing+i*turn
            if run:
                reach *= 1.+i*.90
            else:
                angle += i*2.39996
            x, y = x0+reach*cos(angle), y0+reach*sin(angle)
            edge, stage = lakes[lake](x, y)
            if edge >= -.23 or min(x-left, right-x, y-bottom, top-y) < .20:
                continue
            bed = _bed(h, x, y)
            depth = stage-bed
            if not .51 < depth < 14. or abs(water(x, y)[1]-stage) > .07:
                continue
            gx, gy = h(x+.5, y)-h(x-.5, y), h(x, y+.5)-h(x, y-.5)
            flow = _channel(water, x, y, depth, phase)
            grade, speed = hypot(gx, gy), hypot(*flow)
            if grade >= .72 or speed > .6:
                continue
            chance, weights = habitat(depth, grade, speed, canopy, shade, fen)
            if not chance or not weights[KINDS.index(kind)]:
                continue
            q, tilt = orientation(gx, gy, rng.uniform(-pi, pi), kind)
            variant = "A" if rng.random() < .5 else "B"
            radius, height = size(kind, variant)
            scale = min(.96, host["scale"]*rng.uniform(.68, .98),
                        (depth-WATER_MARGIN)/(height+radius*tilt))
            if scale < .55:
                continue
            footprint = scale*(radius+height*tilt)+WPO
            gap = min(-edge, free(x, y), x-left, right-x, y-bottom, top-y)-footprint
            if gap < .01:
                continue
            yield dict(lake=lake, kind=kind, variant=variant, p=(x, y, bed-.014), q=q, scale=scale,
                       speed_xy=tuple(flow), depth_m=depth, reach_m=footprint, free_m=gap,
                       surface_m=depth+.014-scale*(height+radius*tilt), parent_xy=origin)


def _thin(rows, shoots):
    """Use a local priority rule so a new exclusion cannot cascade across the bed."""
    cells = defaultdict(list)
    def index(row, priority):
        x, y = row["p"][:2]
        radius = row["scale"]*(.077 if row["kind"] == "LakeMoss" else .108)
        item = priority, x, y, radius
        cells[floor(x*3), floor(y*3)].append(item)
        return item
    for row in rows:
        index(row, (0, 0., 0.))
    proposed = [(p, index(p, (1, *p["p"][:2]))) for p in shoots]
    for row, (priority, x, y, radius) in proposed:
        u, v = floor(x*3), floor(y*3)
        if all(rank >= priority or hypot(x-a, y-b) >= radius+r
               for i in range(u-1, u+2) for j in range(v-1, v+2)
               for rank, a, b, r in cells.get((i, j), ())):
            yield row


def sample(region, *, clearance=None, reserves=(), lanes=(), density=1., beds=None, crossing=None,
           colonies=False):
    """Return deterministic metre-space poses for actual Epic Water contours.

    Aster includes its submerged crossing by default. Supply crossing=False
    for a different version of the Mere where the old road has been removed.
    Enable colonies for young shoots amid the established groups.
    """
    if not isfinite(density) or not 0. <= density <= 4.:
        raise ValueError("Expected a density between zero and four")
    water, h = region["water"], region["height"]
    lakes = water.stations["lakes"]
    requested = ({name: kind for name, kind in BEDS.items() if name in lakes} if beds is None else dict(beds))
    if not requested or any(k not in lakes or v not in ("loch", "fen") for k, v in requested.items()):
        raise ValueError("Specify a 'loch' or 'fen' profile for each selected Water lake")
    masks = protection(region, reserves=reserves, lanes=lanes, crossing=crossing)
    free = distance(region, masks, clearance)
    output = []
    if not density:
        return output
    left, bottom, right, top = region["bounds"]
    for lake, profile in sorted(requested.items()):
        fen = profile == "fen"
        stage, contour = lakes[lake][:2]
        hydro = HydroField({}, {lake: lakes[lake]})
        xx, yy = zip(*contour)
        grid = .54 if fen else .64
        seed = int.from_bytes(sha256(f'{region["seed"]}|{lake}'.encode()).digest()[:8], "little")
        phase = seed%104729*tau/104729.
        for j in range(floor(max(bottom, min(yy))/grid), ceil(min(top, max(yy))/grid)):
            for i in range(floor(max(left, min(xx))/grid), ceil(min(right, max(xx))/grid)):
                # The candidate sequence has a stable world address. Edits to a
                # single bank or reserve cannot perturb another lake or island.
                rng = Random(seed ^ ((j & 0xffffffff) << 32) ^ (i & 0xffffffff))
                x, y = (i+.05+.90*rng.random())*grid, (j+.05+.90*rng.random())*grid
                if x <= left or y <= bottom or x >= right or y >= top:
                    continue
                edge, _ = hydro(x, y)
                if edge >= -.23:
                    continue
                bed = _bed(h, x, y)
                depth = stage-bed
                if not .51 < depth < 14. or abs(water(x, y)[1]-stage) > .07:
                    continue
                gx = h(x+.5, y)-h(x-.5, y)
                gy = h(x, y+.5)-h(x, y-.5)
                grade = hypot(gx, gy)
                flow = _channel(water, x, y, depth, phase)
                speed = hypot(*flow)
                if grade >= .82 or speed > 1.13:
                    continue
                # Two wavelengths describe neighbouring stands and the wider
                # bands of exposed sediment on the sloping lake bed.
                colony = (.47*sin(.28*x-.41*y+phase+cos(.12*y))+.41*sin(.61*x+.31*y-phase)
                          +.32*cos(1.61*x-.78*y+phase)+.17*sin(2.07*x+1.89*y))
                mix = (.47*cos(.19*x+.12*y+phase)+.32*sin(.27*x-.24*y+phase)
                       +.43*cos(.76*x+.57*y+cos(.33*x)))
                probability, weights = habitat(depth, grade, speed, colony, mix, fen)
                if rng.random() >= probability*density:
                    continue
                target = sum(weights)*rng.random()
                for kind, weight in zip(KINDS, weights):
                    target -= weight
                    if target <= 0.:
                        break
                variant = "A" if rng.random() < .51 else "B"
                q, tilt = orientation(gx, gy, rng.uniform(-pi, pi), kind)
                radius, height = size(kind, variant)
                scale = rng.uniform(.72, 1.21)*(.86+.19*ramp(-.9, .7, colony))
                scale = min(scale, (depth-WATER_MARGIN)/(height+radius*tilt))
                if scale < .55:
                    continue
                reach = scale*(radius+height*tilt)+WPO
                gap = min(-edge, free(x, y), x-left, right-x, y-bottom, top-y)-reach
                if gap < .01:
                    continue
                output.append(dict(lake=lake, kind=kind, variant=variant, p=(x, y, bed-.014), q=q, scale=scale,
                                   speed_xy=tuple(flow), depth_m=depth, reach_m=reach, free_m=gap,
                                   surface_m=depth+.014-scale*(height+radius*tilt)))
    if colonies:
        return output+list(_thin(output, _shoots(output, region, requested, free)))
    return output


def describe(rows):
    profile = {}
    for lake in sorted({p["lake"] for p in rows}):
        selected = [p for p in rows if p["lake"] == lake]
        profile[lake] = dict(counts=Counter(row["kind"] for row in selected),
                             depths_m=Counter(floor(row["depth_m"]) for row in selected),
                             min_surface_m=min(row["surface_m"] for row in selected),
                             min_clearance_m=min(row["free_m"] for row in selected))
        shoots = [p for p in selected if "parent_xy" in p]
        if shoots:
            profile[lake].update(younger=len(shoots), colonies=len({tuple(p["parent_xy"]) for p in shoots}))
    return profile


def _managed(world, name):
    import unreal as u
    prefix = "ValeAquatic."+name+"."
    records = {}
    labels = {kind+"_"+variation for kind in KINDS for variation in submerged.VARIANTS}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for item in actor.tags:
            if not str(item).startswith(prefix):
                continue
            key = str(item)[len(prefix):]
            if key not in labels or key in records:
                raise RuntimeError(f"Unknown or duplicate underwater planting {item}")
            records[key] = actor
    return records


def _read(records):
    import unreal as u
    counts = {}
    digest = sha256()
    for key, actor in sorted(records.items()):
        [group] = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        kind, variant = key.split("_")
        assert group.static_mesh.get_path_name().split(".")[0] == path(kind, variant)
        assert not group.is_collision_enabled() and group.instance_end_cull_distance == DRAW_CM[kind]
        assert group.get_editor_property("num_custom_data_floats") == 3
        values = list(group.get_editor_property("PerInstanceSMCustomData"))
        count = group.get_instance_count()
        assert count and len(values) == count*3
        points = []
        for i in range(count):
            tf = group.get_instance_transform(i, True)
            p, q, scale = tf.translation, tf.rotation, tf.scale3d
            depth, vx, vy = values[i*3:i*3+3]
            assert .5 < depth < 14.01 and hypot(vx, vy) <= 1.14
            assert .54 <= scale.x <= 1.3 and abs(scale.x-scale.y)+abs(scale.x-scale.z) < .001
            points.append(struct.pack("<11i", *(round(v*10.) for v in (p.x, p.y, p.z)),
                                      *(round(v*10000.) for v in (q.x, q.y, q.z, q.w, scale.x, depth, vx, vy))))
        assert len(set(points)) == len(points)
        counts[key] = count
        digest.update(key.encode())
        digest.update(b"".join(sorted(points)))
    return dict(counts=counts, instances=sum(counts.values()), sha256=digest.hexdigest())


def inspect(world, region):
    return _read(_managed(world, profile_region(region)))


def place(world, region, **options):
    """Replace this region's own noncolliding aquatic groups. Caller saves the map."""
    import unreal as u
    from .. import vale_biomes as vb
    name = profile_region(region)
    scope = asset_scope(region)
    prior = _managed(world, name)
    rows = sample(region, **options)
    grouped = defaultdict(list)
    for item in rows:
        grouped[item["kind"], item["variant"]].append(item)

    def pose(p):
        tf = u.Transform()
        tf.translation = u.Vector(*(v*100. for v in p["p"]))
        tf.rotation = u.Quat(*p["q"])
        tf.scale3d = u.Vector(*(p["scale"],)*3)
        return tf

    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    created = {}
    try:
        for (kind, variant), instances in sorted(grouped.items()):
            key = kind+"_"+variant
            mesh = vb._load(path(kind, variant))
            c = u.ValeEditorTasks.make_group(world, mesh, [pose(row) for row in instances], DRAW_CM[kind], False)
            assert c
            owner = created[key] = c.get_owner()
            assert c.get_instance_count() == len(instances)
            c.set_cast_shadow(False)
            c.set_num_custom_data_floats(3)
            for i, row in enumerate(instances):
                for j, value in enumerate((row["depth_m"], *row["speed_xy"])):
                    assert c.set_custom_data_value(i, j, value, j == 2 and i == len(instances)-1)
            # Keep vegetation out of WaterInfo terrain and collision groups.
            owner.set_actor_label(name+" | "+kind+" "+variant)
            owner.set_folder_path("Vale/"+name+"/LakeBed")
            owner.set_editor_property("tags", ["ValeAquatic."+name+"."+key])
        report = _read(created)
        assert report["instances"] == len(rows)
    except Exception:
        for owner in created.values():
            editor.destroy_actor(owner)
        raise
    for owner in prior.values():
        assert editor.destroy_actor(owner)
    assert inspect(world, region) == report
    details = dict(region=name, groups=report, beds=describe(rows), placements=rows,
                   protection=protection(region, **{k: options[k] for k in ("reserves", "lanes", "crossing")
                                                   if k in options}))
    if options.get("colonies"):
        details["colonies"] = True
    vb.SAVED.mkdir(parents=True, exist_ok=True)
    (vb.SAVED/(scope+"Aquatic.json")).write_text(json.dumps(details, separators=(",", ":"), allow_nan=False),
                                                encoding="utf-8")
    u.log(f'VALE_BIOME Submerged {name} {report["instances"]} plants in {len(grouped)} mesh groups')
    return report
