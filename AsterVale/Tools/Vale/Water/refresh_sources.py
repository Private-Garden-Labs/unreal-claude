"""Rehearse both native spring bodies and their materials in an isolated map.

The study uses the authored survey of the Aster streambed for mesh placement,
and two flat test pads only for the player and runtime shader checks. Use
the regional WaterInfo capture for proof of contact with the actual terrain.
"""

from pathlib import Path
import sys
from types import SimpleNamespace

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(PROJECT/"Tools"/"Vale"))
import basin
from Biomes import support
from common import place,static_mesh
from Water import assets,plume,refresh_plume,springs,water_shaders
from Water import vale_water as W

TEST = "Tests/L_SpringStudy"
REGION = "SpringStudy"
SAMPLES = PROJECT/"Saved"/"ValeWater"/"Study.samples.json"


def verify_material(source):
    nodes = assets.M.get_material_expressions(source)
    codes = {n.get_editor_property("code").strip() for n in nodes if isinstance(n,u.MaterialExpressionCustom)}
    for expr in (water_shaders.SOURCE_GLOW,water_shaders.FALL,water_shaders.MOTION):
        if expr.strip() not in codes:
            raise RuntimeError(f"Stale expression in {source.get_path_name()}")
    if not (source.get_editor_property("blend_mode")==u.BlendMode.BLEND_TRANSLUCENT
            and source.get_editor_property("two_sided")
            and source.get_editor_property("translucency_lighting_mode")==u.TranslucencyLightingMode.TLM_SURFACE):
        raise RuntimeError("The spring material requires two-sided lit translucency")
    for prop in ("BASE_COLOR","OPACITY","EMISSIVE_COLOR","ROUGHNESS","SPECULAR","WORLD_POSITION_OFFSET"):
        if not assets.M.get_material_property_input_node(source,getattr(u.MaterialProperty,"MP_"+prop)):
            raise RuntimeError(f"No {prop} input on the headwater material")
    u.log(f"VALE_WATER source material verified nodes={len(nodes)}")


def geometry(read):
    maps = u.EditorLoadingAndSavingUtils
    _,_,grids = support.load(support.SAVED/"AsterSupport.json")
    opts = dict(rivers=[row for row in basin.hydrology()["rivers"] if row["name"] in springs.PROFILES],
                lakes=[],region=REGION,interactions=True)

    def terrain():
        return SimpleNamespace(ground=grids["height"],water=W.read_field(REGION,spacing=1.))

    expected = None
    if not read:
        assets.backup(TEST)
        world = maps.new_blank_map(False)
        W.build(**opts)
        t = terrain()
        for key,s in springs.sockets(t).items():
            x,y,z = s.origin
            static_mesh("/Engine/BasicShapes/Cube",(x,y,z-3.),f"{key} test bed",scale=(28.,28.,1.),
                        tags=["ValeWaterTerrain"],folder="SpringStudy")
        x,y,z = springs.socket(t,"Greywash").origin
        place(u.PlayerStart,(x+4.,y+2.,z-.7),"Spring viewer",yaw=-153.,folder="SpringStudy")
        place(u.DirectionalLight,(x,y,z+6.),"Spring light",pitch=-54.,yaw=-33.,folder="SpringStudy")
        expected = springs.install(world,t,region=REGION)
        if expected!=springs.install(world,t,region=REGION) or not maps.save_map(world,assets.ROOT+TEST):
            raise RuntimeError("Could not save an idempotent source study")
    world = maps.load_map(assets.ROOT+TEST)
    if not world:
        raise RuntimeError("Missing Aster source study")
    W.verify(**opts)
    report = springs.inspect(world,terrain(),region=REGION,samples=SAMPLES)
    if report["instances"]!=2 or (expected is not None and report!=expected):
        raise RuntimeError("The spring meshes changed during serialization")
    for key,actor in springs._existing(world,REGION).items():
        comp = actor.static_mesh_component
        mesh = comp.static_mesh
        u.log(f"VALE_WATER source component {key} {mesh.get_name()} cpu={mesh.get_editor_property('allow_cpu_access')} "
              f"lods={mesh.get_num_lods()} visible={comp.is_visible()} "
              f"wpo={comp.get_editor_property('evaluate_world_position_offset')} "
              f"collision={comp.is_collision_enabled()} material={comp.get_material(0).get_name()}")
    u.log(f"VALE_WATER source study verified read={read} triangles={report['triangles']}")


def main():
    flags = u.SystemLibrary.get_command_line().lower().split()
    read = "-valewaterread" in flags
    spring = assets.load(assets.ROOT+springs.MATERIAL) if read else springs.material("-refreshsources" in flags)
    verify_material(spring)
    if "-withaeration" in flags:
        air = assets.load(assets.ROOT+plume.MATERIAL) if read else plume.material("-refreshplume" in flags)
        refresh_plume.verify_material(air)
    geometry(read)


if __name__=="__main__":
    main()
