"""Measure contact under two stones from the reopened 1 mm support inventory.

The first method tests triangle contact. The second projects the bottom of
the upper mesh and top of the lower one onto a small world-space XY grid.
It estimates the contact patch for solid stones without overhanging hollows.
"""
import json
from math import ceil, hypot
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import contacts, support


STONE = "/Game/Megascans/3D_Assets/SandstoneBoulder/SM_SandstoneBoulder_04"


def inspect(source, data, package, lower, upper, step_cm=2.):
    import unreal as u
    from Biomes import vale_biomes as vb
    support.verify_tiles(source, data)
    points = [tf for b in source["batches"] if b["mesh"] == package for tf in support.instances(data, b)]
    def find(p):
        matching = [tf for tf in points if hypot(*(a-b for a, b in zip(tf, p))) < .01]
        if len(matching) != 1:
            raise ValueError(f"Expected one rock of type {package} at {p}")
        return matching[0]
    low, high = find(lower), find(upper)
    options = u.GeometryScriptCopyMeshFromAssetOptions()
    options.request_tangents = False
    mesh, state = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        vb._load(package), u.DynamicMesh(), options, u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(state).upper():
        raise RuntimeError(f"Geometry Script could not read {package}")
    def pose(tf):
        p = u.Transform()
        p.translation = u.Vector(*(100.*a for a in tf[:3]))
        p.rotation = u.Quat(*(a/hypot(*tf[3:7]) for a in tf[3:7]))
        p.scale3d = u.Vector(*tf[7:])
        return p
    _, hit = u.GeometryScript_MeshComparison.is_intersecting_mesh(mesh, pose(low), mesh, pose(high))
    spatial = u.GeometryScript_MeshSpatial
    mesh, bvh = spatial.build_bvh_for_mesh(mesh)
    opts = u.GeometryScriptSpatialQueryOptions()
    bounds = source["meshes_cm"][package]
    boxes = [support.bounds(t, bounds) for t in (low, high)]

    def heights(tf, start, sign):
        axes = contacts.oriented(tf, bounds)[1]
        scales = tf[7:]
        ray = [axis[2]*sign/s for axis, s in zip(axes, scales)]
        direction = u.Vector(*(a/hypot(*ray) for a in ray))
        def cast(x, y):
            point = (x-tf[0], y-tf[1], start-tf[2])
            origin = u.Vector(*(100.*sum(a*b for a, b in zip(axis, point))/s
                                for axis, s in zip(axes, scales)))
            _, result, _ = spatial.find_nearest_ray_intersection_with_mesh(mesh, bvh, origin, direction, opts)
            if result.hit:
                return 100.*tf[2]+sum(x*s*axis[2] for x, s, axis in
                                      zip(result.hit_position.to_tuple(), scales, axes))
        return cast

    top = heights(low, boxes[0][5]+1., -1.)
    bottom = heights(high, boxes[1][2]-1., 1.)
    x0, y0 = (max(b[i] for b in boxes) for i in (0, 1))
    x1, y1 = (min(b[i] for b in boxes) for i in (3, 4))
    tested, overlap = [], []
    for j in range(ceil(100.*(y1-y0)/step_cm)):
        for i in range(ceil(100.*(x1-x0)/step_cm)):
            x, y = x0+.01*step_cm*(i+.5), y0+.01*step_cm*(j+.5)
            lower_z = top(x, y)
            if lower_z is None:
                continue
            upper_z = bottom(x, y)
            if upper_z is None:
                continue
            tested.append(lower_z-upper_z)
            if lower_z >= upper_z:
                overlap.append((x, y))
    mesh.reset()
    return dict(sha256=source["sha256"], package=package, lower=low, upper=high,
                triangles_meet=bool(hit), step_cm=step_cm, count=len(tested), touching=len(overlap),
                projected_contact_cm2=len(overlap)*step_cm**2,
                max_overlap_cm=round(max(tested), 3) if tested else None,
                centroid_m=[round(sum(axis)/len(axis), 3) for axis in zip(*overlap)])


def main():
    import unreal as u
    source, data, grids = support.load(support.SAVED / "AsterSupport.json")
    answer = inspect(source, data, STONE, (4.407, 2.042, 7.45), (3.918, 1.657, 8.652))
    (support.SAVED / "MillraceBoulder.json").write_text(json.dumps(answer, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Millrace boulder {answer}")


if __name__ == "__main__":
    main()
