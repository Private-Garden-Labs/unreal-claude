"""Short clover and fine grass recruited from the actual grazed PCG patches."""
from collections import Counter, defaultdict
from hashlib import sha256
from math import cos, floor, hypot, sin, sqrt, tau
import json
from random import Random

from . import regrowth
from .forms import on_slope
from .grazing import Grazing
from ..habitat import ramp
from ..inventory import pack
from ..scope import asset_scope, profile_region


def _plots(region):
    return [p for p in Grazing(region.get("pastures", ())).plots if p[-1]]


def _bases(region, hosts):
    """Millimetre coordinates match the packed result of a map inspection."""
    for label, a, b, rx, ry, _ in _plots(region):
        local = {(round(x*1000), round(y*1000)) for x, y in hosts
                 if abs(x-a) < rx+1. and abs(y-b) < ry+1.}
        bases = sorted((i, j) for i, j in local if hypot((i*.001-a)/(rx+.87), (j*.001-b)/(ry+.87)) <= 1.)
        if not bases:
            raise ValueError(f"No PCG grass hosts around {label}")
        for u, v in bases:
            seed = sha256(f"{region['seed']}:{label}:{u}:{v}".encode()).digest()[:8]
            yield label, a, b, rx, ry, u*.001, v*.001, Random(seed)


def sample(region, hosts):
    """Return world-metre poses. Compete only inside the same paddock."""
    ground, water = region["height"], region["water"]
    free = region["herb_space"]
    crop = region.get("crop")
    candidates = []
    for label, a, b, rx, ry, u, v, rng in _bases(region, tuple(hosts)):
        cover = .49+.3*sin(.68*u+.76*v)+.21*cos(1.4*u-.33*v)
        attempts = 2+int(4.*cover+rng.random())
        for i in range(attempts):
            theta = rng.uniform(-.6, .6)+i*2.4
            distance = .77*sqrt((i+rng.random())/attempts)
            x, y = u+distance*cos(theta), v+distance*sin(theta)
            if hypot((x-a)/rx, (y-b)/ry) >= 1. or (crop and crop(x, y) > 0.):
                continue
            spread = .55+.34*sin(1.32*x-.65*y)+.15*cos(.96*x+1.79*y)
            clover = rng.random() < .045+.49*ramp(.45, .97, spread)
            kind = regrowth.CLOVER if clover else regrowth.GRASS
            size = rng.uniform(.86, 1.3)
            reach = regrowth.RADIUS[kind]*size
            if free(x, y) <= reach or water(x, y)[0] < reach+.17:
                continue
            z = ground(x, y)
            dx = (ground(x+.23, y)-ground(x-.23, y))/.46
            dy = (ground(x, y+.23)-ground(x, y-.23))/.46
            if hypot(dx, dy) > .42:
                continue
            q, _ = on_slope(dx, dy, rng.random()*tau)
            # Short browsed hollows and taller islands, each with a smaller
            # variation across the same clump. Cap local tips at 14.2 cm.
            rise = .48+.43*cover+rng.uniform(-.06, .13)
            pose = dict(plot=label, kind=kind, p=(x, y, z-.004), q=q, scale=(size, size, rise),
                        host=(u, v))
            candidates.append((rng.random(), x, y, pose))
    result, cells = [], defaultdict(list)
    for _, x, y, pose in sorted(candidates, key=lambda row: row[:3]):
        a, b, key = floor(x/.36), floor(y/.36), pose["plot"]
        if any(hypot(x-u, y-v) < .24 for i in range(a-1, a+2) for j in range(b-1, b+2)
               for u, v in cells.get((key, i, j), ())):
            continue
        cells[key, a, b].append((x, y))
        result.append(pose)
    return result


def _hosts(world, region):
    """The native overlap query avoids enumerating the entire grass layer."""
    import unreal as u
    from .. import vale_biomes as vb
    plots = [(u.Vector(x*100., y*100., region["height"](x, y)*100.), 100.*(max(a, b)+5.))
             for _, x, y, a, b, _ in _plots(region)]
    for actor in vb._managed(world, region).values():
        for c in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.component_has_tag("Vale_grass"):
                continue
            for center, radius in plots:
                for i in c.get_instances_overlapping_sphere(center, radius, True):
                    tf = c.get_instance_transform(i, True)
                    yield tf.translation.x*.01, tf.translation.y*.01


def _managed(world, name):
    import unreal as u
    prefix = "ValePasture."+name+"."
    records = {}
    for owner in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in owner.tags:
            if not str(tag).startswith(prefix):
                continue
            key = str(tag)[len(prefix):]
            if key.rsplit(".", 1)[-1] not in regrowth.SPECIES or key in records:
                raise RuntimeError(f"Unknown or duplicate pasture group {tag}")
            records[key] = owner
    return records


def _read(groups):
    import unreal as u
    counts, digest, paths = Counter(), sha256(), set()
    for key, owner in sorted(groups.items()):
        _, kind = key.rsplit(".", 1)
        [group] = owner.get_components_by_class(u.InstancedStaticMeshComponent)
        mesh = group.static_mesh.get_path_name().partition(".")[0]
        assert mesh == regrowth.path(kind)
        assert not group.is_collision_enabled() and not group.get_editor_property("cast_shadow")
        assert group.instance_end_cull_distance == regrowth.DRAW[kind]
        points = [pack(group.get_instance_transform(i, True)) for i in range(group.get_instance_count())]
        assert points and len(set(points)) == len(points)
        digest.update(key.encode())
        digest.update(b"".join(sorted(points)))
        counts[key] = len(points)
        paths.add(mesh)
    return dict(counts=dict(counts), instances=sum(counts.values()), meshes=sorted(paths), sha256=digest.hexdigest())


def inspect(world, region):
    return _read(_managed(world, profile_region(region)))


def install(world, region):
    """Replace only the short regrowth groups. The caller saves the map."""
    import unreal as u
    from .. import vale_biomes as vb
    name = profile_region(region)
    prior = _managed(world, name)
    rows = sample(region, _hosts(world, region))
    groups = defaultdict(list)
    for p in rows:
        tf = u.Transform()
        tf.translation = u.Vector(*(v*100. for v in p["p"]))
        tf.rotation = u.Quat(*p["q"])
        tf.scale3d = u.Vector(*p["scale"])
        groups[p["plot"]+"."+p["kind"]].append(tf)
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    created = {}
    try:
        for key, poses in sorted(groups.items()):
            _, kind = key.rsplit(".", 1)
            asset = vb._load(regrowth.path(kind))
            c = u.ValeEditorTasks.make_group(world, asset, poses, regrowth.DRAW[kind], False)
            if not c:
                raise RuntimeError(f"Cannot create {key}")
            owner = created[key] = c.get_owner()
            c.set_cast_shadow(False)
            c.set_editor_properties(dict(component_tags=["ValePasture_"+kind],
                affect_distance_field_lighting=False, visible_in_ray_tracing=False,
                world_position_offset_disable_distance=1660, receives_decals=False))
            owner.set_editor_property("tags", ["ValePasture."+name+"."+key])
            owner.set_actor_label(name+" | "+key)
            owner.set_folder_path("Vale/"+name+"/Grazing")
        report = _read(created)
        assert report["instances"] == len(rows)
    except Exception:
        for owner in created.values():
            editor.destroy_actor(owner)
        raise
    for owner in prior.values():
        assert editor.destroy_actor(owner)
    assert inspect(world, region) == report
    detail = dict(region=name, groups=report, plots=_plots(region), placements=rows)
    output = vb.SAVED/(asset_scope(region)+"Pasture.json")
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(json.dumps(detail, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    u.log(f"VALE_BIOME Grazing {name} {report['instances']} plants in {len(groups)} groups")
    return report
