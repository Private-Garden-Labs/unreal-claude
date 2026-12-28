"""Grow a spruce on Epic's PVE conifer graph and export a reusable static instancer mesh.

Use Run.ps1 -Script uplands.py -Render once per checkout missing /Game/Vale/Uplands assets.
Plugin samples are read-only. Repeated calls inspect the existing export by default.
"""
from pathlib import Path
import sys
import time

import unreal as u

sys.path.insert(0,str(Path(__file__).parent))
from common import LIB, MAPS, SAVED, backup, load, log

ROOT = "/Game/Vale/Uplands/"
PRESET = "/ProceduralVegetationEditor/SampleAssets/StarterContent/ConiferTree_01/PVE_Sample_Conifer_Tree_01"
GRAPH = ROOT+"PVE_FellSpruce"
MESH = ROOT+"SM_FellSpruce"


def pump(world, read, pending, timeout=420.):
    start=time.monotonic()
    report=0.
    state=read()
    while pending(state):
        elapsed=time.monotonic()-start
        if elapsed>timeout:
            raise TimeoutError(state.export_text())
        if elapsed>=report:
            log(f"{elapsed:.2f} {state.export_text()}")
            report=elapsed+10
        assert u.ValeEditorTasks.advance(world,False)
        time.sleep(.005)
        state=read()
    log(state.export_text())
    return state


def inspect_tree():
    mesh=load(MESH)
    box=mesh.get_bounding_box()
    count=mesh.get_num_vertices(0)
    names=[m.material_interface.get_path_name() for m in mesh.get_editor_property("static_materials")]
    log(f"Tree bounds {box.min}, {box.max} | {count} vertices | {names}")
    detail=mesh.get_editor_property("nanite_settings")
    log(f"Tree Nanite {detail.enabled}, preservation {detail.shape_preservation}")
    # A missing palette still yields a valid but bare trunk.
    assert len(names)>=2 and count>300 and box.max.z-box.min.z>350.
    return mesh


def main():
    refresh="-Regrow" in u.SystemLibrary.get_command_line().split()
    audit="-AuditPreset" in u.SystemLibrary.get_command_line().split()
    preserve="-PreserveNeedles" in u.SystemLibrary.get_command_line().split()
    if preserve:
        # Reuse the exported assembly. Rebuilding the grower would re-sample
        # its branches and make the near/far comparison unpredictable.
        mesh=load(MESH)
        detail=mesh.get_editor_property("nanite_settings").copy()
        assert detail.enabled
        shape=u.NaniteShapePreservation.VOXELIZE
        if detail.shape_preservation!=shape:
            backup(MESH)
            mesh.modify()
            detail.shape_preservation=shape
            mesh.set_editor_property("nanite_settings",detail)
            assert mesh.get_editor_property("nanite_settings").shape_preservation==shape
            assert LIB.save_loaded_asset(mesh,False)
            log("Voxel shape preservation saved for the spruce assembly")
        else:
            log("Spruce assembly already preserves fine needles")
        return
    if LIB.does_asset_exist(MESH) and not refresh and not audit:
        inspect_tree()
        return
    if not audit and "-nullrhi" in u.SystemLibrary.get_command_line().lower():
        raise RuntimeError("The grower dispatches compute shaders. Pass -Render.")
    world=MAPS.new_blank_map(False)
    u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/ProceduralVegetationEditor"],True)
    pv=u.get_editor_subsystem(u.ProceduralVegetationEditorSubsystem)
    support=pv.get_export_support().export_text()
    log("PVE "+support)
    if not audit and ("bNaniteFoliageSupported=True" not in support or "bNaniteVoxelsSupported=True" not in support):
        raise RuntimeError("Enable r.Nanite.Foliage before growing spruce. A fully merged tree is too large.")
    if not LIB.does_asset_exist(GRAPH):
        graph=pv.create_graph("PVE_FellSpruce",ROOT.rstrip("/"),load(PRESET))
        assert graph and LIB.save_loaded_asset(graph.get_outer(),False)
    graph=pv.get_graph(load(GRAPH))
    for node in graph.nodes:
        cfg=node.get_settings()
        if cfg.get_class().get_name()=="PVFoliagePaletteSettings":
            for entry in cfg.get_editor_property("foliage_infos"):
                log("Twig "+entry.export_text()[:620])
                # Only reference existing static parts. Converting a skeletal
                # part at export time could add a new package to the plugin.
                part=entry.get_editor_property("mesh")
                if not isinstance(part,u.StaticMesh):
                    raise ValueError(f"Expected a static branch. Found {part}")
    if audit:
        return
    info,=pv.get_export_settings(graph)
    log(info.export_text())
    settings=info.settings
    settings.import_text(f'(ContentBrowserFolder=(Path="{ROOT.rstrip("/")}"),'
                         f'MeshName="{MESH.split("/")[-1]}",ReplacePolicy=Replace,'
                         'ExportMeshType=StaticMesh,bCreateNaniteFoliage=True,'
                         'NaniteShapePreservation=Voxelize,bCollision=True,CollisionGeneration=TrunkOnly)')
    dump=settings.export_text()
    log(dump)
    assert ROOT.rstrip("/") in dump and 'ExportMeshType=StaticMesh' in dump
    assert 'MeshName="SM_FellSpruce"' in dump
    backup(GRAPH)
    outlet=next(n for n in graph.nodes if n.get_name()==info.node_name)
    outlet.get_settings().set_editor_property("export_settings",settings)
    assert LIB.save_loaded_asset(load(GRAPH),False)
    result=pv.execute_graph(graph)
    assert result
    finished=pump(world,lambda:pv.get_execution_state(graph),lambda s:s.is_running)
    assert finished.has_result and not finished.is_out_of_date
    backup(MESH)
    exporter=pv.export_with_settings(graph,info.node_name,settings,True,refresh)
    assert exporter
    finished=pump(world,lambda:pv.get_export_state(graph),lambda s:s.is_waiting_for_execution or s.is_exporting)
    assert finished.has_result and finished.result.succeeded
    assert u.ValeEditorTasks.advance(world,True)
    inspect_tree()


if __name__=="__main__":
    main()
