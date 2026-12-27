import platform
import unittest
from unittest.mock import patch

from miller import visit
from providers import Reasoner, configured


class LocalMiller(unittest.TestCase):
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
        self.assertEqual(job.ask(view,"")[1], "grind")
        self.assertEqual(attempts, ["miller"] * 3)
        self.assertIsNone(Reasoner(configured("miller", ""), lambda _: False).ask(view,""))


if __name__ == "__main__":
    unittest.main()
