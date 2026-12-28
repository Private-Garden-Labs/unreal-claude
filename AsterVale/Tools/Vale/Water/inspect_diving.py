"""Report the exact surface and submerged material controls in an isolated level.

Run via a read-only Python commandlet. No package is created or saved.
"""

import json
from pathlib import Path
import unreal as u

M = u.MaterialEditingLibrary


def path(obj):
    return obj.get_path_name() if obj else None


def graph(asset):
    """Keep enough information to inspect light-function parameter routing."""
    function = isinstance(asset, u.MaterialFunction)
    if function:
        nodes = M.get_material_function_expressions(asset)
        upstream = M.get_inputs_for_material_function_expression
    else:
        nodes = M.get_material_expressions(asset)
        upstream = M.get_inputs_for_material_expression
    result = {}
    for node in nodes:
        data = dict(sources=[src.get_name() if src else "" for src in upstream(asset, node)],
                    input_names=list(M.get_material_expression_input_names(node)),
                    pins=list(M.get_input_node_output_names_for_material_expression(node)))
        for field in ("parameter_name", "input_name", "output_name", "texture", "material_function",
                      "default_value", "preview_value", "r", "const_a", "const_b", "description"):
            try:
                v = node.get_editor_property(field)
            except Exception:
                continue
            data[field] = path(v) if isinstance(v, u.Object) else str(v)
        result[node.get_name()] = data
    return result


def describe(material):
    simple = isinstance(material, u.Material)
    function = "get_material_default_" if simple else "get_material_instance_"

    def values(kind, cast=lambda x: x):
        names = getattr(M, "get_" + kind + "_parameter_names")(material)
        read = getattr(M, function + kind + "_parameter_value")
        return {str(k): cast(read(material, k)) for k in names}

    report = dict(scalar=values("scalar"), switch=values("static_switch"),
                  vector=values("vector", lambda v: [v.r, v.g, v.b, v.a]),
                  texture=values("texture", path))
    if simple:
        expressions = M.get_material_expressions(material)
        report.update(nodes=len(expressions), functions=sorted({
            path(node.get_editor_property("material_function"))
            for node in expressions if isinstance(node, u.MaterialExpressionMaterialFunctionCall)
            and node.get_editor_property("material_function")
        }))
    else:
        report["parent"] = path(material.get_editor_property("parent"))
    return report


def main():
    level = "/Game/Vale/Water/Tests/L_Hydrology"
    world = u.EditorLoadingAndSavingUtils.load_map(level)
    if not world:
        raise RuntimeError(f"Missing test level {level}")
    report = dict(engine=u.SystemLibrary.get_engine_version(), bodies={}, materials={})
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    sources = {}
    for actor in actors:
        if not isinstance(actor, (u.WaterBodyLake, u.WaterBodyRiver, u.WaterBodyOcean)):
            continue
        component = actor.get_water_body_component()
        under = component.get_editor_property("underwater_post_process_material")
        settings = component.get_editor_property("underwater_post_process_settings")
        surface = component.get_water_material()
        sources.update({path(under): under, path(surface): surface})
        report["bodies"][actor.get_actor_label()] = dict(underwater=path(under), surface=path(surface),
            blend_radius=settings.get_editor_property("blend_radius"),
            blend_weight=settings.get_editor_property("blend_weight"))
    if not sources or None in sources:
        raise RuntimeError("Missing surface or post process")
    for suffix in ("M_UnderWater_PostProcess_Volume", "MI_UnderWater_PostProcess_Volume_Custom"):
        prototype = u.load_asset("/Water/Materials/PostProcessing/" + suffix)
        sources[path(prototype)] = prototype
    for name, material in sources.items():
        report["materials"][name] = describe(material)
    if "-valecaustics" in u.SystemLibrary.get_command_line().lower():
        report["graphs"] = {}
        root = "/Water/Caustics/Materials/"
        for suffix in ("LightFunctions/M_Caustics_LightFunction_Sun", "LightFunctions/M_Caustics_LightFunction_SubUV",
                       "Functions/WaterCaustics_SubUVAnimation", "Functions/WaterCaustics_SubUVAnimation_Depth",
                       "Functions/WaterCaustics_GerstnerWaves", "Functions/WaterCaustics_Static"):
            item = u.load_asset(root + suffix)
            if not isinstance(item, u.MaterialFunction):
                report["materials"][path(item)] = describe(item)
            report["graphs"][path(item)] = graph(item)
        main_post = u.load_asset("/Water/Materials/PostProcessing/M_UnderWater_PostProcess_Volume")
        report["graphs"][path(main_post)] = graph(main_post)
        report["textures"] = {}
        for texture in ("Caustics_Animated_01_HDR", "Caustics_Animated_01_HDR_Volume", "Caustics_Tiling_01_HDR"):
            t = u.load_asset("/Water/Textures/Caustics/" + texture)
            row = {k: str(t.get_editor_property(k)) for k in ("srgb", "compression_settings", "lod_group")}
            if isinstance(t, u.Texture2D):
                row["extent"] = [t.blueprint_get_size_x(), t.blueprint_get_size_y()]
            report["textures"][texture] = row
    folder = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "ValeWater"
    folder.mkdir(parents=True, exist_ok=True)
    (folder/"WaterDiving.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_WATER diving inventory {len(sources)} materials over {len(report['bodies'])} bodies")


if __name__ == "__main__":
    main()
