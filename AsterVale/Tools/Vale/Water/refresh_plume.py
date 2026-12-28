"""Verify the air material and the optional close-camera study.

NullRHI supports isolated material work and placement of the Aster mesh
in a blank test map. A separate rendered commandlet can build a smaller
Headwaters example at /Game/Vale/Water/Tests/L_Aeration for gameplay A/B
captures. Neither path opens a regional level or modifies its map.
"""

from pathlib import Path
import sys
from types import SimpleNamespace
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(PROJECT/"Tools"/"Vale"))
from Water import assets, check_water, plume, water_shaders
from Water import vale_water as W

TEST = "Tests/L_Aeration"
GEOMETRY = "Tests/L_AirMeshes"


def verify_material(source):
    nodes = assets.M.get_material_expressions(source)
    if not any(isinstance(n,u.MaterialExpressionCustom) and
               n.get_editor_property("code").strip()==water_shaders.PLUME.strip() for n in nodes):
        raise RuntimeError("The plume shader differs from its source")
    if not (source.get_editor_property("blend_mode")==u.BlendMode.BLEND_TRANSLUCENT
            and source.get_editor_property("two_sided")
            and source.get_editor_property("disable_depth_test")
            and source.get_editor_property("shading_model")==u.MaterialShadingModel.MSM_DEFAULT_LIT
            and source.get_editor_property("translucency_lighting_mode")==
                u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL):
        raise RuntimeError("Incompatible air scattering mode")
    for prop in ("BASE_COLOR","OPACITY","ROUGHNESS","SPECULAR","EMISSIVE_COLOR"):
        if not assets.M.get_material_property_input_node(source,getattr(u.MaterialProperty,"MP_"+prop)):
            raise RuntimeError(f"No {prop} input on the plunge material")
    u.log(f"VALE_WATER aeration material verified nodes={len(nodes)}")


def geometry(read):
    """Test the Aster asset in a map containing only the movable mesh."""
    import basin
    from Biomes import support
    from Water.field import HydroField
    source,_,grids = support.load(support.SAVED/"AsterSupport.json")
    t = SimpleNamespace(ground=grids["height"],water=HydroField(**source["water"]))
    maps = u.EditorLoadingAndSavingUtils
    falls = basin.hydrology()["falls"]
    expected = None
    if not read:
        assets.backup(GEOMETRY)
        world = maps.new_blank_map(False)
        expected = plume.install(world,t,falls)
        if expected!=plume.install(world,t,falls) or not maps.save_map(world,assets.ROOT+GEOMETRY):
            raise RuntimeError("Could not save an idempotent Aster air test")
    world = maps.load_map(assets.ROOT+GEOMETRY)
    if not world:
        raise RuntimeError("Missing Aster aeration test")
    report = plume.inspect(world,t,falls)
    if report["instances"]!=1 or (expected is not None and report!=expected):
        raise RuntimeError("The Aster air meshes changed during serialization")
    u.log(f"VALE_WATER aeration geometry verified read={read} {report}")


def study(read):
    maps = u.EditorLoadingAndSavingUtils
    flags = u.SystemLibrary.get_command_line().lower().split()
    opts = check_water.fixture()
    region = check_water.REGION
    falls = [dict(site,entrainment=True) for site in opts["falls"]]
    opts.update(falls=falls,interactions=True)
    def terrain():
        field = W.read_field(region)
        return SimpleNamespace(water=field,ground=lambda x,y:check_water.slope(field,x,y))
    expected = None
    if not read:
        if "-nullrhi" in flags:
            raise RuntimeError("Rendering is needed for a new Landscape in the plume study")
        assets.backup(TEST)
        world = maps.new_blank_map(False)
        actors = W.build(**opts)
        actors["Touch"].set_editor_properties({"rain_intensity":.24,"wind":.44,"river_gauge":.71})
        t = terrain()
        check_water.terrain(t.water)
        expected = plume.install(world,t,falls,region=region)
        if (expected!=plume.install(world,t,falls,region=region)
                or not maps.save_map(world,assets.ROOT+TEST)):
            raise RuntimeError("Unstable aeration fixture")
    world = maps.load_map(assets.ROOT+TEST)
    W.verify(**opts)
    report = plume.inspect(world,terrain(),falls,region=region)
    if report["instances"]!=1 or (expected is not None and report!=expected):
        raise RuntimeError("Unexpected plume after reload")
    u.log(f"VALE_WATER aeration scene verified read={read} {report}")


def main():
    flags = u.SystemLibrary.get_command_line().lower().split()
    read = "-valewaterread" in flags
    source = assets.load(assets.ROOT+plume.MATERIAL) if read else plume.material("-refreshplume" in flags)
    verify_material(source)
    if "-valeairgeometry" in flags:
        geometry(read)
    if "-valeaerationstudy" in flags:
        study(read)


if __name__=="__main__":
    main()
