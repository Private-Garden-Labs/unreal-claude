"""Cookable geometry for the two stream sources, without saving a level.

Run a cold second pass with -ReadOnlyCleft. Use -RefreshCleft for an
intentional geometry update or -RefreshGneiss to rebuild the shared finish.
"""
from pathlib import Path
import json
import sys
import unreal as u
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import SAVED,log
from Water.field import HydroField
from Water.springs import sockets
from Headwaters import gneiss,mineral,echo,boarding,cradle


def main():
    args=u.SystemLibrary.get_command_line().split()
    sites=sockets(HydroField.load(SAVED/"Aster.json"))
    if "-ReadOnlyCleft" not in args:
        mineral.install(sites,"-RefreshCleft" in args,"-RefreshGneiss" in args)
        echo.effect("-RefreshReturn" in args)
        if "-WithCradles" in args:
            boarding.bake("-RefreshBoards" in args)
    report=dict(acoustics=echo.check(),meshes=[gneiss.survey(name) for name in gneiss.KEYS],
                falls={k:s.origin for k,s in sites.items()},triangles=mineral.check(sites))
    if "-WithCradles" in args:
        from Biomes.Dreams import palette
        from Hamlet import workshop
        from common import LIB,load
        asset=load(workshop.mesh_path(boarding.KEY))
        straps=json.loads(str(LIB.get_metadata_tag(asset,cradle.KEY)))
        tree=load(palette.windthrow()["mesh"])
        assert straps==cradle.evidence(cradle.survey(tree,boarding.PIVOT,boarding.TRUNK,boarding.SPAN))
        report["straps"]=straps
        log(f"Measured support of {straps['bindings']} iron straps against the actual tree")
    (SAVED/"Gneiss.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    log(f"Solid block check passed for {len(sites)} sources")


if __name__=="__main__":
    main()
