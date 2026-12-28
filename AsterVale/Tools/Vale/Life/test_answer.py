"""Answer proof regressions with loopback fixtures only. No CLI, API keys or personal saves."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import answer_probe as demo
from build_kernel import SAVED
from providers import Retryable
from serve import Local
from test_life import local_request


class AnswerCheck(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=SAVED)
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.db = self.home / "sample.sqlite3"

    @staticmethod
    def offer(link, token="a" * 32):
        return dict(world=link["world"], version=link["version"], kind="greet", id=token,
                    reason=True, words=demo.QUESTION, person="nell", intent="talk")

    def test_isolated_permission_and_single_attempt(self):
        release = threading.Event()

        class Gated(demo.Fixture):
            def request(self, scene, words):
                if not release.wait(5):
                    raise ValueError("Fixture deadline")
                return super().request(scene, words)

        sentinel = self.home / "Vale.link"
        sentinel.write_text("unchanged", encoding="utf-8")
        with ThreadPoolExecutor(max_workers=1) as pool, redirect_stdout(io.StringIO()):
            future = pool.submit(demo.run, self.db, self.home, Gated(), 6)
            permit = self.home / demo.LINK
            try:
                for _ in range(150):
                    if permit.exists() and permit.stat().st_size:
                        break
                    time.sleep(.02)
                link = json.loads(permit.read_text(encoding="utf-8"))
                self.assertTrue(all(link[k] for k in ("preset", "probe", "reasoning", "intent")))
                req = self.offer(link)
                for change in (dict(person="tom"), dict(reason=False, words=""),
                               dict(words="Please go swimming"), dict(words=""), dict(intent="take")):
                    self.assertEqual(local_request(link, req | change)[0], 400)
                self.assertEqual(local_request(link | dict(token="nobody"), req)[0], 403)
                status, result = local_request(link, req)
                self.assertEqual(status, 200)
                self.assertTrue(json.loads(result)["pending"])
                self.assertEqual(local_request(link, req | dict(id="f"*32))[0], 400)
                watch = {k: req[k] for k in ("version", "world", "id")} | dict(kind="watch")
                self.assertTrue(json.loads(local_request(link, watch)[1])["pending"])
                release.set()
                for _ in range(100):
                    reply = json.loads(local_request(link, watch)[1])
                    if not reply["pending"]:
                        break
                    time.sleep(.01)
                proof = future.result(5)
            finally:
                release.set()
            self.assertEqual(proof, demo.receipt(self.db))
            self.assertEqual(proof["provider"], "fixture")
            self.assertEqual(proof["action"], "survey")
            self.assertGreaterEqual(proof["polls"], 2)
            self.assertIn("I’ll", reply["line"])
            actual = hashlib.sha1(reply["line"].encode(), usedforsecurity=False).hexdigest()
            self.assertEqual(proof["sha1"], actual)
            self.assertFalse(permit.exists())
            self.assertEqual(sentinel.read_text(), "unchanged")
            db = sqlite3.connect(self.db)
            try:
                self.assertNotIn("Please go swimming", "\n".join(db.iterdump()))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 1)
            finally:
                db.close()
            self.log_match(actual)

    def log_match(self, actual):
        # The real screenshot format is validated independently by canvas.
        # This fixture checks the game markers and the exact displayed text.
        self.home.joinpath("Run.json").write_text(json.dumps(dict(
            tests=["-ValeAI", "-ValeAnswerCheck"], backend="test fixture")))
        screen = self.home / "Vale_Answer.png"
        screen.touch()
        marks = ["VALE_CHECK Answer" + k + " PASS"
                 for k in ("Link", "Approach", "InReach", "Pending", "Visible")]
        marks += [f"VALE_ANSWER nell sha1 {actual.upper()} wait 1.49 seconds",
                  "VALE_SHOT Vale_Answer character 0", "VALE_CHECK AnswerClosed PASS", "VALE_RUN PASS"]
        log = self.home / "Game.log"
        with patch.object(demo, "canvas", return_value=((1600, 900), "one")):
            log.write_text("\n".join(marks))
            demo.compare(self.db, self.home)
            for stale in (marks[1:], marks + [marks[-1]], marks[:5] + marks[6:],
                          [m.replace(actual.upper(), "1"*40) for m in marks]):
                log.write_text("\n".join(stale))
                with self.assertRaises(AssertionError):
                    demo.compare(self.db, self.home)

    def test_a_reply_can_keep_its_routine_but_never_deliver_for_someone_else(self):
        for proposal in ("continue", "deliver"):
            class Suggestion(demo.Fixture):
                def request(self, *_):
                    return "I’ll stay here by the water.", proposal

            path = self.home / (proposal + ".sqlite3")
            world = demo.Interview(path, Suggestion())
            try:
                offer = self.offer(dict(world=world.guid, version=world.kernel.version))
                early = world.handle(offer)
                watch = {k: offer[k] for k in ("version", "world", "id")} | dict(kind="watch")
                for _ in range(100):
                    final = world.handle(watch)
                    if not final["pending"]:
                        break
                    time.sleep(.01)
                self.assertTrue(world.finished)
                self.assertEqual(early["state"], final["state"])
                self.assertEqual(bool(final["line"]), proposal == "continue")
            finally:
                world.close()
            if proposal == "continue":
                self.assertEqual(demo.receipt(path)["action"], proposal)
            else:
                with self.assertRaises(AssertionError):
                    demo.receipt(path)

    def test_timeout_keeps_greeting_and_cannot_retry(self):
        class Failed(demo.Fixture):
            def request(self, *_):
                raise Retryable("unavailable")

        world = demo.Interview(self.db, Failed())
        try:
            offer = self.offer(dict(world=world.guid, version=world.kernel.version))
            early = world.handle(offer)
            self.assertTrue(early["pending"])
            self.assertTrue(early["line"])
            watch = {k: offer[k] for k in ("version", "world", "id")} | dict(kind="watch")
            for _ in range(100):
                final = world.handle(watch)
                if not final["pending"]:
                    break
                time.sleep(.01)
            self.assertTrue(world.finished)
            self.assertEqual(final["line"], "")
            self.assertEqual(final["state"]["nell.met"], 1)
            self.assertEqual(final["state"]["nell.errand"], 0)
            self.assertEqual(world.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 1)
            self.assertEqual(world.db.execute("SELECT COUNT(*) FROM demonstration").fetchone()[0], 0)
        finally:
            world.close()
        with self.assertRaises(AssertionError):
            demo.receipt(self.db)

    def test_foreign_permission_and_database_are_never_replaced(self):
        entry = self.home / demo.LINK
        entry.write_text("active")
        world = demo.Interview(self.db, demo.Fixture())
        try:
            with Local(world) as server, self.assertRaises(FileExistsError):
                with demo.permit(self.home, server):
                    self.fail("Overwrote an existing permission")
            self.assertEqual(entry.read_text(), "active")
        finally:
            world.close()
        with self.assertRaises(ValueError):
            demo.Interview(self.db, demo.Fixture())

    def test_check_does_not_open_a_provider(self):
        with patch.object(demo, "configured") as configure, patch.object(demo, "compare") as compare:
            with patch.object(sys, "argv", ["answer_probe.py", "Past", "--check"]):
                demo.main()
            compare.assert_called_once()
            configure.assert_not_called()


if __name__ == "__main__":
    unittest.main()
