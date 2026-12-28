"""Seasonal leaf slots on existing Aster stamps, retaining all original meshes.

Run install(world) after any procedural replacement and before saving the
level. inspect(world) verifies the same groups after reopening the level.
"""
from collections import Counter
from hashlib import sha256
import json

from . import sources as S
from ..scope import profile_region


OVERRIDES = {S.LEAF: S.ROOT+"/MI_HornbeamLeaves", S.SHRUB: S.ROOT+"/MI_ElderLeaves"}
FAMILY = {S.LEAF: "Hornbeam", S.SHRUB: "Elderberry"}

# These two Hornbeams carry explicit per-point art direction in Electric
# Dreams. Keep only the matching assembly, mesh and slot combinations.
PRESERVE = {
    ("ValeDreams", S.TIMBER+"Sapling_03", 0):
        S.HORNBEAM+"Materials/SimpleWind/MI_EuropeanHornbeam_TwoSidedBush",
    ("ValeBiome", S.TIMBER+"Forest_09", 0):
        "/Game/PCG/Assets/Materials/MI_EuropeanHornbeam_Forest_09_TwoSided_Inst",
}


def _package(material):
    return material.get_path_name().partition(".")[0] if material else None


def _scan(world, region, *, apply):
    import unreal as u
    name = profile_region({"id": region})
    prefix = ("ValeBiome."+name+".", "ValeDreams."+name+".", "Vale.Standard.")
    if name != "Aster":
        prefix = prefix[:2]
    changed = {key: u.load_asset(path) for key, path in OVERRIDES.items()} if apply else {}
    if apply and not all(changed.values()):
        raise RuntimeError("Run Seasons/author.py -BuildCanopy before seasonal foliage placement")
    rows = []
    components, counts, families = Counter(), Counter(), Counter()
    retained = Counter()
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        labels = [str(tag) for tag in actor.tags if str(tag).startswith(prefix)]
        if not labels:
            continue
        owner, = labels
        for component in actor.get_components_by_class(u.StaticMeshComponent):
            mesh = component.static_mesh
            path = _package(mesh)
            if not path or not S.managed(path):
                continue
            slots = component.get_num_materials()
            n = component.get_instance_count() if isinstance(component, u.InstancedStaticMeshComponent) else 1
            family = S.LEAF if path.startswith(S.TIMBER) else S.SHRUB
            wanted = OVERRIDES[family]
            foliage_slots = [i for i in range(slots) if _package(mesh.get_material(i)) == family]
            if not foliage_slots:
                raise RuntimeError(f"No supported broadleaf slot at {owner} on {path}")
            for idx in foliage_slots:
                existing = _package(component.get_material(idx))
                if existing and existing == PRESERVE.get((owner.partition(".")[0], path, idx)):
                    retained[existing] += n
                    continue
                if apply and existing == family:
                    component.modify()
                    component.set_material(idx, changed[family])
                    existing = _package(component.get_material(idx))
                if existing != wanted:
                    raise RuntimeError(f"Check leaf material at {owner} on {path} slot {idx}: {existing}")
            # Include every slot in the fingerprint so bark and stem changes
            # between the authoring pass and reload are visible to the caller.
            materials = [_package(component.get_material(i)) for i in range(slots)]
            if any(m in OVERRIDES.values() for i, m in enumerate(materials) if i not in foliage_slots):
                raise RuntimeError(f"Canopy material on a woody slot at {owner} on {path}")
            group = "standard" if owner.startswith("Vale.Standard.") else "assembly" if (
                owner.startswith("ValeDreams.")) else "biome"
            rows.append((owner, path, n, tuple(materials), bool(component.get_editor_property("cast_shadow"))))
            components[group] += 1
            counts[group] += n
            families[FAMILY[family]] += n
    if not rows:
        raise RuntimeError(f"No broadleaf components for {name}")
    stream = json.dumps(sorted(rows), separators=(",", ":"), ensure_ascii=True).encode()
    assets = sorted({r[1] for r in rows})
    return dict(sha256=sha256(stream).hexdigest(), components=dict(components), counts=dict(counts),
                retained_variants=dict(retained),
                families=dict(families), unique_meshes=len(assets), meshes=assets,
                materials=sorted(OVERRIDES.values()))


def install(world, region="Aster"):
    """Set only the leaf slots on owned actors, once per ISM component."""
    return _scan(world, region, apply=True)


def inspect(world, region="Aster"):
    """Require the persisted slot overrides and return deterministic totals."""
    return _scan(world, region, apply=False)


def expected(inventory):
    """Reconstruct expected coverage from the independent placement sidecar."""
    assets = set()
    components, counts, families = Counter(), Counter(), Counter()
    for row in inventory["batches"]:
        mesh, n, group = row["mesh"], row["instances"], row["group"]
        if not S.managed(mesh) or group not in ("landmark", "biome", "assembly"):
            continue
        if group == "landmark":
            group = "standard"
        assets.add(mesh)
        components[group] += 1
        counts[group] += n
        families[FAMILY[S.LEAF if mesh.startswith(S.TIMBER) else S.SHRUB]] += n
    return dict(components=dict(components), counts=dict(counts), families=dict(families),
                unique_meshes=len(assets), meshes=sorted(assets), materials=sorted(OVERRIDES.values()))
