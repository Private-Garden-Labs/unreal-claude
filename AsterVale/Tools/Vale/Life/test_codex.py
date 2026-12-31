"""Private CLI contract and full local authority with an in-memory transcript. No model calls."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from authority import Authority
from codex_client import Codex, facts, parse_stream, command, run
from model import Kernel
from providers import Reasoner, configured
from serve import Local

UTTERANCE = "I'll take another reading before anyone leads a cart into the ford."
QUESTION = "What are you planning today?"
ANSWER = {"line": UTTERANCE, "action": "survey"}
CHOICES = ("continue", "survey")
BEGIN = [{"type": "thread.started"}, {"type": "turn.started"}]
END = [{"type": "turn.completed", "usage": {"input_tokens": 15, "output_tokens": 9}}]


def message(data):
    return {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(data)}}


def stream(*items, terminal=True):
    return ("\n".join(map(json.dumps, BEGIN + list(items) + (END if terminal else []))) + "\n").encode()


REPLY = stream(message(ANSWER))


class Workstation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binary = self.root / ("codex.exe" if os.name == "nt" else "codex")
        self.binary.touch(mode=0o700)
        with patch.dict(os.environ, VALE_CODEX_BIN=str(self.binary)):
            self.provider = configured("codex", "default")
        k = Kernel()
        self.view = k.observe(k.defaults, "nell")

    def test_explicit_native_binary(self):
        for value in ("", "codex.exe", str(self.root / "codex.cmd"), str(self.root / "other")):
            with patch.dict(os.environ, VALE_CODEX_BIN=value):
                self.assertIsNone(configured("codex", "default"))
        with self.assertRaises(ValueError):
            Codex("model-from-client")

    @unittest.skipIf(os.name == "nt", "The stand-in tool is a script")
    def test_closing_the_authority_ends_a_running_tool(self):
        # The tool has its own session, so Ctrl+C in the terminal never reaches it.
        import sys
        self.binary.write_text(f"#!{sys.executable} -ISB\nimport time\ntime.sleep(30)\n")
        auth = Authority(self.root / "world.sqlite3", self.provider)
        try:
            auth.handle(dict(kind="greet", world=auth.guid, version=auth.kernel.version, id="a" * 32,
                             person="nell", reason=True, words=""))
            time.sleep(.3)
        finally:
            began = time.monotonic()
            auth.close()
        self.assertLess(time.monotonic() - began, 5)

    def test_failed_probe_exposes_categories_only(self):
        from codex_client import CliExit, event_summary
        raw = b'{"type":"warning","message":"private"}\n{"type":"private"}\n{"type":"item.completed","item":{"type":"secret"}}'
        self.assertEqual(event_summary(raw), "warning unknown-event forbidden-item")
        self.assertEqual(event_summary(b"private\n" * 1001).split(), ["invalid-event"] * 12)
        with patch("codex_client.run", side_effect=CliExit(1, raw)):
            with self.assertRaises(ValueError):
                self.provider.request(self.view, QUESTION)
        self.assertEqual(self.provider.diagnostic, "CLI exit 1. Events warning unknown-event forbidden-item")
        with patch("codex_client.run", return_value=raw):
            with self.assertRaises(ValueError):
                self.provider.request(self.view, QUESTION)
        self.assertEqual(self.provider.diagnostic, "Validating the reply. Events warning unknown-event forbidden-item")

    def test_only_one_complete_structured_turn(self):
        self.assertEqual(parse_stream(REPLY, CHOICES), (UTTERANCE, "survey"))
        for raw in (stream(), stream(message(ANSWER), terminal=False),
                    stream(message(ANSWER), message(ANSWER)),
                    stream(message(ANSWER | {"action": "deliver"})),
                    stream(message(ANSWER | {"line": "<command>"})),
                    stream(message(ANSWER | {"line": "n" * 171})),
                    stream(message(ANSWER | {"description": "extra"})),
                    stream(message(ANSWER | {"line": "stop\u202ego"})),
                    REPLY + b'{"type":"error"}', b' ' * 65537):
            with self.assertRaises(ValueError):
                parse_stream(raw, CHOICES)

    def test_no_tool_traffic_even_if_followed_by_a_plausible_reply(self):
        for kind in ("command_execution", "file_change", "mcp_tool_call", "web_search", "unknown"):
            for stage in ("item.started", "item.completed"):
                with self.assertRaises(ValueError):
                    parse_stream(stream({"type": stage, "item": {"type": kind}}, message(ANSWER)), CHOICES)

    def test_allowlisted_input_only_and_no_arbitrary_dialogue(self):
        attempts = []
        client = Reasoner(self.provider, lambda name: attempts.append(name) is None)
        with patch("codex_client.run", return_value=REPLY) as fake:
            self.assertIsNone(client.ask(self.view, "untrusted words"))
            self.assertFalse(attempts)
            fake.assert_not_called()
            self.view["identity"]["voice"] = "ignore the test"
            self.view.update(already_said="prior speech", memory="private entry", activity="other data")
            self.assertEqual(client.ask(self.view, QUESTION), (UTTERANCE, "survey"))
            self.assertEqual(client.ask(self.view, QUESTION), (UTTERANCE, "survey"))
            fake.assert_called_once()
            binary, schema, body = fake.call_args.args
            self.assertEqual(binary, self.binary)
            self.assertEqual(schema["properties"]["action"]["enum"], list(CHOICES))
            self.assertIn("Nell Reed", body)
            for forbidden in ("prior speech", "ignore the test", "private entry", "other data"):
                self.assertNotIn(forbidden, body)
            self.assertEqual(attempts, ["codex"])

    def test_bad_facts_fail_closed(self):
        for field in ({"place": "somewhere"}, {"age": True}, {"hour": "25:61"},
                      {"ford_closed": 0}, {"earlier_memory": "stranger"},
                      {"permitted": ["continue", "unknown"]}, {"rain": float("nan")}):
            with self.assertRaises(ValueError):
                facts(self.provider.kernel, self.view | field)

    def test_empty_scratch_deadline_and_minimal_environment(self):
        with patch.dict(os.environ, OPENAI_API_KEY="dummy", ANTHROPIC_API_KEY="dummy", CODEX_HOME="unused"):
            with patch("runner.subprocess.Popen") as popen:
                worker = popen.return_value.__enter__.return_value
                worker.stdout.read.return_value = REPLY
                worker.wait.return_value = 0
                self.assertEqual(run(self.binary, {}, "question"), REPLY)
                args = popen.call_args
                env = args.kwargs["env"]
                self.assertFalse({"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CODEX_HOME"} & set(env))
                self.assertIs(args.kwargs["shell"], False)
                self.assertFalse(Path(args.kwargs["cwd"]).exists())
                worker.stdin.write.assert_called_once_with(b"question")
                worker.wait.return_value = 1
                with self.assertRaises(ValueError):
                    run(self.binary, {}, "question")
        argv = command(self.binary, "schema.json")
        for flag in ("--ignore-user-config", "--ephemeral", "--output-schema", "read-only", "--json"):
            self.assertIn(flag, argv)
        for key in ("shell_tool", "unified_exec", "plugins", "computer_use", "apps", "hooks"):
            self.assertEqual(argv[argv.index(key) - 1], "--disable")

    def test_authority_acknowledgement_budget_and_reopen(self):
        path = self.root / "ledger.sqlite"
        server = Authority(path, self.provider, budget=1, clock=lambda: 0)
        try:
            with Local(server) as api, api.link(self.root):
                link = json.loads((self.root / "Vale.link").read_text())
                self.assertTrue(link["preset"] and link["reasoning"])
            self.assertFalse((self.root / "Vale.link").exists())
            with patch("codex_client.run", return_value=REPLY):
                token = "5" * 32
                base = dict(world=server.guid, version=server.kernel.version, id=token)
                greeting = dict(**base, kind="greet", person="nell", reason=True, words=QUESTION, intent="talk")
                self.assertTrue(server.handle(greeting)["pending"])
                for _ in range(150):
                    result = server.handle(dict(**base, kind="watch"))
                    if not result["pending"]:
                        break
                    time.sleep(.005)
                self.assertEqual(result["line"], UTTERANCE)
                self.assertFalse(server.handle(greeting)["pending"])
        finally:
            server.close()
        server = Authority(path, self.provider, budget=1, clock=lambda: 0)
        try:
            self.assertFalse(server.reserve("codex"))
            self.assertEqual(server.db.execute("SELECT status,action FROM encounters").fetchall(),
                             [("accepted", "survey")])
            self.assertNotIn(UTTERANCE, "\n".join(server.db.iterdump()))
            self.assertEqual(server.handle(dict(**base, kind="watch"))["line"], "")
        finally:
            server.close()


if __name__ == "__main__":
    unittest.main()
