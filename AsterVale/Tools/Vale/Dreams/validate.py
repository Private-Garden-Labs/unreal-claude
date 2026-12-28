"""Verify the migrated content in the receiving Unreal editor and measure the palette."""
from collections import Counter
import json
from pathlib import Path
import sys
import unreal as u
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import load, log, SAVED

DIR = SAVED / "Dreams"


def resolve():
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(["/Game", "/Engine", "/PCG", "/AnimationSharing", "/AudioModulation"], False)
    registry.wait_for_completion()
    sources = json.loads((DIR / "registry.json").read_text())
    manifest = json.loads((DIR / "migration.json").read_text())
    expected = {p for p, _, _ in manifest.values()}
    external = {d for p in expected for d in sources[p][1]
                if not d.startswith(("/Script/", "/Game/"))}
    missing = []
    kinds = Counter()
    refs = u.AssetRegistryDependencyOptions()
    refs.include_hard_package_references = True
    refs.include_soft_package_references = True
    for p in sorted(expected | external):
        assets = registry.get_assets_by_package_name(p, True)
        if not assets:
            missing.append(p)
            continue
        if p in expected:
            kinds[sources[p][0]] += 1
            targets = {str(d) for d in registry.get_dependencies(p, refs) or []
                       if str(d).startswith("/Game/")}
            missing.extend((p, dep) for dep in sorted(targets - expected))
    report = dict(registered=kinds, checked_external=len(external), unresolved=missing)
    (DIR / "references.json").write_text(json.dumps(report, indent=1))
    log(f"Receiving editor registered {sum(kinds.values())}/{len(expected)} packages. "
        f"{len(external)} engine/plugin packages. {len(missing)} issues, {missing[:8]}")
    return sorted((p, sources[p][0]) for p in expected), missing


def box(mesh):
    bounds = mesh.get_bounding_box()
    coords = lambda v: [round(q*.01, 4) for q in v.to_tuple()]
    materials = [s.get_editor_property("material_interface") for s in mesh.get_editor_property("static_materials")]
    body = mesh.get_editor_property("body_setup")
    return dict(lo=coords(bounds.min), hi=coords(bounds.max), lods=mesh.get_num_lods(),
                nanite=mesh.get_editor_property("nanite_settings").get_editor_property("enabled"),
                collision=str(body.get_editor_property("collision_trace_flag")) if body else "",
                materials=[m.get_path_name() if m else None for m in materials])


def inspect(items):
    measurements = {}
    with_meshes = "-WithMeshes" in u.SystemLibrary.get_command_line()
    kinds = Counter()
    for path, kind in items:
        if kind in {"PCGGraph", "PCGBlueprintSettings", "MetaSoundSource", "SoundscapePalette"}:
            asset = load(path)
            if kind == "PCGGraph":
                assert len(asset.get_const_pcg_graph().nodes), path
            elif kind == "PCGBlueprintSettings":
                assert asset.get_editor_property("blueprint_element_instance"), path
        elif kind == "Texture2D" and "/Surfaces/" in path:
            asset = load(path)
            measurements[path] = dict(virtual=asset.get_editor_property("virtual_texture_streaming"),
                                      srgb=asset.get_editor_property("srgb"),
                                      compression=str(asset.get_editor_property("compression_settings")))
        elif kind == "StaticMesh" and with_meshes and ("/3D_Assets/" in path or "/3D_Plants/" in path or
                                       "/AssetMeshes/" in path or "/RS_Assets/" in path):
            if any(w in path for w in ("Palm","Ginger","Croton","Dracaena","Cordyline","Taro","DragonTree")):
                continue
            measurements[path] = box(load(path))
        else:
            continue
        kinds[kind] += 1
        if sum(kinds.values()) % 40 == 0:
            (DIR / "measurements.json").write_text(json.dumps(measurements, indent=1))
            log(f"Loaded {dict(kinds)}")
            u.SystemLibrary.collect_garbage()
    (DIR / ("measurements.json" if with_meshes else "surface_inputs.json")).write_text(json.dumps(measurements, indent=1))
    log(f"Verified migrated assets {dict(kinds)}")


if __name__ == "__main__":
    packages, unresolved = resolve()
    if "-RegistryOnly" not in u.SystemLibrary.get_command_line():
        inspect(packages)
    assert not unresolved, unresolved[:20]
