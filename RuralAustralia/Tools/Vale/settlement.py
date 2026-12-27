"""Lay out a freestanding study on either side of an east-west lane, in metres."""
import json
import re
from pathlib import Path

from Hamlet import weirfold


def plan(spec):
    if not isinstance(spec, dict) or set(spec) != {"name", "lane_width_m", "north", "south"}:
        raise ValueError("Expected name, lane_width_m, north and south")
    name = spec["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,39}", name):
        raise ValueError("Invalid settlement name")
    width = spec["lane_width_m"]
    if type(width) not in (int, float) or not 3 <= width <= 12:
        raise ValueError("Lane width must be 3 to 12 metres")
    sites = []
    for bank, sign in (("north", 1), ("south", -1)):
        row = spec[bank]
        if not isinstance(row, list) or not 1 <= len(row) <= 8:
            raise ValueError(f"{bank} requires one to eight plots")
        # Mill wheels need a surveyed channel. These studies have dry, level ground.
        for kind in row:
            if not isinstance(kind, str) or kind not in weirfold.FOOTPRINT or kind == "mill":
                raise ValueError(f"Unsupported dry plot {kind!r}")
        spans = [2 * weirfold.FOOTPRINT[k][1] + 6 for k in row]
        cursor = -sum(spans) / 2
        for i, (kind, span) in enumerate(zip(row, spans), 1):
            depth = weirfold.FOOTPRINT[kind][0]
            sites.append(dict(name=f"{name} {bank} {i}", kind=kind,
                              x=sign * (width / 2 + 3 + depth), y=cursor + span / 2,
                              z=0., yaw=0. if sign > 0 else 180.))
            cursor += span
    return weirfold.validate(sites)


def read(path):
    spec = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return spec, plan(spec)


if __name__ == "__main__":
    import sys
    _, plots = read(sys.argv[1])
    for plot in plots:
        print("{name:<30} {variant:<10} x={x:6.1f} y={y:6.1f} yaw={yaw:3.0f}".format(**plot))
