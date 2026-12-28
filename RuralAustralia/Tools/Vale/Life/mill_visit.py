"""Two real game launches, one delivery and one game day away.

The server exercise uses the production SQLite authority and miller provider.
Only the numbered development link can reach this disposable world. No player
world, free-form text, model credential or external request is involved.
"""
from argparse import ArgumentParser
from contextlib import closing, contextmanager
from hashlib import sha1
import json
from pathlib import Path
import re
import sqlite3
import time

from authority import Authority
from bell import require
from build_kernel import PROJECT, SAVED
from check_workers import canvas
from model import Kernel
from providers import configured
from serve import Local

REVIEW = PROJECT / "Saved" / "Vale" / "Review"
EPOCH = 1800000000
DAY = 3120
QUESTION = "What are you planning today?"
HANDOFF = [("iona", "talk", False, ""), ("iona", "take", False, ""), ("tom", "leave", False, "")]


def signature(line):
    return sha1(line.encode("utf-8")).hexdigest()


class MillVisit(Authority):
    """Match the actual interaction order and keep a receipt, never the text."""
    def __init__(self, path, day):
        if day not in (1, 2) or path.is_file() != (day == 2):
            raise ValueError("Start once on day one, resume once on day two")
        self.chapter = day
        self.sequence = (HANDOFF[:] if day == 1 else []) + [("tom", "talk", True, QUESTION)]
        self.ticket = None
        self.finished = False
        super().__init__(path, configured("miller", ""), budget=2, clock=lambda: EPOCH + (day - 1) * DAY)
        self.db.execute("""CREATE TABLE IF NOT EXISTS visits(
            day INTEGER PRIMARY KEY, digest TEXT NOT NULL, state TEXT NOT NULL)""")
        if self.db.execute("SELECT COUNT(*) FROM visits").fetchone()[0] != day - 1:
            self.close()
            raise ValueError("This visit is incomplete or already finished")

    def handle(self, request):
        self.validate(request)
        kind, token = request["kind"], request["id"]
        if kind == "greet":
            actual = (request["person"], request.get("intent"), request["reason"], request["words"])
            if not self.sequence or actual != self.sequence[0]:
                raise ValueError("Out-of-order encounter or unexpected topic")
        if kind == "watch" and token != self.ticket:
            raise ValueError("Unexpected meeting")
        result = super().handle(request)
        if kind == "greet":
            self.sequence.pop(0)
            if not self.sequence:
                self.ticket = token
        if kind == "watch" and not result["pending"] and not self.finished:
            require(result["line"], "The authority returned no answer")
            with self.transaction():
                self.db.execute("INSERT INTO visits VALUES(?,?,?)",
                                (self.chapter, signature(result["line"]), json.dumps(result["state"])))
            self.finished = True
        return result


@contextmanager
def permit(link, server):
    link.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(dict(version=server.authority.kernel.version, world=server.authority.guid,
                           port=server.server_port, token=server.token, probe=True, **server.capabilities()))
    with link.open("x", encoding="utf-8") as file:
        file.write(data)
    try:
        yield
    finally:
        if link.is_file() and link.read_text(encoding="utf-8") == data:
            link.unlink()


def serve(path, link, day):
    path.parent.mkdir(parents=True, exist_ok=True)
    abort = path.with_suffix(f".stop{day}")
    with closing(MillVisit(path, day)) as world, Local(world) as server, permit(link, server):
        deadline = time.monotonic() + 330
        server.timeout = .25
        while not world.finished:
            if abort.exists() or time.monotonic() >= deadline:
                raise TimeoutError("Mill visit interrupted or timed out")
            server.handle_request()
    print(f"Day {day} authority closed")


def verify_state(kernel, visits):
    """Replay the time away from the first save, then account for the return greeting."""
    first, second = visits
    require(first["tom.met"] == 2 and first["tom.help"] == 1 and not first["cargo"] and
            first["stock"] == 3 and first["flour"] == 5 and first["tom.promised"] and
            first["tom.errand"] == kernel.actions.index("grind"), "The first sack was not promised")
    require(second["tom.met"] == 3 and second["tom.help"] == 1 and second["flour"] == 7 and
            second["tom.trust"] > first["tom.trust"] and not second["tom.promised"],
            "Work or memory missing after the return visit")
    replay = first.copy()
    away = second["tom.last"] - first["second"]
    require(DAY <= away <= DAY + 120, "Unexpected time away")
    _, events = kernel.apply(replay, elapsed=away)
    completed = [event[1] for event in events if kernel.stories[event[2]] == "Tom ground a sack of grain."
                 and event[5] == first["tom.promised"]]
    require(len(completed) == 1, "Missing or duplicate grain from the promised work")
    kernel.apply(replay, person="tom", question=True)
    kernel.apply(replay, person="tom", proposal="continue", meeting=replay["tom.meeting"])
    kernel.apply(replay, elapsed=second["second"] - second["tom.last"])
    require(second == replay, "Replayed state and the return checkpoint differ")
    # Read the actual completion event back through the model's clock.
    clock = first.copy()
    kernel.apply(clock, elapsed=completed[0] - first["second"])
    hour, minute = map(int, kernel.observe(clock, "tom")["hour"].split(":"))
    return hour * 60 + minute


def read_server(path, kernel):
    require(path.is_file(), "No saved mill visit")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        visits = db.execute("SELECT day,digest,state FROM visits ORDER BY day").fetchall()
        checks = db.execute("SELECT person,status,action FROM encounters ORDER BY meeting").fetchall()
        require(checks == [(person, "local", None) for person, *_ in HANDOFF] +
                [("tom", "accepted", "grind"), ("tom", "accepted", "continue")],
                "Unexpected dialogue or action during the exchange")
        require(db.execute("SELECT provider FROM attempts").fetchall() == [("miller",)] * 2,
                "The two questions must be the only budgeted attempts")
        require([v[0] for v in visits] == [1, 2], "Missing one of the visits")
        timeline = db.execute("SELECT * FROM history ORDER BY id").fetchall()
        version, end = db.execute("SELECT version,state FROM world WHERE slot=1").fetchone()
        kernel.archive(version, json.loads(end), timeline)
        states = [json.loads(v[2]) for v in visits]
        require(states[-1] == json.loads(end), "Uncommitted answer")
        return states, [v[1] for v in visits]


def read_local(stem, kernel):
    states = []
    for day in (1, 2):
        save = json.loads(stem.with_name(f"{stem.name}-{day}.json").read_text(encoding="utf-8-sig"))
        require(save["world"] == "offline" and not save["outbox"], "Unexpected saved authority or pending work")
        states.append(kernel.restore(save["version"], save["state"], save["events"]))
    # The first snapshot is after acceptance. Reconstruct the moment
    # of choosing from a fresh delivery, before the sack was promised.
    first = kernel.defaults.copy()
    for person in ("iona", "iona", "tom"):
        kernel.apply(first, person=person)
    digests = [signature(kernel.discuss_mill(kernel.observe(s, "tom"))[0]) for s in (first, states[1])]
    return states, digests


def verify(tag, series, linked, stem, db):
    kernel = Kernel()
    states, hashes = read_server(db, kernel) if linked else read_local(stem, kernel)
    completion = verify_state(kernel, states)
    pictures = set()
    board_views = set()
    for day, expected, state in zip((1, 2), hashes, states):
        folder = REVIEW / f"{tag}{'Link' if linked else 'Mill'}{day}"
        run = json.loads((folder / "Run.json").read_text(encoding="utf-8-sig"))
        flags = {f"-ValeSeries={series}", f"-ValeMiller={day}"}
        require(set(run["tests"]) == (flags | {"-ValeAI"} if linked else flags), "Wrong game series")
        log = (folder / "Game.log").read_text(encoding="utf-8-sig", errors="ignore")
        require(log.count("VALE_RUN PASS") == 1 and not re.search(r"VALE_(RUN|CHECK \S+) FAIL", log),
                "A game check failed")
        matches = re.findall(rf"VALE_MILL day {day} link {int(linked)} meetings {day+1} "
                             rf"trust {state['tom.trust']} flour {state['flour']} due (-?\d+) sha1 ([\da-fA-F]+)", log)
        require(len(matches) == 1 and matches[0][1].lower() == expected, "Wrong words on the conversation panel")
        require(int(matches[0][0]) == (completion if day == 1 else -1), "Displayed time differed from actual work")
        require("VALE_CHECK MillSlate PASS" in log, "Mill board does not match the answer")
        frames = ["Handoff", "Promise"] if day == 1 else ["Return"]
        if day == 1 and not linked:
            for step in ("Shift", "Skid", "StockChange", "Lift", "Pour", "Drive", "Hoist", "Drained"):
                require(f"VALE_CHECK Mill{step} PASS" in log, "Missing physical work step " + step)
            frames.extend(("Lift", "Pour", "Hoist"))
        if not linked:
            require("VALE_CHECK MillBalance PASS" in log, "The board failed its physical inspection")
            sacks, flour = (2, 6) if day == 1 else (state["stock"], state["flour"])
            require(f"VALE_BOARD day {day} sacks {sacks} flour {flour}" in log, "Unexpected flour balance")
            view = re.findall(r"VALE_SHOT Vale_MillBalance character \d+ first 1 at (.+)", log)
            require(len(view) == 1, "Missing first-person view of the slate")
            board_views.add(view[0].strip())
            frames.append("Balance")
        for frame in frames:
            files = list(folder.rglob(f"Vale_Mill{frame}.png"))
            require(len(files) == 1, f"Missing or duplicate {frame} screenshot")
            pictures.add(canvas(files[0].read_bytes())[1])
    require(len(pictures) == (3 if linked else 8), "Duplicate game pictures")
    require(linked or len(board_views) == 1, "Use matching views for the two slate readings")
    print(f"Mill {'authority' if linked else 'offline'} PASS. {len(states[1])} fields replayed, "
          "flour 5 to 7, three meetings, two displayed answers verified.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("series", type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--serve", type=int, choices=(1, 2))
    mode.add_argument("--check", choices=("offline", "linked"))
    parser.add_argument("--editor", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,70}", args.tag) or not 1 <= args.series <= 999999999:
        parser.error("Choose a short label and an isolated series")
    key = f"{args.tag}-{args.series}"
    saved = (PROJECT / "Saved" / "Vale" / "Series" / key / "Saved" if args.editor else
             PROJECT.parent / "Builds" / "Preview" / "RuralAustralia" / "Saved")
    stem = saved / "ValeChecks" / f"Miller{args.series}"
    db = SAVED / "Mill" / key / "Visit.sqlite3"
    if args.serve:
        serve(db, stem.with_suffix(".link"), args.serve)
    else:
        verify(args.tag, args.series, args.check == "linked", stem, db)


if __name__ == "__main__":
    main()
