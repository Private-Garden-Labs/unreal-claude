"""Upgrade selected Electric Dreams assembly recipes for the Vale PCG Biome layer."""
from contextlib import contextmanager
from datetime import datetime
import itertools
import json
from pathlib import Path
import shutil
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import vale_biomes as vb
from Biomes.audit_biomes import assembly_manifest
from Biomes.Dreams import catalog as ed
from Biomes.Dreams import decay


LIB = u.EditorAssetLibrary
M = u.PCGMetadataAccessorHelpers
V = u.Vector
IDENTITY = u.Transform()
OWNER = "ValeElectricDreams"
BACKUP = vb.SAVED / "Backups" / datetime.now().strftime("%Y%m%d_%H%M%S_%f") / "Dreams"


def require(obj, message):
    if not obj:
        raise RuntimeError(f"Electric Dreams adaptation failed at {message}")
    return obj


def load(path):
    return require(u.load_asset(path), path)


def soft(path):
    value = u.SoftObjectPath()
    if path and path != "None":
        value.import_text(path)
        require(value.export_text() == path, f"invalid reference {path}")
    return value


def generated(path, cls, source=None, refresh=False):
    """Create or refresh only project-owned derivatives. Leave source packages intact."""
    if not path.startswith(ed.ROOT+"/"):
        raise ValueError(f"Unexpected destination {path}")
    directory, name = path.rsplit("/", 1)
    if LIB.does_asset_exist(path):
        actual = load(path)
        if not isinstance(actual, cls) or not LIB.get_metadata_tag(actual, OWNER):
            raise RuntimeError(f"Unmanaged package at {path}")
        if refresh:
            file = Path(path.removeprefix(ed.ROOT+"/")+".uasset")
            actual_file = PROJECT / "Content" / (path.removeprefix("/Game/")+".uasset")
            if actual_file.exists():
                (BACKUP / file.parent).mkdir(parents=True, exist_ok=True)
                shutil.copy2(actual_file, BACKUP / file)
            actual.modify()
        return actual, False
    tools = u.AssetToolsHelpers.get_asset_tools()
    if source:
        actual = tools.duplicate_asset(name, directory, load(source))
    else:
        actual = tools.create_asset(name, directory, cls, None)
    return require(actual, path), True


def save(obj, source):
    path = obj.get_path_name()
    require(path.startswith(ed.ROOT+"/"), path)
    LIB.set_metadata_tag(obj, OWNER, source)
    require(LIB.save_loaded_asset(obj, False), path)


def point_graph(name, recipe):
    """Replace the legacy display branch with Electric Dreams' hierarchy copier."""
    graph, new = generated(ed.recipe_graph(name), u.PCGGraph, ed.GRAPH)
    if new:
        nodes = {n.get_name(): n for n in graph.nodes}
        # Keep the original root-copy path and its Get Single Point actor query.
        query, root = nodes["DataFromActor_1"], nodes["CopyPoints_6"]
        for n in list(graph.nodes):
            if n not in (query, root):
                graph.remove_node(n)
        reader = graph.add_node_instance(load(recipe.legacy))
        reader.set_node_position(-128, -256)
        query.set_node_position(-128, 16)
        root.set_node_position(304, -352)
        copier, settings = graph.add_node_of_type(u.PCGSubgraphSettings)
        settings.set_subgraph(load(ed.HIERARCHY))
        copier.set_node_position(304, -96)
        graph.get_output_node().set_node_position(720, -208)
        for src, pin, dst, target in [
            (reader, "Root", root, "Source"),
            (reader, "Points", copier, "CopyPoints Source"),
            (query, "Out", copier, "CopyPoints Target"),
            (copier, "Out", graph.get_output_node(), "Out"),
        ]:
            require(graph.add_edge(src, pin, dst, target), f"{name} {pin} -> {target}")
        graph.description = (f"Resolve the {name} family from Electric Dreams. The source root and "
                             "hierarchy are returned to the PCG Biome data exporter.")
        save(graph, ed.GRAPH)
    sources = [n.get_settings() for n in graph.nodes if isinstance(n.get_settings(), u.PCGBlueprintSettings)]
    require(sources == [load(recipe.legacy)], f"wrong source for {name}")
    return graph


def placement_graph(name, asset):
    """Upgrade the original SmallAssemblyGraph to load the filtered UE 5.9 asset."""
    graph, new = generated(ed.placement_graph(name), u.PCGGraph, ed.GRAPH)
    if new:
        nodes = {n.get_name(): n for n in graph.nodes}
        graph.remove_node(nodes["Debug_4"])
        graph.remove_node(nodes["ExecuteBlueprint_0"])
        reader, settings = graph.add_node_of_type(u.PCGLoadDataAssetSettings)
        reader.set_node_position(-208, -256)
        settings.set_editor_property("asset", asset)
        settings.set_editor_property("synchronous_load", True)
        for pin, target in (("Root", "CopyPoints_6"), ("Points", "CopyPoints_2")):
            require(graph.add_edge(reader, pin, nodes[target], "Source"), f"{name} placement {pin}")
        spawn = nodes["StaticMeshSpawner_3"].get_settings()
        selector = spawn.get_editor_property("mesh_selector_parameters")
        selector.set_editor_properties(dict(attribute_name="Mesh", use_attribute_material_overrides=True,
                                             material_override_attributes=["Material"]))
        graph.description = (f"Stamp {name} at the owner transform with Epic's asset-selected mesh spawner. "
                             "Feed the typed point set and the source root through separate copies.")
        save(graph, ed.GRAPH)
    return graph


@contextmanager
def execute(graph, location, yaw, scale=1.):
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = require(editor.spawn_actor_from_class(u.PCGVolume, location, u.Rotator(0., 0., yaw)), "PCG volume")
    try:
        # The default PCGVolume has a non-unit scale which would stretch the kit.
        actor.set_actor_scale3d(V(scale, scale, scale))
        component = actor.pcg_component
        component.set_editor_properties(dict(
            regenerate_in_editor=False, generation_trigger=u.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND))
        component.set_graph(graph)
        require(u.ValeBiome.generate_and_wait([component], 240.), graph.get_name())
        yield component
    finally:
        require(editor.destroy_actor(actor), "PCG volume cleanup")


def from_graph(component, spec):
    """Extract the source transform and hierarchy after both graph paths have executed."""
    root, points = None, None
    outputs = component.get_generated_graph_output()
    for data, tag in zip(*outputs.get_typed_inputs()):
        props = data.const_metadata()
        names = {str(n) for n in props.get_attributes()[0]}
        if "Source" in names:
            root = data
            require(data.get_num_points() == 1, spec.legacy+" root")
            source = M.get_string_attribute_by_metadata_key(data.get_metadata_entry(0), props, "Source")
            require(source.split(".")[0] == spec.legacy, f"{source} does not match {spec.legacy}")
        elif {"ActorIndex", "ParentIndex", "IgnoreParentRotation", "IgnoreParentScale", "Mesh"} <= names:
            points = data
    require(root and points, "Electric Dreams graph outputs")
    props = points.const_metadata()
    raw = []
    for i in range(points.get_num_points()):
        key = points.get_metadata_entry(i)
        mesh = M.get_string_attribute_by_metadata_key(key, props, "Mesh")
        mat = M.get_string_attribute_by_metadata_key(key, props, "Material")
        raw.append(dict(index=i, mesh=mesh, material=mat, transform=points.get_transform(i),
                        actor=M.get_integer64_attribute_by_metadata_key(key, props, "ActorIndex"),
                        parent=M.get_integer64_attribute_by_metadata_key(key, props, "ParentIndex"),
                        low=points.get_bounds_min(i), high=points.get_bounds_max(i),
                        seed=points.get_seed(i)))
    require(raw and raw[0]["mesh"] == "None", "missing hierarchy root")
    return raw


def select(raw, recipe):
    """Keep approved source mesh families and repair links to omitted ancestors."""
    chosen = [p for p in raw if recipe.accepts(p["mesh"])]
    require(chosen, recipe.source)
    # A packed source actor can supply several mesh points with one ActorIndex.
    # Allocate one index per retained point and attach to the first matching node.
    original = {p["actor"]: p for p in raw}
    first = {}
    for i, p in enumerate(chosen, 1):
        first.setdefault(p["actor"], i)
    for i, p in enumerate(chosen, 1):
        prev = p["parent"]
        seen = {p["actor"]}
        while prev not in first and prev not in seen and prev in original:
            seen.add(prev)
            prev = original[prev]["parent"]
        parent = 0 if prev in seen else first.get(prev, 0)
        relative = p["transform"]
        if parent:
            relative = u.MathLibrary.make_relative_transform(relative, chosen[parent-1]["transform"])
        p.update(packed=i, link=parent, relative=relative)
    for p in chosen:
        cursor, depth, seen = p["link"], 1, set()
        while cursor:
            require(cursor not in seen, "hierarchy cycle")
            seen.add(cursor)
            cursor = chosen[cursor-1]["link"]
            depth += 1
        p["depth"] = depth
    return chosen


def bounds(chosen):
    low = [float("inf")]*3
    high = [-float("inf")]*3
    for p in chosen:
        for vertex in itertools.product(*zip(p["low"].to_tuple(), p["high"].to_tuple())):
            xyz = u.MathLibrary.transform_location(p["transform"], V(*vertex)).to_tuple()
            for i, value in enumerate(xyz):
                low[i] = min(value, low[i])
                high[i] = max(value, high[i])
    return V(*low), V(*high)


def create_data(asset, name, spec, chosen):
    root, points = u.PCGPointData(asset), u.PCGPointData(asset)
    low, high = bounds(chosen)
    base = u.PCGPoint()
    base.bounds_min, base.bounds_max, base.steepness = low, high, 1.
    root.set_points([base])
    rmeta = root.mutable_metadata()
    rmeta.create_string_attribute("Name", name, False)
    rmeta.create_soft_object_path_attribute("Source", soft(load(spec.legacy).get_path_name()), False)
    meta = points.mutable_metadata()
    for key in ("Mesh", "Material", "SkeletalMesh"):
        meta.create_soft_object_path_attribute(key, u.SoftObjectPath(), False)
    for key in ("ActorIndex", "ParentIndex", "HierarchyDepth", "SourcePoint"):
        meta.create_integer64_attribute(key, -1, False)
    meta.create_transform_attribute("RelativeTransform", IDENTITY, False)
    tag = "Vale_" + (spec.layer or "rock")
    meta.create_string_attribute("ComponentTags", tag, False)
    meta.create_bool_attribute("AllowCollision", spec.layer in ("rock", "canopy"), False)
    result = []
    # Match the PCGLevelToAsset dummy root convention. The stock Biome Core
    # AssemblyInstancer ignores its empty mesh, as does MeshSelectorByAttribute.
    blank = M.set_integer64_attribute(u.PCGPoint(), meta, "ActorIndex", 0)
    blank = M.set_integer64_attribute(blank, meta, "HierarchyDepth", 0)
    blank.bounds_min = blank.bounds_max = V()
    result.append(blank)
    refs = {p[key] for p in chosen for key in ("mesh", "material") if p[key] != "None"}
    paths = {}
    for path in refs:
        require(path.startswith("/Game/") and LIB.does_asset_exist(path), path)
        paths[path] = soft(path)
    for p in chosen:
        point = u.PCGPoint()
        point.transform = p["transform"]
        point.bounds_min, point.bounds_max = p["low"], p["high"]
        point.seed = p["seed"]
        for key, value in (("ActorIndex", p["packed"]), ("ParentIndex", p["link"]),
                           ("HierarchyDepth", p["depth"]), ("SourcePoint", p["index"])):
            point = M.set_integer64_attribute(point, meta, key, value)
        point = M.set_transform_attribute(point, meta, "RelativeTransform", p["relative"])
        point = M.set_soft_object_path_attribute(point, meta, "Mesh", paths[p["mesh"]])
        if p["material"] != "None":
            point = M.set_soft_object_path_attribute(point, meta, "Material", paths[p["material"]])
        result.append(point)
    points.set_points(result)
    collection = u.PCGDataCollection()
    collection.add_to_collection(root, "Root", [])
    collection.add_to_collection(points, "Points", [])
    asset.data.assign(collection)
    asset.name = "Vale "+name
    asset.description = str(spec.note or f"PCG Biome {spec.layer} variation from {spec.source}")


def verify(name, spec, raw=None):
    asset = load(ed.asset(name))
    manifest = assembly_manifest(asset)
    root = manifest["Root"]
    points = manifest["Points"]
    require(root["count"] == 1 and sum(points["Mesh"].values()) == points["count"]-1, name+" count")
    require("SOFT_OBJECT_PATH" == points["attributes"]["Mesh"], name+" metadata")
    data = {str(t.pin): b for b, t in zip(*asset.data.get_typed_inputs())}
    lo, hi = data["Root"].get_bounds_min(0), data["Root"].get_bounds_max(0)
    require(all(spec.accepts(p) or (name == "NurseLog" and decay.accepts(p))
                for p in points["Mesh"]), name+" unsuitable species")
    pts = data["Points"]
    prop = pts.const_metadata()
    provenance = {}
    for i in range(1, pts.get_num_points()):
        key = pts.get_metadata_entry(i)
        source = M.get_integer64_attribute_by_metadata_key(key, prop, "SourcePoint")
        parent = M.get_integer64_attribute_by_metadata_key(key, prop, "ParentIndex")
        depth = M.get_integer64_attribute_by_metadata_key(key, prop, "HierarchyDepth")
        require(0 <= parent < pts.get_num_points() and depth >= 1, name+" hierarchy")
        require(source not in provenance, name+" source reuse")
        provenance[source] = parent
        if source < 0:
            path = M.get_soft_object_path_attribute_by_metadata_key(key, prop, "Mesh").export_text()
            require(name == "NurseLog" and decay.accepts(path) and parent > 0, "orphan shelf")
        elif raw:
            actual = pts.get_transform(i)
            original = raw[source]
            require(actual == original["transform"], f"{name} source transform {source}")
            mesh = M.get_soft_object_path_attribute_by_metadata_key(key, prop, "Mesh").export_text()
            require(mesh == original["mesh"], name+" mismatch")
    sizes = dict(min_m=[round(v*.01, 3) for v in lo.to_tuple()],
                 max_m=[round(v*.01, 3) for v in hi.to_tuple()])
    return dict(asset=ed.asset(name), graph=ed.recipe_graph(name), source=spec.legacy,
                layer=spec.layer, instances=points["count"]-1, meshes=points["Mesh"],
                includes=len(set(points["Mesh"])), attachments=sum(bool(x) for x in provenance.values()),
                placement_graph=ed.placement_graph(name) if not spec.layer else None,
                note=spec.note, **sizes)


def build(refresh=False, names=None):
    records = {}
    if names is None:
        names = list(ed.RECIPES)
    for name in names:
        spec = ed.RECIPES[name]
        graph = point_graph(name, spec)
        asset, new = generated(ed.asset(name), u.PCGDataAsset, refresh=refresh)
        raw = None
        if new or refresh:
            location = V(*(v*100 for v in spec.move))
            with execute(graph, location, spec.yaw) as component:
                raw = from_graph(component, spec)
                chosen = select(raw, spec)
                if name == "NurseLog":
                    decay.attach(chosen)
                create_data(asset, name, spec, chosen)
                save(asset, spec.legacy)
        if not spec.layer:
            placement_graph(name, asset)
        records[name] = verify(name, spec, raw)
        rec = records[name]
        if raw:
            retained = sum(p["index"] >= 0 for p in chosen)
            rec.update(source_points=len(raw), omitted=len(raw)-1-retained, added=len(chosen)-retained)
        u.log(f"VALE_BIOME Dreams {name}: {rec['instances']} points on {rec['includes']} meshes")
    if set(names) == set(ed.RECIPES):
        vb.SAVED.mkdir(exist_ok=True, parents=True)
        (vb.SAVED / "Dreams.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records


if __name__ == "__main__":
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    args = u.SystemLibrary.get_command_line().split()
    specific = next((v.split("=")[1].split(",") for v in args if v.startswith("-Assemblies=")), None)
    build("-RefreshDreams" in args, specific)

