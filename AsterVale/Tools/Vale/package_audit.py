"""Inspect the actual staged IoStore container with UE's own UnrealPak.

Run with --preview before publication. Run --play after publication and
--baseline for the original installation. Never uses the player's saved data
as test fixtures. The output contains relative file paths and digests only.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
import os
from pathlib import Path
import re
import subprocess

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
ROOT=PROJECT.parent
SAVED=PROJECT/"Saved"/"Vale"
PLAY=ROOT/"Play"
PREVIEW=ROOT/"Builds"/"Preview"
AVOID=("/Game/Rural","/Game/Vale/Studies/")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def installed_game(folder):
    # Match the bootstrap to the packaged binary even in a pre-rename backup.
    games=[exe.stem for exe in folder.glob("*.exe")
           if (folder/exe.stem/"Binaries/Win64"/exe.name).is_file()]
    if len(games)>1:
        raise ValueError(f"Multiple game installations in {folder}")
    return games[0] if games else "AsterVale"


def settings(folder):
    saved=folder/installed_game(folder)/"Saved"
    return {f.relative_to(saved).as_posix():sha(f)
            for name in ("SaveGames","Config")
            for f in sorted((saved/name).rglob("*")) if f.is_file()}


def exports(index,out):
    version=read(PROJECT/"AsterVale.uproject")["EngineAssociation"]
    tool=Path(os.environ["USERPROFILE"])/"Epic Games"/("UE_"+version)/"Engine/Binaries/Win64/UnrealPak.exe"
    index.stat()
    dest=out/"Contents.csv"
    with (out/"UnrealPak.log").open("wb") as stream:
        subprocess.run([str(tool),str(index),"-List","-Csv="+str(dest),"-Unattended"],
                       stdout=stream,stderr=subprocess.STDOUT,check=True)
    return dest


def parse(path,game):
    content=f"../../../{game}/Content/"
    sizes=Counter()
    maps=[]
    duplicates=[]
    entries=set()
    shader=[]
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for record in csv.DictReader(stream,skipinitialspace=True):
            f=record["Filename"].replace("\\","/")
            if f.endswith(".ushaderbytecode"):
                shader.append(f.rpartition("/")[2])
            if not f.startswith(content):
                continue
            stem,_,ext=f[len(content):].rpartition(".")
            if ext not in {"uasset","umap","ubulk","uptnl","uexp"}:
                continue
            item="/Game/"+stem
            sizes[item]+=int(record["Size"])
            if ext in {"uasset","umap"}:
                if item in entries:
                    duplicates.append(item)
                entries.add(item)
                if ext=="umap":
                    maps.append(item)
    if not maps or not entries or not shader:
        raise ValueError(f"Incomplete UnrealPak export {path}")
    return sizes,maps,duplicates,entries,shader


def check(dest,folder,baseline):
    game=installed_game(folder) if baseline else "AsterVale"
    paks=folder/game/"Content/Paks"
    path=exports(paks/f"{game}-Windows.utoc",dest)
    sizes,maps,duplicates,items,shaders=parse(path,game)
    listed=set(sizes)
    old=sorted(p for p in listed if p.startswith(AVOID))
    archives={p.name:{"size":p.stat().st_size,"sha256":sha(p)}
              for p in sorted(paks.glob("*")) if p.is_file()}
    player=settings(folder)
    summary=dict(files=archives,packages=len(items),project_bytes=sum(sizes.values()),
                 maps=maps,duplicates=duplicates,legacy=old,shaders=shaders,
                 player_files=player,bytes=dict(sorted(sizes.items())))
    if not baseline:
        lib=SAVED/"Library"
        migration=read(SAVED/"Dreams"/"migration.json")
        sources={s[0] for s in migration.values()}
        survey=read(SAVED/"Region.json")
        roots={"/Game/Blueprints/GM_Sandbox",survey["level"],"/Game/Vale/Travel/T_AsterSurvey",
               "/Game/Vale/Sound/T_AsterFooting","/Game/Vale/Climate/MPC_Vale",
               "/Game/Vale/Materials/M_Watershed","/Game/Vale/Materials/T_AsterWear",
               "/Game/Vale/Materials/T_AsterFloor","/Game/Vale/Uplands/SM_FellSpruce"}
        allowed=set(read(lib/"Review.json")["referenced_legacy"])
        extras=sorted(p for p in listed if p.startswith("/Game/PostOffice/") and p not in allowed)
        from Biomes import runtime_meshes
        meshes=runtime_meshes(survey)
        if "turf" in survey:
            roots.add(survey["turf"]["texture"])
            roots.add("/Game/Vale/Biomes/Contact/MPC_Vale_Pressure")
        if "springs" in survey:
            # Spring recipes store names relative to Water.assets.ROOT.
            for site in survey["springs"]["sites"].values():
                mesh = site["mesh"].partition(".")[0]
                roots.add("/Game/Vale/Water/" + mesh if mesh.startswith("Springs/") else mesh)
        if "cleft" in survey:
            from Headwaters import gneiss,echo
            roots.update((echo.SUBMIX,echo.PRESET,echo.RESPONSE,gneiss.ROOT+gneiss.STONE,
                          "/Game/Vale/Sound/S_ValeThread"))
            roots.update(gneiss.path(k) for k in gneiss.KEYS)
            roots.update(gneiss.ROOT+"MI_Cleft_"+r for r in survey["cleft"]["rivers"])
        if "plankway" in survey:
            roots.update((survey["plankway"]["fallen"],"/Game/Vale/Hamlet/Meshes/SM_WF_KnottedPine"))
        roots.update(survey.get("canopy",{}).get("materials",()))
        if "deposits" in survey:
            roots.update(survey["deposits"]["materials"].values())
            roots.add(survey["deposits"]["atlas"])
        roots.update("/Game/Vale/Hamlet/Residents/SM_WF_Resident_" + prop
                     for prop in ("SoundingStaff","Oats","Riddle","Coverlet","MillersPlaid","TollCheck"))
        roots.update("/Game/Vale/Hamlet/Residents/SM_WF_Rush_" + prop
                     for prop in ("Binding","Seasoned","Stubble","Marker","Frame","Plain","Madder"))
        roots.update("/Game/Vale/Hamlet/Millworks/SM_WF_" + key for key in
                     ("PitWheel", "Nut", "Runner", "Drum", "Scoop", "Charge"))
        roots.update("/Game/Vale/Biomes/Botany/SM_Vale_FeatherReed_" + key for key in ("A","B"))
        roots.update("/Game/Vale/Materials/Stone/" + key for key in survey.get("fell_stone",{}))
        roots.update(survey.get("canopy",{}).get("retained_variants",{}))
        if survey.get("flyways"):
            roots.update({"/Game/Vale/Fauna/SK_Swift","/Game/Vale/Fauna/SKEL_Swift",
                          "/Game/Vale/Fauna/M_Quill"})
        if any(k.startswith("Vale.Graze.") for k in survey["anchors"]):
            roots.update({"/Game/Vale/Fauna/SK_FellEwe","/Game/Vale/Fauna/SKEL_FellEwe",
                          "/Game/Vale/Fauna/M_HillCoat","/Game/Vale/Fauna/T_FibreTwist"})
        required=(roots|{p for p in meshes if p.startswith("/Game/")})-items
        epic=sources&items
        isolated=listed & set(read(lib/"Review.json")["isolated_legacy"])
        counts=Counter(p.split("/")[2] for p in epic)
        summary.update(missing_required=sorted(required),placed_meshes=len(meshes),
                       unexpected_reuse=extras,isolated=sorted(isolated),sample_packages=len(epic),
                       sample_by_directory=dict(counts),sample_bytes=sum(sizes[k] for k in epic),
                       sample_ecosystem_meshes=len(meshes & epic))
        summary["passed"]=bool(not (duplicates or old or extras or isolated or required)
                               and maps==[survey["level"]] and meshes & epic
                               and counts["Megascans"] and counts["Audio"]
                               and any("SM6" in s for s in shaders))
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    for name in ["preview","play","baseline"]:
        mode.add_argument("--"+name,action="store_true")
    args=parser.parse_args()
    folder=PREVIEW if args.preview else PLAY
    role="preview" if args.preview else "baseline" if args.baseline else "play"
    build="original" if args.baseline else (folder/"BuildId.txt").read_text().strip()
    if not re.fullmatch(r"original|\d{8}-\d{6}-\d{3}",build):
        raise ValueError("Invalid local build ID")
    out=SAVED/"Packages"/build
    dest=out/role
    dest.mkdir(parents=True,exist_ok=True)
    report=check(dest,folder,args.baseline)
    report.update(role=role,build=build)
    if args.preview:
        report["same_player_files_at_stage"]=settings(PLAY)==report["player_files"]
        report["passed"] &= report["same_player_files_at_stage"]
    if args.play:
        tested=read(out/"preview"/"Audit.json")
        old=settings(ROOT/"Builds"/build/"PreviousPlay")
        report.update(same_player_files=old==report["player_files"],
                      same_tested_archives=tested["files"]==report["files"])
        report["passed"] &= bool(tested["passed"] and report["same_player_files"] and report["same_tested_archives"])
    result=dest/"Audit.json"
    result.write_text(json.dumps(report,indent=1,sort_keys=True),encoding="utf-8")
    print(result)
    for key in ["maps","packages","sample_packages","sample_ecosystem_meshes","placed_meshes",
                "missing_required","shaders","same_player_files_at_stage","same_player_files",
                "same_tested_archives","passed"]:
        if key in report:
            print(key,report[key])
    print("obsolete",len(report["legacy"]),"player files",len(report["player_files"]))
    if not args.baseline and not report["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
