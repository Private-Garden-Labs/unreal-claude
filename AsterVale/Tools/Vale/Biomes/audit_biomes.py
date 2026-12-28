"""Read the installed sample level, graph hierarchy and data assets without saving."""
from collections import Counter
import json
from pathlib import Path

import unreal as u


def _path(asset):
    return asset.get_path_name() if asset else None


def assembly_manifest(asset):
    """Inventory the exact root, attributes and source meshes in an Epic assembly."""
    data, tags = asset.data.get_typed_inputs()
    result = {}
    for blob, tag in zip(data, tags):
        metadata = blob.const_metadata
        if callable(metadata):
            metadata = metadata()
        names, types = metadata.get_attributes()
        attributes = {str(n): t.name for n, t in zip(names, types)}
        info = dict(count=blob.get_num_points(), attributes=attributes)
        read = u.PCGMetadataAccessorHelpers.get_soft_object_path_attribute_by_metadata_key
        for field in ("Source", "Mesh", "Material", "SkeletalMesh"):
            if attributes.get(field) == "SOFT_OBJECT_PATH":
                entries = Counter(read(blob.get_metadata_entry(i), metadata, field).export_text()
                                  for i in range(blob.get_num_points()))
                entries.pop("None", None)
                info[field] = dict(sorted(entries.items()))
        result[str(tag.pin)] = info
    return result


def audit():
    root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "ValeBiome"
    root.mkdir(exist_ok=True, parents=True)
    sample, core = "/PCGBiomeSample", "/PCGBiomeCore"
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([sample, core], False)
    paths = [str(d.package_name) for folder in (sample, core)
             for d in registry.get_assets_by_path(folder, True)
             if "__External" not in str(d.package_name)]
    level = sample + "/Maps/BiomeSampleLevel"
    world = u.EditorLoadingAndSavingUtils.load_map(level)
    if not world:
        raise RuntimeError(f"Unable to load installed level {level}")
    descs = u.WorldPartitionBlueprintLibrary.get_actor_descs()
    # The spatial blueprint actors are external packages in 5.9. Loading the
    # world alone misses all of the authored local and global biome actors.
    guids = [d.guid for d in descs if "Biome" in str(d.actor_path).split(":")[-1]
             or "PCGSpecific" in str(d.actor_path)]
    u.WorldPartitionBlueprintLibrary.load_actors(guids)
    actors = []
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        components = actor.get_components_by_class(u.PCGComponent)
        if not components:
            continue
        actors.append(dict(
            label=actor.get_actor_label(), blueprint=_path(actor.get_class()),
            tags=[str(t) for t in actor.tags], definition=_path(getattr(actor, "definition", None)),
            assets=[_path(a) for a in getattr(actor, "assets", [])],
            runtime_assets=[_path(a) for a in getattr(actor, "runtime_assets", [])],
            local_assets=len(getattr(actor, "local_assets", [])),
            graphs=[dict(graph=_path(c.get_graph()), generated=c.generated, seed=c.seed,
                         trigger=c.generation_trigger.name, partitioned=c.is_component_partitioned)
                    for c in components]))
    graphs = {}
    pcg = u.get_editor_subsystem(u.PCGEditorSubsystem)
    for path in [
        "/PCGBiomeCore/BiomeCore", "/PCGBiomeCore/LocalBiomeCore",
        "/PCGBiomeCore/Core/BiomeCore_RunGenerators", "/PCGBiomeCore/Core/BiomeCore_PerGeneratorLoop",
        "/PCGBiomeCore/Core/BiomeCore_DifferenceByPriority", "/PCGBiomeCore/Core/BiomeCore_SpawningLoop",
        "/PCGBiomeCore/Core/BiomeCore_ChildTransformLoop", "/PCGBiomeCore/Core/BiomeCore_AssemblyInstancer",
        "/PCGBiomeCore/Core/BiomeCore_PrepareChildRecursion", "/PCGBiomeCore/Core/BiomeCore_PrepareChildWeights",
        "/PCGBiomeCore/Core/BiomeCore_DifferenceByRecursionLevel", "/PCGBiomeCore/Transforms/BasicSecondaries",
        "/PCGBiomeCore/Core/BiomeCore_BuildRootAssetTable", "/PCGBiomeCore/Core/BiomeCore_Filters",
        "/PCGBiomeCore/Core/BiomeLocalCache_Spline", "/PCGBiomeCore/Core/BiomeLocalCache_Volume",
        "/PCGBiomeCore/GraphTemplates/TPL_BiomeCore_Generator",
        "/PCGBiomeCore/GraphTemplates/TPL_BiomeCore_Generator_Advanced",
        "/PCGBiomeCore/Runtime/BiomeCoreRuntime_Graph",
        "/PCGBiomeSample/Filters/BiomeFilter_Flow_Projection",
        "/PCGBiomeSample/Filters/BiomeFilter_SunExposure_Projection",
        "/PCGBiomeSample/Filters/BiomeFilter_WaterDistance_Level_Inst",
        "/PCGBiomeSample/BiomeGenerators/BiomesGenerator_SG_Sampler_Trees",
        "/PCGBiomeSample/BiomeGenerators/BiomesGenerator_SG_Sampler_Rocks",
    ]:
        graph = u.load_asset(path).get_const_pcg_graph()
        # Query raw nodes even for dynamic subgraphs without a default instance.
        # GetGraphStructure cannot resolve all such overrides in the runtime graph.
        nodes = Counter(n.get_settings().get_class().get_name() for n in graph.nodes if n.get_settings())
        graphs[path] = dict(source=_path(graph), nodes=dict(nodes), count=len(graph.nodes),
                            schema=pcg.get_graph_schema(graph).export_text())
    biomes = {}
    for name in ("BroadleafForest", "ConiferousForest", "MountainForest", "Desert", "Landslide"):
        definition = u.load_asset(f"{sample}/BiomeDefinitions/{name}").biome_definition
        assets = u.load_asset(f"{sample}/BiomeAssets/{name}")
        biomes[name] = dict(priority=definition.biome_priority, assets=[
            dict(mesh=_path(row.mesh), generator=_path(row.generator), weight=row.weight,
                 child=_path(row.child_assets), assembly=_path(row.assembly),
                 transform=_path(row.transform_graph), filters=row.filter_options.export_text())
            for row in assets.biome_assets])
    assemblies = {path: assembly_manifest(u.load_asset(path)) for path in sorted(paths)
                  if path.startswith(sample + "/PCGAssemblies/") and path.endswith("_PCG")}
    children = {}
    for path in sorted(paths):
        if path.startswith(sample + "/BiomeAssets/Child_") and not path.endswith("_Transform"):
            children[path] = [dict(mesh=_path(row.mesh), child=_path(row.child_assets),
                                   transform=_path(row.transform_graph), weight=row.weight)
                              for row in u.load_asset(path).biome_assets]
    result = dict(engine=u.SystemLibrary.get_engine_version(), level=level,
                  actor_descriptors=len(descs), pcg_actors=actors,
                  packages=sorted(paths), graphs=graphs, biomes=biomes,
                  assemblies=assemblies, children=children)
    (root / "EpicSample.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME audited {len(actors)} PCG actors, {len(graphs)} graphs, {len(paths)} packages")
    if len(actors) < 4 or len(assemblies) < 2 or not children:
        raise RuntimeError("Missing external sample actors, assemblies or child assets")


if __name__ == "__main__":
    audit()
