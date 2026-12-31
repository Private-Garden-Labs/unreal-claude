"""SQLite authority for one Weirfold save and its single local visitor."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
import re
import sqlite3
import threading
import time
import uuid

from minds import VISITOR, Quiet, everyone, memory, portrait, turn, visit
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
# Only the minds provider keeps words, because its residents remember them.
# An exchange is what somebody else said and what this person said next.
MEMORY = """
CREATE TABLE IF NOT EXISTS recollections (
    id INTEGER PRIMARY KEY, person TEXT NOT NULL, day INTEGER NOT NULL, minute INTEGER NOT NULL,
    other TEXT NOT NULL, heard TEXT NOT NULL, said TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_person ON recollections(person, id);
"""
REMEMBERED = 12
KEPT = 3600     # seconds an answer waits to be collected. The game stops asking while it is paused
NOTHING = {"status": "idle", "voice": "", "action": "", "talk": ()}


class Authority:
    def __init__(self, path, provider=None, budget=None, clock=time.time, seed=None):
        self.kernel = Kernel()
        self.lock = threading.Lock()
        self.clock = clock
        self.minds = provider if getattr(provider, "name", "") == "minds" else None
        self.budget = budget if budget is not None else 160 if self.minds else 12
        self.pace = 12 if self.minds else 4
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=1)
        if self.minds and os.name == "posix" and os.path.isfile(path):
            os.chmod(path, 0o600)   # What was said stays with this account. The WAL files copy the mode.
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(DDL + (MEMORY + "PRAGMA secure_delete=ON;" if self.minds else ""))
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
        self.progress = OrderedDict()   # token: the minds object a poll returns
        self.gossiping = None           # token of the one overheard exchange
        self.reasoner = Reasoner(provider, self.reserve) if provider else None
        # An overheard exchange queues one turn at a time. With a second thread
        # a visitor's question never waits for more than the turn being spoken.
        self.worker = ThreadPoolExecutor(max_workers=2 if self.minds else 1, thread_name_prefix="weirfold")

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
        # A command line tool runs in its own session and never sees Ctrl+C.
        stop = getattr(self.reasoner.provider, "stop", None) if self.reasoner else None
        if stop:
            stop()
        self.worker.shutdown(wait=True, cancel_futures=bool(stop))
        self.db.close()

    def reserve(self, provider):
        return not self.spend(provider)

    def spend(self, provider, ambient=False):
        """Reserve one attempt, or say in a status word why there is none.

        Residents talking among themselves leave a quarter of the day and a
        third of the minute for the visitor.
        """
        budget, pace = self.budget, self.pace
        if ambient:
            budget, pace = budget * 3 // 4, pace * 2 // 3
        with self.transaction():
            now = self.now()
            day, minute = self.db.execute(
                "SELECT COUNT(*), COALESCE(SUM(utc>?),0) FROM attempts WHERE utc>?",
                (now - 60, now - 86400)).fetchone()
            if day >= budget:
                return "budget"
            if minute >= pace:
                return "busy"
            self.db.execute("INSERT INTO attempts VALUES(?,?)", (now, provider))
            return ""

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
        kinds = ("sync", "greet", "watch") + (("chat", "overhear") if self.minds else ())
        if (kind not in kinds or type(token) is not str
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
        elif kind == "chat":
            required.update(("person", "words"))
            if (request.get("person") not in tuple(self.kernel.neighbours)
                    or not plain(request.get("words"), 240)):
                raise ValueError("Bad conversation")
        elif kind == "overhear":
            required.add("people")
            people, known = request.get("people"), tuple(everyone(self.kernel))
            if (type(people) is not list or len(people) != 2 or people[0] == people[1]
                    or any(person not in known for person in people)):
                raise ValueError("Bad company")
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
                    ask = request["reason"] and self.reasoner is not None and not self.crowded()
                    news = state[person + ".memory"]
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
                        # An offer of grain is still open. A mind may answer all
                        # the same, but only in words: nothing here is settled.
                        aside = bool(ask and self.minds and request["words"])
                        ask, meeting, status = False, None, "queued" if aside else "handoff"
                        if aside:
                            job = (self.chat, token, person, request["words"])
                            after_commit.append(lambda: self.begin(token, person))
                    else:
                        self.persist(state, events)
                        meeting = state[person + ".meeting"]
                        status = "queued" if ask else "local"
                    self.db.execute("INSERT INTO encounters VALUES(?,?,?,?,NULL)",
                                    (token, person, meeting, status))
                    if ask:
                        view = self.kernel.observe(state, person)
                        view["earlier_memory"] = self.kernel.stories[news]
                        # A mind answers the question itself, not the local line.
                        view["already_said"] = "" if self.minds and request["words"] else line
                        if self.minds:
                            view = self.recall(state, person, view=view)
                        job = (self.resolve, token, person, meeting, view, request["words"])
                        after_commit.append(lambda: self.begin(token, person))
                    elif self.minds and request["reason"] and status == "local":
                        after_commit.append(lambda: self.report(token, status="busy"))
            elif kind in ("chat", "overhear"):
                job = self.converse(request, after_commit)
            if kind in ("watch", "chat", "overhear"):
                response = self.answers.get(token)
                if response and time.monotonic() - response[0] <= KEPT:
                    line = response[1]
            events = self.db.execute("SELECT * FROM history ORDER BY id DESC LIMIT 32").fetchall()
            result = {"version": self.kernel.version, "world": self.guid, "id": token, "state": state,
                      "events": events[::-1], "pending": job is not None or token in self.waiting, "line": line}
            if self.minds:
                after_commit.append(lambda: result.update(minds=self.shown(token)))
        if job:
            self.worker.submit(*job)
        return result

    def remember(self, token, line):
        self.answers[token] = (time.monotonic(), line)
        if len(self.answers) > 64:
            self.answers.popitem(last=False)

    # The next five run under the world lock, after a commit or in a finally.

    def crowded(self):
        """Four people may wait for an answer. An overheard exchange takes no place."""
        return len(self.waiting - {self.gossiping}) >= 4

    def report(self, token, **news):
        """Update what a poll may learn about this token."""
        self.progress[token] = {**self.progress.get(token, NOTHING), **news, "at": time.monotonic()}
        if len(self.progress) > 64:
            self.progress.popitem(last=False)

    def shown(self, token):
        entry = self.progress.get(token)
        if not entry or (token not in self.waiting and time.monotonic() - entry["at"] > KEPT):
            entry = NOTHING
        return {key: list(entry[key]) if key == "talk" else entry[key] for key in NOTHING}

    def begin(self, token, person):
        self.waiting.add(token)
        if self.minds:
            self.report(token, status="thinking", voice=self.minds.voice_for(person))

    def finish(self, token, **news):
        self.waiting.discard(token)
        if self.gossiping == token:
            self.gossiping = None
        if self.minds:
            self.report(token, **news)

    def heading(self, token):
        """Tell the next poll which tool is really answering."""
        def show(label):
            with self.lock:
                self.report(token, voice=label)
        return show

    def resolve(self, token, person, meeting, view, words):
        # Only the meeting token and the outcome enter SQLite. Plaintext dialogue
        # and requests stay in the worker and its short-lived in-memory cache.
        # The minds provider alone also writes the exchange to recollections.
        choice, news = None, {"status": "failed"}
        try:
            with self.transaction():
                state = self.advance()
                fresh = state[person + ".meeting"] == meeting and state["second"] - state[person + ".last"] <= 60
            # A visitor may press E again while a mind is thinking. Its words are
            # still an answer. The kernel refuses the errand below.
            if not fresh and not self.minds:
                news = {"status": "idle"}
            elif self.minds:
                said = self.minds.speak(person, visit(*view, words), self.spend, self.heading(token))
                choice, news = (said.line, said.action), {"status": "spoken", "voice": said.voice}
            else:
                choice = self.reasoner.ask(view, words)
        except Quiet as quiet:
            news = {"status": quiet.category, "voice": quiet.voice}
        except Exception:
            # Don't leak keys, upstream response bodies, prompts or transport details.
            choice = None
        accepted = False
        try:
            with self.transaction() as after_commit:
                status, action = "fallback", None
                if choice:
                    line, suggested = choice
                    state = self.advance()
                    outcome, events = self.kernel.apply(
                        state, person=person, proposal=suggested, meeting=meeting)
                    kept = outcome != "rejected"
                    if kept or self.minds:
                        self.persist(state, events)
                        action, status = suggested if kept else "continue", "accepted"
                        if self.minds:
                            self.recollect(state, person, VISITOR, words, line)
                        after_commit.append(lambda: self.remember(token, line))
                    else:
                        status = "rejected"
                self.db.execute("UPDATE encounters SET status=?, action=? WHERE token=?",
                                (status, action, token))
            accepted = status == "accepted"
        finally:
            with self.lock:
                self.finish(token, **(news if accepted or not choice else {"status": "failed"}))

    # Conversations that only the minds provider can hold. The kernel's clock
    # moves on as it does for any request. Nothing else in the world changes.

    def recollect(self, state, person, other, heard, said):
        """Keep one exchange and let the oldest go. Returns its row."""
        now = self.kernel.scene(state)
        row = self.db.execute("INSERT INTO recollections(person,day,minute,other,heard,said) VALUES(?,?,?,?,?,?)",
                              (person, now["day"], now["minute"], other, heard, said)).lastrowid
        self.db.execute("""DELETE FROM recollections WHERE person=? AND id NOT IN
            (SELECT id FROM recollections WHERE person=? ORDER BY id DESC LIMIT ?)""", (person, person, REMEMBERED))
        return row

    def recall(self, state, person, view=None, visiting=True, without=()):
        """A readable scene, what this person remembers and what they have just said."""
        rows = self.db.execute("SELECT id,day,minute,other,heard,said FROM recollections WHERE person=? ORDER BY id",
                               (person,)).fetchall()
        today = self.kernel.scene(state)["day"]
        return (portrait(self.kernel, state, person, view, visiting),
                [memory(self.minds.names, today, row[1:]) for row in rows if row[0] not in without],
                (view or {}).get("already_said", ""))

    def forget(self):
        """Empty the residents' memories, including what SQLite would leave in its files."""
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='recollections'").fetchone():
            self.db.execute("PRAGMA secure_delete=ON")
            with self.transaction():
                self.db.execute("DELETE FROM recollections")
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()

    def converse(self, request, after_commit):
        """Accept a chat or an overheard exchange once. Return its first job."""
        token, chat = request["id"], request["kind"] == "chat"
        people = [request["person"]] if chat else request["people"]
        label = ",".join(people)
        existing = self.db.execute("SELECT person FROM encounters WHERE token=?", (token,)).fetchone()
        if existing:
            if existing[0] != label:
                raise ValueError("Encounter belongs to other people")
            return None
        busy = self.crowded() if chat else self.gossiping is not None
        self.db.execute("INSERT INTO encounters VALUES(?,?,NULL,?,NULL)", (token, label, "busy" if busy else "queued"))
        if busy:
            after_commit.append(lambda: self.report(token, status="busy"))
            return None
        after_commit.append(lambda: self.begin(token, people[0]))
        if chat:
            return self.chat, token, people[0], request["words"]
        after_commit.append(lambda: setattr(self, "gossiping", token))
        # Settle the length now, so that the last speaker knows to close.
        return self.gossip, token, people, 3 + int(token, 16) % 2, [], {}, []

    def beside(self, state, person):
        """What somebody sees while they talk outside a kernel meeting."""
        if person not in self.kernel.ids:
            return self.kernel.observe_neighbour(state, person)
        # Only reached while a sack is on offer. The kernel settles that when
        # the visitor picks it up or sets it down, never through a reply.
        view = self.kernel.observe(state, person)
        view["local"]["offer"] = True
        return {**view, "permitted": ["continue"]}

    def chat(self, token, person, words):
        news, line = {"status": "failed"}, ""
        try:
            with self.transaction():
                state = self.advance()
                scene = self.recall(state, person, view=self.beside(state, person))
            said = self.minds.speak(person, visit(*scene, words), self.spend, self.heading(token))
            with self.transaction():
                state = self.advance()
                # The weather or the hour may have changed while they thought.
                still = self.beside(state, person)["permitted"]
                wish = said.action if said.action != "continue" and said.action in still else ""
                self.recollect(state, person, VISITOR, words, said.line)
            news, line = {"status": "spoken", "voice": said.voice, "action": wish}, said.line
        except Quiet as quiet:
            news = {"status": quiet.category, "voice": quiet.voice}
        except Exception:
            pass  # As in resolve, no detail of the call may travel further.
        self.settle(token, news, line)

    def gossip(self, token, people, length, talk, waiting, rows):
        """One turn. waiting holds the memory of a line its listener has not answered."""
        speaker, listener = people[len(talk) % 2], people[1 - len(talk) % 2]
        news, more = {"status": "failed"}, False
        try:
            with self.transaction():
                sketch, memories, _ = self.recall(self.advance(), speaker, visiting=False, without=rows)
            other = everyone(self.kernel)[listener]
            so_far = [(self.minds.names[part["person"]], part["line"]) for part in talk]
            said = self.minds.speak(speaker, turn(sketch, memories, other, so_far, len(talk) + 1 == length),
                                    lambda label: self.spend(label, ambient=True), self.heading(token))
            with self.transaction():
                state = self.advance()
                if speaker in waiting:
                    self.db.execute("UPDATE recollections SET said=? WHERE id=?", (said.line, waiting.pop(speaker)))
                else:
                    rows = [*rows, self.recollect(state, speaker, listener, "", said.line)]
                waiting = {**waiting, listener: self.recollect(state, listener, speaker, said.line, "")}
                rows = [*rows, waiting[listener]]
            talk = [*talk, {"person": speaker, "to": listener, "line": said.line, "voice": said.voice}]
            more = len(talk) < length
            news = {"status": "thinking" if more else "spoken", "voice": said.voice, "talk": talk}
        except Quiet as quiet:
            news = {"status": quiet.category, "voice": quiet.voice}
        except Exception:
            pass
        if more:
            with self.lock:
                self.report(token, **news)
            try:
                # Join the back of the queue, behind anything the visitor asked meanwhile.
                self.worker.submit(self.gossip, token, people, length, talk, waiting, rows)
                return
            except RuntimeError:
                pass  # The authority is closing.
        if len(talk) > 1:
            news = {**news, "status": "spoken"}  # They were heard, even if somebody fell silent.
        self.settle(token, news)

    def settle(self, token, news, line=""):
        """Record the outcome in a fixed word, then publish it even if that write fails."""
        try:
            with self.transaction():
                self.db.execute("UPDATE encounters SET status=?, action=? WHERE token=?",
                                (news["status"], news.get("action") or None, token))
        finally:
            with self.lock:
                if line:
                    self.remember(token, line)
                self.finish(token, **news)
