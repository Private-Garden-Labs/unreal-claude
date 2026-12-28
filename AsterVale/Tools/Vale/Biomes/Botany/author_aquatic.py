"""Create just the freshwater meshes and material using UE Geometry Script."""
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes.Botany import aquatic, author, submerged
from Biomes.vale_biomes import _disabled


CURRENT = """
// Horizontal site velocity in m/s comes from the Water survey. The exposed
// shoal receives a short orbital swell that dies away down the shelf.
float now = Study < 0. ? Elapsed : Study;
float2 xy = World.xy;
float stage = .02 * round((Basin.b-.38)*30.);
float depth = max(.08,WaterDepth+stage);
float2 drift = float2(Along,Across);
float speed = length(drift);
float2 axis = speed > .001 ? drift/max(speed,.001) : float2(.8,.6);
float2 side = float2(-axis.y,axis.x);
float wave = sin(dot(xy,float2(.0097,-.0046)) - now*1.72);
float surge = cos(dot(xy,float2(.0031,.007)) - now*.89);
float tremor = sin(dot(xy,float2(-.0173,.012)) + now*2.51 + Seed*4.9);
float energy = (.33+.67*saturate(Weather.b)) * exp(-.28*depth) * (1.-.86*saturate(Season.b));
float2 sweep = axis*(energy*(3.46*wave+1.25*surge)+saturate(speed)*2.87+.34*surge);
sweep += side*(energy*(1.17*surge+.47*tremor)+.44*sin(now*.72+Seed*4.));
float w = saturate(Compliance);
return float3(sweep*w,-.016*w*dot(sweep,sweep));
"""

PIGMENT = """
float edge = smoothstep(.39,.5,abs(UV.x-.5));
float rib = 1.-smoothstep(.0,.046,abs(UV.x-.5));
float strands = cos(33.*UV.x+sin(7.*UV.y))*.038;
float luma = dot(Leaf,float3(.21,.72,.07));
float age = saturate(Season.g)*(.24+.09*Seed);
float3 blade = lerp(Leaf,luma*float3(1.19,.87,.34),age);
// Attenuation belongs to Epic Water. Keep this term restricted to anatomy.
return saturate(blade * (.85+.22*Seed + rib*.21 + strands + .064*edge));
"""


def material(refresh):
    a = author
    edit = u.MaterialEditingLibrary
    mat = a.previous(aquatic.MATERIAL, refresh)
    if mat and not refresh:
        return mat
    if not mat:
        mat = a.checked(u.AssetToolsHelpers.get_asset_tools().create_asset(
            aquatic.MATERIAL.rsplit("/", 1)[1], aquatic.ROOT, u.Material,
            u.MaterialFactoryNew()), "create freshwater material")
    edit.delete_all_material_expressions(mat)
    mat.set_editor_properties(dict(shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
                                   two_sided=True, used_with_instanced_static_meshes=True,
                                   always_evaluate_world_position_offset=True,
                                   dithered_lod_transition=True,
                                   max_world_position_offset_displacement=100.*aquatic.WPO))

    def node(kind, **fields):
        value = a.checked(edit.create_material_expression(
            mat, getattr(u, "MaterialExpression"+kind), 0, 0), kind)
        if fields:
            value.set_editor_properties(fields)
        return value

    def wire(value, target, key):
        source, pin = value if isinstance(value, tuple) else (value, "")
        a.checked(edit.connect_material_expressions(source, pin, target, key), key)

    def code(label, text, **values):
        pins = []
        for key in values:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        expr = node("Custom", description=label, inputs=pins, code=text,
                    output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for key, value in values.items():
            wire(value, expr, key)
        return expr

    def output(expr, slot):
        a.checked(edit.connect_material_property(expr, "", getattr(u.MaterialProperty, "MP_"+slot)), slot)

    climate = a.checked(u.load_asset(a.CLIMATE), a.CLIMATE)
    weather, basin, season = (node("CollectionParameter", collection=climate, parameter_name=k)
                              for k in ("Weather", "Watershed", "Harvest"))
    seed = node("PerInstanceRandom")
    vertex = node("VertexColor")
    color = code("Freshwater leaf margins", PIGMENT, Leaf=vertex, UV=node("TextureCoordinate"),
                 Season=season, Seed=seed)
    output(color, "BASE_COLOR")
    transmission = node("Multiply", const_b=.36)
    wire(color, transmission, "A")
    output(transmission, "SUBSURFACE_COLOR")
    output(node("Constant", r=.62), "ROUGHNESS")
    output(node("Constant", r=.22), "SPECULAR")
    data = [node("PerInstanceCustomData", data_index=j, const_default_value=value)
            for j, value in enumerate((1.3, .075, -.025))]
    flow = code("Submerged current and orbital motion", CURRENT, Seed=seed, Compliance=(vertex, "A"),
                WaterDepth=data[0], Along=data[1], Across=data[2], Weather=weather, Basin=basin, Season=season,
                World=node("WorldPosition", world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS),
                Elapsed=node("Time"), Study=node("ScalarParameter", parameter_name="StudySeconds", default_value=-1.))
    output(flow, "WORLD_POSITION_OFFSET")
    edit.layout_material_expressions(mat)
    return a.save(mat)


def screens(kind):
    return (1., .087, .035) if kind in ("LakeMoss", "Quillwort") else (1., .113, .034)


def verify():
    sub = author.editor()
    checked = author.checked
    mat = checked(u.load_asset(aquatic.MATERIAL), aquatic.MATERIAL)
    for key in ("always_evaluate_world_position_offset", "used_with_instanced_static_meshes", "two_sided"):
        checked(mat.get_editor_property(key), key)
    checked(mat.get_editor_property("max_world_position_offset_displacement") == 100.*aquatic.WPO, "sway bounds")
    records = {}
    for kind in submerged.SPECIES:
        for v in submerged.VARIANTS:
            path = aquatic.path(kind, v)
            mesh = checked(u.load_asset(path), path)
            checked(mesh.get_num_lods() == 3, f"{path} LOD count")
            checked(len(mesh.static_materials) == 1 and mesh.get_material(0) == mat, f"{path} material")
            checked(sub.has_vertex_colors(mesh), f"{path} vertex colours")
            checked(sub.get_simple_collision_count(mesh) == 0, f"{path} collision")
            lods = [mesh.get_num_triangles(i) for i in range(3)]
            expected = [len(submerged.model(kind, v, i).triangles) for i in range(3)]
            checked(lods == expected, f"{path} triangles {lods} expected {expected}")
            checked(all(mesh.get_num_sections(i) == 1 for i in range(3)), f"{path} sections")
            sizes = list(sub.get_lod_screen_sizes(mesh))
            checked(len(sizes) == 3 and all(abs(x-y) < 1.e-4 for x, y in zip(sizes, screens(kind))),
                    f"{path} screens {sizes}")
            records[path] = dict(triangles=lods, screens=sizes, material=aquatic.MATERIAL,
                                 size_m=aquatic.size(kind, v))
    author.SAVED.mkdir(exist_ok=True, parents=True)
    (author.SAVED / "AquaticKit.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Submerged verified {len(records)} plants, {len(records)*3} LODs")
    return records


def build(refresh=False):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    mat = material(refresh)
    with _disabled(world, "Editor.AsyncStaticMeshCompilation"):
        for kind in submerged.SPECIES:
            for variant in submerged.VARIANTS:
                author.write_specimen(aquatic.path(kind, variant),
                                      lambda i: submerged.model(kind, variant, i), mat,
                                      u.Vector(10., 10., 2.), screens(kind), refresh)
        return verify()


if __name__ == "__main__":
    command = u.SystemLibrary.get_command_line().split()
    if "-VerifyAquatic" in command:
        verify()
    else:
        build(refresh="-RefreshAquatic" in command)
