from contextlib import closing
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from authority import Authority
from miller import visit
from mill_visit import MillVisit, read_server, verify_state
from model import Kernel
from providers import Reasoner, configured
from serve import Local


class LocalMiller(unittest.TestCase):
    def test_visit_receipt_survives_two_cold_opens(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Visit.sqlite3"
            for day in (1, 2):
                with closing(MillVisit(path, day)) as world:
                    while world.sequence:
                        person, intent, ask, words = world.sequence[0]
                        request = dict(id=uuid4().hex, version=world.kernel.version, world=world.guid)
                        response = world.handle(dict(request, kind="greet", person=person,
                                                     intent=intent, reason=ask, words=words))
                        self.assertEqual(response["pending"], ask)
                        if ask:
                            world.worker.submit(lambda: None).result(timeout=5)
                            result = world.handle(dict(request, kind="watch"))
                            self.assertTrue(result["line"])
                    self.assertTrue(world.finished)
            kernel = Kernel()
            states, digests = read_server(path, kernel)
            self.assertNotEqual(*digests)
            self.assertEqual(verify_state(kernel, states), 540)
            wrong = states[1] | {"sold": states[1]["sold"] + 1}
            with self.assertRaises(AssertionError):
                verify_state(kernel, [states[0], wrong])
            with self.assertRaises(ValueError):
                MillVisit(path, 1)

    def test_exchange_cannot_spend_a_decision_or_change_work(self):
        with TemporaryDirectory() as tmp, closing(Authority(
                Path(tmp) / "world.sqlite3", configured("miller", ""), clock=lambda: 0)) as world:
            for person, intent in (("iona", "talk"), ("iona", "take"), ("tom", "leave"), ("tom", "talk")):
                # Even a client with the old send-on-greet flag needs the deliberate question.
                result = world.handle(dict(id=uuid4().hex, version=world.kernel.version,
                    world=world.guid, kind="greet", person=person, intent=intent, reason=True, words=""))
                self.assertFalse(result["pending"])
            self.assertEqual(result["state"]["stock"], 3)
            self.assertFalse(result["state"]["tom.promised"])
            self.assertEqual(world.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)
            with Local(world) as server:
                self.assertEqual(server.capabilities(), dict(intent=True, reasoning=True, preset=True, miller=True))
                world.budget = 0
                self.assertEqual(server.capabilities(), dict(intent=True, reasoning=False))

    def test_return_visit_without_network_or_cli(self):
        platform.machine()  # Windows discovers the kernel architecture via a subprocess.
        with patch("providers.https", side_effect=AssertionError), \
                patch("subprocess.Popen", side_effect=AssertionError):
            result = visit()
        self.assertEqual(result["flour"], [5, 7])
        self.assertEqual(result["meetings"], 3)
        self.assertIn("7 measures", result["next_day"])
        self.assertNotEqual(result["decision"], result["next_day"])

    def test_scope_and_budget(self):
        attempts = []
        job = Reasoner(configured("miller", ""), lambda name: attempts.append(name) or True)
        view = dict(identity=dict(id="nell"))
        self.assertIsNone(job.ask(view, ""))
        view["identity"]["id"] = "tom"
        self.assertIsNone(job.ask(view, "arbitrary text"))
        self.assertFalse(attempts)
        view.update(local=dict(stock=1, flour=2, debris=1), personal=dict(help=0),
                    permitted=["continue"], ford_closed=True)
        self.assertEqual(job.ask(view,"")[1], "continue")
        view["local"]["debris"] = 0
        self.assertEqual(job.ask(view,"")[1], "continue")
        view["permitted"].append("grind")
        # A stale permission cannot restart the wheel in a flood.
        self.assertEqual(job.ask(view,"")[1], "continue")
        view["ford_closed"] = False
        self.assertEqual(job.ask(view,"")[1], "grind")
        self.assertEqual(attempts, ["miller"] * 4)
        self.assertIsNone(Reasoner(configured("miller", ""), lambda _: False).ask(view,""))

    def test_promised_grain_and_empty_hopper(self):
        policy = configured("miller", "")
        view = dict(identity=dict(id="tom"), day=2, personal=dict(help=1),
                    local=dict(stock=1, flour=3, debris=0, promised_sack=True),
                    permitted=["continue", "grind"], ford_closed=False)
        line, action = policy.request(view, "What are you planning today?")
        self.assertEqual(action, "continue")
        self.assertIn("already", line)
        view["local"].update(stock=0, promised_sack=False)
        line, action = policy.request(view, "")
        self.assertIn("Iona", line)
        self.assertEqual(action, "continue")
        view["local"]["flour"] = 11
        line, action = policy.request(view, "")
        self.assertIn("11 measures", line)
        self.assertEqual(action, "continue")


if __name__ == "__main__":
    unittest.main()
