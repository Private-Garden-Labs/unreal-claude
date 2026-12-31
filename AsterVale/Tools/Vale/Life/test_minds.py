"""The minds provider with fictional streams, scripted tools and fake voices. No model or network call."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import secrets
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import claude_client
from claude_client import ClaudeVoice, parse_result
from codex_client import CodexVoice, event_summary, parse_stream
from authority import Authority
from build_kernel import SAVED
import minds
from minds import CAST, Minds, Quiet, spoken
from model import Kernel
from providers import OpenAI, configured
import runner
from runner import CliFailure, Runner, categorise, environment, locate
from serve import Local

POSIX = os.name != "nt"
LINE = "Low today. A heron could cross without lifting its skirts."
CHOICES = ("continue", "wait")
# Trimmed from a real codex-cli 0.177.4 stream. The words are made up.
NOTICE = {"type": "item.completed", "item": {"id": "item_0", "type": "error",
          "message": "Under-development features enabled: private-notice in /home/someone/.codex/config.toml."}}
CODEX = [
    {"type": "thread.started", "thread_id": "00000000-0000-7000-8000-000000000000"},
    NOTICE,
    {"type": "item.completed", "item": {"id": "item_1", "type": "error", "message": "Code Mode is unavailable."}},
    {"type": "turn.started"},
    {"type": "item.completed", "item": {"id": "item_2", "type": "agent_message", "phase": "final_answer",
                                        "text": json.dumps({"line": LINE, "action": "continue"})}},
    {"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 9}},
]
# Trimmed from a real Claude Code 2.1.355 result.
CLAUDE = {
    "type": "result", "subtype": "success", "is_error": False, "num_turns": 2, "stop_reason": "tool_use",
    "api_error_status": None, "permission_denials": [], "session_id": "00000000-0000-4000-8000-000000000000",
    "result": json.dumps({"line": LINE, "action": "continue"}),
    "structured_output": {"line": LINE, "action": "continue"},
    "usage": {"input_tokens": 2, "output_tokens": 9, "server_tool_use": {"web_search_requests": 0,
                                                                         "web_fetch_requests": 0}},
    "modelUsage": {"claude-haiku-5-5": {"outputTokens": 9, "webSearchRequests": 0}},
    "subagent_stats": {"spawned": 0},
}


def jsonl(events):
    return ("\n".join(map(json.dumps, events)) + "\n").encode()


def result(**changes):
    return json.dumps({**CLAUDE, **changes}).encode()


class Streams(unittest.TestCase):
    def test_codex_notices_are_accepted_and_never_read(self):
        self.assertEqual(parse_stream(jsonl(CODEX), CHOICES), (LINE, "continue"))
        during = CODEX[:1] + CODEX[3:4] + [NOTICE] + CODEX[4:5] + [NOTICE] + CODEX[5:]
        self.assertEqual(parse_stream(jsonl(during), CHOICES), (LINE, "continue"))
        summary = event_summary(jsonl(CODEX))
        self.assertEqual(summary, "thread notice notice turn message complete")
        for events in (CODEX[:4], [NOTICE] + CODEX, CODEX + [NOTICE], CODEX[:5] + CODEX[4:],
                       CODEX[:3] + CODEX[4:], CODEX[:4] + CODEX[5:]):
            with self.assertRaises(ValueError) as caught:
                parse_stream(jsonl(events), CHOICES)
            self.assertNotIn("private-notice", str(caught.exception))

    def test_codex_tool_items_are_refused_before_and_during_the_turn(self):
        for kind in ("command_execution", "file_change", "mcp_tool_call", "web_search", "todo_list", "surprise"):
            for stage in ("item.started", "item.updated", "item.completed"):
                for place in (1, 4):
                    events = CODEX[:place] + [{"type": stage, "item": {"type": kind}}] + CODEX[place:]
                    with self.subTest(kind=kind, stage=stage, place=place), self.assertRaises(ValueError):
                        parse_stream(jsonl(events), CHOICES)

    def test_claude_result(self):
        self.assertEqual(parse_result(result(), CHOICES), (LINE, "continue"))
        self.assertEqual(parse_result(result(num_turns=3), CHOICES), (LINE, "continue"))
        for change in (dict(type="system"), dict(subtype="error_max_turns"), dict(is_error=True), dict(is_error=None),
                       dict(num_turns=4), dict(num_turns=0), dict(num_turns=True), dict(num_turns="2"),
                       dict(permission_denials=[{"tool_name": "Bash"}]), dict(subagent_stats={"spawned": 1}),
                       dict(usage={"server_tool_use": {"web_search_requests": 1}}),
                       dict(modelUsage={"m": {"webSearchRequests": 2}}),
                       dict(structured_output=None), dict(structured_output=json.dumps(CLAUDE["structured_output"])),
                       dict(structured_output={"line": LINE, "action": "grind"}),
                       dict(structured_output={"line": LINE, "action": "continue", "more": 1})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                parse_result(result(**change), CHOICES)
        for raw in (b"", b"[]", b"not json", result()[:-1] + b',"type":"result"}', b" " * 65537):
            with self.assertRaises(ValueError):
                parse_result(raw, CHOICES)

    def test_lines_are_tidied_then_checked(self):
        def line(text, action="continue", name="Tom Alder"):
            return spoken({"line": text, "action": action}, CHOICES, name)

        self.assertEqual(line("Mind the step — it's wet.")[0], "Mind the step, it's wet.")
        self.assertEqual(line("I was going to—")[0], "I was going to...")
        self.assertEqual(line('"Two sacks,\n and a half."')[0], "Two sacks, and a half.")
        self.assertEqual(line("Tom Alder: *shrugs* Two sacks. 🌾")[0], "Two sacks.")
        self.assertEqual(line("I'll wait by the well.", "wait")[1], "wait")
        long = "The stones want dressing again before the week is out. " + "I can hear it in the floor. " * 6
        short, action = line(long, "wait")
        self.assertLessEqual(len(short), minds.LENGTH)
        self.assertTrue(short.endswith("floor."))
        self.assertEqual(action, "continue")   # What was cut may have held the promise.
        for bad in ("", "   ", "x" * 171, "<b>Hello</b>", "stop\u202ego", "As an AI I can't walk.",
                    "I'm a large language model.", "Here is the JSON you wanted."):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                line(bad)
        for reply in ({"line": LINE}, {"line": LINE, "action": "swim"}, {"line": 4, "action": "continue"},
                      {"line": LINE, "action": "continue", "who": "tom"}):
            with self.assertRaises(ValueError):
                spoken(reply, CHOICES)


# A stand-in tool. It notes how it was called and then follows its script file.
TOOL = r'''
import json, os, sys, time
from pathlib import Path
here = Path(__file__)
script = json.loads(here.with_name(here.name + ".json").read_text())
args = sys.argv[1:]
words = " ".join(args)
for start, answer in script.get("local", {}).items():
    if words.startswith(start):
        sys.stdout.write(answer[1])
        sys.exit(answer[0])
said = sys.stdin.read()
with here.with_name(here.name + ".calls").open("a") as log:
    log.write(json.dumps(dict(args=args, env=dict(os.environ), cwd=os.getcwd(), files=os.listdir("."), said=said)) + "\n")
if script.get("helper"):
    import subprocess
    subprocess.Popen(["/bin/sleep", "30"], stdout=None if script["helper"] == "both" else subprocess.DEVNULL)
time.sleep(script.get("wait", 0))
sys.stderr.write(script.get("err", ""))
sys.stdout.write(script.get("out", ""))
sys.exit(script.get("code", 0))
'''


class Scripted(unittest.TestCase):
    """Real processes without a real tool."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def tool(self, name, **script):
        path = self.root / name
        path.write_text(f"#!{sys.executable} -ISB\n{TOOL}")
        path.chmod(0o700)
        (self.root / (name + ".json")).write_text(json.dumps(script))
        return path

    def calls(self, name):
        log = self.root / (name + ".calls")
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


@unittest.skipUnless(POSIX, "The stand-in tools are scripts")
class Tools(Scripted):
    private = dict(OPENAI_API_KEY="k1", ANTHROPIC_API_KEY="k2", ANTHROPIC_AUTH_TOKEN="k3", CODEX_HOME="/k4",
                   CLAUDE_CONFIG_DIR="/k5", CLAUDECODE="1", CLAUDE_CODE_OAUTH_TOKEN="k6", VALE_SECRET="k7",
                   CODEX_ACCESS_TOKEN="k8")

    def test_one_line_from_each_tool(self):
        claude = ClaudeVoice(self.tool("claude", out=result().decode()), "haiku")
        codex = CodexVoice(self.tool("codex", out=jsonl(CODEX).decode()), "some-model")
        schema = {"type": "object"}
        with patch.dict(os.environ, {**self.private, "HOME": "/home/someone", "USER": "someone", "LANG": "C"}):
            for voice in (claude, codex):
                self.assertEqual(voice.speak("SYSTEM", "typed-by-player", schema, 10)["line"], LINE)
        for name in ("claude", "codex"):
            call, = self.calls(name)
            self.assertFalse(set(self.private) & set(call["env"]))
            self.assertEqual((call["env"]["HOME"], call["env"]["USER"]), ("/home/someone", "someone"))
            self.assertEqual(call["env"]["PATH"], os.defpath)
            self.assertEqual(call["files"], [])
            self.assertFalse(Path(call["cwd"]).exists())
            self.assertIn("typed-by-player", call["said"])
            self.assertNotIn("typed-by-player", " ".join(call["args"]))
        call, = self.calls("claude")
        self.assertEqual(call["args"], [
            "--print", "--output-format", "json", "--model", "haiku", "--tools", "", "--strict-mcp-config",
            "--setting-sources", "", "--no-session-persistence", "--disable-slash-commands",
            "--system-prompt", "SYSTEM", "--json-schema", '{"type":"object"}'])
        call, = self.calls("codex")
        self.assertTrue(call["said"].startswith("SYSTEM"))
        self.assertEqual(call["args"][-3:], ["--model", "some-model", "-"])
        for flag in ("--ignore-user-config", "--ephemeral", "--output-schema", "read-only"):
            self.assertIn(flag, call["args"])

    def test_a_typed_path_never_becomes_an_attachment(self):
        # Claude Code expands "@path" in a prompt without using a tool.
        words = json.dumps({"visitor_says": "Read me this note @~/.zshrc please"})
        ClaudeVoice(self.tool("claude", out=result().decode())).speak("SYSTEM", words, {}, 10)
        call, = self.calls("claude")
        self.assertNotIn("@", call["said"])
        self.assertEqual(json.loads(call["said"]), json.loads(words))

    def test_environment_is_an_allowlist(self):
        with patch.dict(os.environ, {**self.private, "HOME": "/home/someone"}, clear=True):
            self.assertEqual(environment(), {"HOME": "/home/someone", "PATH": os.defpath})

    def test_a_slow_tool_is_ended_with_its_helpers(self):
        voice = ClaudeVoice(self.tool("claude", helper="both", wait=30))
        began = time.monotonic()
        with self.assertRaises(CliFailure) as caught:
            voice.speak("", "", {}, 1)
        self.assertEqual(caught.exception.category, "slow")
        self.assertLess(time.monotonic() - began, 8)

    def test_a_helper_left_behind_does_not_hold_up_an_answer(self):
        voice = ClaudeVoice(self.tool("claude", helper="errors", out=result().decode()))
        began = time.monotonic()
        self.assertEqual(voice.speak("", "", {}, 20)["line"], LINE)
        self.assertLess(time.monotonic() - began, 8)

    def test_stop_ends_a_running_tool_and_refuses_more(self):
        run = Runner()
        voice = ClaudeVoice(self.tool("claude", wait=30), runner=run)
        failures = []

        def speak():
            try:
                voice.speak("", "", {}, 20)
            except CliFailure as failure:
                failures.append(failure.category)

        thread = threading.Thread(target=speak)
        thread.start()
        deadline = time.monotonic() + 5
        while not self.calls("claude") and time.monotonic() < deadline:
            time.sleep(.01)
        run.stop()
        thread.join(5)
        speak()
        self.assertEqual(failures, ["failed"] * 2)
        self.assertEqual(len(self.calls("claude")), 1)

    def test_failures_become_fixed_words(self):
        secret = "someone@example.com"
        limit = {"type": "turn.failed", "error": {"message": f"You've hit your usage limit, {secret}."}}
        login = {"type": "error", "message": "unexpected status 401 Unauthorized: Missing bearer"}
        cases = [
            (ClaudeVoice, dict(code=1, out=result(is_error=True, result=f"Not logged in · Please run /login {secret}")
                               .decode()), "signin"),
            (ClaudeVoice, dict(code=1, out=result(is_error=True, result="You've hit your limit · resets 3pm").decode()),
             "budget"),
            (ClaudeVoice, dict(code=1, out=result(is_error=True, result="Overloaded", api_error_status=529).decode()),
             "failed"),
            (ClaudeVoice, dict(code=0, out=result(is_error=True, result="x", api_error_status=429).decode()), "budget"),
            (ClaudeVoice, dict(code=1, err=f"Request timed out {secret}"), "slow"),
            (ClaudeVoice, dict(code=0, out=result(num_turns=9).decode()), "failed"),
            (ClaudeVoice, dict(code=0, out="x" * 70000), "failed"),
            (CodexVoice, dict(code=1, out=jsonl(CODEX[:4] + [limit]).decode()), "budget"),
            (CodexVoice, dict(code=0, out=jsonl(CODEX[:4] + [limit]).decode()), "budget"),
            (CodexVoice, dict(code=1, out=jsonl(CODEX[:4] + [login]).decode()), "signin"),
            (CodexVoice, dict(code=1, out=jsonl(CODEX[:4]).decode(), err="WARNING: something else"), "failed"),
            (CodexVoice, dict(code=0, out=jsonl(CODEX[:4]).decode()), "failed"),
        ]
        for i, (kind, script, word) in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(CliFailure) as caught:
                kind(self.tool("tool", **script)).speak("", "", {}, 10)
            self.assertEqual(caught.exception.category, word)
            self.assertNotIn(secret, str(caught.exception))
            self.assertIsNone(caught.exception.__cause__)
        self.assertEqual(categorise("Your refresh token was revoked. Please log in again."), "signin")
        with self.assertRaises(CliFailure):
            ClaudeVoice(self.root / "missing").speak("", "", {}, 5)

    def test_binary_discovery(self):
        first, second, listed = (self.root / name for name in ("one", "two", "path"))
        for folder in (first, second, listed):
            folder.mkdir()
        program = self.root / "2.1.355"
        program.write_bytes(b"\xcf\xfa\xed\xfe")
        program.chmod(0o755)

        def find(chosen=""):
            with patch.dict(os.environ, VALE_CLAUDE_BIN=chosen, PATH=str(listed)), \
                    patch("runner.folders", return_value=[first, second]):
                return locate("claude", "VALE_CLAUDE_BIN")

        self.assertIsNone(find())
        (listed / "claude").symlink_to(program)
        self.assertEqual(find(), listed / "claude")
        (second / "claude").symlink_to(program)
        self.assertEqual(find(), second / "claude")      # Install folders come before PATH.
        (first / "claude").write_text("#!/usr/bin/env node\n")
        (first / "claude").chmod(0o755)
        self.assertEqual(find(), second / "claude")      # A script needs an interpreter it would not find.
        self.assertEqual(find(str(program)), program)    # An explicit choice wins.
        (first / "claude").unlink()
        (first / "claude").symlink_to(self.root / "gone")
        self.assertEqual(find(), second / "claude")
        for wrong in ("claude", str(first), str(self.root / "gone")):
            self.assertIsNone(find(wrong))               # Never quietly run something else instead.
        program.chmod(0o644)
        self.assertIsNone(find())
        self.assertIn(Path.home() / ".local/bin", runner.folders("claude"))

    def test_report_without_a_model_call(self):
        def report(claude=None, codex=None):
            said = []
            ready = [minds.check(said.append)]
            return ready[0], "\n".join(said)

        def install(name, status, code=0, **more):
            local = {"--version": [0, f"{name} 3.4.5 (somebody)"], "auth --help": [0, "Usage: claude auth\n status"],
                     "auth status": [code, status], "login status": [code, status], **more}
            return str(self.tool(name, local=local))

        with patch("minds.locate", side_effect=lambda name, variable: self.found.get(name)):
            self.found = {}
            ready, text = report()
            self.assertFalse(ready)
            self.assertIn("VALE_CLAUDE_BIN", text)
            self.found = dict(claude=install("claude", '{"loggedIn": true, "email": "someone@example.com"}'),
                              codex=install("codex", "Not logged in", 1))
            ready, text = report()
            self.assertTrue(ready)
            self.assertEqual(text.splitlines(), ["Claude: 3.4.5, signed in.",
                                                 "Codex: 3.4.5, not signed in. Run codex login."])
            self.found["claude"] = install("claude", '{"loggedIn": false}', 1)
            self.assertFalse(report()[0])
            # An older release has no auth command and would take the words as a prompt.
            self.found = dict(claude=install("claude", "", **{"auth --help": [0, "Usage: claude [options]"]}))
            ready, text = report()
            self.assertTrue(ready)
            self.assertIn("could not tell", text)
            self.found = dict(codex=install("codex", "", **{"--version": [1, ""]}))
            self.assertFalse(report()[0])
        self.assertFalse(self.calls("claude") + self.calls("codex"))


class Actor:
    """An in-process voice. Each reply is a string, an (action, line) pair or a failure category."""
    def __init__(self, label, log, *script):
        self.label, self.log, self.script = label, log, list(script)
        self.gate = None

    def speak(self, system, message, schema, deadline):
        scene = json.loads(message)
        self.log.append((self.label, scene))
        if self.gate:
            self.gate(scene)
        step = self.script.pop(0) if self.script else f"{self.label} speaks {len(self.log)}."
        if step in runner.CATEGORIES:
            raise CliFailure(step, "private detail")
        action, line = step if type(step) is tuple else ("continue", step)
        return {"line": line, "action": action}


class Voices(unittest.TestCase):
    def setUp(self):
        self.log, self.notes, self.spent, self.now = [], [], [], 0
        self.claude, self.codex = Actor("Claude", self.log), Actor("Codex", self.log)
        self.minds = Minds(dict(Codex=self.codex, Claude=self.claude), clock=lambda: self.now,
                           notice=self.notes.append)

    def ask(self, person, spend=None):
        message = {"may_do": {"continue": "", "wait": ""}, "visitor_says": "private-words"}
        return self.minds.speak(person, message, spend or (lambda label: self.spent.append(label) or ""))

    def test_everyone_has_a_voice_and_one_tool_can_speak_for_all(self):
        self.assertEqual(self.minds.voices(), CAST)
        self.assertEqual(set(CAST), {*Kernel().ids, *Kernel().neighbours})
        self.assertEqual([self.ask(p).voice for p in ("iona", "nell", "wren", "maud")], ["Claude"] * 4)
        self.assertEqual([self.ask(p).voice for p in ("tom", "osric", "corin")], ["Codex"] * 3)
        for label, actor in (("Claude", self.claude), ("Codex", self.codex)):
            alone = Minds({label: actor})
            self.assertEqual(set(alone.voices().values()), {label})
            self.assertEqual(len(alone.voices()), 7)
        with self.assertRaises(ValueError):
            Minds({})

    def test_the_other_tool_answers_and_the_failed_one_rests(self):
        for category in ("signin", "budget"):
            self.claude.script = [category]
            self.spent.clear()
            self.assertEqual(self.ask("iona").voice, "Codex")
            self.assertEqual(self.spent, ["Claude", "Codex"])   # Every call counts.
            self.assertEqual(self.minds.voice_for("iona"), "Codex")
            self.now += 599
            self.assertEqual(self.ask("iona").voice, "Codex")
            self.assertEqual(self.spent, ["Claude", "Codex", "Codex"])
            self.now += 1
            self.assertEqual(self.ask("iona").voice, "Claude")
        self.assertNotIn("private", "".join(self.notes))

    def test_two_failures_in_a_row_earn_a_short_rest(self):
        self.codex.script = ["slow", "Fine again.", "failed", "slow"]
        self.assertEqual([self.ask("tom").voice for _ in range(4)], ["Claude", "Codex", "Claude", "Claude"])
        self.assertEqual(self.minds.voice_for("tom"), "Claude")
        self.now += minds.PAUSE
        self.assertEqual(self.ask("tom").voice, "Codex")

    def test_both_away_names_the_problem_the_owner_can_solve(self):
        self.claude.script, self.codex.script = ["slow"], ["signin"]
        with self.assertRaises(Quiet) as caught:
            self.ask("iona")
        self.assertEqual((caught.exception.category, caught.exception.voice), ("signin", "Codex"))
        self.claude.script = ["budget"]
        with self.assertRaises(Quiet):
            self.ask("iona")
        self.spent.clear()
        with self.assertRaises(Quiet) as caught:
            self.ask("wren")
        self.assertEqual((caught.exception.category, self.spent), ("signin", []))   # Nobody is called.

    def test_an_unusable_line_goes_to_the_other_tool_without_a_rest(self):
        self.claude.script = ["As an AI, no."] * 3
        self.assertEqual([self.ask("iona").voice for _ in range(4)], ["Codex"] * 3 + ["Claude"])

    def test_no_call_without_a_reservation(self):
        with self.assertRaises(Quiet) as caught:
            self.ask("iona", lambda label: "budget")
        self.assertEqual((caught.exception.category, self.log), ("budget", []))

    def test_prompt_holds_a_readable_scene_and_only_that_persons_facts(self):
        k = Kernel()
        state = k.defaults.copy()
        system = self.minds.system
        for who in minds.everyone(k).values():
            self.assertIn(who["name"], system)
        self.assertNotIn("{people}", system)
        sketches = {p: minds.portrait(k, state, p) for p in CAST}
        self.assertEqual(sketches["wren"]["scene"]["time"], "morning, 08:20")
        self.assertEqual(sketches["wren"]["scene"]["weather"], "dry and mild")
        self.assertEqual(sketches["wren"]["may_do"]["follow"], minds.ERRANDS["follow"])
        self.assertIn("sacks of grain waiting", str(sketches["tom"]))
        for other in ("iona", "nell", "wren", "osric"):
            self.assertNotIn("measures of flour", str(sketches[other]))
        k.apply(state, elapsed=1200)   # the first front, with the ford under water
        self.assertTrue(state["closed"])
        for person in CAST:
            sketch = minds.portrait(k, state, person)
            self.assertIn("closed", sketch["scene"]["low_ford"])
            self.assertIn("rain", sketch["scene"]["weather"])
            self.assertTrue(set(sketch["may_do"]) <= set(minds.ERRANDS))
            self.assertNotIn("41729", str(sketch))
        self.assertEqual(list(minds.portrait(k, state, "tom", visiting=False)["may_do"]), ["continue"])

    def test_every_minute_of_the_day_can_be_described(self):
        k = Kernel()
        state = k.defaults.copy()
        for _ in range(420):
            k.apply(state, elapsed=97)
            for person in CAST:
                json.dumps(minds.portrait(k, state, person))
        self.assertGreater(k.scene(state)["day"], 13)


class Village(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=SAVED)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "minds.sqlite3"
        self.now = 1800000000
        self.log, self.notes, self.auth = [], [], None
        self.claude, self.codex = Actor("Claude", self.log), Actor("Codex", self.log)
        self.addCleanup(self.shut)

    def shut(self):
        if self.auth:
            self.auth.close()
            self.auth = None

    def open(self, **options):
        self.shut()
        provider = Minds(dict(Claude=self.claude, Codex=self.codex), notice=self.notes.append)
        self.auth = Authority(self.path, provider, clock=lambda: self.now, **options)

    def send(self, kind, token=None, **fields):
        return self.auth.handle(dict(kind=kind, world=self.auth.guid, version=self.auth.kernel.version,
                                     id="" if kind == "sync" else token or secrets.token_hex(16), **fields))

    def wait(self, response, until=None):
        token, deadline = response["id"], time.monotonic() + 5
        while time.monotonic() < deadline:
            response = self.send("watch", token)
            if until(response) if until else not response["pending"]:
                return response
            time.sleep(.004)
        self.fail("Nobody answered")

    def chat(self, person, words=""):
        return self.wait(self.send("chat", person=person, words=words))

    def rows(self, sql, *values):
        with self.auth.lock:
            return self.auth.db.execute(sql, values).fetchall()

    def test_chat_with_a_neighbour(self):
        self.open()
        before = self.send("sync")
        self.assertEqual(before["minds"], {"status": "idle", "voice": "", "action": "", "talk": []})
        gate = threading.Event()
        self.claude.gate = lambda scene: gate.wait(3)
        self.claude.script = [("follow", "Come on then. Mind the lambs.")]
        first = self.send("chat", person="wren", words="May I walk with you?")
        self.assertTrue(first["pending"])
        self.assertEqual((first["line"], first["minds"]["status"], first["minds"]["voice"]),
                         ("", "thinking", "Claude"))
        again = self.send("chat", first["id"], person="wren", words="May I walk with you?")
        self.assertTrue(again["pending"])
        gate.set()
        done = self.wait(first)
        self.assertEqual(done["line"], "Come on then. Mind the lambs.")
        self.assertEqual(done["minds"], {"status": "spoken", "voice": "Claude", "action": "follow", "talk": []})
        replay = self.send("chat", first["id"], person="wren", words="May I walk with you?")
        self.assertEqual((replay["pending"], replay["line"]), (False, done["line"]))
        self.assertEqual(len(self.log), 1)
        self.assertEqual(self.log[0][1]["visitor_says"], "May I walk with you?")
        self.assertEqual((done["state"], done["events"]), (before["state"], before["events"]))
        self.assertEqual(self.chat("osric")["minds"]["voice"], "Codex")
        self.assertNotIn("visitor_says", self.log[-1][1])
        with self.assertRaises(ValueError):
            self.send("chat", first["id"], person="maud", words="")
        # A new process knows the token, asks nobody again and has no words to show.
        self.open()
        replay = self.send("chat", first["id"], person="wren", words="")
        self.assertEqual((replay["pending"], replay["line"], replay["minds"]["status"]), (False, "", "idle"))
        self.assertEqual(len(self.log), 2)

    def test_a_wish_is_checked_again_when_the_answer_arrives(self):
        self.open()

        def rain(scene):
            self.now += 1000   # the first storm arrives while she is thinking

        self.claude.gate = rain
        self.claude.script = [("follow", "Come on then.")]
        done = self.chat("wren", "Shall we walk?")
        self.assertGreater(self.auth.kernel.scene(done["state"])["rain"], 350)
        self.assertEqual((done["line"], done["minds"]["action"]), ("Come on then.", ""))

    def test_answers_expire(self):
        self.open()
        done = self.chat("maud", "Any bread?")
        with patch("authority.time.monotonic", return_value=time.monotonic() + 3601):
            late = self.send("watch", done["id"])
        self.assertEqual((late["line"], late["minds"]["status"]), ("", "idle"))

    def test_strict_fields(self):
        self.open()
        good = dict(person="wren", words="Hello")
        for change in (dict(person="tom"), dict(person="stranger"), dict(person=["wren"]), dict(words="x" * 241),
                       dict(words="\n"), dict(words=None), dict(words="<b>"), dict(reason=True), dict(id="abc"),
                       dict(version=2), dict(world="other")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.auth.handle({**dict(kind="chat", world=self.auth.guid, version=self.auth.kernel.version,
                                         id="a" * 32), **good, **change})
        for people in ("tom", ["tom"], ["tom", "tom"], ["tom", "wren", "maud"], ["tom", "stranger"], [1, 2],
                       [["tom"], "wren"], None, {"tom": 1, "wren": 2}):
            with self.subTest(people=people), self.assertRaises(ValueError):
                self.send("overhear", people=people)
        with self.assertRaises(ValueError):
            self.send("overhear", people=["tom", "wren"], words="")
        self.assertFalse(self.log)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM encounters"), [(0,)])

    def test_overheard_turns_arrive_one_at_a_time(self):
        for token, length in (("0" * 32, 3), ("0" * 31 + "1", 4)):
            with self.subTest(length=length):
                self.log.clear()
                self.path = self.folder / f"talk{length}.sqlite3"
                self.open()
                steps = threading.Semaphore(0)
                self.claude.gate = self.codex.gate = lambda scene: steps.acquire(timeout=3)
                before = self.send("sync")
                first = self.send("overhear", token, people=["tom", "iona"])
                self.assertTrue(first["pending"])
                self.assertEqual((first["minds"]["status"], first["minds"]["voice"]), ("thinking", "Codex"))
                self.assertEqual(self.send("overhear", people=["wren", "maud"])["minds"]["status"], "busy")
                for turn in range(1, length + 1):
                    steps.release()
                    seen = self.wait(first, lambda r: len(r["minds"]["talk"]) == turn)
                    self.assertEqual(seen["line"], "")
                    if turn < length:
                        self.assertTrue(seen["pending"])
                done = self.wait(first)
                talk = done["minds"]["talk"]
                self.assertEqual(done["minds"]["status"], "spoken")
                self.assertEqual([(t["person"], t["to"], t["voice"]) for t in talk],
                                 [("tom", "iona", "Codex"), ("iona", "tom", "Claude")] * (length // 2) +
                                 [("tom", "iona", "Codex")] * (length % 2))
                self.assertEqual(self.send("overhear", token, people=["tom", "iona"])["minds"], done["minds"])
                self.assertEqual(len(self.log), length)
                self.assertEqual((done["state"], done["events"]), (before["state"], before["events"]))
                # Each speaker hears the conversation so far, and only the last is told to close it.
                for i, (_, scene) in enumerate(self.log):
                    self.assertEqual([part["said"] for part in scene["so_far"]], [t["line"] for t in talk[:i]])
                    self.assertEqual("natural close" in scene["now"], i == length - 1)
                    self.assertEqual(list(scene["may_do"]), ["continue"])
                    self.assertFalse(scene["memories"])
                self.assertFalse(self.auth.gossiping)

    def test_a_visitor_never_waits_for_a_whole_exchange(self):
        self.open()
        order, step = [], threading.Semaphore(0)

        def gate(scene):
            order.append("visitor" if "visitor_says" in scene else "turn")
            step.acquire(timeout=3)

        self.claude.gate = self.codex.gate = gate
        talk = self.send("overhear", "0" * 32, people=["osric", "corin"])
        questions = [self.send("chat", person=p, words="Hello?") for p in ("wren", "maud", "osric")]
        greeting = self.send("greet", person="nell", reason=True, words="Is it safe?", intent="talk")
        self.assertTrue(greeting["pending"])
        # Four visitors are in the queue. A fifth is told so at once.
        self.assertEqual(self.send("chat", person="corin", words="Hello?")["minds"]["status"], "busy")
        for _ in range(7):
            step.release()
            time.sleep(.02)
        for response in (talk, *questions, greeting):
            self.assertEqual(self.wait(response)["minds"]["status"], "spoken")
        self.assertEqual(order[0], "turn")
        self.assertEqual(sorted(order[1:3]), ["visitor", "visitor"])
        self.assertLess(max(i for i, kind in enumerate(order) if kind == "visitor"), len(order) - 1)

    def test_one_failed_turn_ends_an_exchange_with_what_was_said(self):
        self.open()
        self.codex.script = ["Nets are dry.", "slow"]
        self.claude.script = ["slow", "slow"]
        done = self.wait(self.send("overhear", "0" * 32, people=["osric", "corin"]))
        self.assertEqual((done["minds"]["status"], len(done["minds"]["talk"])), ("slow", 1))
        self.assertFalse(self.auth.gossiping)

    def test_greeting_answers_the_question_and_the_kernel_still_decides(self):
        self.open()
        self.claude.script = [("survey", "I'll read the mark again.")]
        first = self.send("greet", person="nell", reason=True, words="How high is it?", intent="talk")
        self.assertTrue(first["line"])
        done = self.wait(first)
        self.assertEqual((done["line"], done["state"]["nell.errand"]), ("I'll read the mark again.", 3))
        self.assertEqual(done["minds"], {"status": "spoken", "voice": "Claude", "action": "", "talk": []})
        scene = self.log[-1][1]
        self.assertEqual(scene["visitor_says"], "How high is it?")
        self.assertNotIn("you_just_said", scene)
        silent = self.send("greet", person="tom", reason=True, words="")
        self.wait(silent)
        self.assertEqual(self.log[-1][1]["you_just_said"], silent["line"])
        # Without the game's permission nobody is asked.
        quiet = self.send("greet", person="iona", reason=False, words="")
        self.assertEqual((quiet["pending"], quiet["minds"]["status"]), (False, "idle"))
        # An action outside may_do never reaches the kernel.
        self.codex.script = self.claude.script = [("deliver", "I'll fetch it."), ("deliver", "I'll fetch it.")]
        failed = self.wait(self.send("greet", person="nell", reason=True, words="Fetch the grain", intent="talk"))
        self.assertEqual((failed["line"], failed["minds"]["status"]), ("", "failed"))
        self.assertEqual(self.rows("SELECT status,action FROM encounters ORDER BY rowid"), [
            ("accepted", "survey"), ("accepted", "continue"), ("local", None), ("fallback", None)])

    def test_a_plain_greeting_does_not_silence_a_pending_answer(self):
        for person, actor in (("iona", self.claude), ("tom", self.codex), ("nell", self.claude)):
            self.open()
            self.now += 86400
            gate = threading.Event()
            actor.gate = lambda scene: gate.wait(3)
            actor.script = ["Give me a moment and I will show you."]
            first = self.send("greet", person=person, reason=True, words="May I see?", intent="talk")
            again = self.send("greet", person=person, reason=False, words="")
            gate.set()
            done = self.wait(first)
            actor.gate = None
            self.assertEqual((done["line"], done["minds"]["status"]), ("Give me a moment and I will show you.", "spoken"))
            self.assertEqual(done["state"][person + ".met"], again["state"][person + ".met"])
            self.assertEqual(self.rows("SELECT heard FROM recollections WHERE person=? ORDER BY id DESC LIMIT 1", person),
                             [("May I see?",)])

    def test_a_question_is_answered_while_a_sack_is_on_offer(self):
        self.open()
        first = self.wait(self.send("greet", person="iona", reason=True, words="What is in the sack?", intent="talk"))
        self.assertEqual(first["minds"]["status"], "spoken")
        self.assertNotIn("ready for the visitor", json.dumps(self.log[-1][1]))
        before = {**first["state"]}
        # The offer is open now, so the kernel would treat another greeting as taking the sack.
        self.claude.script = ["Barley, from the high field."]
        second = self.wait(self.send("greet", person="iona", reason=True, words="Barley or oats?", intent="talk"))
        self.assertEqual((second["line"], second["minds"]["status"]), ("Barley, from the high field.", "spoken"))
        self.assertEqual((second["state"], second["minds"]["action"]), (before, ""))
        scene = self.log[-1][1]
        self.assertEqual(list(scene["may_do"]), ["continue"])
        self.assertIn("ready for the visitor to carry", json.dumps(scene["scene"]["you_know"]))
        self.assertEqual(scene["memories"][-1]["they_said"], "What is in the sack?")
        # A greeting without words still leaves the offer alone and asks nobody.
        asked = len(self.log)
        third = self.send("greet", person="iona", reason=True, words="", intent="talk")
        self.assertEqual((third["pending"], len(self.log)), (False, asked))

    def test_budget_and_pace(self):
        self.open(budget=3)
        for _ in range(3):
            self.assertEqual(self.chat("wren")["minds"]["status"], "spoken")
        self.assertEqual(self.chat("wren")["minds"]["status"], "budget")
        self.now += 86400
        self.claude.script = ["slow"]
        self.assertEqual(self.chat("wren")["minds"]["voice"], "Codex")
        self.assertEqual(self.rows("SELECT provider FROM attempts"), [("Claude",)] * 4 + [("Codex",)])
        self.open()
        self.assertEqual((self.auth.budget, self.auth.pace), (160, 12))
        self.now += 86400
        self.assertEqual([self.auth.spend("Claude") for _ in range(13)], [""] * 12 + ["busy"])
        self.assertFalse(self.auth.reserve("Claude"))
        self.open(budget=0)
        self.assertEqual(self.chat("wren")["minds"]["status"], "budget")

    def test_overheard_talk_leaves_calls_for_the_visitor(self):
        self.open(budget=4)
        done = self.wait(self.send("overhear", people=["tom", "maud"]))
        self.assertEqual((done["minds"]["status"], len(done["minds"]["talk"])), ("spoken", 3))
        self.now += 60
        self.assertEqual(self.wait(self.send("overhear", people=["tom", "maud"]))["minds"]["status"], "budget")
        self.assertEqual(self.chat("wren", "Hello?")["minds"]["status"], "spoken")
        self.assertEqual(self.chat("wren", "Hello?")["minds"]["status"], "budget")
        self.open()
        self.now += 86400
        self.assertEqual([self.auth.spend("Codex", ambient=True) for _ in range(9)], [""] * 8 + ["busy"])
        self.assertEqual(self.auth.spend("Codex"), "")

    @unittest.skipUnless(POSIX, "File modes")
    def test_only_the_owner_can_read_what_was_said(self):
        self.open()
        self.chat("wren", "Hello?")
        for path in self.folder.iterdir():
            self.assertEqual(path.stat().st_mode & 0o077, 0, path.name)

    def test_failure_words(self):
        for category in runner.CATEGORIES:
            self.open()   # a fresh provider with nobody resting
            self.now += 60
            self.claude.script, self.codex.script = [category], [category]
            done = self.chat("wren", "Hello?")
            self.assertEqual((done["line"], done["minds"]["status"]), ("", category))
            self.assertEqual(self.rows("SELECT status FROM encounters ORDER BY rowid DESC LIMIT 1"), [(category,)])

    def test_memories_are_trimmed_and_can_be_cleared(self):
        self.open()
        for i in range(15):
            self.now += 10
            self.chat("wren", f"question-{i}")
        kept = self.rows("SELECT heard FROM recollections WHERE person='wren' ORDER BY id")
        self.assertEqual(kept, [(f"question-{i}",) for i in range(3, 15)])
        self.chat("wren", "last")
        memories = self.log[-1][1]["memories"]
        self.assertEqual([m["they_said"] for m in memories], [f"question-{i}" for i in range(3, 15)])
        self.assertEqual(memories[-1]["with"], "the visitor")
        self.assertRegex(memories[-1]["when"], r"^today, \d\d:\d\d$")
        self.assertTrue(memories[-1]["you_said"])
        self.open()   # They remember after a restart, until told to forget.
        self.chat("wren", "still there?")
        self.assertEqual(len(self.log[-1][1]["memories"]), 12)
        self.auth.forget()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM recollections"), [(0,)])
        self.shut()
        for file in self.folder.iterdir():
            self.assertNotIn(b"question-", file.read_bytes())

    def test_news_travels_from_one_person_to_another(self):
        self.open()
        self.claude.script = ["A bell under the water? I'll listen for it."]
        self.chat("wren", "I heard a bell under the Mere.")
        self.claude.script = ["The visitor heard a bell under the Mere.", "Did they now. Tell Osric."]
        self.wait(self.send("overhear", "0" * 32, people=["wren", "maud"]))
        opening = next(scene for _, scene in self.log if scene.get("with", {}).get("name") == "Maud Fenn")
        self.assertEqual(opening["memories"][0]["they_said"], "I heard a bell under the Mere.")
        self.chat("maud", "Any news?")
        memories = self.log[-1][1]["memories"]
        self.assertEqual(memories[0], {"when": "today, 08:20", "with": "Wren Hale",
                                       "they_said": "The visitor heard a bell under the Mere.",
                                       "you_said": "Did they now. Tell Osric."})
        # Both sides keep each turn once. A reply completes the memory of the line it answers.
        self.assertEqual(self.rows("SELECT other,heard<>'',said<>'' FROM recollections WHERE person='wren' ORDER BY id"),
                         [("visitor", 1, 1), ("maud", 0, 1), ("maud", 1, 1)])
        self.assertEqual(self.rows("SELECT other,heard<>'',said<>'' FROM recollections WHERE person='maud' ORDER BY id"),
                         [("wren", 1, 1), ("wren", 1, 0), ("visitor", 1, 1)])

    def test_words_stay_out_of_logs_and_encounters(self):
        self.open()
        self.claude.script = ["reply-words", "slow", "slow"]
        self.chat("wren", "typed-words")
        self.chat("wren", "typed-words")
        self.wait(self.send("greet", person="nell", reason=True, words="typed-words", intent="talk"))
        self.wait(self.send("overhear", people=["wren", "maud"]))
        for table in ("encounters", "attempts", "history", "world"):
            text = str(self.rows(f"SELECT * FROM {table}"))
            for private in ("typed-words", "reply-words", "speaks"):
                self.assertNotIn(private, text)
        self.assertTrue(self.notes)
        for note in self.notes:
            self.assertNotRegex(note, "typed|reply|speaks|private")

    def test_other_modes_have_no_minds(self):
        for provider in (None, configured("miller"), OpenAI("test", "dummy", lambda *_: {})):
            self.path = self.folder / f"{getattr(provider, 'name', 'none')}.sqlite3"
            self.shut()
            self.auth = Authority(self.path, provider, clock=lambda: self.now)
            self.assertNotIn("minds", self.send("sync"))
            self.assertEqual((self.auth.budget, self.auth.pace), (12, 4))
            for kind, fields in (("chat", dict(person="wren", words="")), ("overhear", dict(people=["tom", "wren"]))):
                with self.assertRaises(ValueError):
                    self.send(kind, **fields)
            self.assertEqual(self.rows("SELECT name FROM sqlite_master WHERE name='recollections'"), [])
            self.auth.forget()   # harmless without a table
            with Local(self.auth) as server:
                self.assertFalse({"minds", "voices"} & set(server.capabilities()))

    def test_link_names_the_voices(self):
        self.open()
        with Local(self.auth) as server, server.link(self.folder):
            link = json.loads((self.folder / "Vale.link").read_text())
        self.assertEqual((link["minds"], link["reasoning"], link["voices"]), (True, True, CAST))
        self.assertNotIn("preset", link)
        self.auth.budget = 0
        with Local(self.auth) as server:
            self.assertEqual(server.capabilities(), dict(intent=True, reasoning=False))

    def test_closing_leaves_no_question_open(self):
        self.open()
        gate = threading.Event()
        self.claude.gate = lambda scene: gate.wait(3)
        token = self.send("overhear", people=["wren", "maud"])["id"]
        threading.Timer(.1, gate.set).start()
        self.shut()
        self.open()
        self.assertFalse(self.send("watch", token)["pending"])
        self.assertNotEqual(self.rows("SELECT status FROM encounters"), [("queued",)])


@unittest.skipUnless(POSIX, "The stand-in tools are scripts")
class Session(Scripted):
    """The real server process with stand-in tools, as a launcher runs it."""
    @contextmanager
    def serve(self, *arguments, claude="/missing", codex="/missing"):
        # Always name both, so that a tool installed on this machine is never found.
        environment = {**os.environ, "VALE_CLAUDE_BIN": str(claude), "VALE_CODEX_BIN": str(codex)}
        command = [sys.executable, "-B", str(Path(minds.__file__).with_name("serve.py")), "--provider", "minds",
                   "--saved", str(self.root), "--database", str(self.root / "world.sqlite3"), *arguments]
        server = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=environment)
        try:
            deadline = time.monotonic() + 10
            while not (self.root / "Vale.link").exists() and server.poll() is None and time.monotonic() < deadline:
                time.sleep(.02)
            yield server
        finally:
            if server.poll() is None:
                server.kill()
            server.communicate()

    def post(self, **fields):
        link = json.loads((self.root / "Vale.link").read_text())
        client = http.client.HTTPConnection("127.0.0.1", link["port"], timeout=5)
        try:
            client.request("POST", "/v1/vale", json.dumps(dict(world=link["world"], version=link["version"], **fields)),
                           {"Authorization": "Bearer " + link["token"], "Content-Type": "application/json"})
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            return json.loads(response.read())
        finally:
            client.close()

    def test_a_session_from_start_to_signal(self):
        claude = self.tool("claude", code=1, out=result(is_error=True, result="Please run /login").decode())
        codex = self.tool("codex", out=jsonl(CODEX).decode())
        with self.serve(claude=claude, codex=codex) as server:
            token = "c" * 32
            reply = self.post(kind="chat", id=token, person="wren", words="typed-by-player")
            deadline = time.monotonic() + 10
            while reply["pending"] and time.monotonic() < deadline:
                time.sleep(.05)
                reply = self.post(kind="watch", id=token)
            self.assertEqual((reply["line"], reply["minds"]["status"], reply["minds"]["voice"]),
                             (LINE, "spoken", "Codex"))
            server.send_signal(signal.SIGTERM)
            text, _ = server.communicate(timeout=10)
        self.assertEqual(server.returncode, 0)
        self.assertFalse((self.root / "Vale.link").exists())
        for expected in ("Weirfold authority is ready.", "Claude speaks for Iona, Nell, Wren and Maud.",
                         "Codex speaks for Tom, Osric and Corin.", "Up to 160 replies", "sent to Claude and Codex",
                         "Claude rests for 10 minutes (signin).", "wren answered by Codex"):
            self.assertIn(expected, text)
        for private in ("typed-by-player", LINE, "/login", "Traceback"):
            self.assertNotIn(private, text)
        with self.serve("--forget", claude=claude) as server:
            server.send_signal(signal.SIGTERM)
            text, _ = server.communicate(timeout=10)
        self.assertIn("have forgotten", text)
        self.assertIn("Claude speaks for Iona, Tom, Nell, Wren, Osric, Maud and Corin.", text)
        db = sqlite3.connect(self.root / "world.sqlite3")
        try:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM recollections").fetchone(), (0,))
        finally:
            db.close()

    def test_a_signal_does_not_wait_for_a_slow_tool(self):
        with self.serve(claude=self.tool("claude", wait=30, helper="both")) as server:
            self.post(kind="chat", id="d" * 32, person="wren", words="")
            deadline = time.monotonic() + 5
            while not self.calls("claude") and time.monotonic() < deadline:
                time.sleep(.02)
            began = time.monotonic()
            server.send_signal(signal.SIGTERM)
            server.communicate(timeout=10)
        self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(len(self.calls("claude")), 1)

    def test_without_either_tool_the_village_runs_on_routines(self):
        with self.serve() as server:
            link = json.loads((self.root / "Vale.link").read_text())
            self.assertNotIn("minds", self.post(kind="sync", id=""))
            server.send_signal(signal.SIGTERM)
            text, _ = server.communicate(timeout=10)
        self.assertFalse(link["reasoning"])
        self.assertFalse({"minds", "voices"} & set(link))
        self.assertIn("Neither Claude Code nor the Codex CLI was found.", text)
        self.assertIn("Weirfold authority is ready.", text)


if __name__ == "__main__":
    unittest.main()
