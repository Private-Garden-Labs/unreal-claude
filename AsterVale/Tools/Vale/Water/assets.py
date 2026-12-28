"""Editable project derivatives. Epic's plugin originals are always read-only."""

import datetime
from pathlib import Path
import shutil

import unreal as u

ROOT = "/Game/Vale/Water/"
LIB = u.get_editor_subsystem(u.EditorAssetSubsystem)
M = u.MaterialEditingLibrary
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
SURFACE = "/Water/Materials/WaterSurface/"


def load(path):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing dependency {path}")
    return a


def _dir(path):
    return Path(u.Paths.convert_relative_path_to_full(path))


def backup(name):
    if "\\" in name or any(not part or part in (".", "..") or ":" in part for part in name.split("/")):
        raise ValueError(f"Expected local generated name, got {name!r}")
    folder = _dir(u.Paths.project_content_dir()) / "Vale/Water" / Path(name).parent
    saved = _dir(u.Paths.project_saved_dir()) / "ValeWater/Backups" / STAMP / Path(name).parent
    for file in folder.glob(Path(name).name + ".*"):
        if file.is_file():
            saved.mkdir(parents=True, exist_ok=True)
            if not (saved / file.name).exists():
                shutil.copy2(file, saved / file.name)


def save(asset):
    if not asset.get_path_name().startswith(ROOT):
        raise RuntimeError("Water authoring never edits external assets")
    if not LIB.save_loaded_asset(asset, False):
        raise RuntimeError(f"Could not save {asset}")
    return asset


def prepare(name, refresh=False, source=None, cls=None, factory=None):
    path = ROOT + name
    if LIB.does_asset_exist(path):
        asset = load(path)
        if not refresh:
            return asset, False
        backup(name)
    elif source:
        # A mounted plugin's asset registry can still be scanning during
        # Python commandlet startup. Resolve the package before duplicating.
        asset = LIB.duplicate_loaded_asset(load(source), path)
    elif cls:
        directory, _, object_name = path.rpartition("/")
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(object_name, directory, cls, factory)
    else:
        return None, True
    if not asset or not asset.get_path_name().startswith(ROOT):
        raise RuntimeError(f"Unable to create derivative {name}")
    asset.modify()
    return asset, True


# The Water master divides by its Absorption vector and multiplies Scattering
# by its alpha / 1000. These values retain the standard river and lake switches.
PROFILES = {
    "River": ("Water_Material_River", (32., 73., 61., 6.), (.52, .87, .78, .96), .087, .65),
    "Lake": ("Water_Material_Lake", (33., 91., 81., 7.), (.42, .77, .70, .83), .062, .70),
    "Inlet": ("Transitions/Water_Material_River_To_Lake_Transition",
              (32., 82., 72., 6.5), (.47, .83, .74, .90), .076, .68),
    "Torrent": ("Water_Material_River", (30., 78., 72., 7.), (.62, .91, .86, 1.17), .12, .43),
    "Spring": ("Water_Material_River", (48., 113., 123., 8.), (.41, .81, .93, .53), .076, .49),
    "Creek": ("Water_Material_River", (47., 74., 47., 5.), (.76, .91, .69, .81), .101, .59),
    "Marsh": ("Water_Material_Lake", (31., 50., 24., 4.), (.89, .93, .57, 1.92), .089, .82),
    "Pond": ("Water_Material_Lake", (37., 71., 46., 5.), (.60, .85, .58, 1.24), .054, .89),
    "Tarn": ("Water_Material_Lake", (51., 123., 146., 8.), (.31, .76, .95, .48), .058, .72),
    "Ocean": ("Water_Material_Ocean", (28., 77., 108., 7.), (.38, .69, .93, .78), .078, .63),
    "Shelf": ("Water_Material_Ocean", (36., 93., 90., 6.), (.58, .91, .83, 1.18), .095, .61),
    "Estuary": ("Transitions/Water_Material_River_To_Ocean_Transition",
                 (33., 77., 88., 6.), (.49, .82, .81, .92), .093, .68),
}

# Smaller channel details keep a 2 m creek from showing the same foam and
# normal features as the 20 m river. The real flow still comes from Water.
DETAILS = {
    "Spring": {"River Foam Scale": 369., "River Flowmap Speed": .0027,
               "River Flowmap Detection Velocity": 45., "Default Near Water Scale": 141.,
               "Default Near Normal Strength": .15, "Foam Opacity": .67,
               "Foam Distance": 46., "Depth for DF Foam": 13.},
    "Creek": {"River Foam Scale": 315., "River Flowmap Speed": .00228,
              "River Flowmap Detection Velocity": 36., "Default Near Water Scale": 164.,
              "Default Near Normal Strength": .19, "Foam Opacity": .59,
              "Foam Distance": 33., "Depth for DF Foam": 10.},
    "Pond": {"Default Near Water Scale": 189., "Default Near Normal Strength": .084,
             "Foam Opacity": .24, "Foam Distance": 31.},
    "Tarn": {"Default Near Water Scale": 263., "Default Near Normal Strength": .136,
             "Foam Opacity": .54, "Foam Distance": 52.},
    "Shelf": {"Default Near Water Scale": 248., "Default Near Normal Strength": .23,
              "Foam Opacity": .88, "Foam Distance": 140., "Depth for DF Foam": 29.},
}


OPTICS = {"Refraction": 1.058, "Fluidsim Normal Strength": .54}


def water_surface(style, refresh=False):
    parent, absorption, scattering, roughness, flatness = PROFILES[style]
    mi, edit = prepare("MI_" + style, refresh, cls=u.MaterialInstanceConstant,
                       factory=u.MaterialInstanceConstantFactoryNew())
    if not edit:
        return mi
    M.set_material_instance_parent(mi, load(SURFACE + parent))
    for k, v in (("Scattering", scattering), ("Absorption", absorption), ("Foam Emissive", (0., 0., 0., 0.))):
        if not M.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v)):
            raise RuntimeError(f"Missing Water vector {k}")
    scalars = {"Water Roughness": roughness, **OPTICS,
               "River Normal Flatness": flatness, "River Foam Scale": 725.,
               "River Flowmap Speed": .00245, "River Flowmap Detection Velocity": 82.,
               "Default Near Water Scale": 296., "Default Near Normal Strength": .18,
               "Water Opacity Mask Offset": -18.,
               "Foam Opacity": .76, "Foam Distance": 88., "Depth for DF Foam": 18.}
    scalars.update(DETAILS.get(style, {}))
    if style in ("Lake", "Tarn"):
        if not M.set_material_instance_static_switch_parameter_value(mi, "Caustics", True):
            raise RuntimeError("Lake caustics switch unavailable")
        scalars["Caustics Brightness Adjust"] = .86 if style == "Lake" else 1.08
    for name, value in scalars.items():
        if not M.set_material_instance_scalar_parameter_value(mi, name, value):
            raise RuntimeError(f"Missing Water scalar {name}")
    M.update_material_instance(mi)
    return save(mi)


# Values are in centimetres. The open ocean retains the original spectrum.
# Shorter fetch gives a lower cap for the exposed shelf and for still ponds.
WAVES = {
    "Lake": ("WW_Sheltered", 80.), "Tarn": ("WW_Sheltered", 80.),
    "Marsh": ("WW_Sheltered", 480.), "Pond": ("WW_Pond", 180.),
    "Ocean": ("GerstnerWaves_Ocean", 360.), "Shelf": ("WW_Shelf", 260.),
}

SPECTRA = {
    "WW_Sheltered": ("Lake", 16., dict(
        NumWaves=10, Seed=391, MinWavelength=76., MaxWavelength=685.,
        MinAmplitude=.38, MaxAmplitude=3.25, AmplitudeFalloff=2.4,
        WindAngleDeg=47., DirectionAngularSpreadDeg=96.,
        SmallWaveSteepness=.27, LargeWaveSteepness=.15)),
    "WW_Pond": ("Lake", 4., dict(
        NumWaves=6, Seed=979, MinWavelength=32., MaxWavelength=218.,
        MinAmplitude=.12, MaxAmplitude=.62, AmplitudeFalloff=2.7,
        WindAngleDeg=29., DirectionAngularSpreadDeg=119.,
        SmallWaveSteepness=.14, LargeWaveSteepness=.11)),
    "WW_Shelf": ("Ocean", 79., dict(
        NumWaves=17, Seed=679, MinWavelength=110., MaxWavelength=1350.,
        MinAmplitude=.78, MaxAmplitude=9.3, AmplitudeFalloff=2.5,
        WindAngleDeg=64., DirectionAngularSpreadDeg=41.,
        SmallWaveSteepness=.33, LargeWaveSteepness=.21)),
}


def verify_waves(waves, expected):
    if not waves or waves.get_name() != expected:
        raise RuntimeError(f"Missing wave asset {expected}")
    if expected in SPECTRA:
        _, maximum, data = SPECTRA[expected]
        source = waves.get_editor_property("WaterWaves")
        if (len(source.get_editor_property("GerstnerWaves")) != data["NumWaves"]
                or not 0. < source.get_editor_property("MaxWaveHeight") <= maximum):
            raise RuntimeError(f"{expected} has a stale or excessive wave spectrum")


def wave_asset(name, refresh=False):
    if name == "GerstnerWaves_Ocean":
        return load("/Water/Waves/GerstnerWaves_Ocean")
    family, _, data = SPECTRA[name]
    waves, edit = prepare(name, refresh, source="/Water/Waves/GerstnerWaves_" + family)
    source = waves.get_editor_property("WaterWaves")
    if edit:
        generator = source.get_editor_property("GerstnerWaveGenerator")
        if not generator.get_path_name().startswith(ROOT):
            raise RuntimeError("Refusing to edit shared wave source")
        generator.modify()
        generator.set_editor_properties(data)
        # GerstnerWaterWaves caches a separate physical wave list. Notify
        # the parent even though the nested generator pointer did not change.
        source.set_editor_property("GerstnerWaveGenerator", generator, u.PropertyAccessChangeNotifyMode.ALWAYS)
        verify_waves(waves, name)
        save(waves)
    return waves


class Material:
    """Small material graph helper shared by the spray, ripple and wood assets."""

    def __init__(self, name, refresh, translucent=True):
        self.mat, self.edit = prepare(name, refresh, cls=u.Material, factory=u.MaterialFactoryNew())
        if not self.edit:
            return
        M.delete_all_material_expressions(self.mat)
        if translucent:
            self.mat.set_editor_properties({"blend_mode": u.BlendMode.BLEND_TRANSLUCENT,
                "two_sided": True, "translucency_lighting_mode": u.TranslucencyLightingMode.TLM_SURFACE})

    def node(self, kind, **props):
        n = M.create_material_expression(self.mat, getattr(u, "MaterialExpression" + kind), 0, 0)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def code(self, description, body, dimension=1, **terms):
        inputs = []
        for key in terms:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", key)
            inputs.append(pin)
        n = self.node("Custom", description=description, inputs=inputs, code=body,
                      output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dimension}"))
        for key, source in terms.items():
            if not M.connect_material_expressions(source, "", n, key):
                raise RuntimeError(f"{description} has no input {key}")
        return n

    def attach(self, key, source, pin=""):
        if not M.connect_material_property(source, pin, getattr(u.MaterialProperty, "MP_" + key)):
            raise RuntimeError(f"Cannot connect {key} on {self.mat}")

    def fade(self, source, distance):
        fade = self.node("DepthFade", fade_distance_default=distance)
        if not M.connect_material_expressions(source, "", fade, ""):
            raise RuntimeError("Could not connect depth fade")
        self.attach("OPACITY", fade)

    def save(self):
        if self.edit:
            M.layout_material_expressions(self.mat)
            save(self.mat)
        return self.mat


def ripple_material(refresh=False):
    m = Material("M_SurfaceTouch", refresh)
    if m.edit:
        from . import spill_materials
        spill_materials.wake(m)
    return m.save()


def mesh(name, material, vertices, normals, triangles, uv, colors, refresh=False, physical=False):
    """Use the project's Geometry Script buffer workflow, with simple collision for movable assets."""
    asset, edit = prepare(name, refresh)
    if not edit:
        return asset
    buf = u.GeometryScriptSimpleMeshBuffers()
    buf.vertices, buf.normals, buf.triangles = vertices, normals, triangles
    buf.uv0, buf.vertex_colors = uv, colors
    data = u.DynamicMesh()
    data.append_buffers_to_mesh(buf)
    if asset:
        opt = u.GeometryScriptCopyMeshToAssetOptions()
        opt.enable_recompute_normals = False
        opt.enable_recompute_tangents = True
        _, state = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(data, asset, opt, u.GeometryScriptMeshWriteLOD())
    else:
        opt = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        opt.enable_collision = physical
        opt.enable_recompute_normals = False
        opt.enable_recompute_tangents = True
        asset, state = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(data, ROOT + name, opt)
    if not asset or "SUCCESS" not in str(state).upper():
        raise RuntimeError(f"{name} Geometry Script failed with {state}")
    asset.modify()
    asset.set_material(0, material)
    if physical:
        # The StaticMeshEditor subsystem is not initialized in commandlets.
        # Fit a capsule to the largest connected part through Geometry Script.
        options = u.GeometryScriptCollisionFromMeshOptions()
        options.method = u.GeometryScriptCollisionGenerationMethod.CAPSULES
        options.max_shape_count = 1
        api = u.GeometryScript_Collision
        api.set_static_mesh_collision_from_mesh(data, asset, options)
        shapes = api.get_simple_collision_from_static_mesh(asset)
        if api.get_simple_collision_shape_count(shapes) != 1:
            raise RuntimeError(f"Cannot build physics hull for {name}")
    return save(asset)
