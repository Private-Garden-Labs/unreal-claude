"""Fit shelf fungi to the actual wood surface of Electric Dreams' fallen spruce."""
from collections import defaultdict
import json
import math

import unreal as u

from .. import vale_biomes as vb
from ..Botany import plants
from . import catalog


# Station in local mesh centimetres, outward direction, variation, scale, intended height.
STATIONS = ((-162., 1., "A", .88, 46.), (-198., 1., "B", .71, 41.),
            (-309., -1., "A", 1.12, 31.), (-358., -1., "B", .86, 28.))


def accepts(path):
    package = path.split(".")[0]
    return any(package == plants.path("Bracket", v) for v in ("A", "B"))


def _bark_frames():
    asset = vb._load(catalog.asset("NurseLog"))
    points = next(data for data, tag in zip(*asset.data.get_typed_inputs()) if str(tag.pin) == "Points")
    meta = points.const_metadata()
    accessor = u.PCGMetadataAccessorHelpers
    for i in range(1, points.get_num_points()):
        key = points.get_metadata_entry(i)
        path = accessor.get_soft_object_path_attribute_by_metadata_key(key, meta, "Mesh").export_text()
        if accepts(path):
            parent = accessor.get_integer64_attribute_by_metadata_key(key, meta, "ParentIndex")
            yield path, u.MathLibrary.make_relative_transform(points.get_transform(i), points.get_transform(parent))


def check_shelves(actors, options, replace=()):
    """Keep colonies with a supporting trunk, including across shared tile boundaries."""
    wood = options["mesh"].split(".")[0]
    frames = list(_bark_frames())
    supports = defaultdict(list)
    colonies = []
    cm = 2.
    for tile, actor in actors.items():
        if not tile.endswith("_Deadwood"):
            continue
        for ism in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            path = ism.static_mesh.get_path_name()
            if accepts(path):
                colonies.append((tile, ism, path))
            elif path.split(".")[0] == wood:
                for i in range(ism.get_instance_count()):
                    trunk = ism.get_instance_transform(i, True)
                    for child, frame in frames:
                        site = u.MathLibrary.transform_location(trunk, frame.translation)
                        supports[child, math.floor(site.x/cm), math.floor(site.y/cm)].append(site.to_tuple())
    attached = removed = 0
    error = 0.
    for tile, ism, path in colonies:
        orphans = []
        for i in range(ism.get_instance_count()):
            p = ism.get_instance_transform(i, True).translation.to_tuple()
            x, y = math.floor(p[0]/cm), math.floor(p[1]/cm)
            distance = min((math.dist(p, q) for a in range(x-1, x+2) for b in range(y-1, y+2)
                            for q in supports.get((path, a, b), ())), default=math.inf)
            if distance <= cm:
                attached += 1
                error = max(error, distance)
            else:
                orphans.append(i)
        if orphans:
            if tile not in replace:
                raise RuntimeError(f"Shelf fungi on {tile} lost their supporting trunk. Extend the update bounds.")
            removed += len(orphans)
            ism.modify()
            vb._require(ism.remove_instances(orphans), "clipping unsupported shelf fungi")
            if not ism.get_instance_count():
                ism.destroy_component(ism.get_owner())
    if removed and not attached and supports:
        raise RuntimeError("No shelf fungi matched their source bark frames. Check the NurseLog assembly.")
    return dict(attached=attached, clipped=removed, max_error_cm=round(error, 4))


def attach(chosen):
    """Use a cross section to find sound bark with room for each attachment."""
    [spruce] = [row for row in chosen if row["mesh"].endswith(".SM_FallenSpruce_01")]
    src = vb._load(spruce["mesh"])
    mesh, state = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        src, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(state).upper():
        raise RuntimeError(f"Unable to read the fallen spruce source mesh. Geometry Script returned {state}")
    spatial = u.GeometryScript_MeshSpatial
    mesh, bvh = spatial.build_bvh_for_mesh(mesh)
    opts = u.GeometryScriptSpatialQueryOptions()

    def hit(x, z, side):
        _, result, _ = spatial.find_nearest_ray_intersection_with_mesh(
            mesh, bvh, u.Vector(x, side*140., z), u.Vector(0., -side, 0.), opts)
        return result.hit_position.y if result.hit else None

    placements = []
    for i, (x, side, variant, scale, height) in enumerate(STATIONS):
        candidates = []
        # Sample both sides to reject twigs. A local patch must support both
        # neighbouring shelves and the centre of the colony.
        for z in range(19, 75, 2):
            contacts = [hit(x+dx*scale, z+dz*scale, side) for dx, dz in
                        ((0., 0.), (-6., 1.), (4., -1.), (0., -4.), (0., 4.))]
            other = hit(x, z, -side)
            if None in contacts or other is None:
                continue
            thickness = (contacts[0]-other)*side
            if thickness < 9.:
                continue
            spread = max(contacts)-min(contacts)
            score = spread+.12*abs(z-height)-.035*min(thickness, 41.)
            candidates.append((score, z, contacts[0], spread, thickness))
        if not candidates:
            raise RuntimeError(f"No supported bark surface at station {x}")
        _, z, y, spread, thickness = min(candidates)
        yaw = (0. if side > 0 else 180.) + (-4., 7., 4., -8.)[i]
        attach = u.Vector(x, y-.53*scale*side, z)
        relative = u.Transform(attach, u.Rotator(0., 0., yaw), u.Vector(scale, scale, scale))
        final = u.MathLibrary.compose_transforms(relative, spruce["transform"])
        asset = vb._load(plants.path("Bracket", variant))
        box = asset.get_bounding_box()
        chosen.append(dict(index=-1-i, mesh=asset.get_path_name(), material="None", transform=final,
                           packed=len(chosen)+1, link=spruce["packed"], relative=relative, depth=spruce["depth"]+1,
                           low=box.min, high=box.max, seed=12173+61*i))
        placements.append(dict(parent=spruce["mesh"], mesh=asset.get_path_name(), bark_cm=[x, y, z],
                               side=side, scale=scale, contact_range_cm=spread, thickness_cm=thickness,
                               attachment_cm=attach.to_tuple()))
    vb.SAVED.mkdir(exist_ok=True, parents=True)
    (vb.SAVED / "BarkContacts.json").write_text(json.dumps(placements, indent=2), encoding="utf-8")
    return placements

