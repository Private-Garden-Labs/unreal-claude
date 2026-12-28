"""UE 5.9 Geometry Script writer and readback for the meadow kit."""
from datetime import datetime
import json
from pathlib import Path
import shutil

import unreal as u

from ..vale_biomes import _disabled
from . import plants, specimens


LIB = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SAVED = PROJECT / "Saved" / "ValeBiome"
BACKUP = SAVED / "Backups" / datetime.now().strftime("%Y%m%d_%H%M%S_%f") / "Botany"
OWNER = "ValeBotany"
GRASS_WIND = "/Engine/Functions/Engine_MaterialFunctions01/WorldPositionOffset/SimpleGrassWind"
CLIMATE = "/Game/Vale/Climate/MPC_Vale"
LOD_SIZES = {
    "Grass": (1., .181, .056),
    "Oxeye": (1., .087, .032),
    "Lupin": (1., .096, .035),
    "Cattail": (1., .13, .047),
    "Reed": (1., .16, .049),
    "Oat": (1., .14, .046),
    "Bracket": (1., .062, .021),
    "Verge": (1., .123, .043),
}


def checked(result, operation):
    if not result:
        raise RuntimeError(f"Botany authoring failed during {operation}")
    return result


def previous(path, refresh):
    if not path.startswith(plants.ROOT + "/"):
        raise ValueError(f"Unexpected destination {path}")
    if not LIB.does_asset_exist(path):
        return None
    obj = checked(u.load_asset(path), path)
    if not refresh:
        return obj
    if not LIB.get_metadata_tag(obj, OWNER):
        raise RuntimeError(f"Refusing to overwrite an unrelated asset at {path}")
    file = PROJECT / "Content" / (path.removeprefix("/Game/") + ".uasset")
    if file.exists():
        BACKUP.mkdir(exist_ok=True, parents=True)
        shutil.copy2(file, BACKUP / file.name)
    obj.modify()
    return obj


def save(obj):
    checked(obj.get_path_name().startswith(plants.ROOT + "/"), "asset location")
    LIB.set_metadata_tag(obj, OWNER, "GeometryScript_v1")
    checked(LIB.save_loaded_asset(obj, False), obj.get_path_name())
    return obj


def material(refresh, cereal=False):
    path = plants.CEREAL if cereal else plants.MATERIAL
    mat = previous(path, refresh)
    if mat and not refresh:
        return mat
    if not mat:
        tools = u.AssetToolsHelpers.get_asset_tools()
        mat = checked(tools.create_asset(path.rsplit("/", 1)[1], plants.ROOT, u.Material,
                                         u.MaterialFactoryNew()), "create foliage material")
    M.delete_all_material_expressions(mat)
    mat.set_editor_properties(dict(
        shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True,
        dithered_lod_transition=True, max_world_position_offset_displacement=72. if cereal else 8.,
        # Epic's ISM pass can skip WPO on crops despite a nonzero draw
        # distance. Only oats require deformation for their seasonal height.
        always_evaluate_world_position_offset=cereal, used_with_instanced_static_meshes=True))

    def node(kind, **properties):
        n = checked(M.create_material_expression(mat, getattr(u, "MaterialExpression"+kind), 0, 0), kind)
        if properties:
            n.set_editor_properties(properties)
        return n

    def wire(source, target, key, pin=""):
        checked(M.connect_material_expressions(source, pin, target, key), f"{target.get_name()} {key}")

    def output(n, key):
        checked(M.connect_material_property(n, "", getattr(u.MaterialProperty, "MP_"+key)), key)

    def code(description, body, width=3, **terms):
        pins = []
        for label in terms:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", label)
            pins.append(pin)
        n = node("Custom", description=description, inputs=pins, code=body,
                 output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        for label, src in terms.items():
            wire(src[0], n, label, src[1]) if isinstance(src, tuple) else wire(src, n, label)
        return n

    vertex = node("VertexColor")
    random = node("PerInstanceRandom")
    climate = checked(u.load_asset(CLIMATE), CLIMATE)
    channels = {str(v.get_editor_property("parameter_name")) for v in climate.get_editor_property("vector_parameters")}
    if not {"Weather", "Harvest"} <= channels:
        raise RuntimeError("Run climate.py before generating the meadow materials")
    weather = node("CollectionParameter", collection=climate, parameter_name="Weather")
    season = node("CollectionParameter", collection=climate, parameter_name="Harvest")
    wet = code("Rain and retained moisture", """
return saturate(Atmosphere.g*.82 + Atmosphere.r*.29);
""", width=1, Atmosphere=weather)
    if cereal:
        color = code("Green culms to ripe straw and stubble", """
float brightness = dot(Pigment, float3(.2126, .7152, .0722));
float dry = saturate(Season.g);
float ripe = max(dry, smoothstep(.44, .99, saturate(Season.r)*.88 + dry*.42));
float3 spring = brightness * float3(.42, .77, .16);
float3 harvest = lerp(Pigment, brightness * float3(1.31, .94, .36), dry*.7);
return lerp(spring, harvest, ripe);
""", Pigment=vertex, Season=season)
    else:
        color = code("Fading leaves and seasonal blossom", """
float brightness = dot(Pigment, float3(.2126, .7152, .0722));
float leaf = smoothstep(.003, .095, Pigment.g-Pigment.b) * smoothstep(.001, .06, Flex);
float3 dry = brightness * float3(1.24, .93, .38);
float3 blades = lerp(Pigment, dry, saturate(Season.g) * leaf * .79);
float bud = Flowers * (1.-saturate(Season.a)) * smoothstep(.13, .29, Flex);
float3 washed = brightness * float3(.37, .49, .15);
return lerp(blades, washed, bud);
""", Pigment=vertex, Flex=(vertex, "A"), Season=season,
                     Flowers=node("ScalarParameter", parameter_name="Blossom", default_value=0.))
    pigment = code("Blade rib and instance tint", """
float rib = saturate(1.0 - abs(LeafUV.x - 0.5) * 22.0);
float edge = smoothstep(0.39, 0.5, abs(LeafUV.x-0.5));
float fine = cos(LeafUV.x * 32.0 + LeafUV.y * 1.23);
float green = saturate((Pigment.g-Pigment.b) * 6.0);
float3 tint = lerp(float3(0.88,0.93,0.95), float3(1.13,1.08,1.01), Variation);
return saturate(Pigment * tint * (1.0 - 0.17 * Dew) * (1.0 + green * (0.117*rib + 0.062*edge + 0.043*fine)));
""", Pigment=color, LeafUV=node("TextureCoordinate"), Variation=random, Dew=wet)
    output(pigment, "BASE_COLOR")
    scatter = node("Multiply", const_b=.54)
    wire(pigment, scatter, "A")
    output(scatter, "SUBSURFACE_COLOR")
    rough = node("LinearInterpolate", const_a=.73, const_b=.41)
    wire(wet, rough, "Alpha")
    output(rough, "ROUGHNESS")
    output(node("Constant", r=.22), "SPECULAR")

    gust = code("Regional wind response", """
return clamp(Breeze * (.38 + 2.32 * saturate(Atmosphere.b)), 0.0, 1.5);
""", width=1, Atmosphere=weather, Breeze=node("ScalarParameter", parameter_name="Breeze", default_value=1.))
    swing = code("Directional gust across the meadow", """
float2 xy = Ground.xy;
float swell = sin(dot(xy, float2(.0046,.0023)) - Clock*1.72);
float crossWind = sin(dot(xy, float2(-.0082,.0094)) - Clock*2.83);
float bend = saturate(Flex) * Strength;
float drift = bend * (.27 + .48*swell + .18*crossWind);
return float3(4.72*drift, 1.91*drift + bend*.64*crossWind, -.52*drift*drift);
""", Ground=node("WorldPosition", world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS),
                 Clock=node("Time"), Flex=(vertex, "A"), Strength=gust)
    if cereal:
        # Scale the planted portion of each stem about its own soil pivot.
        # Instance space keeps tilted, resized and jointly batched rows aligned.
        local = node("LocalPosition", included_offsets=u.PositionIncludedOffsets.EXCLUDE_OFFSETS,
                     local_origin=u.LocalPositionOrigin.INSTANCE)
        change = code("Crop height above the soil", """
return float3(0., 0., -.48 * (1. - saturate(Season.r)) * max(0., RootSpace.z));
""", RootSpace=local, Season=season)
        adjusted = node("Transform",
                        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        wire(change, adjusted, "")
        combined = node("Add")
        wire(swing, combined, "A")
        wire(adjusted, combined, "B")
        swing = combined
    wind = node("MaterialFunctionCall")
    checked(wind.set_material_function(checked(u.load_asset(GRASS_WIND), GRASS_WIND)), "grass wind")
    flutter = node("Multiply", const_b=.23)
    wire(gust, flutter, "A")
    wire(flutter, wind, "WindIntensity")
    wire(vertex, wind, "WindWeight", "A")
    wire(node("Constant", r=.24), wind, "WindSpeed")
    wire(swing, wind, "AdditionalWPO")
    output(wind, "WORLD_POSITION_OFFSET")
    if not cereal:
        from ..Contact.install import retain
        retain(mat)
    M.layout_material_expressions(mat)
    return save(mat)


def blossom(mat, refresh):
    instance = previous(plants.FLOWER, refresh)
    if instance and not refresh:
        return instance
    if not instance:
        instance = checked(u.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_Vale_Wildflower", plants.ROOT, u.MaterialInstanceConstant,
            u.MaterialInstanceConstantFactoryNew()), "create wildflower material")
    M.set_material_instance_parent(instance, mat)
    checked(M.set_material_instance_scalar_parameter_value(instance, "Blossom", 1.), "flower response")
    M.update_material_instance(instance)
    return save(instance)


def species_material(species):
    if species == "Oat":
        return plants.CEREAL
    return plants.FLOWER if species in ("Lupin", "Oxeye") else plants.MATERIAL


def dynamic_mesh(buffers):
    data = u.GeometryScriptSimpleMeshBuffers()
    data.vertices = [u.Vector(*p) for p in buffers.positions]
    data.triangles = [u.IntVector(*a) for a in buffers.triangles]
    data.normals = [u.Vector(*n) for n in buffers.normals]
    data.vertex_colors = [u.LinearColor(*c) for c in buffers.colors]
    data.uv0 = [u.Vector2D(*p) for p in buffers.uv]
    mesh = u.DynamicMesh()
    mesh.append_buffers_to_mesh(data)
    return mesh


def editor():
    # The editor subsystem instance is created too late in a Python commandlet.
    # These StaticMeshEditor methods operate on the supplied mesh and use no
    # subsystem state. Its class default object exposes the same native methods.
    return u.get_default_object(u.StaticMeshEditorSubsystem)


def specimen(species, variation, mat, refresh):
    path = plants.path(species, variation)
    margin = u.Vector() if species == "Bracket" else u.Vector(7., 6., 1.)
    return write_specimen(path, lambda lod: specimens.model(species, variation, lod),
                          mat, margin, LOD_SIZES[species], refresh)


def write_specimen(path, model, mat, margin, screens, refresh=False):
    """Create or refresh one three-LOD, single-section, noncolliding plant."""
    asset = previous(path, refresh)
    if asset and not refresh:
        return asset
    for lod in range(3):
        data = model(lod)
        mesh = dynamic_mesh(data)
        if not asset:
            opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
            opt.enable_collision = False
            opt.enable_recompute_normals = False
            opt.enable_recompute_tangents = True
            opt.enable_nanite = False
            asset, state = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh, path, opt)
        else:
            opt = u.GeometryScriptCopyMeshToAssetOptions()
            opt.enable_recompute_normals = False
            opt.enable_recompute_tangents = True
            opt.enable_remove_degenerates = True
            opt.generate_lightmap_u_vs = u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS
            slot = u.GeometryScriptMeshWriteLOD()
            slot.lod_index = lod
            _, state = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh, asset, opt, slot)
        checked(asset and "SUCCESS" in str(state).upper(), f"{path} LOD {lod} {state}")
    asset.modify()
    asset.set_material(0, mat)
    asset.set_editor_properties(dict(positive_bounds_extension=margin, negative_bounds_extension=margin))
    checked(editor().set_lod_screen_sizes(asset, screens), f"{path} LOD screens")
    return save(asset)


def verify():
    """Inspect persisted render sections, LOD transitions, geometry and material."""
    sub = editor()
    report = {}
    materials = {p: checked(u.load_asset(p), p) for p in (plants.MATERIAL, plants.CEREAL, plants.FLOWER)}
    for path, allowance in ((plants.MATERIAL, 8.), (plants.CEREAL, 72.)):
        mat = materials[path]
        checked(mat.get_editor_property("two_sided"), "two sided")
        checked(mat.get_editor_property("used_with_instanced_static_meshes"), "instancing")
        checked(mat.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
                "foliage model")
        checked(mat.get_editor_property("max_world_position_offset_displacement") == allowance, "WPO budget")
        checked(mat.get_editor_property("always_evaluate_world_position_offset") == (path == plants.CEREAL),
                "seasonal stem height")
    bloom = materials[plants.FLOWER]
    checked(bloom.get_editor_property("parent") == materials[plants.MATERIAL], "wildflower parent")
    checked(M.get_material_instance_scalar_parameter_value(bloom, "Blossom") == 1., "wildflower bloom")
    for species in specimens.ALL_SPECIES:
        mat = materials[species_material(species)]
        for v in ("A", "B"):
            path = plants.path(species, v)
            a = checked(u.load_asset(path), path)
            checked(a.get_num_lods() == 3, f"{path} LOD count")
            checked(a.get_material(0) == mat and len(a.static_materials) == 1, f"{path} material")
            checked(sub.has_vertex_colors(a), f"{path} colour stream")
            checked(sub.get_simple_collision_count(a) == 0, f"{path} collision")
            actual = [a.get_num_triangles(i) for i in range(3)]
            expected = [len(specimens.model(species, v, i).triangles) for i in range(3)]
            checked(actual == expected, f"{path} triangles {actual} expected {expected}")
            checked(all(a.get_num_sections(i) == 1 for i in range(3)), f"{path} draw sections")
            sizes = list(sub.get_lod_screen_sizes(a))
            checked(all(abs(x-y) < 1.e-4 for x, y in zip(sizes, LOD_SIZES[species])),
                    f"{path} screens {sizes}")
            box = a.get_bounding_box()
            report[path] = dict(triangles=actual, screens=sizes, material=species_material(species),
                                min_cm=[round(x, 2) for x in (box.min.x, box.min.y, box.min.z)],
                                max_cm=[round(x, 2) for x in (box.max.x, box.max.y, box.max.z)])
    SAVED.mkdir(exist_ok=True, parents=True)
    (SAVED / "Botany.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Botany verified {len(report)} plants, {len(report)*3} LODs")
    return report


def build(refresh=False):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    with _disabled(world, "Editor.AsyncStaticMeshCompilation"):
        mat = material(refresh)
        surfaces = {plants.MATERIAL: mat, plants.CEREAL: material(refresh, cereal=True),
                    plants.FLOWER: blossom(mat, refresh)}
        for species in specimens.ALL_SPECIES:
            for v in ("A", "B"):
                u.log("VALE_BIOME Writing " + plants.path(species, v))
                specimen(species, v, surfaces[species_material(species)], refresh)
        return verify()

