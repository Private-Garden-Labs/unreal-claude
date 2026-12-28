"""Editor-only commit and readback for the short yard and path margins."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

import unreal as u

from . import yard
from .. import vale_biomes as vb
from ..inventory import pack
from ..scope import asset_scope, profile_region


def owners(world, region, plants=yard):
    prefix = plants.TAG+profile_region(region)+"."
    groups = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in actor.tags:
            if not str(tag).startswith(prefix):
                continue
            name = str(tag)[len(prefix):]
            if name in groups or name.rsplit(".", 1)[-1] not in plants.MESHES:
                raise RuntimeError(f"Unknown or duplicate planted margin {tag}")
            groups[name] = actor
    return groups


def measure(records,plants=yard):
    digest, counts, meshes = sha256(), {}, set()
    for key, actor in sorted(records.items()):
        _, kind = key.rsplit(".", 1)
        [component] = actor.get_components_by_class(u.InstancedStaticMeshComponent)
        path = component.static_mesh.get_path_name().partition(".")[0]
        assert path == plants.MESHES[kind]
        assert component.instance_end_cull_distance == plants.DRAW[kind]
        assert not component.is_collision_enabled() and not component.get_editor_property("cast_shadow")
        n = component.get_instance_count()
        points = {pack(component.get_instance_transform(i, True)) for i in range(n)}
        assert n and len(points) == n
        digest.update(key.encode())
        digest.update(b"".join(sorted(points)))
        counts[key] = n
        meshes.add(path)
    return dict(counts=counts, instances=sum(counts.values()), meshes=sorted(meshes), sha256=digest.hexdigest())


def inspect(world, region, plants=yard):
    return measure(owners(world, region, plants), plants)


def install(world, region):
    return commit(world,region,yard,yard.sample(region),"Yard")


def commit(world, region, plants, rows, label):
    """Replace only this profile's tagged actors. The caller saves the world."""
    name = profile_region(region)
    previous = owners(world, region, plants)
    grouped = defaultdict(list)
    for row in rows:
        tf = u.Transform()
        tf.translation = u.Vector(*(100.*v for v in row["p"]))
        tf.rotation = u.Quat(*row["q"])
        tf.scale3d = u.Vector(*row["scale"])
        grouped[plants.group_name(row)].append(tf)
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    created = {}
    try:
        for key, poses in sorted(grouped.items()):
            _, kind = key.rsplit(".", 1)
            mesh = vb._load(plants.MESHES[kind])
            group = u.ValeEditorTasks.make_group(world, mesh, poses, plants.DRAW[kind], False)
            if not group:
                raise RuntimeError(f"No plant group for {key}")
            actor = created[key] = group.get_owner()
            group.set_cast_shadow(False)
            group.set_editor_properties(dict(component_tags=[plants.TAG.rstrip(".")+"_"+kind],
                affect_distance_field_lighting=False, visible_in_ray_tracing=False,
                world_position_offset_disable_distance=1660, receives_decals=False))
            actor.set_editor_property("tags", [plants.TAG+name+"."+key])
            actor.set_actor_label(name+" | "+label+" | "+key)
            actor.set_folder_path("Vale/"+name+"/"+label)
        summary = measure(created,plants)
        assert summary["instances"] == len(rows)
    except Exception:
        for actor in created.values():
            editor.destroy_actor(actor)
        raise
    for actor in previous.values():
        assert editor.destroy_actor(actor)
    assert inspect(world, region, plants) == summary
    detail = dict(region=name, groups=summary, sites=dict(Counter(r["plot"] for r in rows)), placements=rows)
    output = vb.SAVED/(asset_scope(region)+label+".json")
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(json.dumps(detail, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    u.log(f"VALE_BIOME {name} {label} {len(rows)} tufts at {len(detail['sites'])} sites")
    return summary
