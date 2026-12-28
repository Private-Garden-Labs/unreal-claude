"""Reproject pasture grass onto the surveyed Landscape at grazing height."""
import argparse
from math import hypot
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import contacts, support
from Biomes.Botany.grazing import Grazing
from Biomes.Botany.survey_sward import geometry


def pasture(source, data, grids, plot, *, project=False):
    """Use actual LOD0 blade vertices, including collars rooted outside a pasture."""
    name, cx, cy, a, b, count = plot
    grass = Grazing([plot])
    bed = grids["height"]
    values, blocked, patches = [], [], 0
    max_local = 0.
    for row in source["batches"]:
        layer = row["layer"]
        if layer in ("flower", "fern", "scree", "moss", "reed"):
            continue
        path = row["mesh"]
        top = source["meshes_cm"][path][1][2]*.01
        radius = 1.13 if layer == "grass" else .82
        points = geometry(path, 0).positions if layer in ("grass", "verge") else None
        for tf in support.instances(data, row):
            x, y, z = tf[:3]
            if abs(x-cx) > a+3.3 or abs(y-cy) > b+3.3:
                continue
            gap = grass.edge(x, y)
            if points is None:
                if gap == 0.:
                    blocked.append(dict(layer=layer, owner=row["owner"], mesh=path, pivot_m=tf[:3]))
                continue
            sx, sy, sz = tf[7:]
            if project:
                sz = grass.clip(x, y, radius, top, (sx, sy, sz))
            if gap == 0.:
                max_local = max(max_local, top*sz)
                patches += 1
            if gap > max(sx, sy, 1.)*radius:
                continue
            _, axes, _ = contacts.oriented(tf, source["meshes_cm"][path])
            for u, v, w in points:
                if w < 7.:
                    continue
                px = x+.01*(axes[0][0]*u*sx+axes[1][0]*v*sy+axes[2][0]*w*sz)
                py = y+.01*(axes[0][1]*u*sx+axes[1][1]*v*sy+axes[2][1]*w*sz)
                if hypot((px-cx)/a, (py-cy)/b) > 1.:
                    continue
                values.append(100.*(z-bed(px, py))+axes[0][2]*u*sx+axes[1][2]*v*sy+axes[2][2]*w*sz)
    if not values:
        raise ValueError(f"No grass found on {name}")
    values.sort()
    if not project and (blocked or max_local > .192):
        raise ValueError(f"Check the grazing survey for {name}, {max_local=}, {blocked[:5]=}")
    return dict(animals=count, patches=patches, projected_vertices=len(values),
                percentiles_cm=[round(values[int(p*(len(values)-1))], 2) for p in (.5, .9, .99, 1.)],
                max_local_m=round(max_local, 4), other_pivots=blocked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", action="store_true", help="Estimate from an older ungrazed stamp")
    args = parser.parse_args()
    src, data, grids = support.load(support.SAVED/"AsterSupport.json")
    support.verify_tiles(src, data)
    if args.project:
        import basin
        plots = basin.PASTURES
    else:
        bake = json.loads((support.SAVED/"Aster.json").read_text(encoding="utf-8-sig"))
        if src["tiles"] != bake["tiles"]:
            raise ValueError("Stale regional survey")
        plots = bake["updated_grazing"]["plots"]
    rows = {r[0]: pasture(src, data, grids, r, project=args.project) for r in plots if r[-1]}
    report = dict(sha256=src["sha256"], readback=not args.project, plots=rows)
    file = support.SAVED/("GrazingStudy.json" if args.project else "AsterGrazing.json")
    file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(file)
    for name, row in rows.items():
        print(name, row["patches"], "grass groups, cm (50, 90, 99, max)", row["percentiles_cm"])
