"""Read the actual Epic sample registry without saving its packages.

Invoke with Run.ps1 -ProjectPath <separate .uproject> -Script Dreams/inventory.py.
The private report stays under the destination project's Saved directory.
"""
from collections import Counter
import json
from pathlib import Path
import sys
import unreal as u

TOOLS = Path(__file__).resolve().parents[1]
OUT = TOOLS.parents[1] / "Saved" / "Vale" / "Dreams"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(TOOLS))
from Biomes.audit_biomes import assembly_manifest

REGISTRY = u.AssetRegistryHelpers.get_asset_registry()
REGISTRY.scan_paths_synchronous(["/Game"], False)
REGISTRY.wait_for_completion()


def info(msg):
    u.log(f"VALE_DREAMS {msg}")


def save(name, value):
    (OUT / f"{name}.json").write_text(json.dumps(value, indent=1, sort_keys=True), encoding="utf-8")


def scan():
    assets = REGISTRY.get_assets_by_path("/Game", recursive=True, include_only_on_disk_assets=True)
    by_type = Counter()
    packages = {}
    refs = u.AssetRegistryDependencyOptions()
    refs.include_hard_package_references = True
    refs.include_soft_package_references = True
    for a in assets:
        path = str(a.package_name)
        kind = str(a.asset_class_path.asset_name)
        if path in packages:
            continue
        by_type[kind] += 1
        deps = sorted({str(d) for d in REGISTRY.get_dependencies(path, refs) or []
                       if str(d) != path})
        packages[path] = [kind, deps]
    save("registry", packages)
    info(f"{len(packages)} unique packages, {by_type.most_common(16)}")
    levels = [p for p, (k, _) in packages.items() if k=="World" and "/ElectricDreams_" in p]
    info(f"levels = {levels}")
    graphs = {}
    assemblies = {}
    pcg = u.get_editor_subsystem(u.PCGEditorSubsystem)
    for path, (kind, deps) in sorted(packages.items()):
        if not path.startswith("/Game/PCG/"):
            continue
        if kind in ("PCGGraph", "PCGGraphInstance"):
            g = u.load_asset(path).get_const_pcg_graph()
            nodes = [n.get_settings() for n in g.nodes if n.get_settings()]
            contents = Counter(x.get_class().get_name() for x in nodes)
            graphs[path] = dict(nodes=dict(contents), graph=g.get_path_name(), dependencies=deps)
            try:
                graphs[path]["schema"] = pcg.get_graph_schema(g).export_text()
            except Exception as exc:
                info(f"Cannot export nested graph schema for {path}: {exc}")
        elif kind in ("PCGDataAsset","PCGBlueprintSettings") or kind.endswith("LoadDataAssetSettings"):
            obj = u.load_asset(path)
            try:
                assemblies[path] = assembly_manifest(obj)
            except Exception as exc:
                assemblies[path] = {"kind":kind, "access":str(exc), "dependencies":deps}
                if len(assemblies)==1:
                    info(f"Assembly API {dir(obj)}")
                    try:
                        legacy=obj.get_editor_property("blueprint_element_instance")
                        info(f"Legacy API {dir(legacy)}")
                    except Exception as err:
                        info(f"Legacy access {err}")
    save("graphs", graphs)
    save("assemblies", assemblies)
    info(f"Inspected {len(graphs)} PCG graphs and {len(assemblies)} assembly data assets")
    return levels


def inspect_level(level):
    # For the 4 km partitioned worlds enumerate the actor descriptors and their
    # dependencies instead of generating or loading every forest tile into RAM.
    world = u.EditorLoadingAndSavingUtils.load_map(level)
    if not world:
        raise RuntimeError(level)
    descs = []
    if world.get_world_partition() if hasattr(world, "get_world_partition") else (
            u.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(
                level.replace("/Game/", "/Game/__ExternalActors__/"), True)):
        descs = u.WorldPartitionBlueprintLibrary.get_actor_descs() or []
    actors = u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
    active = []
    for actor in actors:
        components = actor.get_components_by_class(u.PCGComponent)
        if not components:
            continue
        graphs = [c.get_graph().get_path_name() for c in components if c.get_graph()]
        active.append(dict(label=actor.get_actor_label(), path=actor.get_class().get_path_name(),
                           position=actor.get_actor_location().to_tuple(), graphs=graphs))
    data = dict(level=level, types=dict(Counter(a.get_class().get_name() for a in actors)),
                pcg=active, external=[str(d.actor_path) for d in descs])
    save(level.rsplit("/", 1)[-1], data)
    info(f"{level} | {len(actors)} actors | {len(active)} PCG owners | {len(descs)} external descriptors")
    u.SystemLibrary.collect_garbage()


def main():
    args = u.SystemLibrary.get_command_line().split()
    specific = next((s.split("=", 1)[1] for s in args if s.startswith("-DreamLevel=")), None)
    if specific:
        inspect_level(specific)
    else:
        levels = scan()
        if "-WithRegions" in args:
            for level in sorted(levels,reverse=True):
                if "/Breakdown_Levels/" not in level:
                    inspect_level(level)
        if "-WithBreakdowns" in args:
            for level in sorted(levels):
                if "/Breakdown_Levels/" in level:
                    inspect_level(level)


if __name__ == "__main__":
    main()
