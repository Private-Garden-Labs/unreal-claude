"""Extend Epic's two leaf masters at their existing Substrate conversion.

Use -BuildCanopy once, -RefreshCanopy for a pigment change or no flags for
a read-only check. No operation saves a level or an original sample asset.
"""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Seasons import foliage, pigment, sources as S
from Biomes.Seasons.inspect_canopy import material

PROJECT = Path(__file__).resolve().parents[4]
SAVED = PROJECT/"Saved"/"ValeBiome"
BACKUP = SAVED/"Backups"/str(time.time_ns())/"Seasons"
M, LIB = u.MaterialEditingLibrary, u.EditorAssetLibrary
STAMP = "ValeSeasonalSource"
MASTERS = {S.TREES: S.ROOT+"/M_HornbeamLeaves", S.SHRUBS: S.ROOT+"/M_ElderLeaves"}
INSTANCES = {S.WOOD: S.ROOT+"/MI_HornbeamWind", **foliage.OVERRIDES}
DEST = {**MASTERS, **INSTANCES}
OUTPUTS = ("BaseColor", "Subsurface Color", "Roughness")


def load(package):
    obj = u.load_asset(package)
    if not obj:
        raise RuntimeError(f"Missing package {package}")
    return obj


def package(obj):
    return obj.get_path_name().partition(".")[0] if obj else ""


def binary(path):
    return PROJECT/"Content"/(path.removeprefix("/Game/")+".uasset")


def digest(path):
    with binary(path).open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def duplicate(src, refresh):
    path = DEST[src]
    if LIB.does_asset_exist(path):
        target = load(path)
        if LIB.get_metadata_tag(target, STAMP) != src:
            raise RuntimeError(f"An unrelated package already exists at {path}")
        if refresh:
            BACKUP.mkdir(parents=True, exist_ok=True)
            shutil.copy2(binary(path), BACKUP/binary(path).name)
            target.modify()
        return target, refresh, False
    target = LIB.duplicate_asset(src, path)
    if not target or package(target) != path:
        raise RuntimeError(f"Could not derive {path} from {src}")
    LIB.set_metadata_tag(target, STAMP, src)
    return target, True, True


def save(obj):
    dst = package(obj)
    if dst not in DEST.values() or not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Cannot save generated material {dst}")


def inputs(mat, node):
    names = M.get_material_expression_input_names(node)
    sources = M.get_inputs_for_material_expression(mat, node)
    outputs = M.get_input_node_output_names_for_material_expression(node)
    return {str(k): (src, str(out)) for k, src, out in zip(names, sources, outputs) if src}


def connect(pin, dest, key):
    src, out = pin
    if not M.connect_material_expressions(src, out, dest, key):
        raise RuntimeError(f"Cannot wire {src.get_name()}.{out} into {dest.get_name()}.{key}")


def conversion(mat):
    front = M.get_material_property_input_node(mat, u.MaterialProperty.MP_FRONT_MATERIAL)
    if not front or "LegacyConversion" not in front.get_name():
        raise RuntimeError(f"Expected the UE 5.9 Substrate conversion pin in {package(mat)}")
    return front


def extension(mat):
    [stage] = [n for n in M.get_material_expressions(mat) if isinstance(n, u.MaterialExpressionCustom)
               and n.get_editor_property("description") == pigment.DESCRIPTION]
    return stage


def adapt(mat, tree):
    front = conversion(mat)
    terms = [inputs(mat, front)[k] for k in OUTPUTS]
    # Hornbeam's MF_TwoSided_Leaves routes the packed transmission mask
    # directly to the AO pin. The elder's existing ART sample packs it in B.
    if tree:
        trans = (terms[0][0], "AmbientOcclusion")
        if not isinstance(trans[0], u.MaterialExpressionBreakMaterialAttributes):
            raise RuntimeError("Unexpected leaf branch mask source")
    else:
        [art] = [n for n in M.get_material_expressions(mat) if isinstance(n, u.MaterialExpressionTextureSampleParameter2D)
                 and str(n.get_editor_property("parameter_name")) == "ART"]
        trans = (art, "B")
    x, y = M.get_material_expression_node_position(front)
    def node(cls, dx, dy, **properties):
        expr = M.create_material_expression(mat, getattr(u, "MaterialExpression"+cls), x+dx, y+dy)
        if not expr:
            raise RuntimeError(f"Cannot create {cls} on {package(mat)}")
        if properties:
            expr.set_editor_properties(properties)
        return expr

    climate = load(S.CLIMATE)
    for i, key in enumerate(("Harvest", "Weather")):
        terms_param = node("CollectionParameter", -920, 820+i*192, collection=climate, parameter_name=key)
        terms.append((terms_param, ""))
    terms.insert(3, trans)
    terms.append((node("PerInstanceRandom", -920, 1232), ""))
    pins = []
    for name in pigment.PINS:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    types = u.CustomMaterialOutputType
    stage = node("Custom", -420, 765, inputs=pins, description=pigment.DESCRIPTION,
                 output_type=types.CMOT_FLOAT3, code=pigment.shader(tree))
    for k, width in (("VeinLight", types.CMOT_FLOAT3), ("LeafRoughness", types.CMOT_FLOAT1)):
        if M.add_custom_output(stage, k, width) < 0:
            raise RuntimeError(f"Cannot allocate custom output {k}")
    for key, term in zip(pigment.PINS, terms, strict=True):
        connect(term, stage, key)
    outputs = list(M.get_material_expression_output_names(stage))
    for key, out in zip(OUTPUTS, outputs, strict=True):
        connect((stage, out), front, key)


def verify():
    fields = load(S.CLIMATE)
    names = {str(p.get_editor_property("parameter_name")) for p in fields.get_editor_property("vector_parameters")}
    if not {"Harvest", "Weather"} <= names:
        raise RuntimeError("Author MPC_Vale first")
    report = {}
    for src, dst in DEST.items():
        asset, reference = load(dst), load(src)
        if LIB.get_metadata_tag(asset, STAMP) != src:
            raise RuntimeError(f"Missing derivation stamp on {dst}")
        row = dict(source=src, digest=digest(src))
        stock, derived = material(reference), material(asset)
        for field in ("scalar", "switch", "vector", "texture"):
            if stock[field] != derived[field]:
                raise RuntimeError(f"Unexpected {field} change on {dst}")
        if src in INSTANCES:
            base = package(reference.get_editor_property("parent"))
            assert package(asset.get_editor_property("parent")) == DEST[base]
            row.update(parent=DEST[base], enabled=[k for k, v in derived["switch"].items() if v],
                       textures=len(derived["texture"]))
        else:
            assert stock["options"] == derived["options"]
            original, current = inputs(reference, conversion(reference)), inputs(asset, conversion(asset))
            stage = extension(asset)
            assert stage.get_editor_property("code") == pigment.shader(src == S.TREES)
            feeds = inputs(asset, stage)
            assert tuple(feeds) == pigment.PINS
            for key in ("Harvest", "Weather"):
                p = feeds[key][0]
                assert package(p.get_editor_property("collection")) == S.CLIMATE
                assert str(p.get_editor_property("parameter_name")) == key
            for pin, result in zip(OUTPUTS, M.get_material_expression_output_names(stage), strict=True):
                assert current[pin] == (stage, result), (pin, result)
            def identity(term):
                return term[0].get_name(), term[1]
            for pin, term in original.items():
                after = feeds[pigment.PINS[OUTPUTS.index(pin)]] if pin in OUTPUTS else current[pin]
                assert identity(term) == identity(after), pin
            for pin in ("WORLD_POSITION_OFFSET", "OPACITY_MASK", "NORMAL"):
                assert stock["outputs"].get(pin) == derived["outputs"].get(pin), pin
            def samples(m):
                return sum(isinstance(n, u.MaterialExpressionTextureSample) for n in M.get_material_expressions(m))
            assert samples(reference) == samples(asset)
            row.update(options=derived["options"], local_samples=samples(asset),
                       added_expressions=derived["nodes"]-stock["nodes"])
            assert row["added_expressions"] == 4
        report[dst] = row
    return report


def build(refresh=False):
    before = {src: digest(src) for src in DEST}
    for source in MASTERS:
        mat, write, fresh = duplicate(source, refresh)
        if not write:
            continue
        if fresh:
            adapt(mat, source == S.TREES)
        else:
            extension(mat).set_editor_property("code", pigment.shader(source == S.TREES))
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            M.recompile_material(mat)
        save(mat)
    for source in INSTANCES:
        mi, write, _ = duplicate(source, refresh)
        if not write:
            continue
        base = package(load(source).get_editor_property("parent"))
        M.set_material_instance_parent(mi, load(DEST[base]))
        M.update_material_instance(mi)
        save(mi)
    if before != {src: digest(src) for src in DEST}:
        raise RuntimeError("A source material changed while generating the variants")
    return verify()


if __name__ == "__main__":
    args = u.SystemLibrary.get_command_line().split()
    result = build("-RefreshCanopy" in args) if {"-BuildCanopy", "-RefreshCanopy"}.intersection(args) else verify()
    (SAVED/"LeafMaterials.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Verified {len(result)} derived leaf materials")
    if "-CanopyFixture" in args:
        from Biomes.Seasons import check_canopy
        check_canopy.main()
