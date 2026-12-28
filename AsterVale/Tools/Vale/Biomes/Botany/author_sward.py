"""Write the pasture profile without regenerating the existing plant library."""
import json
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes.Botany import author, plants, sward
from Biomes.vale_biomes import _disabled


CROWN_TAG = "ValeBowProfile"
CROWN_VERSION = "DistantSheaves_v1"


def crowns_digest(name):
    """Fingerprint exactly the two mesh buffers eligible for installation."""
    digest=sha256()
    for lod in (1,2):
        source=sward.model(name,lod,crowns=True)
        digest.update(json.dumps((source.positions,source.triangles,source.normals,
                                  source.colors,source.uv),separators=(",",":")).encode())
    return digest.hexdigest()


def shape(mesh):
    """Measure three authored LODs in Unreal, independent of vertex ordering."""
    opts = u.GeometryScriptCopyMeshFromAssetOptions()
    opts.request_tangents = False
    src = u.GeometryScriptMeshReadLOD()
    src.lod_type = u.GeometryScriptLODType.SOURCE_MODEL
    result = []
    for lod in range(3):
        src.lod_index = lod
        data,state = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),opts,src)
        author.checked("SUCCESS" in str(state).upper(), f"{mesh.get_name()} source LOD {lod}")
        _,vertices,_ = data.get_all_vertex_positions(True)
        coords = sorted({pack("<3f",v.x,v.y,v.z) for v in vertices.convert_vector_list_to_array()})
        author.checked(len(coords)>30, f"{mesh.get_name()} empty LOD {lod}")
        result.append(dict(points=len(coords),sha256=sha256(b"".join(coords)).hexdigest()))
    return result


def has_crowns(mesh):
    profile = author.LIB.get_metadata_tag(mesh,CROWN_TAG)
    if profile and str(profile) != CROWN_VERSION:
        raise ValueError(f"Unknown grass profile {profile}")
    return bool(profile)


def screens(name):
    if name in sward.FRINGE:
        return (1., .079, .032)
    # Match the original clumps' transition distances at the larger diameter.
    return (1., .26, .083) if name in sward.FIELD else (1., .222, .078)


def verify(frayed=False):
    sub = author.editor()
    checked = author.checked
    mat = checked(u.load_asset(plants.MATERIAL), plants.MATERIAL)
    records = {}
    for name in (sward.ALL if frayed else sward.FIELDS):
        path = sward.path(name)
        mesh = checked(u.load_asset(path), path)
        crowns = has_crowns(mesh)
        checked(mesh.get_num_lods() == 3, f"{path} LOD count")
        checked(len(mesh.static_materials) == 1 and mesh.get_material(0) == mat, f"{path} material")
        checked(sub.has_vertex_colors(mesh), f"{path} vertex colours")
        checked(sub.get_simple_collision_count(mesh) == 0, f"{path} collision")
        lods = [mesh.get_num_triangles(i) for i in range(3)]
        expected = [len(sward.model(name, i, crowns=crowns).triangles) for i in range(3)]
        checked(lods == expected, f"{path} triangles {lods} expected {expected}")
        checked(all(mesh.get_num_sections(i) == 1 for i in range(3)), f"{path} sections")
        sizes = list(sub.get_lod_screen_sizes(mesh))
        checked(len(sizes) == 3 and all(abs(x-y) < 1.e-4 for x, y in zip(sizes, screens(name))),
                f"{path} screens {sizes}")
        box = mesh.get_bounding_box()
        records[path] = dict(triangles=lods, screens=sizes, material=plants.MATERIAL,
                             profile="tufts" if name in sward.FRINGE else "crowns" if crowns else "arched",
                             min_cm=[round(x, 2) for x in box.min.to_tuple()],
                             max_cm=[round(x, 2) for x in box.max.to_tuple()])
        if crowns:
            records[path]["geometry"] = shape(mesh)
            if json.loads(author.LIB.get_metadata_tag(mesh,"ValeBowShape")) != records[path]["geometry"]:
                raise ValueError(f"{path} differs from the accepted LOD geometry")
    author.SAVED.mkdir(exist_ok=True, parents=True)
    (author.SAVED / "SwardKit.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME Pasture verified {len(records)} plants, {len(records)*3} LODs")
    return records


def build(refresh=False, frayed=False, tall_only=False):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    mat = author.checked(u.load_asset(plants.MATERIAL), plants.MATERIAL)
    with _disabled(world, "Editor.AsyncStaticMeshCompilation"):
        for name in (sward.ALL if frayed else sward.FIELDS):
            if tall_only and name in sward.FRINGE:
                continue
            existing = author.previous(sward.path(name),False)
            crowns = bool(existing and has_crowns(existing))
            author.write_specimen(sward.path(name), lambda i: sward.model(name, i, crowns=crowns), mat,
                                  u.Vector(7., 6., 1.), screens(name), refresh)
        return verify(frayed)


def install_crowns():
    """Apply the tested medium and distant geometry to four owned grass meshes."""
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    before = verify(True)
    if all(before[sward.path(name)]["profile"]=="crowns" for name in sward.FIELD):
        return before
    result = json.loads((author.SAVED/"CrownKit.json").read_text(encoding="utf-8-sig"))
    if not result.get("profiles") or not result.get("bell"):
        raise ValueError("Check the medium and distant crowns in the render study")
    pending = {}
    for name in sward.FIELD:
        path = sward.path(name)
        if before[path]["profile"]=="crowns":
            continue
        original = PROJECT/"Content"/(path[6:]+".uasset")
        if sha256(original.read_bytes()).hexdigest() != result["unchanged"][path]:
            raise ValueError(f"Original grass mesh has changed since the study at {path}")
        if before[path]["triangles"] != result["assets"][name]["triangles"]:
            raise ValueError(f"The triangle budget changed for {name}")
        if result["assets"][name]["buffers"] != crowns_digest(name):
            raise ValueError(f"Retest revised geometry for {name} before installing")
        pending[name] = author.previous(path,True)
    # All backups are complete. Leave LOD 0, the material, sections, bounds,
    # vertex alpha and culling settings of the closest grass intact.
    with _disabled(world,"Editor.AsyncStaticMeshCompilation"):
        for name,asset in pending.items():
            for lod in (1,2):
                geo = author.dynamic_mesh(sward.model(name,lod,crowns=True))
                opts = u.GeometryScriptCopyMeshToAssetOptions()
                opts.enable_recompute_normals = False
                opts.enable_recompute_tangents = True
                opts.enable_remove_degenerates = True
                opts.generate_lightmap_u_vs = u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS
                slot = u.GeometryScriptMeshWriteLOD()
                slot.lod_index = lod
                _,state = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(geo,asset,opts,slot)
                author.checked("SUCCESS" in str(state).upper(), f"{name} LOD {lod} {state}")
            author.checked(author.editor().set_lod_screen_sizes(asset,screens(name)),name)
            expected = result["assets"][name]["geometry"]
            if shape(asset) != expected:
                raise ValueError(f"The two distant LODs or original close shape changed for {name}")
            author.LIB.set_metadata_tag(asset,CROWN_TAG,CROWN_VERSION)
            author.LIB.set_metadata_tag(asset,"ValeBowShape",json.dumps(expected,sort_keys=True))
            author.save(asset)
    after = verify(True)
    receipt = dict(backup=str(author.BACKUP), meshes={})
    for name in sward.ALL:
        expected = dict(before[sward.path(name)])
        if name in sward.FIELD:
            expected["profile"] = "crowns"
            expected["geometry"] = result["assets"][name]["geometry"]
        assert after[sward.path(name)] == expected
        if name in pending:
            path = sward.path(name)
            asset = PROJECT/"Content"/(path[6:]+".uasset")
            original = sha256((author.BACKUP/asset.name).read_bytes()).hexdigest()
            current = sha256(asset.read_bytes()).hexdigest()
            assert original==result["unchanged"][path] and current!=original
            receipt["meshes"][path] = dict(before=original,after=current,geometry=expected["geometry"])
    (author.SAVED/"CrownLive.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    return after


if __name__ == "__main__":
    command = u.SystemLibrary.get_command_line()
    frayed = "-Frayed" in command
    if "-InstallCrowns" in command.split():
        install_crowns()
    elif "-VerifySward" in command:
        verify(frayed)
    else:
        build(refresh="-RefreshSward" in command, frayed=frayed, tall_only="-TallOnly" in command)
