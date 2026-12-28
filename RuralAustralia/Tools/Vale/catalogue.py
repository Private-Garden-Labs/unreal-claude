"""Build the offline catalogue from inspect_library.py. No Unreal imports.

Run again after a region bake, a migration or a cook. Assets.json is the
on-disk Asset Registry snapshot. An inferred reference is not proof of cook.
"""
from collections import Counter, defaultdict, deque
from pathlib import Path
import argparse
import csv
import json
import re

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
SAVED=PROJECT/"Saved"/"Vale"
OUT=SAVED/"Library"
SOURCE=PROJECT/"Plugins"/"RuralExplorer"/"Source"/"RuralExplorer"
LEGACY=("/Game/RuralAustralia/","/Game/RuralMenu/","/Game/RuralPlayer/","/Game/PostOffice/")
PATH=re.compile(r'/Game/[\w/-]+')


def load(path,default=None):
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(path,value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=1),encoding="utf-8")
    temp.replace(path)


def source_paths(records):
    roots=defaultdict(set)
    for file in sorted([*(PROJECT/"Config").glob("Default*.ini"),*SOURCE.rglob("*.cpp"),*SOURCE.rglob("*.h")]):
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            if line.lstrip().startswith((";","//","-")):
                continue
            for match in PATH.finditer(line):
                p=match.group()
                # This is a type/ownership test on an existing material. It
                # cannot load a package and may end mid-name (e.g. MI_).
                if line[:match.start()].rstrip().endswith('StartsWith(TEXT("'):
                    continue
                if "DirectoriesToAlwaysCook" in line or p.endswith("/") or line[match.end():].startswith("%"):
                    prefix=p.rstrip("/")+"/" if "DirectoriesToAlwaysCook" in line else p
                    for candidate in records:
                        if candidate.startswith(prefix):
                            roots[candidate].add(file.name)
                elif p in records:
                    roots[p].add(file.name)
                else:
                    print(f"Check source path {file.name} {p}")
    return {p:sorted(files) for p,files in sorted(roots.items())}


def walk(records,roots,hard_only=False):
    """Shortest incoming edge from a seed. Cycles are expected in UE content."""
    parent=dict.fromkeys(roots)
    todo=deque(roots)
    while todo:
        path=todo.popleft()
        row=records[path]
        for dep in row["hard"]+([] if hard_only else row["soft"]):
            if dep in records and dep not in parent:
                parent[dep]=path
                todo.append(dep)
    return parent


def analyse(records,roots):
    parent=walk(records,roots)
    hard=walk(records,roots,True)
    retained=walk(records,[p for p in records if not p.startswith(LEGACY)])
    # Keep any dependencies of reused runtime content, even those loaded only in code.
    retained.update(parent)
    old=sorted(p for p in records if p.startswith(LEGACY))
    errors=defaultdict(list)
    for p,r in records.items():
        r["parent"]=parent.get(p)
        r["via"]=roots.get(p,[])
        r["use"]=("Entry" if p in roots else "Hard" if p in hard else
                  "Soft" if p in parent else "Library")
        for d in r["hard"]+r["soft"]:
            if d.startswith("/Game/") and d not in records:
                errors[p].append(d)
    return dict(active_legacy=[p for p in old if p in parent],
                referenced_legacy=[p for p in old if p in retained],
                isolated_legacy=[p for p in old if p not in retained],
                missing_active={p:v for p,v in errors.items() if p in parent},
                missing=dict(errors),roots=roots)


def verified_container():
    for role,relative in [("play","Play"),("preview","Builds/Preview")]:
        directory=PROJECT.parent/relative
        marker=directory/"BuildId.txt"
        if not marker.is_file():
            continue
        build=marker.read_text().strip()
        if not re.fullmatch(r"\d{8}-\d{6}-\d{3}",build):
            continue
        report=load(SAVED/"Packages"/build/role/"Audit.json",{})
        if report.get("passed") and report.get("build")==build:
            yield report


def enrich(records):
    directory=PROJECT/"Content"
    audit=max(verified_container(),key=lambda r:r["build"],default=None)
    manifest=load(SAVED/"Dreams"/"migration.json",{})
    dreams={p for p,_,_ in manifest.values()}
    for p,r in records.items():
        if p in dreams:
            origin="Electric Dreams"
        elif p.startswith("/Game/Vale/"):
            origin="Aster Vale"
        elif p.startswith("/Game/PostOffice/"):
            origin="Shared building finishes"
        elif p.startswith(LEGACY):
            origin="Retired starter content"
        elif p.startswith(("/Game/Blueprints/","/Game/Characters/","/Game/MetaHumans/","/Game/Input/",
                           "/Game/Widgets/","/Game/Levels/","/Game/ThirdPerson/","/Game/FX/")):
            origin="Animation sample"
        else:
            origin="Project library"
        r["origin"]=origin
        stem=directory/p[6:]
        file=stem.with_suffix(".umap" if r["kind"]=="World" else ".uasset")
        r["bytes"]=file.stat().st_size if file.exists() else 0
        if audit:
            r["build"]=audit["build"]
            r["cooked_bytes"]=audit["bytes"].get(p,0)
            r["status"]="Packaged" if p in audit["bytes"] else "Excluded"
        else:
            r["status"]="Unverified"
    region=load(SAVED/"Region.json",{})
    for layer,group in region.get("biomes",{}).get("meshes",{}).items():
        for name,metrics in group.items():
            p=name.partition(".")[0]
            if p in records:
                records[p].setdefault("locations",{})[layer]=metrics


def publish(records,systems,library=OUT):
    library.mkdir(parents=True,exist_ok=True)
    by_id={s["path"]:s for s in systems}
    if len(by_id)!=len(systems):
        raise ValueError("A system path was reused")
    for p,s in by_id.items():
        if not (PROJECT/p).is_file():
            raise FileNotFoundError(p)
        s.update(kind="System",origin="Aster Vale",use="Guide",hard=[],soft=[],via=[],status="Source")
    data={**by_id,**records}
    dump(library/"Catalogue.json",data)
    with (library/"Index.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["path","kind","origin","use","source bytes","via","hard","soft","system",
                         "status","build","cooked bytes"])
        for path,r in data.items():
            writer.writerow([path,r["kind"],r["origin"],r["use"],r.get("bytes",""),
                             ", ".join(r["via"])," ".join(r["hard"])," ".join(r["soft"]),
                             r.get("title",""),r["status"],r.get("build",""),r.get("cooked_bytes","")])
    page=(HERE/"library.html").read_text(encoding="utf-8")
    serialized=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    assert page.count("/*INDEX*/")==1
    (library/"Library.html").write_text(page.replace("/*INDEX*/",serialized),encoding="utf-8")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",action="store_true",help="Reference check only")
    parser.add_argument("--find",nargs="+",help="Search the saved catalogue by path or system title")
    args=parser.parse_args()
    if args.find:
        for path,row in load(OUT/"Catalogue.json").items():
            if all(word.lower() in (path+" "+row.get("title","")).lower() for word in args.find):
                print(row["use"],row["kind"],path)
        return
    records=load(OUT/"Assets.json")
    roots=source_paths(records)
    assert "/Game/Vale/Regions/L_AsterVale" in roots
    report=analyse(records,roots)
    dump(OUT/"Review.json",report)
    for k,v in report.items():
        print(f"{k} {len(v)}")
    print(Counter(r["use"] for r in records.values()))
    if args.audit:
        return
    enrich(records)
    data=publish(records,load(HERE/"systems.json"))
    print(Counter(r["origin"] for r in data.values()))
    print(OUT/"Library.html")


if __name__=="__main__":
    main()
