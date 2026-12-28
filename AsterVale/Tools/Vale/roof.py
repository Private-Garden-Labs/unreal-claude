"""Measure the rain field in an open street, under roofs and in the talus cave."""
from argparse import ArgumentParser
import json
import re
from statistics import median

from frames import session


def bridge_passage(records):
    """Use moving rain samples to verify a crossing above the closed ford."""
    from basin import DECK,NODES
    cx,cy=NODES["Crown"]
    # The rain field follows the third-person camera. Its height must
    # clear the deck, and its course must enter and leave on opposite banks.
    deck=[r["eye"] for r in records if abs(r["eye"][0]-cx)<2
          and NODES["West"][1]<r["eye"][1]<NODES["East"][1]
          and r["eye"][2]>DECK["Crown"]]
    if not deck or deck[0][1]<=cy+2 or deck[-1][1]>=cy-2:
        raise ValueError("The high-water walk did not cross Bell Bridge")
    return dict(samples=len(deck),start=deck[0],end=deck[-1])


def analyse(label):
    folder=session(label)
    log=(folder/"Game.log").read_text(encoding="utf-8-sig",errors="ignore")
    pattern=(r"VALE_SHELTER eye ([-.\d]+) ([-.\d]+) ([-.\d]+) ceiling ([-.\d]+) "
             r"hidden (\d+)/(\d+) near_visible (\d+)/(\d+) rays (\d+) ms ([.\d]+) high ([.\d]+)")
    records=[]
    for row in re.findall(pattern,log):
        x,y,z,dz,masked,count,n,near,rays,ms,peak=map(float,row)
        records.append(dict(eye=[x,y,z],dz=dz,masked=int(masked),total=int(count),visible=int(n),
                            close=int(near),traces=int(rays),ms=ms,peak_ms=peak))
    if not records or "VALE_RUN PASS" not in log:
        raise ValueError(f"{label} needs a successful rain session with -RoofAudit")
    # Skip first sample on every cut. It refreshes the 28-m window near
    # to far and can report an empty field before distant columns are ready.
    stable=[r for r,last in zip(records[1:],records) if r["eye"]==last["eye"] and r["close"]>0]
    rooms=[r for r in stable if r["dz"]>=2.2]
    outside=[r for r in stable if r["dz"]<=-.84]
    def group(items):
        return dict(samples=len(items),within_m=2.2,close=sum(a["close"]for a in items),
                    visible=sum(a["visible"]for a in items),
                    open_streaks=sum(a["total"]-a["masked"]for a in items))
    summary=dict(covered=group(rooms),open=group(outside),records=len(records),
                 cpu_ms=median(r["ms"] for r in records),max_ms=max(r["peak_ms"] for r in records),
                 trace_budget=max(r["traces"] for r in records))
    assert summary["trace_budget"]<=64
    # A two-metre sphere near an opening can legitimately span both the
    # room and the street. Retain the camera position for closer review.
    summary["near_openings"]=[r["eye"] for r in rooms if r["visible"]]
    if outside and summary["open"]["close"]>=10 and not summary["open"]["visible"]:
        raise ValueError(f"Sky-facing drops have disappeared {label}")
    launch=json.loads((folder/"Run.json").read_text(encoding="utf-8-sig"))
    if launch.get("route")=="GreywashHigh.csv":
        if not re.search(r"VALE_STOCK .*ford 1\b",log) or "VALE_CHECK SpringArrival PASS" not in log:
            raise ValueError("Expected a closed ford and arrival at the spring")
        summary["bell_bridge"]=bridge_passage(records)
    if "-ValeMarket=2" in launch["tests"]:
        # Deliberately select by the workroom position, not by whether the
        # probe thinks the camera has cover. A missing roof reports floor.
        chute=[r for r in stable if all(abs(a-b)<.12 for a,b in
               zip(r["eye"],(52.55,10.49,10.65)))]
        mill=group(chute)
        summary["mill"]=mill
        if (len(chute)<3 or mill["close"]<10 or mill["visible"] or
                min(r["dz"] for r in chute)<2.2):
            raise ValueError(f"{label} mill intake exposed {mill['visible']}/{mill['close']} close drops "
                             f"in {len(chute)} stable samples")
        if not outside or not summary["open"]["visible"]:
            raise ValueError(f"{label} needs visible rain in the yard")
    (folder/"Shelter.json").write_text(json.dumps(dict(summary=summary,records=records),indent=2))
    print(label,summary)
    return summary


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("sessions",nargs="+")
    for item in cli.parse_args().sessions:
        analyse(item)
