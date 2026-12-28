"""Verify one fixed question at Nell's riverbank. Never use an ordinary player link.

Start this script before Review.ps1. Select the local fixture or explicitly
opt into one authorized provider request. Use a fresh tag for each attempt.
After both processes finish, --check compares the Slate answer and capture
to the committed test row without connecting or invoking a provider.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from bell import require
from build_kernel import PROJECT, SAVED
from check_workers import canvas
from model import Kernel
from providers import check_choice, configured
from serve import Local

QUESTION = "What are you planning today?"
LINK = "ValeAnswerProbe.link"
EPOCH = 1800000000
FILES = SAVED / "Answers"


class Fixture:
    """No credentials, subprocess or model. Deliberately identifiable in the receipt."""
    name = "fixture"

    def request(self, observation, words):
        require(words == QUESTION and observation["identity"]["name"] == "Nell Reed", "Unexpected fixture")
        return check_choice({"action": "survey", "line": "I’ll read the brass marks again before the carts cross."},
                            observation["permitted"])


class Interview(Authority):
    """Fresh disposable world, one resident, one exact preset, at most one attempt."""
    def __init__(self, path, provider):
        if path.exists() or provider is None:
            raise ValueError("A fresh database and a configured answer source are required")
        super().__init__(path, provider, budget=1, clock=lambda: EPOCH)
        self.ticket = None
        self.finished = False
        self.polls = 0
        # The approved demonstration stores only a validated response to
        # this fixed question. Ordinary Authority never records any dialogue.
        self.db.execute("""CREATE TABLE demonstration(
            token TEXT PRIMARY KEY REFERENCES encounters(token), response TEXT NOT NULL, polls INTEGER NOT NULL)""")

    def handle(self, request):
        self.validate(request)
        kind, token = request["kind"], request["id"]
        if kind == "greet":
            if (self.ticket is not None or request["person"] != "nell" or
                    request.get("intent") != "talk" or request["reason"] is not True or
                    request["words"] != QUESTION):
                raise ValueError("Only one preset conversation is permitted")
        elif kind == "watch" and token != self.ticket:
            raise ValueError("Unknown meeting")
        result = super().handle(request)
        if kind == "greet":
            self.ticket = token
        if kind == "watch" and not self.finished:
            self.polls += 1
            if not result["pending"]:
                with self.transaction():
                    status, action = self.db.execute(
                        "SELECT status,action FROM encounters WHERE token=?", (token,)).fetchone()
                    if status == "accepted":
                        line = result["line"]
                        permissions = self.kernel.observe(self.kernel.defaults.copy(), "nell")["permitted"]
                        check_choice({"line": line, "action": action}, permissions)
                        self.db.execute("INSERT INTO demonstration VALUES(?,?,?)", (token, line, self.polls))
                self.finished = True
        return result


@contextmanager
def permit(saved, server):
    saved.mkdir(parents=True, exist_ok=True)
    target = saved / LINK
    data = json.dumps(dict(version=server.authority.kernel.version, world=server.authority.guid,
                           port=server.server_port, token=server.token, intent=True,
                           probe=True, reasoning=True, preset=True))
    # Never overwrite an active or stale session, including another review.
    with target.open("x", encoding="utf-8") as handle:
        handle.write(data)
    try:
        yield
    finally:
        if target.is_file() and target.read_text(encoding="utf-8") == data:
            target.unlink()


def receipt(path):
    """Replay the actual proposal at the actual meeting from a cold SQLite connection."""
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        provider = db.execute("SELECT provider FROM attempts").fetchall()
        require(provider in ([("codex",)], [("fixture",)]), "Expected one budgeted attempt")
        rows = db.execute("""SELECT person,meeting,status,action,response,polls
                             FROM encounters LEFT JOIN demonstration USING(token)""").fetchall()
        require(len(rows) == 1, "Expected one encounter")
        person, meeting, status, action, line, polls = rows[0]
        require(person == "nell" and status == "accepted" and line and polls > 0,
                "No accepted answer. Nell's normal local greeting remains available.")
        version, data = db.execute("SELECT version,state FROM world WHERE slot=1").fetchone()
        history = db.execute("SELECT * FROM history ORDER BY id").fetchall()
    finally:
        db.close()

    kernel = Kernel()
    state = kernel.defaults.copy()
    greeting, met = kernel.apply(state, person="nell", question=True)
    require(line != greeting and state["nell.meeting"] == meeting, "Answer did not match the greeting")
    check_choice({"line": line, "action": action}, kernel.observe(state, person)["permitted"])
    outcome, events = kernel.apply(state, person=person, proposal=action, meeting=meeting)
    require(outcome != "rejected" and history == met + events and
            kernel.restore(version, json.loads(data), history) == state, "Action or meeting did not survive reopen")
    # Match the diagnostic checksum in ValeCheck. No bearer or player
    # input is written to the game log.
    return dict(provider=provider[0][0], action=action, polls=polls,
                sha1=hashlib.sha1(line.encode("utf-8"), usedforsecurity=False).hexdigest())


def run(path, saved, provider, timeout):
    world = Interview(path, provider)
    try:
        with Local(world) as server, permit(saved, server):
            print(f"Ready for -ValeAI -ValeAnswerCheck ({provider.name})", flush=True)
            server.timeout = .25
            deadline = time.monotonic() + timeout
            while not world.finished:
                if time.monotonic() >= deadline or path.with_suffix(".stop").exists():
                    raise TimeoutError("No complete question and reply before the probe deadline")
                server.handle_request()
    finally:
        world.close()
    return receipt(path)


def compare(path, review):
    proof = receipt(path)
    metadata = json.loads((review / "Run.json").read_text(encoding="utf-8-sig"))
    require(set(metadata["tests"]) == {"-ValeAI", "-ValeAnswerCheck"}, "Unexpected launch flags")
    log = (review / "Game.log").read_text(encoding="utf-8-sig", errors="replace")
    require("VALE_RUN PASS" in log and "VALE_RUN FAIL" not in log and
            not re.search(r"VALE_CHECK \S+ FAIL", log), "Gameplay checks did not pass")
    marks = re.findall(r"VALE_ANSWER nell sha1 ([A-Fa-f0-9]{40}) wait ([0-9.]+) seconds", log)
    require(len(marks) == 1 and marks[0][0].lower() == proof["sha1"],
            "The committed answer differed from the displayed line")
    markers = ["VALE_CHECK Answer" + key + " PASS"
               for key in ("Link", "Approach", "InReach", "Pending", "Visible")]
    markers += ["VALE_ANSWER nell", "VALE_SHOT Vale_Answer character", "VALE_CHECK AnswerClosed PASS",
                "VALE_RUN PASS"]
    last = -1
    for marker in markers:
        require(log.count(marker) == 1 and log.index(marker) > last, "Missing or out-of-order " + marker)
        last = log.index(marker)
    captures = list(review.rglob("Vale_Answer.png"))
    require(len(captures) == 1, "Expected one visible reply")
    dims, digest = canvas(captures[0].read_bytes())
    pending = list(review.rglob("Vale_AnswerPending.png"))
    if pending:
        require(len(pending) == 1 and canvas(pending[0].read_bytes())[1] != digest, "Repeated answer image")
    require(bool(pending) == ("VALE_SHOT Vale_AnswerPending" in log), "Missing waiting capture")
    print(f"{proof['provider']} PASS. {metadata['backend']}, {dims}, {proof['polls']} polls, "
          f"{marks[0][1]} seconds, action {proof['action']}. The displayed answer matches SQLite.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="Unique, single-use Review.ps1 -Label")
    parser.add_argument("--saved", type=Path, help="Review-only Saved directory")
    parser.add_argument("--timeout", type=int, default=360)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true", help="Local stand-in with a known survey")
    mode.add_argument("--live-codex", action="store_true", help="Authorize one Codex attempt with synthetic data")
    mode.add_argument("--check", action="store_true", help="Offline check after the game exits")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", args.tag):
        parser.error("Choose a short review label")
    path = FILES / args.tag / "Answer.sqlite3"
    review = PROJECT / "Saved" / "Vale" / "Review" / args.tag
    if args.check:
        compare(path, review)
        return
    if not args.saved or not 30 <= args.timeout <= 900:
        parser.error("Supply --saved and a timeout of 30 to 900 seconds")
    preview = PROJECT.parent / "Builds" / "Preview" / "RuralAustralia" / "Saved"
    if args.saved.resolve() not in (preview.resolve(), (review / "Saved").resolve()):
        parser.error("Choose the staged preview or this label's private editor directory")
    if path.parent.exists() or (review / "Game.log").exists():
        parser.error("Use a fresh label for the isolated interview")
    provider = configured("codex", "default") if args.live_codex else Fixture()
    if not provider:
        raise SystemExit("Provider unavailable. No link created. The game can still run locally.")
    path.parent.mkdir(parents=True, exist_ok=False)
    try:
        proof = run(path, args.saved, provider, args.timeout)
    except (ValueError, AssertionError):
        if args.live_codex:
            print(f"Provider check stopped at this step — {provider.diagnostic}", flush=True)
        raise
    print(f"{proof['provider']} answer committed, action {proof['action']}. Verify with --check after gameplay.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, AssertionError, ValueError, KeyError) as err:
        raise SystemExit(f"Answer review incomplete. {err}") from None
