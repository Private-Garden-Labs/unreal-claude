"""Migrate a dependency closure at its original mount point, without loading the full show map.

Run with a standalone Python 3 interpreter after running inventory.py in Epic's project.
No package edits, renames, source mutations or file overwrites. Run validate.py in the
receiving editor to verify mounted packages, references, materials and sample graphs.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import os
import shutil
import tempfile

PROJECT = Path(__file__).resolve().parents[3]
AUDIT = PROJECT / "Saved" / "Vale" / "Dreams"
CONTENT = PROJECT / "Content"
ROOTS = ("/Game/PCG/", "/Game/Audio/", "/Game/Megascans/", "/Game/SmartAssets/",
         "/Game/Landscape/", "/Game/Custom/RootsTest/", "/Game/Custom/RS_Assets/",
         "/Game/Meshes/_GENERATED/RockFormation/", "/Game/Meshes/_GENERATED/SM_RiverbedEmbankment")


def selected(reg):
    pending = {p for p in reg if p.startswith(ROOTS)}
    paths = set()
    while pending:
        p = pending.pop()
        if p in paths or not p.startswith("/Game/"):
            continue
        if p not in reg or ".." in p or "\\" in p or ":" in p:
            raise ValueError(f"Unresolved package {p}")
        paths.add(p)
        pending.update(reg[p][1])
    return paths


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pairs(src, reg, paths):
    for package in sorted(paths):
        path = Path(package[6:])
        main = src / path.with_suffix(".umap" if reg[package][0] == "World" else ".uasset")
        if not main.is_file() or not main.resolve().is_relative_to(src):
            raise FileNotFoundError(main)
        for file in sorted(main.parent.glob(main.stem + ".*")):
            if file.suffix not in {".umap", ".uasset", ".ubulk", ".uexp", ".uptnl"}:
                continue
            dst = CONTENT / file.relative_to(src)
            if not dst.resolve().is_relative_to(CONTENT) or not file.resolve().is_relative_to(src):
                raise ValueError(file)
            if dst.exists() and digest(dst) != digest(file):
                raise FileExistsError(f"Package collision at {dst}")
            yield package, file, dst


def migrate(source, apply):
    src = (source.resolve().parent / "Content").resolve()
    if source.name != "ElectricDreamsEnv.uproject" or src == CONTENT or not source.is_file():
        raise ValueError("Supply the original ElectricDreamsEnv.uproject")
    reg = json.loads((AUDIT / "registry.json").read_text(encoding="utf-8"))
    paths = selected(reg)
    batch = list(pairs(src, reg, paths))
    need = sum(f.stat().st_size for _, f, dest in batch if not dest.exists())
    print(f"{len(paths)} packages, {len(batch)} files, {need/1024**3:.2f} GiB to copy", flush=True)
    print(Counter(reg[p][0] for p in paths).most_common(18), flush=True)
    if not apply:
        return
    if need + 40 * 1024**3 > shutil.disk_usage(CONTENT).free:
        raise OSError("Keep room for shader data, cooking and packaging")
    manifest = {}
    for i, (package, file, dest) in enumerate(batch):
        expected = digest(file)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=AUDIT, delete=False) as staging:
                temp = Path(staging.name)
                with file.open("rb") as f:
                    shutil.copyfileobj(f, staging, 1024**2)
            try:
                if digest(temp) != expected:
                    raise IOError(f"Copy mismatch for {file}")
                # Both directories are on the project volume. Never replace an
                # existing file even when another process writes during import.
                if os.name == "nt":
                    temp.rename(dest)
                else:
                    dest.hardlink_to(temp)
            finally:
                temp.unlink(missing_ok=True)
        if digest(dest) != expected:
            raise IOError(dest)
        manifest[dest.relative_to(CONTENT).as_posix()] = [package, expected, dest.stat().st_size]
        if i % 250 == 249:
            print(f"Verified {i+1}/{len(batch)}", flush=True)
    (AUDIT / "migration.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"Verified {len(manifest)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    migrate(args.project, args.apply)
