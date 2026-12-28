"""Narrow-phase check of priority gaps using UE Geometry Script triangle tests.

Run directly under ordinary Python to inspect the proposed mesh pairs, then
as a NullRHI commandlet. This reads the sidecar and static meshes only.
"""
from collections import Counter, defaultdict
from math import hypot
from pathlib import Path
import json
import sys

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "Tools" / "Vale"))
from Biomes import support
from Biomes.Botany.forms import cross, sub


def key(owner, mesh, point):
    return owner, mesh, tuple(round(v*1000.) for v in point)


def overlap(box, other):
    return all(box[i] <= other[i+3]+.002 and box[i+3]+.002 >= other[i] for i in range(3))


def oriented(tf, bounds_cm):
    a, b, c, d = tf[3:7]
    w = 2./(a*a+b*b+c*c+d*d)
    axes = ((1.-w*(b*b+c*c), w*(a*b+c*d), w*(a*c-b*d)),
            (w*(a*b-c*d), 1.-w*(a*a+c*c), w*(b*c+a*d)),
            (w*(a*c+b*d), w*(b*c-a*d), 1.-w*(a*a+b*b)))
    lo, hi = bounds_cm
    centre = tuple(.5*(x+y) for x, y in zip(lo, hi))
    origin = support.bounds(tf, (centre, centre))[:3]
    reach = tuple(.005*abs(v)*(y-x) for x, y, v in zip(lo, hi, tf[7:]))
    return origin, axes, reach


def intersects(a, b):
    """Separating-axis check removes most costly false contacts of tilted rocks."""
    def dot(p, q):
        return p[0]*q[0]+p[1]*q[1]+p[2]*q[2]

    def extent(box, axis):
        return sum(d*abs(dot(axis, v)) for v, d in zip(box[1], box[2]))

    offset = sub(a[0], b[0])
    axes = a[1]+b[1]+tuple(cross(x, y) for x in a[1] for y in b[1])
    return all(abs(dot(offset, axis)) <= extent(a, axis)+extent(b, axis)+.002*hypot(*axis) for axis in axes)


def prepare(source, data, screening):
    if source["sha256"] != screening["sha256"]:
        raise ValueError("Support report is stale")
    support.verify_tiles(source, data)
    review = [dict(p) for items in screening["floating_candidates"]["examples"].values() for p in items]
    ids, cells = {}, defaultdict(set)
    for i, p in enumerate(review):
        ids[key(p["owner"], p["package"], p["xyz_m"])] = i
        p["neighbours"] = []
        for cell in support.cells(p["bounds_m"], .01):
            cells[cell].add(i)
    if len(ids) != len(review):
        raise ValueError("Ambiguous duplicate instances in support report")
    targets = {p["package"] for p in review}
    for row in source["batches"]:
        light = (row["layer"] in ("flower", "grass", "verge", "reed", "crop", "fern", "wrack", "scrub",
                                  "heath", "bracken")
                 or (row["layer"] == "moss" and "/3D_Plants/" in row["mesh"]))
        if light and row["mesh"] not in targets:
            continue
        path = row["mesh"]
        bounds_cm = source["meshes_cm"][path]
        for tf in support.instances(data, row):
            test = ids.get(key(row["owner"], path, tf[:3]))
            if test is not None:
                review[test]["transform"] = tf
            if light:
                # A grass blade may itself be unsupported. It does not
                # supply structural support for a rock or suspended branch.
                continue
            box = support.bounds(tf, bounds_cm)
            for i in {n for c in support.cells(box) for n in cells.get(c, ())}:
                p = review[i]
                if i == test or not overlap(p["bounds_m"], box):
                    continue
                p["neighbours"].append(dict(package=path, transform=tf, owner=row["owner"],
                                            review_index=test))
    if not all("transform" in item for item in review):
        raise ValueError("Could not resolve every support transform")
    for row in review:
        target = oriented(row["transform"], source["meshes_cm"][row["package"]])
        row["neighbours"] = [p for p in row["neighbours"]
                             if intersects(target, oriented(p["transform"], source["meshes_cm"][p["package"]]))]
    return review


def summary(screening, review):
    counts = Counter(pair["package"] for target in review for pair in target["neighbours"])
    return dict(sha256=screening["sha256"], listed=len(review),
                candidates=screening["floating_candidates"]["count"], pairs=sum(counts.values()),
                neighbours=counts)


def trace(u, review, chosen, progress):
    from Biomes import vale_biomes as vb

    def pose(tf):
        x, y, z, *rest = tf
        q = rest[:4]
        length = hypot(*q)
        obj = u.Transform()
        obj.translation = u.Vector(100.*x, 100.*y, 100.*z)
        obj.rotation = u.Quat(*(v/length for v in q))
        obj.scale3d = u.Vector(*rest[4:])
        return obj

    def mesh(path):
        opts = u.GeometryScriptCopyMeshFromAssetOptions()
        # Triangle intersection needs positions and topology only. Retain
        # build scale and LOD selection but avoid the editable tangent stream.
        opts.request_tangents = False
        model, state = u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
            vb._load(path), u.DynamicMesh(), opts, u.GeometryScriptMeshReadLOD())
        if "SUCCESS" not in str(state).upper():
            raise RuntimeError(f"Geometry Script could not read {path}")
        return model

    # Process adjacent tests in pairs of mesh packages so large rock scans
    # only exist as temporary editable geometry for as long as needed.
    batches = defaultdict(list)
    for i, row in enumerate(review):
        if i not in chosen:
            continue
        for neighbour in row["neighbours"]:
            if "intersects" in neighbour:
                continue
            batches[row["package"], neighbour["package"]].append((i, neighbour))

    def cost(pair):
        # Try the inexpensive leaf and small stone contacts first. A confirmed
        # external contact makes remaining tests on that object unnecessary.
        a, b = pair[0]
        package = PROJECT / "Content" / (b.removeprefix("/Game/")+".uasset")
        return a, package.stat().st_size

    left = None
    active = None
    for batch, ((a, b), pairs) in enumerate(sorted(batches.items(), key=cost)):
        live = chosen - supported_indices(review)
        if not any(i in live for i, pair in pairs):
            continue
        # Editable source geometry for large Nanite assets can be several
        # gigabytes per mesh. Avoid retaining it across unrelated comparisons.
        if active != a:
            if left:
                left.reset()
                left = None
            u.SystemLibrary.collect_garbage()
            active, left = a, mesh(a)
        if not batch % 8 or (PROJECT / "Content" / (b.removeprefix("/Game/")+".uasset")).stat().st_size > 60*1024**2:
            u.SystemLibrary.collect_garbage()
        right = left if a == b else mesh(b)
        for i, pair in pairs:
            if i not in live:
                continue
            target = review[i]
            _, hit = u.GeometryScript_MeshComparison.is_intersecting_mesh(
                left, pose(target["transform"]), right, pose(pair["transform"]))
            pair["intersects"] = bool(hit)
            if hit:
                live -= supported_indices(review)
        if right is not left:
            right.reset()
        del right
        progress()
        u.log(f"VALE_BIOME Surface check {a.rsplit('/',1)[1]} / {b.rsplit('/',1)[1]} {len(pairs)}")
    if left:
        left.reset()


def supported_indices(review):
    edges = defaultdict(set)
    supported = set()
    for i, row in enumerate(review):
        for other in row["neighbours"]:
            if not other.get("intersects"):
                continue
            j = other["review_index"]
            if j is None:
                supported.add(i)
            else:
                edges[i].add(j)
                edges[j].add(i)
    queue = list(supported)
    while queue:
        for j in edges[queue.pop()]:
            if j not in supported:
                supported.add(j)
                queue.append(j)
    return supported


def classify(review, chosen=None):
    supported = supported_indices(review)
    if chosen is None:
        chosen = set(range(len(review)))
    for i, row in enumerate(review):
        if i not in chosen:
            continue
        if i not in supported and any("intersects" not in p for p in row["neighbours"]):
            raise ValueError("Incomplete coverage of an unresolved contact")
        row["external_contact"] = i in supported
    return sorted((row for row in review if row.get("external_contact") is False), key=lambda p: -p["clear_air_m"])


def matching_contacts(review, reports, versions):
    """Reconstruct only positive tests at exactly the same two measured poses.

    The former support classification is intentionally discarded. An unchanged
    pair of touching saplings may now lack a third, grounded neighbour.
    """
    def pose(p):
        return p["package"], p["owner"], tuple(p["transform"])

    confirmed = set()
    for report in reports:
        def current(p):
            name = p["package"]
            return name in versions and versions[name] == report["versions"].get(name)
        for row in report["review"]:
            if current(row):
                for n in row["neighbours"]:
                    if n.get("intersects") is True and current(n):
                        confirmed.add((pose(row), pose(n)))
    links = []
    for i, row in enumerate(review):
        for n in row["neighbours"]:
            if (pose(row), pose(n)) in confirmed:
                n["intersects"] = True
                links.append(dict(index=i, target=pose(row), contact=pose(n),
                                  review_index=n["review_index"]))
    supported = supported_indices(review)
    remaining = [dict(owner=row["owner"], package=row["package"], xyz_m=row["xyz_m"])
                 for i, row in enumerate(review) if i not in supported]
    return dict(supported=len(supported), unresolved=remaining, links=links)


def replay(folder, name, prior, review, report):
    if len(prior) != 12 or any(c not in "0123456789abcdef" for c in prior):
        raise ValueError("Expected the first 12 hexadecimal digits of an archived inventory digest")
    archive = folder / "Prior" / prior
    previous, data, _ = support.load(archive / (name+"Support.json"))
    if not previous["sha256"].startswith(prior):
        raise ValueError("Archive name disagrees with the original inventory")
    support.verify_tiles(previous, data)
    reports = []
    for phase in ("Plants", "Stone"):
        path = archive / (name+"Contacts"+phase+".json")
        proof = json.loads(path.read_text(encoding="utf-8-sig"))
        if proof["sha256"] != previous["sha256"] or proof["phase"] != phase:
            raise ValueError(f"{path} does not describe the archived inventory")
        reports.append(proof)
    result = matching_contacts(review, reports, report["versions"])
    result.update(prior_sha256=previous["sha256"], sha256=report["sha256"],
                  versions=report["versions"], listed=report["listed"], candidates=report["candidates"])
    (folder/(name+"ContactsReplay.json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f'{result["supported"]}/{report["listed"]} listed candidates connected by '
          f'{len(result["links"])} unchanged triangle contacts. '
          f'{len(result["unresolved"])} lack a matching prior test.')


def main():
    try:
        import unreal as u
    except ImportError:
        u = None
    args = u.SystemLibrary.get_command_line().split() if u else sys.argv
    name = next((arg.split("=", 1)[1] for arg in args if arg.startswith("-ContactScope=")), "Aster")
    phase = next((arg.split("=", 1)[1] for arg in args if arg.startswith("-ContactPass=")), "All")
    prior = next((arg.split("=", 1)[1] for arg in args if arg.startswith("-ContactReplay=")), None)
    if phase not in ("Plants", "Stone", "All"):
        raise ValueError("Expected -ContactPass=Plants, Stone or All")
    if not name.isidentifier():
        raise ValueError("Expected a single region name")
    folder = support.SAVED
    source, data, grids = support.load(folder/(name+"Support.json"))
    screening = json.loads((folder/(name+"SupportAudit.json")).read_text(encoding="utf-8-sig"))
    review = prepare(source, data, screening)
    chosen = {i for i, item in enumerate(review) if phase == "All"
              or (phase == "Stone") == (item["layer"] == "rock")}
    report = summary(screening, review)
    report.update(phase=phase, selected=len(chosen), selected_pairs=sum(len(review[i]["neighbours"]) for i in chosen))
    if u is None and prior is None:
        print(json.dumps(report, indent=2))
        return
    filename = name+"Contacts"+(phase if phase != "All" else "")
    checkpoint = folder/(filename+".progress.json")
    packages = set(report["neighbours"]) | {p["package"] for p in review}
    report["versions"] = {p: (PROJECT / "Content" / (p.removeprefix("/Game/")+".uasset")).stat().st_mtime_ns
                          for p in sorted(packages)}
    if prior is not None:
        if phase != "All" or u is not None:
            raise ValueError("Replay both passes in ordinary Python without -ContactPass")
        return replay(folder, name, prior, review, report)
    if checkpoint.exists():
        old = json.loads(checkpoint.read_text(encoding="utf-8"))
        if old.get("versions") == report["versions"] and old.get("sha256") == report["sha256"]:
            review = old["review"]

    def progress():
        tmp = checkpoint.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(report, review=review)), encoding="utf-8")
        tmp.replace(checkpoint)

    # Include any connected candidates in the other phase. Their external
    # support can establish a path from the selected cluster to the world.
    required = set(chosen)
    queue = list(chosen)
    while queue:
        for neighbour in review[queue.pop()]["neighbours"]:
            j = neighbour["review_index"]
            if j is not None and j not in required:
                required.add(j)
                queue.append(j)
    trace(u, review, required, progress)
    isolated = classify(review, chosen)
    contacts = [{k: v for k, v in p.items() if k not in ("neighbours", "transform")} for p in isolated]
    report.update(isolated=len(contacts), priority=contacts[:20], review=[review[i] for i in sorted(chosen)],
                  tested=sum("intersects" in n for i in chosen for n in review[i]["neighbours"]))
    (folder/(filename+".json")).write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"VALE_BIOME {len(contacts)} of {len(chosen)} have no contact with nearby mesh triangles")


if __name__ == "__main__":
    main()
