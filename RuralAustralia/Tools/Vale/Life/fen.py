"""Trace both harvests with the authority and optionally compare two real game launches.

Pass the Proof.ps1 -Tag value to check its logs, screenshots and isolated checkpoint.
No link, live world, game process, hosted provider or shared authority is used.
"""
import argparse
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

if __name__=="__main__":
    sys.dont_write_bytecode=True

from audit import inspect
from authority import Authority
from bell import at,clock,require
from build_kernel import PROJECT,SAVED
from check_workers import canvas
from model import Kernel

STEPS=((3,1010),(3,1010),(3,1050),(4,1040),(4,1095),(8,545),(97,720))
VIEWS=("Beds","Refuge","Cut","Frame","Screen","Regrowth")


def witness(protect=True):
    """Apply one actual mark, or let the cutters choose the wide pattern."""
    k=Kernel()
    visits={}
    state,history=k.defaults.copy(),[]
    now=1800000000
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        path=Path(temp)/"rushes.sqlite3"
        db=Authority(path,clock=lambda:now)
        identity=db.guid
        try:
            for n,(day,minute) in enumerate(STEPS):
                elapsed=at(day,minute)-state["second"]
                now+=elapsed
                request=dict(world=identity,version=k.version,kind="sync",id="")
                action={}
                if n==1 and protect:
                    action=dict(person="nell",protect=state["fen.trip"])
                    request.update(kind="greet",id="1"*32,person="nell",intent="protect",
                                   trip=state["fen.trip"],words="",reason=False)
                _,events=k.apply(state,elapsed,**action)
                history.extend(events)
                if n in (1,3,5,6):
                    db.close()
                    db=Authority(path,clock=lambda:now)
                answer=db.handle(request)
                if n==1 and protect:
                    require(not answer["pending"] and "red wool" in answer["line"],"Missing immediate reply")
                    answer=db.handle(request)
                require(answer["state"]==state and answer["events"]==history[-32:],"Authority divergence")
                require(k.restore(k.version,state,history[-32:])==state,"Local restore changed a harvest")
                key="Rescue" if n==5 else VIEWS[min(n,5)]
                visits[key]=state.copy()
                if n==2:
                    # The game's JSON checkpoint encodes the native event tuples as arrays.
                    visits["Tail"]=[list(row) for row in history[-32:]]
            screen=visits["Screen"]
            rescued=visits["Rescue"]["fen.saved"]
            require(bool(rescued)==protect and visits["Regrowth"]["fen.saved"]==rescued,
                    "Unexpected sheltered grain")
            require(screen["fen.border"]==1+protect and visits["Regrowth"]["fen.screen"]==screen["fen.screen"],
                    "Spring removed the fitted screen")
            require(not state["fen.stake"] and not state["fen.cut"] and state["fen.bed"]==1,
                    "Regrowth lost the alternating bank")
            cause=rescued or screen["fen.screen"]
            chain=inspect(k,path,trace=cause)["events"]
            expected=[screen["fen."+field] for field in ("tide","trip","cut","rack","ready","screen")]
            if protect: expected.append(rescued)
            require([e["id"] for e in chain][-len(expected):]==expected,"Weather or harvest cause missing")
            require(next(e["amount"] for e in chain if e["id"]==screen["fen.cut"])==(4 if protect else 6),
                    "The mark did not change the cut")
            require(screen["fen.screen"]<history[-32][0],"History did not rotate")
            return visits,chain
        finally:
            db.close()


def tokens(step,state):
    keys=("tide","trip","stake","cut","rack","ready","screen","saved")
    ids=tuple(state["fen."+key] for key in keys)
    day=state["second"]//3120+1
    proof=f"VALE_FEN step {step} day {day}"
    for label,value in zip(("tide","trip","peg","cut","rack","ready","screen","saved"),ids):
        proof+=f" {label} {value}"
    return proof+f" grain {state['grain']}"


def picture(step,state):
    cut=int(bool(state["fen.cut"]))
    green=27-9*cut
    thread=int(bool(state["fen.stake"]))
    dry=4 if step==4 else 0
    return (f"VALE_FEN view {step} green {green} cut {cut} thread {thread} "
            f"fresh 0 dry {dry} trim {state['fen.border']}")


def check(chapter,log,reference):
    done=f"VALE_CHECK Fen{chapter} PASS"
    require(done in log and "VALE_RUN PASS" in log and "VALE_RUN FAIL" not in log and
            not re.search(r"VALE_CHECK \S+ FAIL",log),"Game did not complete the harvest")
    if chapter==2:
        require("Weirfold restored day 4 after 3090 s away." in log,"Missing authenticated catch-up")
        rescue=reference["Rescue"]
        require(f"VALE_FEN sheltered grain {rescue['fen.saved']} stock {rescue['grain']} "
                f"screen {rescue['fen.screen']}" in log,"Missing extra sack")
    frames=[]
    last=-1
    for step in range(1+3*(chapter-1),1+3*chapter):
        name=VIEWS[step-1]
        state=reference[name]
        visible=log.find(picture(step,state))
        row=log.find(tokens(step,state))
        shot=f"Vale_Fen{chapter}_{name}"
        capture=log.find("VALE_SHOT "+shot)
        require(last<visible<row<capture<log.index(done),f"Projection did not match {name}")
        if step<=4:
            contact=re.search(rf"VALE_FEN hands {step} grip 2 error ([\d.]+) seen 1 travel ([\d.]+)",log)
            require(contact and visible<contact.start()<row and float(contact.group(1))<=4.2,
                    f"Missing two-handed contact at {name}")
            travel=float(contact.group(2))
            require(55<=travel<=260 if step==3 else travel<=12,f"Unexpected placement at {name}")
        last=capture
        frames.append(shot)
    observed=re.findall(r"VALE_SHOT (Vale_Fen\d+_\w+)",log)
    require(observed==frames,"Repeated, missing or unordered harvest screenshots")
    return frames


def game(tag,reference,checkpoint=None):
    records=[]
    images=set()
    sizes=set()
    for chapter in (1,2):
        folder=PROJECT/"Saved"/"Vale"/"Review"/f"{tag}Fen{chapter}"
        report=json.loads((folder/"Run.json").read_text(encoding="utf-8-sig"))
        flags=report["tests"]
        if isinstance(flags,str): flags=[flags]
        series=[int(m[1]) for flag in flags if (m:=re.fullmatch(r"-ValeSeries=([1-9]\d{0,8})",flag))]
        require(len(series)==1 and f"-ValeFen={chapter}" in flags,"Missing review isolation flags")
        records.append((series[0],report["backend"],report["build"],report["map"]))
        log=(folder/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
        for frame in check(chapter,log,reference):
            paths=list(folder.rglob(frame+".png"))
            require(len(paths)==1,f"Missing {frame}")
            dimensions,digest=canvas(paths[0].read_bytes())
            require(digest not in images,f"Reused image for {frame}")
            images.add(digest)
            sizes.add(dimensions)
    require(records[0]==records[1] and len(sizes)==1,"Build, map, series or resolution changed")
    series,backend,build,_=records[0]
    if checkpoint is None:
        if backend=="Editor game":
            home=PROJECT/"Saved"/"Vale"/"Series"/f"{tag}-{series-2}"
        else:
            require(backend=="Win64 Development" and build,"Unexpected game runner")
            home=PROJECT.parent/"Builds"/"Preview"/"RuralAustralia"
        checkpoint=home/"Saved"/"ValeChecks"/f"Fen{series}.json"
    save=json.loads(checkpoint.read_text(encoding="utf-8-sig"))
    k=Kernel()
    require(save["world"]==f"Fen{series}" and not save["outbox"] and save["version"]==k.version,
            "Expected one private series with no pending requests")
    require(save["events"]==reference["Tail"] and k.restore(save["version"],save["state"],save["events"])==
            reference["Cut"],"Second launch changed the first checkpoint or the cut differed")
    print(f"{tag} PASS. {backend}, {len(images)} distinct {sizes.pop()} views and unchanged {checkpoint.name}.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag",nargs="?",help="Proof.ps1 -Tag prefix")
    parser.add_argument("--checkpoint",type=Path,help="Explicit isolated Fen<series>.json if the build was moved")
    args=parser.parse_args()
    if args.tag and not re.fullmatch(r"[a-zA-Z0-9_-]+",args.tag):
        parser.error("Expected a proof tag")
    if args.checkpoint and not args.tag:
        parser.error("Supply the capture tag for the checkpoint")
    try:
        for mark in (False,True):
            ref,chain=witness(mark)
            print("Red edge, nesting strip retained" if mark else "Green edge, six bundles")
            for row in chain:
                print(f"{clock(row['second'])}  #{row['id']:3}  from {row['cause']:3}  {row['description']}")
        print("PASS. Both screens survived spring, four authority restarts and the local event window.")
        if args.tag: game(args.tag,ref,args.checkpoint)
    except (OSError,ValueError,KeyError,AssertionError,struct.error) as error:
        raise SystemExit(f"Fen FAILED. {error}") from None


if __name__=="__main__":
    main()
