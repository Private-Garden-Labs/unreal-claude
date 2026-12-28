"""Adapt the forest graph's uneven-ground check for wide deadwood footprints."""
import unreal as u


FOREST = "/Game/PCG/Graphs/Forest/PCGDemo_Forest"
PROJECTION = "/Game/PCG/Graphs/Forest/DiscardPointsInBumpyAreas"
LABEL = "Electric Dreams | "


def install(graph, enabled):
    """Wire in the source forest's first projection branch before random tilt."""
    nodes = {n.get_name(): n for n in graph.nodes}
    existing = [n for n in graph.nodes if str(n.node_title).startswith(LABEL)]
    if not existing and not enabled:
        return
    sampler, transform = nodes["SurfaceSampler_0"], nodes["TransformPoints_1"]
    if existing:
        if enabled:
            if len(existing) != 6:
                raise RuntimeError(f"Unexpected terrain filter structure on {graph.get_name()}")
            return
        for n in existing:
            graph.remove_node(n)
        if not graph.add_edge(sampler, "Out", transform, "In"):
            raise RuntimeError(f"Cannot restore {graph.get_name()} sampler")
        return
    source = u.load_asset(FOREST)
    projection = u.load_asset(PROJECTION)
    if not source or not projection:
        raise RuntimeError("Missing Electric Dreams forest terrain filter")
    donor = {n.get_name(): n for n in source.nodes}
    if not graph.remove_edge(sampler, "Out", transform, "In"):
        raise RuntimeError("Unknown PCG Biome Rocks surface chain")
    test, settings = graph.add_node_of_type(u.PCGSubgraphSettings)
    settings.set_subgraph(projection)
    test.node_title = LABEL+"Test trunk support"
    test.set_node_position(128, 486)
    # The legacy helper exposes Any, and its Difference can produce either
    # discrete points or a continuous spatial result. Resolve both explicitly.
    points, _ = graph.add_node_of_type(u.PCGCollapseSettings)
    points.node_title = LABEL+"Supported trunks"
    points.set_node_position(737, 486)
    spatial, typed = graph.add_node_of_type(u.PCGFilterByTypeSettings)
    typed.set_editor_property("target_type", points.input_pins[0].properties.allowed_types)
    spatial.node_title = LABEL+"Keep spatial data"
    spatial.set_node_position(478, 486)
    edges = [(sampler, "Out", test, "In"), (nodes["GetLandscapeData_0"], "Out", test, "Projection Target"),
             (test, "Out", spatial, "In"), (spatial, spatial.output_pins[0].properties.label, points, "In"),
             (points, "Out", transform, "In")]
    # Preserve the sample's two-metre probes and normal threshold. The larger
    # height tolerance admits a gently sloping forest floor below fallen timber.
    for i, (src, pin) in enumerate((("CreateAttribute_6", "SampleDistance"),
                                     ("CreateAttribute_3", "HeightThreshold"),
                                     ("CreateAttribute_1", "NormalThreshold"))):
        n, constant = graph.add_node_copy(donor[src].get_settings())
        if pin == "HeightThreshold":
            values = constant.get_editor_property("attribute_types")
            values.set_editor_property("double_value", 38.)
            constant.set_editor_property("attribute_types", values)
        n.node_title = LABEL+pin
        n.set_node_position(-310, 419+i*134)
        edges.append((n, "Out", test, pin))
    for src, out, dst, target in edges:
        if not graph.add_edge(src, out, dst, target):
            raise RuntimeError(f"Cannot connect {src.get_name()} to {dst.get_name()}.{target}")

