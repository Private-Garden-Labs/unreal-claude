"""Audit only the opaque materials referenced by the installed dense geometry.

By default, fail if the required material usage isn't saved. Only
-HamletFixUsage enables the Nanite repair. -FitMillUsage permits the two
elevator finishes to support instancing. Run in its own NullRHI process so
loading a component cannot set a transient flag and mask the problem.
"""
import hashlib
import json
from pathlib import Path
import sys
import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/Vale"))
from Hamlet import workshop
from Hamlet.workshop import log


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    args = u.SystemLibrary.get_command_line().lower().split()
    if "-nullrhi" not in args:
        raise RuntimeError("Run as a standalone NullRHI commandlet.")
    fix_dense = "-hamletfixusage" in args
    fix_belt = "-fitmillusage" in args
    write = fix_dense or fix_belt
    belt = {f"{workshop.ROOT}/Finishes/M_WF_{label}" for label in workshop.BUCKET_FINISHES}
    flag = "used_with_instanced_static_meshes"
    paths = [f"{workshop.ROOT}/Finishes/M_WF_{label}" for label in workshop.DENSE_FINISHES]
    paths.extend(f"{workshop.SOURCE}/M_PO_{label}" for label in workshop.DENSE_SOURCES)
    paths.append("/Game/Vale/Materials/M_AlpineCirque")
    if len(set(paths)) != 18:
        raise RuntimeError("Review the allowlist before updating the installed kit.")
    content = (workshop.PROJECT / "Content").resolve()
    root = workshop.SAVED / "MaterialBackups" / workshop.STAMP
    out = root / "Manifest.json" if write else workshop.SAVED / "MaterialReadback.json"
    assets, packages, rows = {}, {}, {}
    for key in paths:
        path = (content / (key.removeprefix("/Game/") + ".uasset")).resolve(strict=True)
        if not path.is_relative_to(content) or path.stem != key.rsplit("/", 1)[1]:
            raise RuntimeError(f"Unexpected package path {path}")
        mat = workshop.load(key)
        if not isinstance(mat,u.Material) or mat.get_path_name() != key + "." + path.stem:
            raise RuntimeError(f"Unexpected asset for {key}")
        assets[key], packages[key] = mat, path
        rows[key] = dict(before=digest(path), enabled_before=workshop.has_nanite_usage(mat),
                         expressions=workshop.M.get_num_material_expressions(mat))
        if key in belt:
            rows[key]["instances_before"]=mat.get_editor_property(flag)
    if not belt.issubset(assets):
        raise RuntimeError("Missing mill finishes")
    if write:
        workshop.protect_kit()
        for path in packages.values():
            for src in path.parent.glob(path.stem + ".*"):
                if not src.is_file() or src.is_symlink():
                    raise RuntimeError(f"Unexpected package companion {src}")
                workshop._verified_copy(src,root / src.relative_to(content))
        log(f"Protected {len(rows)} materials in {root}")
        out.write_text(json.dumps(rows,indent=2),encoding="utf-8")
    changed = 0
    for key, mat in assets.items():
        path, row = packages[key], rows[key]
        if digest(path) != row["before"]:
            raise RuntimeError(f"Concurrent change to {key}")
        edited=fix_dense and workshop.enable_nanite_usage(mat)
        if fix_belt and key in belt:
            edited=workshop.enable_instances(mat) or edited
        if edited:
            if not workshop.LIB.save_loaded_asset(mat,False):
                raise RuntimeError(f"Could not persist {key}")
            changed += 1
        row.update(after=digest(path), enabled_after=workshop.has_nanite_usage(mat))
        if key in belt:
            row["instances_after"]=mat.get_editor_property(flag)
            if not row["instances_after"]:
                raise RuntimeError(f"{key} needs the -FitMillUsage pass")
        if not row["enabled_after"] or row["expressions"] != workshop.M.get_num_material_expressions(mat):
            raise RuntimeError(f"Material usage or graph check failed for {key}")
        if write:
            if row["before"] != digest(root / path.relative_to(content)):
                raise RuntimeError(f"Backup mismatch on {key}")
            out.write_text(json.dumps(rows,indent=2),encoding="utf-8")
        log(f"{key} Nanite usage verified")
    out.write_text(json.dumps(rows,indent=2),encoding="utf-8")
    log(f"Nanite PASS. {len(rows)} verified, {len(belt)} support instancing. {changed} written. SHA-256 manifest at {out}")


if __name__ == "__main__":
    main()
