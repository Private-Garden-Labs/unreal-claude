"""Build or verify the local insect material and Geometry Script meshes."""
from pathlib import Path
import json
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import vale_biomes as vb
from Biomes.Botany.author import checked, dynamic_mesh, editor
from Biomes.Flight import anatomy, insects, surface


TAG = "ValeFlight"
LIB = u.EditorAssetLibrary
DESTINATIONS = {insects.MATERIAL, *insects.MESHES.values()}
BACKUP = vb.SAVED / "Backups" / str(time.time_ns()) / "Flight"
SCREENS = (1., .087, .026)


def previous(path, refresh):
    if path not in DESTINATIONS:
        raise ValueError(f"Unknown flight package {path}")
    if not LIB.does_asset_exist(path):
        return None
    asset = vb._load(path)
    if refresh:
        checked(LIB.get_metadata_tag(asset, TAG), "flight package ownership")
        file = PROJECT / "Content" / (path.removeprefix("/Game/")+".uasset")
        BACKUP.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, BACKUP/file.name)
        asset.modify()
    return asset


def save(asset):
    if asset.get_path_name().split(".")[0] not in DESTINATIONS:
        raise ValueError("Unexpected destination for flight package")
    LIB.set_metadata_tag(asset, TAG, "SurveyedHosts_v1")
    checked(LIB.save_loaded_asset(asset, False), asset.get_path_name())
    return asset


def material(refresh):
    mat = previous(insects.MATERIAL, refresh)
    if mat and not refresh:
        return mat
    if not mat:
        mat = checked(u.AssetToolsHelpers.get_asset_tools().create_asset(
            insects.MATERIAL.split("/")[-1], insects.ROOT, u.Material, u.MaterialFactoryNew()), insects.MATERIAL)
    surface.build(mat)
    return save(mat)


def specimen(species, mat, refresh):
    path = insects.MESHES[species]
    asset = previous(path, refresh)
    if asset and not refresh:
        return asset
    for lod in range(3):
        mesh = dynamic_mesh(anatomy.model(species, lod))
        if not asset:
            setup = u.GeometryScriptCreateNewStaticMeshAssetOptions()
            setup.enable_collision = False
            setup.enable_recompute_normals = False
            setup.enable_recompute_tangents = True
            setup.enable_nanite = False
            asset, state = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh, path, setup)
        else:
            setup = u.GeometryScriptCopyMeshToAssetOptions()
            setup.enable_recompute_normals = False
            setup.enable_recompute_tangents = True
            setup.enable_remove_degenerates = True
            setup.generate_lightmap_u_vs = u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS
            slot = u.GeometryScriptMeshWriteLOD()
            slot.lod_index = lod
            _, state = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh, asset, setup, slot)
        checked(asset and "SUCCESS" in str(state).upper(), f"{species} LOD {lod} {state}")
    asset.modify()
    asset.set_material(0, mat)
    # The WPO budget dilates render bounds. Keep a little additional room
    # for wing folding when a specimen is previewed without a flight path.
    asset.set_editor_properties(dict(positive_bounds_extension=u.Vector(2., 2., 2.),
                                     negative_bounds_extension=u.Vector(2., 2., .7)))
    checked(editor().set_lod_screen_sizes(asset, SCREENS), f"{species} screens")
    return save(asset)


def verify():
    mat = vb._load(insects.MATERIAL)
    for key in ("always_evaluate_world_position_offset", "used_with_instanced_static_meshes", "two_sided"):
        checked(mat.get_editor_property(key), key)
    checked(mat.get_editor_property("max_world_position_offset_displacement") == 110., "motion bounds")
    report = {}
    for species in anatomy.SPECIES:
        path = insects.MESHES[species]
        asset = vb._load(path)
        checked(editor().get_simple_collision_count(asset) == 0, "collision")
        checked(editor().has_vertex_colors(asset), "anatomy vertex channels")
        checked(asset.get_num_lods() == 3 and asset.get_material(0) == mat, "LODs and material")
        geometry = [anatomy.model(species, lod) for lod in range(3)]
        counts = [asset.get_num_triangles(i) for i in range(3)]
        checked(counts == [len(m.triangles) for m in geometry], f"{species} triangles {counts}")
        sizes = list(editor().get_lod_screen_sizes(asset))
        checked(all(abs(x-y) < 1.e-4 for x, y in zip(sizes, SCREENS)), f"{species} screens {sizes}")
        checked(all(asset.get_num_sections(i) == 1 for i in range(3)), "draw sections")
        report[species] = dict(mesh=path, triangles=counts, screens=sizes, bounds_cm=geometry[0].bounds())
    vb.SAVED.mkdir(parents=True, exist_ok=True)
    (vb.SAVED / "FlightKit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Flight verified {report}")
    return report


def build(refresh=False):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    with vb._disabled(world, "Editor.AsyncStaticMeshCompilation"):
        mat = material(refresh)
        for species in anatomy.SPECIES:
            specimen(species, mat, refresh)
        return verify()


if __name__ == "__main__":
    build("-RefreshFlight" in u.SystemLibrary.get_command_line().split())
