"""Read stock leaf material links, used slots and switches. Saves only JSON."""
from pathlib import Path
import json
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import runtime_meshes, hillside
from Biomes.Seasons import sources as S
from Water.inspect_diving import describe, graph, path
import basin

M = u.MaterialEditingLibrary
PROJECT = Path(__file__).resolve().parents[4]
SAVED = PROJECT/"Saved"/"ValeBiome"


def properties(obj, fields):
    found = {}
    for field in fields:
        try:
            v = obj.get_editor_property(field)
        except Exception:
            continue
        found[field] = path(v) if isinstance(v, u.Object) else str(v)
    return found


def material(item):
    row = describe(item)
    row["options"] = properties(item, ("shading_model", "two_sided", "blend_mode",
        "use_material_attributes", "used_with_instanced_static_meshes", "used_with_nanite",
        "opacity_mask_clip_value", "max_world_position_offset_displacement",
        "dithered_lod_transition", "enable_tessellation", "base_property_overrides"))
    if isinstance(item, u.Material):
        outputs = {}
        for key in ("BASE_COLOR", "NORMAL", "ROUGHNESS", "SUBSURFACE_COLOR", "SPECULAR",
                    "WORLD_POSITION_OFFSET", "MATERIAL_ATTRIBUTES", "OPACITY", "OPACITY_MASK",
                    "EMISSIVE_COLOR", "AMBIENT_OCCLUSION", "FRONT_MATERIAL"):
            prop = getattr(u.MaterialProperty, "MP_"+key, None)
            if prop is None:
                continue
            try:
                src = M.get_material_property_input_node(item, prop)
            except Exception:
                # The traditional and Substrate front-material pins are
                # mutually exclusive on some older sample masters.
                continue
            if src:
                outputs[key] = (src.get_name(), M.get_material_property_input_node_output_name(item, prop))
        row["outputs"] = outputs
    return row


def links(item):
    nodes = graph(item)
    exprs = M.get_material_expressions(item) if isinstance(item, u.Material) else M.get_material_function_expressions(item)
    for node in exprs:
        row = nodes[node.get_name()]
        row["outputs"] = list(M.get_material_expression_output_names(node))
        row["xy"] = list(M.get_material_expression_node_position(node))
        row.update(properties(node, ("collection", "attribute_get_types", "attribute_set_types", "const_alpha",
                                    "g", "b", "a", "const_exponent", "input_type", "mask_r", "mask_g", "mask_b")))
    return nodes


def main():
    region = json.loads((PROJECT/"Saved"/"Vale"/"Region.json").read_text(encoding="utf-8-sig"))
    meshes = runtime_meshes(region)
    meshes.update(i["mesh"] for rows in hillside.palette().values() for i in rows)
    meshes.update(S.TIMBER+shape for _, _, _, shape, _, _ in basin.STANDARDS)
    names = ("MF_TwoSided_Leaves", "MF_TwoSidedBaseColor", "MF_SimpleWind", "MF_HealthSeason",
             "MF_GenerateBranchMask", "MF_adjustTwoSidedBaseColor", "MF_generateTranslucency",
             "MF_WorldspaceColorVariation", "MF_TwoSidedRoughness", "MF_DistanceBasedOpacity")
    graphs, materials, slots, collections, errors = {}, {}, {}, {}, {}
    report = dict(engine=u.SystemLibrary.get_engine_version(), materials=materials, graphs=graphs,
                  slots=slots, collections=collections, errors=errors)
    for p in (S.TREES, S.SHRUBS, S.WOOD, S.LEAF, S.SHRUB, S.CUSTOM+"MF_CustomTranslucency",
              S.GLOBAL, S.CLIMATE, *(S.FUNCTIONS+k for k in names), *sorted(filter(S.managed, meshes))):
        try:
            asset = u.load_asset(p)
            if not asset:
                raise ValueError(f"Unknown package {p}")
            if isinstance(asset, u.StaticMesh):
                slots[p] = [dict(material=path(s.get_editor_property("material_interface")),
                                 slot=str(s.get_editor_property("material_slot_name")))
                            for s in asset.get_editor_property("static_materials")]
            if isinstance(asset, u.MaterialParameterCollection):
                collections[p] = {str(par.get_editor_property("parameter_name")):
                                  str(par.get_editor_property("default_value"))
                                  for k in ("scalar_parameters", "vector_parameters")
                                  for par in asset.get_editor_property(k)}
            if isinstance(asset, (u.Material, u.MaterialInstanceConstant)):
                materials[p] = material(asset)
            if isinstance(asset, (u.Material, u.MaterialFunction)):
                graphs[p] = links(asset)
        except Exception as exc:
            errors[p] = str(exc)
    dest = SAVED/"LeafSources.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    u.log(f"VALE_BIOME Leaf inventory {len(materials)} materials, {len(graphs)} graphs, {len(slots)} meshes")
    if errors:
        raise RuntimeError(f"Leaf inventory needs attention: {errors}")


if __name__ == "__main__":
    main()
