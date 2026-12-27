"""Chronological proof of the two ways Weirfold can light Bell Bridge.

Run against private, disposable databases. No provider, game session or live
save is opened. Compare every authority transition with the same gameplay
kernel advancing an independent local checkpoint.
"""
from pathlib import Path
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from audit import inspect
from authority import Authority
from build_kernel import SAVED
from model import Kernel


DAY = 3120


def at(day, minute):
    return (day - 1) * DAY + minute + 2 * min(840, max(0, minute - 360))


def clock(second):
    day, t = divmod(second, DAY)
    m = t if t < 360 else (360 + (t - 360) // 3 if t < 2880 else t - 1680)
    return f"day {day + 1:2}  {m // 60:02}:{m % 60:02}"


def require(result, message):
    if not result:
        raise AssertionError(message)


def journey(volunteer):
    model = Kernel()
    local = model.defaults.copy()
    history, timeline = [], []
    now = 1800000000
    with tempfile.TemporaryDirectory(dir=SAVED) as temp:
        path = Path(temp) / "bridge.sqlite3"
        db = Authority(path, clock=lambda: now)
        guid = db.guid

        def step(day, minute, who=None, restart=False):
            nonlocal db, now
            elapsed = at(day, minute) - local["second"]
            now += elapsed
            _, events = model.apply(local, elapsed, person=who)
            history.extend(events)
            if restart:
                db.close()
                db = Authority(path, clock=lambda: now)
            cmd = dict(version=model.version, world=guid, id="", kind="sync")
            if who:
                cmd.update(kind="greet", person=who, words="", reason=False, id=f"{len(history):032x}")
            packet = db.handle(cmd)
            require(packet["state"] == local, "Authority diverged from local play")
            require(packet["events"] == history[-32:], "Event windows diverged")
            check = model.restore(packet["version"], packet["state"], packet["events"])
            require(check == local, "Checkpoint changed on readback")
            return events

        try:
            if volunteer:
                for who in ("iona", "iona", "tom"):
                    step(1, 500, who)
            step(1, 885)
            require(local["closed"] and local["bridge.requested"] and not local["bridge.funded"],
                    "No public request while the grain was held")
            step(1, 1080, restart=True)
            require(bool(local["bridge.funded"]) == volunteer, "Wrong household contribution")
            day, start = (1, 1080) if volunteer else (2, 1010)
            if not volunteer:
                step(day, start)
                require(local["sold"] == 1 and local["bridge.spent"] == 1, "Missing flour transaction")
            step(day, start + 20)
            require(local["bridge.minutes"] == 20 and model.observe(local, "nell")["place"] == "bridge",
                    "Nell did not walk to the bridge")
            step(day, start + 40, restart=True)
            opened = local["bridge.opened"]
            require(opened and local["bridge.minutes"] == 40, "Work did not finish during absence")
            chain = inspect(model, path, trace=opened)["events"]
            require([e["id"] for e in chain[-3:]] == [local["bridge.requested"], local["bridge.funded"], opened],
                    "Missing project milestones")
            require(len(chain) == 7, "Rain to lanterns chain broken")
            # With the default weather seed, the next blocked morning delivery
            # is on day 13. The original flood is now outside the client's tail.
            step(13, 625, restart=True)
            grain, stock = local["grain"], local["stock"]
            require(local["closed"] and opened < history[-32][0], "Expected another flood")
            events = step(13, 630)
            require([e[2] for e in events] == [25, 15] and not local["delayed"],
                    "The high crossing should be chosen before the cart is held")
            require(model.observe(local, "iona")["place"] == "mill", "Missing on-foot delivery")
            events = step(13, 670, restart=True)
            require([e[2] for e in events] == [26] and local["stock"] == stock + 1
                    and local["grain"] == grain - 1, "Expected exactly one delivered sack")
            require(inspect(model, path, trace=opened)["events"] == chain,
                    "Archive lost the original decision")
            require(local["bridge.opened"] == opened and len([e for e in history if e[2] == 24]) == 1,
                    "Bridge was built twice")
            for event, when, kind, _, _, cause, _ in history:
                if when < DAY and kind in (1, 2, 3, 8, 14, 20, 21) or kind in (22, 23, 24, 25, 26):
                    timeline.append(f"{clock(when)}  #{event:3}  from {cause:3}  {model.stories[kind]}")
            return timeline
        finally:
            db.close()


def seasons(volunteer, count=128):
    """Check that the public project still balances the economy across a whole year."""
    from statistics import median
    k = Kernel()
    openings, loads = [], []
    for seed in range(count):
        s = dict(k.defaults, seed=seed)
        initial = s["grain"] + s["stock"] + s["flour"]
        events = []
        if volunteer:
            for name in ("iona", "iona", "tom"):
                events.extend(k.apply(s, person=name)[1])
        for duration in (29, 35, 48):
            events.extend(k.apply(s, duration * DAY)[1])
            require(k.restore(k.version, s, events[-32:]) == s, "Yearly checkpoint failed")
        grants = [e for e in events if e[2] in (22, 23)]
        opened = [e for e in events if e[2] == 24]
        require(len(grants) == len(opened) == 1, f"Repeated or absent public works in seed {seed}")
        require(opened[0][5] == grants[0][0] and grants[0][5] == s["bridge.requested"]
                and s["bridge.opened"] == opened[0][0], "Milestone identity lost")
        require(s["bridge.spent"] == int(not volunteer), "Wrong contribution")
        harvested = sum(e[6] for e in events if e[2] in (6, 34))
        eaten = sum(e[6] for e in events if e[2] == 10)
        accounted = sum(s[n] for n in ("grain", "stock", "flour", "sold", "bridge.spent"))
        require(initial + harvested == eaten + accounted + int(bool(s["cargo"])), "Unbalanced stores")
        openings.append(1 + opened[0][1] // DAY)
        loads.append(sum(e[2] == 26 for e in events))
    return dict(seeds=count, earliest=min(openings), latest=max(openings),
                median_opening_day=median(openings), median_marked_loads=median(loads))


if __name__ == "__main__":
    for manual in (True, False):
        print("\n" + ("Traveller helped" if manual else "Residents acted on their own"))
        print("\n".join(journey(manual)))
        print("Yearly sample", seasons(manual))
    print("\nPASS. Both projects persisted through four restarts and altered the next flooded delivery.")
