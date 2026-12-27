"""Place visible pollinators on the actual reopened PCG flower and marsh layers."""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from math import atan2, degrees, floor, hypot, isfinite
import json
import struct

from ..Botany import plants, specimens
from ..Botany.forms import move, rgb
from ..habitat import ramp
from .anatomy import SPECIES


ROOT = "/Game/Vale/Biomes/Flight"
MATERIAL = ROOT+"/M_Vale_Flight"
HOSTS = {"Oxeye": "Copper", "Cattail": "Damselfly"}
MESHES = {species: ROOT+"/SM_Vale_"+species for species in SPECIES}
DRAW_CM = {"Copper": 2190, "Damselfly": 1790}
SPACING = {"Copper": 4.65, "Damselfly": 4.1}
PROBABILITY = {"Copper": .119, "Damselfly": .264}


@lru_cache(maxsize=8)
def sites(species, variation, layout):
    """Use authored disc centres, not the mesh pivot or an estimated height."""
    if layout not in (1, 2):
        raise ValueError(f"Unknown perch layout {layout}")
    model = specimens.model(species, variation, 0)
    tint = rgb("ffd65a" if species == "Oxeye" else "ab8852")
    target = tuple(min(v, .99) for v in tint)
    results = []
    for p, n, color, uv in zip(model.positions, model.normals, model.colors, model.uv):
        if uv == (.5, .5) and color[:3] == target:
            # Use the outer disc florets on a daisy or the shoulder of a spike.
            site = move(p, n, .081 if species == "Oxeye" else .042)
            bearing = None
            if species == "Cattail" and layout == 2:
                # Settle on the high shoulder opposite the cane's lean.
                # This perpendicular lies in the actual seed head cap.
                slope = hypot(n[0], n[1])
                x, y = (-n[0]/slope, -n[1]/slope) if slope else (-1., 0.)
                bearing = degrees(atan2(y, x))
                site = move(p, (x*n[2], y*n[2], slope), .52)
                # The inward tarsi sit roughly .32 cm inside the thorax.
                # Lower the body enough to meet the sloped cap there.
                site = move(site, n, -.32*slope)
            elif species == "Cattail":
                site = move(site, (1., 0., 0.), .28)
            results.append((site, color[3], bearing))
    if not results:
        raise ValueError(f"No supported landing points on {species} {variation}")
    return tuple(results)


def heads(species, variation, layout=1):
    return tuple((p, flex) for p, flex, _ in sites(species, variation, layout))


def azimuth(quat):
    x, y, z, w = quat
    return degrees(atan2(2.*(w*z+x*y), w*w+x*x-y*y-z*z))


def resting_yaw(host, bearing, random):
    # Face just inside the tangent with the long abdomen directed outward.
    # Alternate which side grips the stalk, and vary the heading by 8 degrees.
    offset = (98.+8.*((random*2.)%1.))*(1. if random < .5 else -1.)
    return (host+bearing+offset+180.)%360.-180.


def choose(plant, variation, position, seed, layout=1, host_yaw=0., host_scale=1.):
    """Stable rank, assigned head, phase, yaw and scale per real host."""
    name = HOSTS[plant]
    key = f"{seed}/{name}/{variation}/"+",".join(str(round(v*10.)) for v in position)
    raw = struct.unpack_from("<5I", sha256(key.encode()).digest())
    rank, phase, yaw, size = (n/4294967296. for n in raw[:4])
    options = sites(plant, variation, layout)
    point, flexibility, bearing = options[raw[4] % len(options)]
    angle = yaw*360.-180. if bearing is None else resting_yaw(host_yaw, bearing, yaw)
    scale = .96+.32*size
    if bearing is not None:
        scale = min(scale, host_scale*1.035)
    return dict(species=name, rank=rank, phase=phase, yaw=angle, scale=scale,
                local=point, flex=flexibility)


def select(candidates, density=1.):
    """Distribute independent perches, respecting spacing across tile edges."""
    if not isfinite(density) or density < 0.:
        raise ValueError("Flight density must be a nonnegative finite value")
    selected = []
    occupied = defaultdict(list)
    for entry in sorted(candidates, key=lambda row: (row["rank"], row["cm"])):
        species, point = entry["species"], entry["cm"]
        if entry["rank"] >= PROBABILITY[species]*entry["suitability"]*density:
            continue
        x, y = point[0]*.01, point[1]*.01
        spacing = SPACING[species]
        i, j = floor(x/spacing), floor(y/spacing)
        if any(hypot(a-x, b-y) < spacing
               for col in range(i-1, i+2) for row in range(j-1, j+2)
               for a, b in occupied.get((species, col, row), ())):
            continue
        occupied[species, i, j].append((x, y))
        selected.append(entry)
    return selected


def survey(world, region):
    import unreal as u
    from .. import vale_biomes as vb
    lookup = {plants.path(k, v): (k, v) for k in HOSTS for v in ("A", "B")}
    water = region.get("water")
    soil = region.get("height")
    clear = region.get("clearance")
    focus = region.get("focus")
    entries = []
    for tile, actor in sorted(vb._managed(world, region).items()):
        for component in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh = component.static_mesh.get_path_name().split(".")[0]
            if mesh not in lookup:
                continue
            plant, variation = lookup[mesh]
            for i in range(component.get_instance_count()):
                tf = component.get_instance_transform(i, True)
                root = tf.translation.to_tuple()
                q = tf.rotation
                choice = choose(plant, variation, root, region["seed"], region.get("perch_layout", 1),
                                azimuth((q.x, q.y, q.z, q.w)), tf.scale3d.x)
                perch = u.MathLibrary.transform_location(tf, u.Vector(*choice["local"])).to_tuple()
                x, y = perch[0]*.01, perch[1]*.01
                if clear and clear(x, y) <= .05:
                    continue
                if soil and perch[2]*.01-soil(x, y) < .15:
                    continue
                if water:
                    bank, stage = water(x, y)
                    if bank <= 0. and (plant == "Oxeye" or perch[2]*.01-stage < .12):
                        continue
                    if plant == "Cattail" and bank > 9.5:
                        continue
                # Favour the more distant open meadow less heavily. The PCG
                # host already supplies moisture, slope, light and soil limits.
                suitability = 1.
                if focus:
                    radius = region.get("focus_radius", 225.)
                    suitability = .39+.61*ramp(radius*1.72, radius*.82, hypot(x-focus[0], y-focus[1]))
                entries.append(dict(choice, cm=perch, host=mesh, root_cm=root, tile=tile,
                                    suitability=suitability))
    return entries


def _managed(world, region):
    import unreal as u
    prefix = "ValeFlight."+region["id"]+"."
    groups = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in actor.tags:
            if not str(tag).startswith(prefix):
                continue
            key = str(tag)[len(prefix):]
            if key not in SPECIES or key in groups:
                raise RuntimeError(f"Unknown or duplicate flight group {tag}")
            groups[key] = actor
    return groups


def _read(groups):
    import unreal as u
    counts = {}
    fingerprint = sha256()
    for species, actor in sorted(groups.items()):
        [group] = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        assert group.static_mesh.get_path_name().split(".")[0] == MESHES[species]
        assert not group.is_collision_enabled() and group.instance_end_cull_distance == DRAW_CM[species]
        assert group.get_editor_property("num_custom_data_floats") == 2
        values = list(group.get_editor_property("PerInstanceSMCustomData"))
        count = group.get_instance_count()
        assert count and len(values) == count*2
        records = []
        for i in range(count):
            tf = group.get_instance_transform(i, True)
            p, q = tf.translation, tf.rotation
            phase, wind = values[2*i:2*i+2]
            assert 0. <= phase <= 1. and 0. < wind <= 1.
            records.append(struct.pack("<3i5i", *(round(v*100.) for v in (p.x, p.y, p.z)),
                                       *(round(v*10000.) for v in (q.z, q.w, tf.scale3d.x, phase, wind))))
        assert len(set(records)) == len(records)
        counts[species] = count
        fingerprint.update(species.encode())
        fingerprint.update(b"".join(sorted(records)))
    return dict(counts=counts, sha256=fingerprint.hexdigest())


def inspect(world, region):
    return _read(_managed(world, region))


def place(world, region, density=1.):
    """Replace this region's groups only. The caller saves and reopens its map."""
    import unreal as u
    from .. import vale_biomes as vb
    name = vb._profile_region(region)
    scope = vb._asset_scope(region)
    previous = _managed(world, region)
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    candidates = survey(world, region)
    placements = select(candidates, density)
    created = {}
    try:
        for species in SPECIES:
            rows = [row for row in placements if row["species"] == species]
            if not rows:
                continue
            mesh = vb._load(MESHES[species])
            poses = [u.Transform(u.Vector(*r["cm"]), u.Rotator(0., 0., r["yaw"]),
                                 u.Vector(*(r["scale"],)*3)) for r in rows]
            component = u.ValeEditorTasks.make_group(world, mesh, poses, DRAW_CM[species], False)
            assert component and component.get_instance_count() == len(rows)
            owner = created[species] = component.get_owner()
            component.set_cast_shadow(False)
            component.set_num_custom_data_floats(2)
            for i, row in enumerate(rows):
                assert component.set_custom_data_value(i, 0, row["phase"], False)
                assert component.set_custom_data_value(i, 1, row["flex"], i == len(rows)-1)
            component.set_editor_property("component_tags", ["ValeFlight_"+species])
            owner.set_actor_label(name+" | "+species)
            owner.set_folder_path("Vale/"+name+"/Pollinators")
            owner.set_editor_property("tags", ["ValeFlight."+name+"."+species])
        report = _read(created)
    except Exception:
        for actor in created.values():
            editor.destroy_actor(actor)
        raise
    for actor in previous.values():
        assert editor.destroy_actor(actor)
    assert inspect(world, region) == report
    counts = Counter(item["species"] for item in candidates)
    vb.SAVED.mkdir(parents=True, exist_ok=True)
    (vb.SAVED / (scope+"Flight.json")).write_text(json.dumps(
        dict(region=name, layout=region.get("perch_layout", 1), candidates=counts, density=density,
             placements=placements, groups=report), indent=2),
        encoding="utf-8")
    u.log(f"VALE_BIOME Flight {name} {report['counts']} from {dict(counts)} candidates")
    return report
