"""Assemble an offline, read-only index of actual engine photographs.

Images remain in place under Saved. No conversion, resizing or retouching.
Use --final to require every requested frame and matching Win64 build IDs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SAVED = PROJECT / "Saved"
VALE = SAVED / "Vale"
REVIEW = VALE / "Review"
OUT = VALE / "Walkthrough"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def href(path):
    return quote(os.path.relpath(path, OUT).replace("\\", "/"),safe="/.-_")


def image(path):
    path = path.resolve(strict=True)
    if not path.is_relative_to(SAVED) or path.suffix.casefold()!=".png":
        raise ValueError(path)
    with path.open("rb") as src:
        head=src.read(24)
        if not (head.startswith(b"\x89PNG\r\n\x1a\n") and head[12:16]==b"IHDR"):
            raise ValueError(f"Bad PNG {path}")
        width,height = struct.unpack(">II",head[16:24])
        src.seek(0)
        digest=hashlib.file_digest(src,"sha256").hexdigest()
    return dict(src=href(path),width=width,height=height,sha256=digest)


def view(locator):
    # The fixture syntax is explicitly distinct from a run of the main game.
    if locator.startswith("@"):
        return dict(**image(SAVED/locator[1:]),backend="Editor study",label=locator.split("/")[-1],build=None)
    label,name=locator.split("/")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",label+name):
        raise ValueError(locator)
    session=REVIEW/label
    runtime=session/"Run.json"
    files=list(session.rglob("Vale_"+name+".png"))
    # Before Run.json was introduced all main game sessions were editor-game.
    run=read(runtime) if runtime.exists() else dict(backend="Editor game",build=None)
    if not files:
        raise FileNotFoundError(locator)
    path,=files
    log=(session/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    if run["build"] and not ("VALE_RUN PASS" in log and "VALE_RUN FAIL" not in log):
        raise RuntimeError(f"No successful game run in {label}")
    if run["build"] and path.stat().st_mtime + 1 < runtime.stat().st_mtime:
        raise RuntimeError(f"Stale frame {locator}")
    frame=dict(**image(path),backend=run["backend"],label=label,build=run["build"],log=href(session/"Game.log"))
    match=re.search(r"VALE_SHOT Vale_"+name+r" .*",log)
    if name in ("MillBalance","MillPour"):
        pose=re.search(r"first 1 at (.+)",match[0]) if match else None
        if not pose or f"VALE_CHECK {name} PASS" not in log:
            raise ValueError(f"Unverified mill pose at {locator}")
        frame.update(camera=pose[1].strip())
    if match:
        prefix=log[:match.start()]
        if name.startswith(("Land_","Water_","Life_","Study_","Deep_","Bell_","Gorge_")):
            cameras=re.findall(r"VALE_CAMERA \d+ (.*)",prefix)
            if cameras:
                frame.update(camera=cameras[-1])
    return frame


def sound(locator,frame):
    """Include the mix only when its raw WAV matches the recorded audit."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]+/(Ear|Front|Herd|Room)_[0-9]{2}",locator):
        raise ValueError(locator)
    label,clip=locator.split("/")
    folder=REVIEW/label
    data=read(folder/"Audio.json")
    meta=data["clips"]["Vale_"+clip]
    if (data["run"]["build"]!=frame["build"] or not data["run"]["bounce"] or
        meta["clip_samples"] or not meta["stereo"] or meta["duration"]<=0):
        raise ValueError(f"Unmatched field recording {locator}")
    path=(folder/("Vale_"+clip+".wav")).resolve(strict=True)
    if not path.is_relative_to(REVIEW):
        raise ValueError(locator)
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=meta["sha256"]:
            raise ValueError(f"Recording changed {locator}")
    return dict(src=href(path),sha256=meta["sha256"],rate=meta["rate"],seconds=meta["duration"])


def collection(spec,final=False):
    sections=[]
    missing=[]
    ids=set()
    builds=set()
    for chapter in spec:
        entries=[]
        for item in chapter["entries"]:
            key=item["id"]
            if key in ids or not re.fullmatch(r"[a-z0-9-]+",key):
                raise ValueError(key)
            ids.add(key)
            try:
                pictures=[view(ref) for ref in item["images"]]
                track=sound(item["audio"],pictures[-1]) if "audio" in item else None
            except FileNotFoundError as e:
                if final:
                    raise
                missing.append(str(e))
                continue
            assert len(pictures) in (1,2) and len(pictures)==len(item["labels"])
            if len(pictures)==2:
                left,right=pictures
                if left["sha256"]==right["sha256"]:
                    raise ValueError("Both pictures are identical for "+key)
                if left["width"]*right["height"]!=right["width"]*left["height"]:
                    raise ValueError(f"Different aspect ratios for {key}")
                if left.get("camera") and right.get("camera") and left["camera"]!=right["camera"]:
                    raise ValueError(f"Camera moved for {key}")
            if chapter.get("packaged"):
                if not all(p["build"] for p in pictures):
                    raise ValueError("Expected a packaged game for "+key)
                builds.update(p["build"] for p in pictures)
            entries.append(dict(item,images=pictures,audio=track))
        if entries:
            sections.append(dict(title=chapter["title"],entries=entries))
    if len(builds)>1:
        raise ValueError(f"Mixed packaged builds {builds}")
    return dict(chapters=sections,build=next(iter(builds),None)),missing


def generate(final=False):
    book,missing=collection(read(HERE/"shots.json"),final)
    if not book["chapters"]:
        raise ValueError("No current views")
    text=json.dumps(book,ensure_ascii=False,indent=1)
    page=(HERE/"album.html").read_text(encoding="utf-8")
    assert page.count("/*PHOTOGRAPHS*/")==1
    OUT.mkdir(exist_ok=True,parents=True)
    for name,value in (("Album.json",text),("index.html",page.replace("/*PHOTOGRAPHS*/",text.replace("<","\\u003c")))):
        path=OUT/name
        tmp=path.with_suffix(".tmp")
        tmp.write_text(value,encoding="utf-8")
        tmp.replace(path)
    for section in book["chapters"]:
        print(section["title"],len(section["entries"]))
    if missing:
        print("Awaiting",", ".join(missing))
    print(OUT/"index.html")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final",action="store_true")
    generate(parser.parse_args().final)
