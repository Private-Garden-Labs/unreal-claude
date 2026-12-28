"""Private, explicitly configured developer workstation. No typed dialogue.

The game knows only the authority's session token. The optional CLI owns its
own login and runs in an empty scratch directory. Its process environment,
question, input facts, output schema and event stream are all restricted here.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from threading import Timer

from model import Kernel, PLACES

DISABLED = ("shell_tool", "unified_exec", "code_mode_host", "plugins", "hooks",
            "apps", "browser_use", "browser_use_external", "computer_use", "in_app_browser",
            "image_generation", "view_image", "tool_search", "multi_agent", "shell_snapshot")
QUESTIONS = {"": "A traveller has stopped to hear what is on your mind.",
             "What are you planning today?": "What are you planning today?"}
LOCAL = {"nell": ("river", "debris"), "iona": ("grain", "wetness"), "tom": ("stock", "flour", "debris")}
ACTIONS = {"continue": "keep to the usual routine", "deliver": "bring grain to the mill",
           "grind": "grind some grain", "survey": "check the river gauge",
           "visit": "call at the square", "portage": "carry grain on foot"}
PROMPT = (
    "This is a fictional dialogue writing test for an original game. Return only the "
    "required JSON. No tools, file access or searches. Write as the named villager "
    "of Weirfold in Aster Vale. The visitor has already been greeted. Give one short, "
    "concrete, natural first-person reply to the visitor, in English under 150 characters. "
    "Speak about the next thing you need to do, using a local detail. Do not recite stats. "
    "Choose a fitting permitted errand for yourself for the next 40 village minutes. "
    "If you choose one, the reply should describe your intent. Otherwise choose continue. "
    "Nothing you promise has happened yet. Do not invent a flood, a deal or a meeting.\n"
)


def facts(k, view):
    # Rebuild the text from static simulation definitions. Never forward a
    # serialized client packet, a prior answer, arbitrary words or save data.
    who = view["identity"]["id"]
    choices = view["permitted"]
    if (who not in LOCAL or view["place"] not in PLACES or
            not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", view["hour"]) or
            type(view["ford_closed"]) is not bool or type(choices) is not list or
            not choices or len(choices) != len(set(choices)) or
            not set(choices) <= ACTIONS.keys() & set(k.actions)):
        raise ValueError("Invalid fictional context")
    memory = view.get("earlier_memory", "")
    if memory not in k.stories:
        raise ValueError("Unknown observation")
    local = {key: view["local"][key] for key in LOCAL[who]}
    personal = {key: view["personal"][key] for key in ("met", "trust", "help")}
    weather = {key: view[key] for key in ("rain", "temperature_c")}
    for n in (*local.values(), *personal.values(), *weather.values(), view["age"]):
        if type(n) not in (int, float) or not -100 <= n <= 2147483647:
            raise ValueError("Unexpected fact")
    return dict(resident=k.profiles[who], age=view["age"], place=view["place"], time=view["hour"],
                weather=weather, earlier_memory=memory, personal=personal, local=local,
                ford_closed=view["ford_closed"], permitted={key: ACTIONS[key] for key in choices})


def parse_stream(raw, permitted):
    from providers import MAX_BODY, strict_object, check_choice
    if len(raw) > MAX_BODY:
        raise ValueError("Transcript too long")
    phase, reply = "before", None
    for line in raw.decode("utf-8").splitlines():
        obj = strict_object(line)
        kind = obj["type"]
        if kind == "thread.started" and phase == "before":
            phase = "created"
        elif kind == "turn.started" and phase == "created":
            phase = "active"
        elif kind in ("item.started", "item.completed") and phase == "active":
            item = obj["item"]
            if item["type"] not in ("reasoning", "agent_message"):
                raise ValueError("Tools and non-dialogue items are forbidden")
            if item["type"] == "agent_message" and kind == "item.completed":
                if reply is not None:
                    raise ValueError("Expected one line")
                reply = check_choice(strict_object(item["text"]), permitted)
        elif kind == "turn.completed" and phase == "active" and reply:
            phase = "done"
        else:
            raise ValueError("Unexpected CLI event")
    if phase != "done":
        raise ValueError("Incomplete turn")
    return reply


def event_summary(raw):
    """Only fixed event categories can leave the worker during a failed probe."""
    from providers import strict_object
    labels = {"thread.started": "thread", "turn.started": "turn", "turn.completed": "complete",
              "error": "error", "turn.failed": "failed", "warning": "warning"}
    categories = []
    for line in raw.splitlines()[:12]:
        try:
            event = strict_object(line)
            kind = event["type"]
            if kind in ("item.started", "item.completed"):
                item = event["item"]["type"]
                label = {"agent_message": "message", "reasoning": "reasoning"}.get(item, "forbidden-item")
            else:
                label = labels.get(kind, "unknown-event")
        except (ValueError, KeyError, TypeError, RecursionError):
            label = "invalid-event"
        categories.append(label)
    return " ".join(categories) or "empty"


class CliExit(ValueError):
    def __init__(self, code, raw):
        super().__init__(f"CLI exit {int(code)}. Events {event_summary(raw)}")


def command(path, schema):
    result = [str(path), "exec", "--ephemeral", "--ignore-user-config", "--json",
              "--color", "never", "--sandbox", "read-only", "--skip-git-repo-check",
              "--output-schema", str(schema), "-c", 'web_search="disabled"',
              "-c", 'model_reasoning_effort="low"', "-c", "mcp_servers={}",
              "--enable", "skip_host_skill_discovery"]
    for key in DISABLED:
        result.extend(("--disable", key))
    return [*result, "-"]


def run(path, schema, prompt, deadline=38):
    from providers import MAX_BODY
    # The binary is chosen by the local operator. Never look one up on a
    # game's PATH and never pass through cmd.exe, PowerShell or a shell.
    allowed = ("SYSTEMROOT", "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
               "TEMP", "TMP", "TMPDIR", "HOME", "LANG", "LC_ALL")
    env = {key: os.environ[key] for key in allowed if key in os.environ}
    if os.name == "nt":
        env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")
    else:
        env["PATH"] = os.defpath
    with tempfile.TemporaryDirectory(prefix="weirfold-") as work:
        file = Path(work) / "reply.json"
        file.write_text(json.dumps(schema), encoding="utf-8")
        with subprocess.Popen(command(path, file), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env=env, cwd=work, shell=False,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as worker:
            timer = Timer(deadline, worker.kill)
            timer.start()
            try:
                worker.stdin.write(prompt.encode("utf-8"))
                worker.stdin.close()
                result = worker.stdout.read(MAX_BODY + 1)
                if len(result) > MAX_BODY:
                    raise ValueError("Excessive output")
                code = worker.wait()
                if code:
                    raise CliExit(code, result)
                return result
            finally:
                timer.cancel()
                if worker.poll() is None:
                    worker.kill()
                timer.join()


class Codex:
    name, preset, questions = "codex", True, QUESTIONS

    def __init__(self, model):
        if model != "default":
            raise ValueError("This private preview uses the installed CLI's default model.")
        path = Path(os.environ.get("VALE_CODEX_BIN", ""))
        if (not path.is_absolute() or path.name != ("codex.exe" if os.name == "nt" else "codex")
                or (os.name == "nt" and path.drive.startswith("\\\\"))
                or not path.is_file() or not os.access(path, os.X_OK)):
            raise FileNotFoundError("Set VALE_CODEX_BIN on the server to a trusted native CLI.")
        self.binary = path
        self.kernel = Kernel()
        self.diagnostic = "No request"

    def request(self, observation, words):
        from providers import response_schema
        self.diagnostic = "Checking the village observation"
        guest = QUESTIONS[words]
        data = facts(self.kernel, observation)
        permitted = tuple(data["permitted"])
        prompt = PROMPT + json.dumps(dict(scene=data, visitor=guest), ensure_ascii=True)
        self.diagnostic = "Starting the restricted CLI or reading its output"
        try:
            raw = run(self.binary, response_schema(permitted), prompt)
        except CliExit as exc:
            self.diagnostic = str(exc)
            raise
        try:
            result = parse_stream(raw, permitted)
        except (ValueError, KeyError, TypeError, RecursionError):
            self.diagnostic = "Validating the reply. Events " + event_summary(raw)
            raise
        self.diagnostic = "Validating the action in the simulation"
        return result
