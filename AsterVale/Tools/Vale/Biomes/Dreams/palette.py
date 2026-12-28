"""Public interface for biome palette blending and curated assembly placement.

Only authoring requires Unreal. blend() is also usable by a pure Python survey.
"""
from collections import Counter
import math
import re

from . import catalog as ed
from . import ivy


def windthrow(screen_ground=True):
    """Region option for the fallen-spruce pass. Trunk endpoints use mesh metres."""
    return dict(mesh="/Game/PCG/Assets/Meshes/SM_FallenSpruce_01", screen_ground=screen_ground, shelves=True,
                tail=(-6.16, 0., .45), head=(.13, 0., .45), radius=4.8)


def blend(palette, factor=1.):
    """Add low-frequency assembly variations while preserving the other weights."""
    if not math.isfinite(factor) or not 0. <= factor <= 2.:
        raise ValueError("factor must lie between 0 and 2")
    out = {}
    paths = {ed.asset(k) for k in ed.MIX}
    for key, items in palette.items():
        rows = [items] if isinstance(items, (str, dict)) else list(items)
        out[key] = [dict(mesh=item) if isinstance(item, str) else dict(item) for item in rows
                    if not isinstance(item, dict) or item.get("assembly") not in paths]
    # Keep the optional fallback layers independent if, for example, no conifers
    # were specified. A group has a single biome layer name in its metadata.
    for fallback, primary in (("conifer", "canopy"), ("scree", "rock")):
        if not out.get(fallback) and out.get(primary):
            out[fallback] = [dict(v) for v in out[primary]]
    if factor:
        for key, rows in out.items():
            additions = {k: v for k, v in ed.MIX.items() if ed.RECIPES[k].layer == key}
            if not rows or not additions:
                continue
            base = sum(float(r.get("weight", 1.)) for r in rows)
            remaining = 1.-factor*sum(v[0] for v in additions.values())
            for k, (share, scale, sink) in additions.items():
                rows.append(dict(assembly=ed.asset(k), weight=base*factor*share/remaining,
                                 scale=scale, sink=sink))
    return out


def pieces():
    """Return real geometry bounds, placement instructions and counts in metres."""
    from . import author
    return {name: author.verify(name, spec) for name, spec in ed.RECIPES.items() if not spec.layer}


def _tag(region):
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,40}", region):
        raise ValueError(f"Invalid region identifier {region!r}")
    return f"ValeDreams.{region}."


def _managed(world, region):
    import unreal as u
    prefix = _tag(region)
    managed = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in actor.tags:
            text = str(tag)
            if text.startswith(prefix):
                name = text[len(prefix):]
                if name in managed:
                    raise RuntimeError(f"Duplicate assembly {text}")
                managed[name] = actor
    return managed


def _validate(placements):
    result = {}
    for item in placements:
        name, kind = item["name"], item["kind"]
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", name) or name in result:
            raise ValueError(f"Expected a unique alphanumeric placement name, received {name!r}")
        if kind not in ed.RECIPES or ed.RECIPES[kind].layer:
            raise ValueError(f"Expected a manual assembly kind, received {kind!r}")
        values = [float(item[k]) for k in ("x", "y", "z")]
        yaw, scale = float(item.get("yaw", 0.)), float(item.get("scale", 1.))
        if not all(math.isfinite(v) for v in (*values, yaw, scale)) or scale <= 0.:
            raise ValueError(f"Nonfinite or nonpositive transform for {name}")
        result[name] = dict(kind=kind, xyz=values, yaw=yaw, scale=scale, collision=bool(item.get("collision", True)))
    return result


def _component_settings(ism, kind, collision):
    import unreal as u
    family = ed.family(ism.static_mesh.get_path_name())
    plant = family in {"Elderberry", "BeechFern", "EnglishIvy", "Periwinkle",
                       "YellowArchangel", "DeadLeaves", "EuropeanHornbeam"}
    wood = family in {"Roots", "ErosionRoots", "ForestRoots", "MossyForestRoots", "OldTreeBranch",
                      "OakBranch", "BrokenStump", "RottenTreeStump", "DeadTree"}
    solid = family in {"SandstoneBoulder", "MossyForestBoulder", "MossyForestRock", "MassiveSandstoneCliff",
                       "NordicBoulder", "LichenedForestBoulder", "Cliff", "CliffPart", "MassiveTundraRockFormation",
                       "TundraMossyBoulder", "MossyEmbankment", "Embankment", "SandstoneCliff", "HugeSandstoneCliff"}
    key = "shrub" if plant else "fallen" if wood else "rock"
    ism.modify()
    ism.set_editor_property("component_tags", ["Vale_"+key, "Dreams_"+kind])
    ism.set_collision_profile_name("BlockAll" if solid and collision else "NoCollision")
    draw = (350 if family == "EuropeanHornbeam" else 115) if plant else 235 if wood else (
        1550 if kind == "Escarpment" else 950 if kind == "Tor" else 460)
    ism.set_cull_distances(int(draw*84), draw*100)
    ism.set_editor_property("world_position_offset_disable_distance", 6800)


def inspect(world, region="Aster"):
    """Read back cooked actor components without running any PCG graph."""
    import unreal as u
    from .. import vale_biomes as vb
    result = {}
    for name, actor in sorted(_managed(world, region).items()):
        [kind] = [str(t).removeprefix("ValeDreamsKind.") for t in actor.tags if str(t).startswith("ValeDreamsKind.")]
        if actor.get_components_by_class(u.PCGComponent):
            raise RuntimeError(f"Live PCG component on stamp {name}")
        report = vb._signature(actor)
        report.update(kind=kind)
        if ivy.TAG in map(str, actor.tags):
            if name not in ivy.OBSERVED or kind != "RootBank" or region != "Aster":
                raise RuntimeError(f"Unexpected ivy trim on {name}")
            report["trimmed_source"] = ivy.SOURCE
        result[name] = report
    return result


def place(world, placements, region="Aster", replace_all=False, *, trim_ivy=False):
    """Stamp ground-anchored assemblies. The caller owns map saving.

    Pass a list of dicts containing name, kind, x, y, z, optional yaw and scale.
    Coordinates are in metres. Only named stamps are replaced by default. Set
    replace_all to retire other authored Dreams stamps for the same region.
    trim_ivy applies only to the five surveyed Aster perches in Dreams.ivy.
    """
    import unreal as u
    from . import author
    from .. import vale_biomes as vb
    rows = _validate(placements)
    old = _managed(world, region)
    if not rows and replace_all:
        raise ValueError("Refusing replacement without any new placed assemblies")
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    new = {}
    manifests = {}
    try:
        for name, item in rows.items():
            kind, xyz = item["kind"], item["xyz"]
            graph = author.load(ed.placement_graph(kind))
            if kind not in manifests:
                manifests[kind] = author.verify(kind, ed.RECIPES[kind])
            p = u.Vector(*(v*100 for v in xyz))
            with author.execute(graph, p, item["yaw"], item["scale"]) as comp:
                stamp = author.require(comp.clear_pcg_link(), f"empty {name} stamp")
            new[name] = stamp
            stamp.set_actor_label(f"{region} | {kind} | {name}")
            stamp.set_folder_path(f"Vale/{region}/Assemblies")
            stamp.set_editor_property("tags", [_tag(region)+name, "ValeDreamsKind."+kind])
            components = stamp.get_components_by_class(u.InstancedStaticMeshComponent)
            expected = Counter(manifests[kind]["meshes"])
            target = ivy.verified(region, name, item) if trim_ivy else None
            if target:
                ivy.remove(stamp, components, target)
                expected[ivy.MESH+".SM_EnglishIvy_07"] -= 1
            counts = Counter()
            for ism in components:
                counts[ism.static_mesh.get_path_name()] += ism.get_instance_count()
                _component_settings(ism, kind, item["collision"])
            if counts != expected:
                raise RuntimeError(f"{name} incomplete. Missing {expected-counts}, extra {counts-expected}")
            vb._signature(stamp)
            u.log(f"VALE_BIOME Stamped {name}, {kind}, {sum(counts.values())} meshes")
    except Exception:
        for stamp in new.values():
            editor.destroy_actor(stamp)
        raise
    for name, actor in old.items():
        if replace_all or name in new:
            author.require(editor.destroy_actor(actor), f"old {name}")
    return inspect(world, region)

