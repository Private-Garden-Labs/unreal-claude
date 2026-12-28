"""SQLite authority for one Weirfold save and its single local visitor."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import re
import sqlite3
import threading
import time
import uuid

from model import AWAY_LIMIT, Kernel
from providers import Reasoner, plain

DDL = """
CREATE TABLE IF NOT EXISTS world (
    slot INTEGER PRIMARY KEY CHECK(slot=1), guid TEXT UNIQUE, version INTEGER,
    updated INTEGER, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY, second INTEGER, kind INTEGER, actor INTEGER,
    other INTEGER, cause INTEGER, amount INTEGER);
CREATE TABLE IF NOT EXISTS encounters (
    token TEXT PRIMARY KEY, person TEXT NOT NULL, meeting INTEGER REFERENCES history(id),
    status TEXT NOT NULL, action TEXT);
CREATE TABLE IF NOT EXISTS attempts (utc INTEGER NOT NULL, provider TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_time ON attempts(utc);
"""


class Authority:
    def __init__(self, path, provider=None, budget=12, clock=time.time, seed=None):
        self.kernel = Kernel()
        self.lock = threading.Lock()
        self.clock = clock
        self.budget = budget
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=1)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(DDL)
        try:
            with self.transaction():
                state = self.kernel.defaults.copy()
                if seed is not None:
                    state["seed"] = seed
                self.kernel.apply(state)  # Reject invalid seeds before creating a world.
                self.db.execute("INSERT OR IGNORE INTO world VALUES(1,?,?,?,?)",
                                (uuid.uuid4().hex, self.kernel.version, self.now(), json.dumps(state)))
                self.guid, version, data = self.db.execute(
                    "SELECT guid, version, state FROM world WHERE slot=1").fetchone()
                rows = self.db.execute("SELECT * FROM history ORDER BY id DESC LIMIT 32").fetchall()[::-1]
                restored = self.kernel.restore(version, json.loads(data), rows)
                if seed is not None and seed != restored["seed"]:
                    raise ValueError("Existing world has another seed. Choose a separate database.")
                if version != self.kernel.version:
                    self.migrate(version, restored)
                self.advance()
                self.db.execute("UPDATE encounters SET status='interrupted' WHERE status='queued'")
        except BaseException:
            self.db.close()
            raise
        self.waiting = set()
        self.answers = OrderedDict()
        self.reasoner = Reasoner(provider, self.reserve) if provider else None
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="weirfold")

    def migrate(self, version, state):
        """Archive the old row and replace it atomically, retaining the event log and world ID."""
        # The authority also retains old events beyond the recent game window.
        self.kernel.archive(version, state, self.db.execute("SELECT * FROM history ORDER BY id"))
        self.db.execute("""CREATE TABLE IF NOT EXISTS checkpoints(
            version INTEGER PRIMARY KEY, guid TEXT, updated INTEGER, state TEXT NOT NULL)""")
        self.db.execute("INSERT INTO checkpoints SELECT version,guid,updated,state FROM world WHERE slot=1")
        self.db.execute("UPDATE world SET version=?,state=? WHERE slot=1",
                        (self.kernel.version, json.dumps(state, separators=(",", ":"))))

    def now(self):
        return int(self.clock())

    @contextmanager
    def transaction(self):
        # The HTTP thread and the optional provider worker serialize mutations.
        # Neither holds this lock while waiting for the external service.
        # Publish in-memory replies and queue reservations only after SQLite
        # commits, while observers are still excluded by the same world lock.
        with self.lock:
            after_commit = []
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                yield after_commit
            for publish in after_commit:
                publish()

    def close(self):
        self.worker.shutdown(wait=True)
        self.db.close()

    def reserve(self, provider):
        with self.transaction():
            now = self.now()
            day, minute = self.db.execute(
                "SELECT COUNT(*), COALESCE(SUM(utc>?),0) FROM attempts WHERE utc>?",
                (now - 60, now - 86400)).fetchone()
            if day >= self.budget or minute >= 4:
                return False
            self.db.execute("INSERT INTO attempts VALUES(?,?)", (now, provider))
            return True

    def persist(self, state, events, now=None):
        self.db.executemany("INSERT INTO history VALUES(?,?,?,?,?,?,?)", events)
        self.db.execute("UPDATE world SET state=?, updated=COALESCE(?,updated) WHERE slot=1",
                        (json.dumps(state, separators=(",", ":")), now))

    def advance(self):
        last, data = self.db.execute("SELECT updated,state FROM world WHERE slot=1").fetchone()
        state = json.loads(data)
        now = max(last, self.now())
        _, history = self.kernel.apply(state, elapsed=min(now - last, AWAY_LIMIT))
        if now != last:
            self.persist(state, history, now)
        return state

    def validate(self, request):
        if type(request) is not dict:
            raise ValueError("Bad command")
        required = {"kind", "world", "id", "version"}
        kind, token = request.get("kind"), request.get("id")
        if (kind not in ("sync", "greet", "watch") or type(token) is not str
                or type(request.get("version")) is not int or request["version"] != self.kernel.version
                or request.get("world") != self.guid):
            raise ValueError("Bad envelope")
        if kind == "sync":
            if token:
                raise ValueError("Unexpected token")
        elif not re.fullmatch(r"[a-f0-9]{32}", token):
            raise ValueError("Bad encounter token")
        if kind == "greet":
            required.update(("person", "reason", "words"))
            if (request.get("person") not in self.kernel.ids or type(request.get("reason")) is not bool
                    or not plain(request.get("words"), 240)
                    or (not request["reason"] and request["words"])):
                raise ValueError("Bad greeting")
            # Unmarked callers retain the original one-button exchange.
            # A modern replay must carry the decision made at first contact.
            if "intent" in request:
                required.add("intent")
                intent, person = request["intent"], request["person"]
                if intent == "protect":
                    required.add("trip")
                    if (person != "nell" or request["words"] or request["reason"] or
                            type(request.get("trip")) is not int or
                            not 1 <= request["trip"] <= self.kernel.bounds["fen.trip"][1]):
                        raise ValueError("Invalid wetland visit")
                elif intent != "talk" and (request["words"] or
                        (intent, person) not in (("take", "iona"), ("leave", "tom"))):
                    raise ValueError("Bad handoff")
        if request.keys() != required:
            raise ValueError("Unexpected command fields")

    def handle(self, request):
        self.validate(request)
        kind, token = request["kind"], request["id"]
        job = None
        line = ""
        with self.transaction() as after_commit:
            state = self.advance()
            if kind == "greet":
                person = request["person"]
                existing = self.db.execute("SELECT person FROM encounters WHERE token=?", (token,)).fetchone()
                if existing and existing[0] != person:
                    raise ValueError("Encounter belongs to another person")
                if not existing:
                    ask = request["reason"] and self.reasoner is not None and len(self.waiting) < 4
                    memory = state[person + ".memory"]
                    # Check again under the same world lock that persists the
                    # events. The offer may have changed since local preview.
                    question = bool(request["words"]) or request.get("intent") == "talk"
                    trip = request.get("trip", 0)
                    line, events = self.kernel.apply(state, person=person, question=question, protect=trip)
                    # Handovers are an exchange of goods. Leave the local
                    # miller's decision and budget for the separate question.
                    if ask and self.reasoner.provider.name == "miller":
                        ask = (person == "tom" and question and not trip and
                               request["words"] == "What are you planning today?")
                    if trip:
                        if events:
                            self.persist(state, events)
                        # Never schedule hosted dialogue or a proposal for a marker.
                        ask, meeting, status = False, None, "refuge" if events else "closed"
                    elif question and not events:
                        ask, meeting, status = False, None, "handoff"
                    else:
                        self.persist(state, events)
                        meeting = state[person + ".meeting"]
                        status = "queued" if ask else "local"
                    self.db.execute("INSERT INTO encounters VALUES(?,?,?,?,NULL)",
                                    (token, person, meeting, status))
                    if ask:
                        view = self.kernel.observe(state, person)
                        view["earlier_memory"] = self.kernel.stories[memory]
                        view["already_said"] = line
                        job = (token, person, meeting, view, request["words"])
                        after_commit.append(lambda: self.waiting.add(token))
            elif kind == "watch":
                response = self.answers.get(token)
                if response and time.monotonic() - response[0] <= 90:
                    line = response[1]
            events = self.db.execute("SELECT * FROM history ORDER BY id DESC LIMIT 32").fetchall()
            result = {"version": self.kernel.version, "world": self.guid, "id": token, "state": state,
                      "events": events[::-1], "pending": job is not None or token in self.waiting, "line": line}
        if job:
            self.worker.submit(self.resolve, *job)
        return result

    def remember(self, token, line):
        self.answers[token] = (time.monotonic(), line)
        if len(self.answers) > 64:
            self.answers.popitem(last=False)

    def resolve(self, token, person, meeting, view, words):
        # Only the meeting token and the outcome enter SQLite. Plaintext dialogue
        # and requests stay in the worker and its short-lived in-memory cache.
        try:
            with self.transaction():
                state = self.advance()
                fresh = state[person + ".meeting"] == meeting and state["second"] - state[person + ".last"] <= 60
            choice = self.reasoner.ask(view, words) if fresh else None
        except Exception:
            # Don't leak keys, upstream response bodies, prompts or transport details.
            choice = None
        try:
            with self.transaction() as after_commit:
                status, action = "fallback", None
                if choice:
                    line, suggested = choice
                    state = self.advance()
                    outcome, events = self.kernel.apply(
                        state, person=person, proposal=suggested, meeting=meeting)
                    if outcome != "rejected":
                        self.persist(state, events)
                        action, status = suggested, "accepted"
                        after_commit.append(lambda: self.remember(token, line))
                    else:
                        status = "rejected"
                self.db.execute("UPDATE encounters SET status=?, action=? WHERE token=?",
                                (status, action, token))
        finally:
            with self.lock:
                self.waiting.discard(token)
