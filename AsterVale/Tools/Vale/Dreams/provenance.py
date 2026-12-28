"""Recreate the local migration inventory on a clean private content checkout.

Only path, original package name, source size and SHA-256 enter the checksum.
A new reference project needs a separate inventory and review before changing
the roots or checksum. The original source packages stay in private LFS.
"""
from pathlib import Path
import hashlib
import json
import sys
sys.dont_write_bytecode=True
from migrate import CONTENT, AUDIT, digest

EXPECTED="1eae48166a6890092829e2a279dffce0b3f747f0a18c8b649945e5fe37fad4cb"
ROOTS=("Asmbly","__ExternalActors__/Asmbly","Custom","Landscape","MSPresets",
       "Meshes/_GENERATED","PCG","Megascans","SmartAssets","PhysicalMaterials",
       "FX/MistCards","Textures/EnvRnD",
       *("Audio/"+name for name in
         ("Aud_Source","Soundscape","Metasound_Presets","Submix","Effects",
          "Metasounds","AudioModulation","Attenuation","Sound_Classes")))


def checksum(manifest):
    rows=json.dumps(sorted(manifest.items()),separators=(",",":")).encode()
    return hashlib.sha256(rows).hexdigest()


def inspect():
    paths=sorted(p for root in ROOTS for p in (CONTENT/root).rglob("*")
                 if p.suffix in {".uasset",".umap",".uexp",".ubulk",".uptnl"} and p.is_file())
    if len(paths)!=3097:
        raise ValueError(f"Expected 3097 original packages, found {len(paths)}")
    records={}
    for i,path in enumerate(paths):
        name=path.relative_to(CONTENT).as_posix()
        if path.stat().st_size<256 and path.read_bytes().startswith(b"version https://git-lfs"):
            raise ValueError("Hydrate the private LFS checkout first")
        records[name]=["/Game/"+name.rsplit(".",1)[0],digest(path),path.stat().st_size]
        if (i+1)%500==0:
            print("Checked",i+1,flush=True)
    identity=checksum(records)
    if identity!=EXPECTED:
        raise ValueError(f"Unexpected reference content fingerprint {identity}")
    target=AUDIT/"migration.json"
    if target.exists():
        if checksum(json.loads(target.read_text(encoding="utf-8")))!=identity:
            raise ValueError("Local migration record conflicts with this sample version")
    else:
        AUDIT.mkdir(exist_ok=True,parents=True)
        with target.open("x",encoding="utf-8") as file:
            json.dump(records,file,indent=1)
    print(f"Verified {len(records)} dependencies and {target.name} against the original sample")


if __name__=="__main__":
    inspect()
