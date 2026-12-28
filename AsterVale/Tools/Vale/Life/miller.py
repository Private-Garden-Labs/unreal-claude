"""Replay a delivery and a return visit through the real authority, in a disposable world."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import uuid

from authority import Authority
from providers import configured


def visit():
    now = 0

    def open_world():
        return closing(Authority(db, configured("miller", ""), clock=lambda: now))

    def greet(person, intent, ask=False):
        key = uuid.uuid4().hex
        envelope = dict(version=world.kernel.version, world=world.guid, id=key)
        reply = world.handle(dict(envelope, kind="greet", person=person, intent=intent,
                                  reason=ask, words="What are you planning today?" if ask else ""))
        if ask:
            # The authority serializes requests on a single worker. Wait for its commit.
            world.worker.submit(lambda: None).result(timeout=5)
            reply = world.handle(dict(envelope, kind="watch"))
            if not reply["line"] or reply["pending"]:
                raise RuntimeError("The authority did not accept the miller's response")
        return reply

    with TemporaryDirectory(prefix="vale-miller-") as folder:
        db = Path(folder) / "study.sqlite3"
        with open_world() as world:
            guid = world.guid
            greet("iona", "talk")
            sack = greet("iona", "take")["state"]["cargo"]
            delivery = greet("tom", "leave")
            if not sack or delivery["state"]["cargo"] or not delivery["state"]["tom.trust"]:
                raise RuntimeError("The handoff failed")
            work = greet("tom", "talk", True)
            if not work["state"]["tom.promised"]:
                raise RuntimeError("Tom did not commit to the work")
            flour = work["state"]["flour"]
        now += 3120  # one simulated day
        with open_world() as world:
            response = greet("tom", "talk", True)
            state = response["state"]
            if world.guid != guid or state["flour"] <= flour or not state["tom.help"]:
                raise RuntimeError("Delivery, work or resident memory lost after restart")
            decisions = world.db.execute(
                "SELECT action FROM encounters WHERE status='accepted' ORDER BY meeting"
            ).fetchall()
            if decisions != [("grind",), ("continue",)]:
                raise RuntimeError(f"Unexpected decisions {decisions}")
            return dict(delivery=delivery["line"], decision=work["line"],
                        next_day=response["line"], flour=[flour, state["flour"]],
                        meetings=state["tom.met"], provider=world.reasoner.provider.name)


if __name__ == "__main__":
    print(json.dumps(visit(), indent=2))
