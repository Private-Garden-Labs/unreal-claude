"""Verify the contact graphs. Only -InstallPressure can update live masters.

The transient fixture never calls this module. Both masters and their tested
derivatives are checked before either live graph is touched. Backups and a
digest report go under Saved/ValeBiome.
"""
import json
from pathlib import Path
import shutil
import sys

import unreal as u

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import plants
from Biomes.Contact import author, pressure
from Biomes.Flight import insects


TAG = "ValeInstalledContact"
VERSION = "LocalMotion_v1"
OWNERS = {plants.MATERIAL: ("ValeBotany","GeometryScript_v1",8.),
          insects.MATERIAL: ("ValeFlight","SurveyedHosts_v1",110.)}


def retain(mat):
    """Reconnect an installed profile if an owner regenerates its graph."""
    state = author.LIB.get_metadata_tag(mat,TAG)
    if not state:
        return
    src = author.package(mat)
    if src not in OWNERS or state != VERSION:
        raise ValueError(f"Unknown pressure profile on {src}")
    field = author.collection(False)
    author.attach(mat,field,src==insects.MATERIAL)
    author.validate(mat,field)


def verify(masters, field):
    result = {}
    for path, mat in masters.items():
        if str(author.LIB.get_metadata_tag(mat,TAG)) != VERSION:
            raise ValueError(f"No installed contact motion on {path}")
        values = author.validate(mat,field)
        if values["displacement_cm"] != OWNERS[path][2]:
            raise ValueError(f"Check the displacement allowance on {path}")
        result[path] = values
    if author.load(plants.FLOWER).get_editor_property("parent") != masters[plants.MATERIAL]:
        raise ValueError("The meadow flower instance does not inherit the master")
    if author.stage(author.load(plants.CEREAL)):
        raise ValueError("Crop growth should retain its independent animation")
    return result


def run(install=False):
    before = author.fingerprints()
    field = author.collection(False)
    masters = {path:author.load(path) for path in OWNERS}
    for path,(tag,owner,allowance) in OWNERS.items():
        mat = masters[path]
        if str(author.LIB.get_metadata_tag(mat,tag)) != owner or author.package(mat)!=path:
            raise ValueError(f"Unrecognized owner of {path}")
        if mat.get_editor_property("max_world_position_offset_displacement") != allowance:
            raise ValueError(f"Changed displacement budget on {path}")
    result = dict(before=before,collection=pressure.COLLECTION)
    if install and not all(author.stage(mat) for mat in masters.values()):
        if any(author.stage(mat) for mat in masters.values()):
            raise ValueError("The two masters are at different contact revisions")
        study = json.loads((author.SAVED/"PressureMotion.json").read_text(encoding="utf-8-sig"))
        for key in ("meadow","grazing","perch"):
            if not study.get(key):
                raise ValueError(f"The measured {key} motion study is missing")
        if author.assets(set()) != study["assets"]:
            raise ValueError("The rendered study differs from the current derivatives")
        for path in OWNERS:
            if study["originals"][path] != before[path]:
                raise ValueError(f"Check {path} against an updated motion study before installing")
        author.BACKUP.mkdir(parents=True,exist_ok=True)
        for path in OWNERS:
            src = author.binary(path)
            shutil.copy2(src,author.BACKUP/src.name)
        result["backup"] = str(author.BACKUP)
        for path,mat in masters.items():
            mat.modify()
            author.attach(mat,field,path==insects.MATERIAL)
            author.LIB.set_metadata_tag(mat,TAG,VERSION)
        verify(masters,field)
        for path, mat in masters.items():
            if author.package(mat) != path or not author.LIB.save_loaded_asset(mat,False):
                raise RuntimeError(f"Cannot save {path}. Backups are at {author.BACKUP}")
    result.update(masters=verify(masters,field),after=author.fingerprints())
    changed = {path for path,h in before.items() if result["after"][path] != h}
    if changed != (set(OWNERS) if result.get("backup") else set()):
        raise ValueError(f"Unexpected material changes {changed}")
    return result


if __name__=="__main__":
    flags = set(u.SystemLibrary.get_command_line().split())
    requested = "-InstallPressure" in flags
    if "-InstallCrowns" in flags and not requested:
        raise ValueError("Use Botany/author_sward.py for a grass-only update")
    summary = run(requested)
    path = author.SAVED/("PressureLive.json" if "backup" in summary else "PressureReadback.json")
    path.write_text(json.dumps(summary,indent=2),encoding="utf-8")
    u.log(f"VALE_BIOME Verified contact {summary['masters']} at {path}")
    if "-InstallCrowns" in flags or "-VerifySward" in flags:
        from Biomes.Botany import author_sward
        if "-InstallCrowns" in flags:
            author_sward.install_crowns()
        else:
            author_sward.verify(True)
    if "-VerifyTurfProbe" in flags:
        from Biomes.Botany.check_turf import read_probe
        read_probe()
