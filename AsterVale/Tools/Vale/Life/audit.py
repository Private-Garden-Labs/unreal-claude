"""Read a local checkpoint or SQLite history without advancing the original."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from model import AWAY_LIMIT, Kernel


def inspect(kernel, source, limit=32, elapsed=0, trace=None, seed=None):
    if not 0 <= limit <= 1000:
        raise ValueError("Choose 0 to 1000 events")
    if source is None:
        state, rows = kernel.defaults.copy(), []
        if seed is not None:
            state["seed"] = seed
    elif source.name.lower().endswith((".json", ".json.bak")):
        save = json.loads(source.read_text(encoding="utf-8-sig"))
        rows = save["events"]
        state = kernel.restore(save["version"], save["state"], rows)
    else:
        db = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            version, data = db.execute("SELECT version,state FROM world WHERE slot=1").fetchone()
            tail = db.execute("SELECT * FROM history ORDER BY id DESC LIMIT 32").fetchall()[::-1]
            state = kernel.restore(version, json.loads(data), tail)
            rows = db.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()[::-1]
            if trace:
                # Trace a historical event even when its cause predates the tail.
                event = trace
                while event and len(rows) < limit + 1000:
                    row = db.execute("SELECT * FROM history WHERE id=?", (event,)).fetchone()
                    if not row or row[5] >= event:
                        break
                    rows.append(row)
                    event = row[5]
        finally:
            db.close()
    _, more = kernel.apply(state, elapsed=elapsed)
    index = {e[0]: e for e in rows + more}
    if trace is not None:
        selected = []
        while trace in index and len(selected) < limit:
            event = index.pop(trace)
            selected.append(event)
            trace = event[5]
        selected.reverse()
    else:
        selected = sorted(index.values())[-limit:] if limit else []
    people = [kernel.observe(state, p) for p in kernel.ids]
    names = {-2: "visitor", -1: "environment", **dict(enumerate(kernel.ids))}
    return {
        "seed": state["seed"], "day": people[0]["day"], "time": people[0]["hour"],
        "forecast_seconds": elapsed, "rain": people[0]["rain"], "river": state["river"] / 1000,
        "ford_closed": bool(state["closed"]), "grain": state["grain"], "mill_stock": state["stock"],
        "flour": state["flour"], "carrying_grain": bool(state["cargo"]),
        "bell_bridge": {key.split(".", 1)[1]: value for key, value in state.items() if key.startswith("bridge.")},
        "snipe_fen": {key.split(".", 1)[1]: value for key, value in state.items() if key.startswith("fen.")},
        "residents": [{"person": p["identity"]["name"], "activity": p["activity"], "place": p["place"],
                       "meetings": p["personal"]["met"], "trust": p["personal"]["trust"],
                       "helped_on_day": p["personal"]["help"], "memory": p["memory"]} for p in people],
        "total_events": state["serial"], "market": kernel.market(state),
        "events": [{"id": e[0], "second": e[1], "description": kernel.describe_event(e),
                    "actor": names[e[3]], "other": names[e[4]], "cause": e[5], "amount": e[6]}
                   for e in selected],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, help="Local .json, .json.bak or authority .sqlite3")
    parser.add_argument("--limit", type=int, default=32)
    parser.add_argument("--trace", type=int, help="Follow causes of a specific event")
    parser.add_argument("--seed", type=int, help="Weather sequence for a new forecast")
    parser.add_argument("--advance", type=int, default=0,
                        help=f"Forecast up to {AWAY_LIMIT} real seconds on a private copy")
    args = parser.parse_args()
    if args.source and args.seed is not None:
        parser.error("Choose either an existing source or a new seed.")
    print(json.dumps(inspect(Kernel(), args.source, args.limit, args.advance, args.trace, args.seed), indent=2))
