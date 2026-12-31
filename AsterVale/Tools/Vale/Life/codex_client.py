"""The Codex command line tool, for two providers.

Codex is the private developer workstation. It needs an explicit binary, sends
one of two preset questions and never typed dialogue. CodexVoice is one of the
two voices behind the minds provider, which writes its own prompt. The game
knows only the authority's session token. The CLI owns its own login. Its
arguments, output schema and event stream are all restricted here.
"""
import json
import os
from pathlib import Path
import re

from model import Kernel, PLACES
from runner import DEADLINE, CliFailure, Runner, ask, categorise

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


def read_stream(raw):
    """The single answer of one complete turn that used no tools."""
    from providers import MAX_BODY, strict_object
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
        elif kind == "item.completed" and phase in ("created", "active") and obj["item"]["type"] == "error":
            pass  # A notice about features or settings. Its text is never read.
        elif kind in ("item.started", "item.completed") and phase == "active":
            item = obj["item"]
            if item["type"] not in ("reasoning", "agent_message"):
                raise ValueError("Tools and non-dialogue items are forbidden")
            if item["type"] == "agent_message" and kind == "item.completed":
                if reply is not None:
                    raise ValueError("Expected one line")
                reply = strict_object(item["text"])
        elif kind == "turn.completed" and phase == "active" and reply:
            phase = "done"
        else:
            raise ValueError("Unexpected CLI event")
    if phase != "done":
        raise ValueError("Incomplete turn")
    return reply


def parse_stream(raw, permitted):
    from providers import check_choice
    return check_choice(read_stream(raw), permitted)


def complaints(raw):
    """Text of the failure events, only for matching against fixed patterns."""
    from providers import strict_object
    found = []
    for line in raw.splitlines():
        try:
            event = strict_object(line)
            if event["type"] in ("error", "turn.failed"):
                found.append(json.dumps(event))
        except (ValueError, KeyError, TypeError, RecursionError):
            pass
    return "\n".join(found)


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
                label = {"agent_message": "message", "reasoning": "reasoning",
                         "error": "notice"}.get(item, "forbidden-item")
            else:
                label = labels.get(kind, "unknown-event")
        except (ValueError, KeyError, TypeError, RecursionError):
            label = "invalid-event"
        categories.append(label)
    return " ".join(categories) or "empty"


class CliExit(CliFailure):
    def __init__(self, code, raw, notes=b""):
        super().__init__(categorise(complaints(raw) + "\n" + notes.decode("utf-8", "replace")),
                         f"CLI exit {int(code)}. Events {event_summary(raw)}")


def command(path, schema, model=""):
    result = [str(path), "exec", "--ephemeral", "--ignore-user-config", "--json",
              "--color", "never", "--sandbox", "read-only", "--skip-git-repo-check",
              "--output-schema", str(schema), "-c", 'web_search="disabled"',
              "-c", 'model_reasoning_effort="low"', "-c", "mcp_servers={}",
              "--enable", "skip_host_skill_discovery"]
    for key in DISABLED:
        result.extend(("--disable", key))
    if model:
        result.extend(("--model", model))
    return [*result, "-"]


def run(path, schema, prompt, deadline=DEADLINE, model="", runner=None):
    # The binary is chosen by the local operator. Never look one up on a
    # game's PATH and never pass through cmd.exe, PowerShell or a shell.
    done = (runner or Runner())(lambda scratch: command(path, scratch / "reply.json", model), prompt, deadline,
                                {"reply.json": json.dumps(schema)})
    if done.code:
        raise CliExit(done.code, done.out, done.err)
    return done.out


class CodexVoice:
    """The player's own Codex login. The prompt is the caller's responsibility."""
    label, login = "Codex", "codex login"

    def __init__(self, binary, model="", runner=None):
        self.binary, self.model, self.runner = binary, model, runner or Runner()

    def speak(self, system, message, schema, deadline):
        raw = run(self.binary, schema, system + "\n\n" + message, deadline, self.model, self.runner)
        try:
            return read_stream(raw)
        except (ValueError, KeyError, TypeError, RecursionError):
            raise CliFailure(categorise(complaints(raw)), "Events " + event_summary(raw)) from None

    def signed_in(self):
        """True, False or None when the tool cannot say. Not a model call."""
        answer = ask(self.runner, self.binary, "login", "status")
        if answer is None:
            return None
        return True if answer.code == 0 else False if categorise(answer.out + answer.err) == "signin" else None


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
        self.runner = Runner()
        self.kernel = Kernel()
        self.diagnostic = "No request"

    def stop(self):
        self.runner.stop()

    def request(self, observation, words):
        from providers import response_schema
        self.diagnostic = "Checking the village observation"
        guest = QUESTIONS[words]
        data = facts(self.kernel, observation)
        permitted = tuple(data["permitted"])
        prompt = PROMPT + json.dumps(dict(scene=data, visitor=guest), ensure_ascii=True)
        self.diagnostic = "Starting the restricted CLI or reading its output"
        try:
            raw = run(self.binary, response_schema(permitted), prompt, runner=self.runner)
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
