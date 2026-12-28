"""Optional sidecar for terrain support checks outside Unreal.

Batch positions, rotations and scales use the exact bytes hashed by the
biome inspector. No source mesh geometry or materials are duplicated.
"""
from array import array
from hashlib import sha256
import json
import struct
import sys

from .scope import asset_scope


POINT = struct.Struct("<10i")


def pack(tf):
    p, q, scale = tf.translation, tf.rotation, tf.scale3d
    return POINT.pack(*(round(v*10.) for v in (p.x, p.y, p.z)),
                      *(round(v*10000.) for v in (q.x, q.y, q.z, q.w, scale.x, scale.y, scale.z)))


class Inventory:
    def __init__(self):
        self.payload = bytearray()
        self.meshes = {}
        self.rows = []
        self.notes = []
        self.failed = None

    def add(self, name, layer, mesh, points, group="biome"):
        if self.failed or not points:
            return
        try:
            path = mesh.get_path_name().split(".")[0]
            if path not in self.meshes:
                box = mesh.get_bounding_box()
                self.meshes[path] = [list(box.min.to_tuple()), list(box.max.to_tuple())]
            self.rows.append(dict(owner=name, layer=layer, mesh=path, group=group,
                                  offset=len(self.payload), instances=len(points)))
            self.payload.extend(b"".join(points))
        except Exception as error:
            if group == "biome":
                self.failed = str(error)
            else:
                self.notes.append(f"{name} {error}")

    def landmarks(self, world, region, inspect):
        import unreal as u
        from .Dreams import palette
        for name, actor in sorted(palette._managed(world, region["id"]).items()):
            try:
                inspect(actor, inventory=self, owner=name, group="assembly")
            except Exception as error:
                self.notes.append(f"{name} {error}")
        for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
            tags = [str(t) for t in actor.tags
                    if str(t).startswith(("Vale.Standard.", "Vale.Rock.", "Vale.Cleft."))]
            if not tags:
                continue
            try:
                if isinstance(actor, u.StaticMeshActor):
                    mesh = actor.static_mesh_component.static_mesh
                    # Hand-seated rock roofs are geology. Their overhang
                    # warrants a separate author check at the fixed sockets.
                    category = "strata" if tags[0].startswith("Vale.Cleft.") else "landmark"
                    self.add(tags[0], "canopy" if tags[0].startswith("Vale.Standard.") else "rock",
                             mesh, [pack(actor.get_actor_transform())], category)
                else:
                    for component in actor.get_components_by_class(u.InstancedStaticMeshComponent):
                        points = [pack(component.get_instance_transform(i, True))
                                  for i in range(component.get_instance_count())]
                        self.add(tags[0], "rock", component.static_mesh, points, "strata")
            except Exception as error:
                self.notes.append(f"{tags[0]} {error}")

    def save(self, folder, region, report):
        if self.failed:
            raise RuntimeError(self.failed)
        scope = asset_scope(region)
        name = scope+"Support"
        count = sum(row["instances"] for row in self.rows if row["group"] == "biome")
        if count != report["instances"]:
            raise RuntimeError(f"Incomplete biome readback {count} of {report['instances']}")
        from .Botany import sward
        grids = {}
        grid_names = ["height", "clearance"]
        if any(sward.path(k) in self.meshes for k in sward.ALL):
            grid_names.append("herb_space")
            if "wear" in region:
                grid_names.append("wear")
        for key in grid_names:
            field = region.get("structural_space", region.get(key)) if key == "clearance" else region.get(key)
            if not field or not hasattr(field, "data") or not hasattr(field, "half"):
                continue
            values = array("f", field.data)
            if sys.byteorder == "big":
                values.byteswap()
            grids[key] = dict(offset=len(self.payload), half=field.half, count=len(values))
            self.payload.extend(values.tobytes())
        summary = dict(format=1, region=region["id"], seed=region["seed"], grids=grids,
                       bounds=region["bounds"], tiles=report["tiles"], meshes_cm=self.meshes,
                       batches=self.rows, sha256=sha256(self.payload).hexdigest(),
                       water=getattr(region.get("water"), "stations", None), notes=self.notes)
        if "paths" in region:
            survey = dict(paths=list(region["paths"]), fields=list(region.get("fields", ())))
            packed = json.dumps(survey, separators=(",", ":"), allow_nan=False).encode("utf-8")
            summary["survey"] = dict(**survey, sha256=sha256(packed).hexdigest())
        if scope != region["id"]:
            summary["asset_scope"] = scope
        file, index = folder/(name+".bin"), folder/(name+".json")
        folder.mkdir(parents=True, exist_ok=True)
        data_tmp, meta_tmp = file.with_suffix(".bin.tmp"), index.with_suffix(".json.tmp")
        data_tmp.write_bytes(self.payload)
        meta_tmp.write_text(json.dumps(summary, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        data_tmp.replace(file)
        meta_tmp.replace(index)
        return index
