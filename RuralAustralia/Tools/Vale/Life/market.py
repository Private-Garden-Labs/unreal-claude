"""Witness a negotiation in the shared gameplay model and SQLite authority.

No installed save is touched. Restart from the current exchange, then from a
pending agreement, then again at fulfilment. Test live changes independently
from any template text, character mesh, camera or provider.
"""
from pathlib import Path
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from bell import at, clock, require
from build_kernel import SAVED
from model import Kernel


def witness(day, visit="none", seed=41729):
    if visit not in ("none", "carried", "delivered"):
        raise ValueError("Choose none, carried or delivered")
    kernel = Kernel()
    local = dict(kernel.defaults, seed=seed)
    transcript, spoken, history, captions = [], [], [], []
    now = 1800000000
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        file = Path(temp) / "market.sqlite3"
        db = Authority(file, clock=lambda: now, seed=seed)
        world = db.guid

        def step(when, who=None, restart=False):
            nonlocal local, db, now
            elapsed = when - local["second"]
            now += elapsed
            _, events = kernel.apply(local, elapsed, person=who)
            history.extend(events)
            if restart:
                db.close()
                db = Authority(file, clock=lambda: now, seed=seed)
                local = kernel.restore(kernel.version, local, history[-32:])
            cmd = dict(version=kernel.version, world=world, id="", kind="sync")
            if who:
                cmd.update(kind="greet", person=who, words="", reason=False, id=f"{len(history):032x}")
            packet = db.handle(cmd)
            require(packet["state"] == local and packet["events"] == history[-32:],
                    "Authority or local timeline changed on restart")
            require(kernel.market(local) == db.kernel.market(packet["state"]),
                    "A cold transfer changed the exchange")
            return events

        try:
            if visit != "none":
                for name in (("iona", "iona", "tom") if visit == "delivered" else ("iona", "iona")):
                    step(at(day, 500), name)
            step(at(day, 719))
            require(not kernel.market(local), "Unexpected early speech")
            for turn, offset in enumerate((0, 8, 15, 23, 30, 38)):
                step(at(day, 720) + offset, restart=turn == 2)
                current = kernel.market(local)
                require(current and current["turn"] == turn, "Expected both principals at market")
                text = f'{clock(local["second"])}  {kernel.profiles[current["speaker"]]["name"]:<12}  {current["words"]}'
                transcript.append(text)
                spoken.append(current["words"])
                captions.append((kernel.profiles[current["speaker"]]["name"], current["words"]))
            before = tuple(local[k] for k in ("grain", "stock", "flour", "cargo"))
            decision = step(at(day, 735))
            require(not kernel.market(local), "Speech survived the meeting")
            require(decision and decision[0][2] == 18, "No agreement or refusal in the journal")
            record = decision[0]
            transcript.append(f'{clock(record[1])}  #{record[0]}  {kernel.describe_event(record)}')
            require(before == tuple(local[k] for k in ("grain", "stock", "flour", "cargo")),
                    "The meeting itself moved inventory")
            planned = [e for e in decision if e[2] == 15]
            step(at(day, 761), restart=True)
            worker = None
            if planned:
                require(len(planned) == 1 and planned[0][5] == record[0], "Plan lost its cause")
                promised = planned[0]
                worker = kernel.ids[promised[3]]
                require(local[worker + ".promised"] == promised[0], "Lost errand identity")
                require(local[worker + ".due"] == at(day, 775), "Changed errand deadline")
            step(at(day, 775), restart=True)
            final = None
            if planned:
                outcomes = [e for e in history if e[5] == promised[0]]
                require(len(outcomes) == 1 and not local[worker + ".errand"], "Repeated or lost errand")
                final = outcomes[0]
                transcript.append(f'{clock(final[1])}  #{final[0]} via #{promised[0]}  {kernel.describe_event(final)}')
            attempts = db.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
            require(not attempts, "Ambient conversation spent a provider request")
            archive = "\n".join(db.db.iterdump())
            require(not any(line.replace("'", "''") in archive for line in spoken),
                    "A speech transcript was persisted")
            after = tuple(local[k] for k in ("grain", "stock", "flour", "cargo"))
            require(sum(before[:3]) == sum(after[:3]) and before[3] == after[3], "Unbalanced exchange")
            return dict(lines=transcript, term=record[6], worker=worker, captions=captions,
                        result=kernel.describe_event(final) if final else None,
                        outcome=final[2] if final else None, before=before, after=after)
        finally:
            db.close()


CASES = (
    (1, "none", 1, "iona", 7),
    (1, "delivered", 2, "tom", 9),
    (1, "carried", 5, None, None),
    (2, "none", 6, None, None),
    (3, "none", 3, "nell", 17),
    (50, "none", 3, "nell", 16),
    (74, "none", 4, None, None),
)

if __name__ == "__main__":
    for day, visit, term, worker, outcome in CASES:
        case = witness(day, visit)
        require((case["term"], case["worker"], case["outcome"]) == (term, worker, outcome),
                "Negotiated decision changed")
        print(f"\nVisitor assistance {visit}")
        print("\n".join(case["lines"]))
        print(f"Farm sacks, mill sacks, flour, cargo ID   {case['before']} -> {case['after']}")
    print("\nPASS. Seven market histories agreed across three restarts each.")
