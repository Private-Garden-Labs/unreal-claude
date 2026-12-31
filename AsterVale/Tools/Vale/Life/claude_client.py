"""The Claude Code command line tool, one of the two voices behind the minds provider.

It answers one prompt in print mode under the player's own login, with every
tool, setting, hook, skill and saved session switched off. The direct API
adapter, which needs a key, is the separate Claude class in providers.py.
"""
import json
import re

from providers import check_choice, strict_object
from runner import LIMIT, CliFailure, Runner, ask, categorise

# Structured output takes a second turn. Allow one more for a corrected answer.
TURNS = 3


def command(path, model, system, schema):
    # --bare would skip the subscription login. The prompt itself goes to stdin,
    # so nothing a player typed ever appears in a process list.
    return [str(path), "--print", "--output-format", "json", "--model", model, "--tools", "",
            "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
            "--disable-slash-commands", "--system-prompt", system,
            "--json-schema", json.dumps(schema, separators=(",", ":"))]


def read_result(raw):
    """The structured answer of one successful run that used no tools."""
    if len(raw) > LIMIT:
        raise ValueError("Result too long")
    data = strict_object(raw.decode("utf-8"))
    if (data.get("type") != "result" or data.get("subtype") != "success" or data.get("is_error") is not False
            or type(data.get("num_turns")) is not int or not 1 <= data["num_turns"] <= TURNS):
        raise ValueError("Incomplete or unsuccessful run")
    usage = data.get("usage") or {}
    helpers = data.get("subagent_stats") or {}
    models = data.get("modelUsage") or {}
    if (data.get("permission_denials") or any((usage.get("server_tool_use") or {}).values())
            or helpers.get("spawned") or any(used.get("webSearchRequests") for used in models.values())):
        raise ValueError("Tools are forbidden")
    if type(data.get("structured_output")) is not dict:
        raise ValueError("Expected structured output")
    return data["structured_output"]


def parse_result(raw, permitted):
    return check_choice(read_result(raw), permitted)


def complaint(raw):
    """What a failed run says about itself, only for matching against fixed patterns."""
    try:
        data = strict_object(raw.decode("utf-8"))
        if not data.get("is_error"):
            return ""
        return f"{data.get('result')}\n{data.get('errors')}\nstatus {data.get('api_error_status')}"
    except (ValueError, RecursionError):
        return raw.decode("utf-8", "replace")


class ClaudeVoice:
    """The player's own Claude login. The prompt is the caller's responsibility."""
    label, login = "Claude", "claude auth login"

    def __init__(self, binary, model="haiku", runner=None):
        self.binary, self.model, self.runner = binary, model, runner or Runner()

    def speak(self, system, message, schema, deadline):
        # Claude Code replaces "@path" in a prompt with that file's contents, and
        # it needs no tool to do so. The message is JSON, so escape the sign. It
        # still reads as the same words.
        message = message.replace("@", "\\u0040")
        done = self.runner(lambda scratch: command(self.binary, self.model, system, schema), message, deadline)
        if done.code == 0:
            try:
                return read_result(done.out)
            except (ValueError, AttributeError, TypeError, RecursionError):
                pass
        raise CliFailure(categorise(complaint(done.out) + "\n" + done.err.decode("utf-8", "replace")))

    def signed_in(self):
        """True, False or None when the tool cannot say. Not a model call."""
        # An older release would read "auth status" as a prompt, so ask for help first.
        guide = ask(self.runner, self.binary, "auth", "--help")
        if not guide or guide.code or not re.search(rb"claude auth\b", guide.out) or b"status" not in guide.out:
            return None
        answer = ask(self.runner, self.binary, "auth", "status")
        if answer is None:
            return None
        said = re.search(rb'"loggedIn"\s*:\s*(true|false)', answer.out)
        return said.group(1) == b"true" if said else answer.code == 0
