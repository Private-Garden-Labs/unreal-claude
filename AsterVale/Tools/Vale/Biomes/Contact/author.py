"""Author a dedicated pressure collection and isolated derivatives for motion tests.

Unreal editor only. A study never writes either live master, their meshes,
the climate package or a map. Existing study materials require an explicit
refresh switch and their original source paths in metadata.
"""
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import time

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import plants
from Biomes.Botany.author import CLIMATE, checked
from Biomes.Contact import pressure
from Biomes.Flight import insects


PROJECT = Path(__file__).resolve().parents[4]
SAVED = PROJECT/"Saved"/"ValeBiome"
BACKUP = SAVED/"Backups"/str(time.time_ns())/"Contact"
M, LIB = u.MaterialEditingLibrary, u.EditorAssetLibrary
STAMP = "ValePressureSource"
STUDIES = {plants.MATERIAL: pressure.ROOT+"/M_StudyMeadow",
           insects.MATERIAL: pressure.ROOT+"/M_StudyFlight"}
LABEL = "Local plant contact"


def package(obj):
    return obj.get_path_name().partition(".")[0] if obj else ""


def binary(path):
    return PROJECT/"Content"/(path.removeprefix("/Game/")+".uasset")


def fingerprints():
    return {path: sha256(binary(path).read_bytes()).hexdigest()
            for path in (*STUDIES, plants.FLOWER, plants.CEREAL, CLIMATE)}


def load(path):
    return checked(u.load_asset(path), path)


def save(asset):
    name = package(asset)
    if name not in {*STUDIES.values(), pressure.COLLECTION}:
        raise ValueError(f"Refusing to overwrite {name} in a study")
    checked(LIB.save_loaded_asset(asset, False), name)


def collection(build):
    path = pressure.COLLECTION
    if not LIB.does_asset_exist(path):
        if not build:
            raise RuntimeError("Run -BuildPressure first")
        obj = checked(u.AssetToolsHelpers.get_asset_tools().create_asset(
            path.split("/")[-1], pressure.ROOT, u.MaterialParameterCollection,
            u.MaterialParameterCollectionFactoryNew()), path)
        params = []
        for name in pressure.PARAMETERS:
            param = u.CollectionVectorParameter()
            param.set_editor_properties(dict(parameter_name=name, default_value=u.LinearColor(*pressure.OFF)))
            params.append(param)
        obj.set_editor_property("vector_parameters", params)
        LIB.set_metadata_tag(obj, STAMP, "Pressure_v1")
        save(obj)
    obj = load(path)
    checked(LIB.get_metadata_tag(obj, STAMP) == "Pressure_v1", path)
    params = obj.get_editor_property("vector_parameters")
    assert tuple(str(x.get_editor_property("parameter_name")) for x in params) == pressure.PARAMETERS
    assert all(x.get_editor_property("default_value") == u.LinearColor(*pressure.OFF) for x in params)
    return obj


def stage(mat):
    return [n for n in M.get_material_expressions(mat) if isinstance(n, u.MaterialExpressionCustom)
            and n.get_editor_property("description") == LABEL]


def validate(mat, field):
    [bend] = stage(mat)
    assert bend.get_editor_property("code").strip() == pressure.PRESSURE.strip()
    terms = list(M.get_material_expressions(mat))
    switches = [n for n in terms if isinstance(n, u.MaterialExpressionPreviousFrameSwitch)]
    assert len(switches) == len(pressure.NAMES)
    bindings = set()
    for switch in switches:
        current, previous = M.get_inputs_for_material_expression(mat, switch)
        assert current.get_editor_property("collection") == previous.get_editor_property("collection") == field
        name = str(current.get_editor_property("parameter_name"))
        assert str(previous.get_editor_property("parameter_name")) == "Last"+name
        bindings.add(name)
    assert bindings == set(pressure.NAMES)
    assert any(bend in M.get_inputs_for_material_expression(mat, n)
               for n in terms if isinstance(n, (u.MaterialExpressionAdd, u.MaterialExpressionMaterialFunctionCall)))
    assert mat.get_editor_property("used_with_instanced_static_meshes")
    return dict(vectors=len(switches)*2, displacement_cm=mat.get_editor_property("max_world_position_offset_displacement"))


def attach(mat, field, flight):
    """Insert a local contribution before the existing SimpleGrassWind flutter."""
    if stage(mat):
        [bend] = stage(mat)
        bend.set_editor_property("code", pressure.PRESSURE)
        return
    nodes = list(M.get_material_expressions(mat))

    def one(name, **attributes):
        cls = getattr(u, "MaterialExpression"+name)
        [expr] = [n for n in nodes if isinstance(n, cls)
                  and all(str(n.get_editor_property(k)) == str(v) for k, v in attributes.items())]
        return expr

    def node(name, **settings):
        expr = checked(M.create_material_expression(mat, getattr(u, "MaterialExpression"+name), 0, 0), name)
        if settings:
            expr.set_editor_properties(settings)
        return expr

    def wire(src, dest, key, output=""):
        checked(M.connect_material_expressions(src, output, dest, key), f"{dest.get_name()} {key}")

    def code(label, text, **terms):
        pins = []
        for key in terms:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        expr = node("Custom", description=label, inputs=pins, code=text,
                    output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for key, src in terms.items():
            wire(src[0], expr, key, src[1]) if isinstance(src, tuple) else wire(src, expr, key)
        return expr

    def vector(source):
        converted = node("Transform",
                         transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                         transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        wire(source, converted, "")
        return converted

    wind = one("Custom", description="Meadow and reed sway" if flight else "Directional gust across the meadow")
    [dest] = [n for n in nodes if isinstance(n, (u.MaterialExpressionAdd, u.MaterialExpressionMaterialFunctionCall))
              and wind in M.get_inputs_for_material_expression(mat, n)]
    weather = one("CollectionParameter", parameter_name="Weather")
    season = one("CollectionParameter", parameter_name="Harvest")
    ground = one("WorldPosition")
    if flight:
        # Apply one coherent offset to the insect's original host pivot.
        # Its independent flight and hinge animation are added later.
        assert isinstance(dest, u.MaterialExpressionAdd)
        pivot = node("Subtract")
        wire(ground, pivot, "A")
        wire(vector(one("LocalPosition")), pivot, "B")
        ground = pivot
        flex = one("PerInstanceCustomData", data_index=1)
    else:
        assert isinstance(dest, u.MaterialExpressionMaterialFunctionCall)
        flex = (one("VertexColor"), "A")
    up = vector(node("Constant3Vector", constant=u.LinearColor(0., 0., 1., 1.)))
    response = pressure.contact(code, node, wire, field, ground, flex, weather, season, wind, up)
    wire(response, dest, "B" if flight else "AdditionalWPO")
    M.layout_material_expressions(mat)


def assets(flags):
    build = bool({"-BuildPressure", "-RefreshPressure"}.intersection(flags))
    field = collection(build)
    report = {}
    for src, dst in STUDIES.items():
        fresh = not LIB.does_asset_exist(dst)
        if fresh:
            if not build:
                raise RuntimeError("Run -BuildPressure first")
            mat = checked(LIB.duplicate_asset(src, dst), dst)
            checked(package(mat) == dst, dst)
            LIB.set_metadata_tag(mat, STAMP, src)
        else:
            mat = load(dst)
            checked(LIB.get_metadata_tag(mat, STAMP) == src, dst)
        if fresh or "-RefreshPressure" in flags:
            if not fresh:
                BACKUP.mkdir(parents=True, exist_ok=True)
                shutil.copy2(binary(dst), BACKUP/binary(dst).name)
                mat.modify()
            attach(mat, field, src == insects.MATERIAL)
            save(mat)
        report[dst] = validate(mat, field)
        assert report[dst]["displacement_cm"] == (110. if src == insects.MATERIAL else 8.)
    return report
