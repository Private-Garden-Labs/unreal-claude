"""Verify the screenshots and native checks produced by Proof.ps1 -Group Workers."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import sys
import zlib

if __name__=="__main__":
    sys.dont_write_bytecode=True

from bell import require
from build_kernel import PROJECT


DAY=("Farm","Mill","Bank","Visitor")
ROOMS=("Greenbank","MillersRow","TollHouse")
NIGHT=ROOMS+tuple(room+"Foot" for room in ROOMS)
WOOL=("Coverlet","MillersPlaid","TollCheck")


def check(text,night=False,*,legacy=False):
    mode="Sleep" if night else "Workers"
    require("VALE_RUN PASS" in text and f"VALE_CHECK {mode} PASS" in text,
            f"Missing completed {mode} review")
    require("VALE_RUN FAIL" not in text and not re.search(r"VALE_CHECK \S+ FAIL",text),
            "Native observation failed")
    names=(ROOMS if legacy else NIGHT) if night else DAY
    observed=re.findall(r"VALE_SHOT Vale_Workers_(\w+)",text)
    require(tuple(observed)==names,f"Expected {names}, saw {observed}")
    if night and not legacy:
        blankets=list(re.finditer(r"VALE_COVER resident (\d+) SM_WF_Resident_(\w+) slots (\d+) "
                                  r"lids 1 gap ([\d.]+) cm",text))
        require(len(blankets)==len(names),"Missing blanket or lid observation")
    previous=-1
    for i,name in enumerate(names):
        if night:
            marker=re.search(rf"VALE_ROOM {name} head [^\r\n]+ here 1 asleep 1",text)
            require(marker,f"No sleeper or pillow contact for {name}")
            if not legacy:
                report=blankets[i]
                local=i%len(ROOMS)
                require(previous<report.start()<marker.start(),f"Cover checked out of order at {name}")
                require(int(report.group(1))==local and report.group(2)==WOOL[local],
                        f"Unexpected bedding at {name}")
                require(int(report.group(3))>=4 and 0<=float(report.group(4))<=.13,
                        f"Clipping risk or open eyes at {name}")
        else:
            marker=re.search(rf"VALE_WORK {name} grip (\d+) error ([\d.]+) wrist ([\d.]+) cm "
                             r"here 1 contact 1 greeting 1",text)
            require(marker,f"Missing visible contact or greeting at {name}")
            require(int(marker.group(1))>=(1 if name=="Bank" else 2) and float(marker.group(2))<=4.2,
                    f"Hands missed the tool at {name}")
            require(i==3 or float(marker.group(3))>=.66,f"No wrist motion at {name}")
        shot=text.index(f"VALE_SHOT Vale_Workers_{name}")
        require(previous<marker.start()<shot,f"Photo taken before the {name} check")
        previous=shot


def canvas(png):
    # Detect a saved screenshot interrupted during shutdown, without requiring Pillow.
    require(png.startswith(b"\x89PNG\r\n\x1a\n"),"Invalid PNG signature")
    cursor=8
    dimensions=None
    data=[]
    while cursor+12<=len(png):
        size,kind=struct.unpack_from(">I4s",png,cursor)
        cursor+=8
        end=cursor+size
        require(end+4<=len(png),"Incomplete PNG payload")
        require((zlib.crc32(png[cursor-4:end]) & 0xffffffff)==struct.unpack_from(">I",png,end)[0],
                "Incorrect PNG checksum")
        if kind==b"IHDR":
            dimensions=struct.unpack_from(">II",png,cursor)
        if kind==b"IDAT":
            data.append(png[cursor:end])
        if kind==b"IEND":
            require(dimensions and data and min(dimensions)>128,"Missing image data or unexpected resolution")
            return dimensions,hashlib.sha256(b"".join(data)).digest()
        cursor=end+4
    raise AssertionError("PNG end not found")


def run(folder,night=False,*,legacy=False):
    text=(folder/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    check(text,night,legacy=legacy)
    unique=set()
    sizes=set()
    for name in (ROOMS if legacy else NIGHT) if night else DAY:
        frame=f"Vale_Workers_{name}.png"
        found=list(folder.rglob(frame))
        require(len(found)==1,f"Expected one {frame} under {folder}")
        dims,digest=canvas(found[0].read_bytes())
        require(digest not in unique,f"Stale repeated capture {frame}")
        unique.add(digest)
        sizes.add(dims)
    require(len(sizes)==1,"Resolution changed during observation")
    print(f"{folder.name} PASS. {len(unique)} distinct {sizes.pop()} captures.")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tag",help="Proof.ps1 -Tag prefix")
    cli.add_argument("--legacy",action="store_true",help="Earlier review with three room views and no blanket checks")
    args=cli.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.tag):
        cli.error("Expected a proof tag")
    for mode in ("Workers","Sleep"):
        path=PROJECT/"Saved"/"Vale"/"Review"/(args.tag+mode)
        try:
            run(path,mode=="Sleep",legacy=args.legacy)
        except (OSError,ValueError,AssertionError,struct.error) as error:
            raise SystemExit(f"{path.name} FAILED. {error}") from None
