"""Ranges, identities, legal actions and event types come from the gameplay header."""
from ctypes import CDLL, CFUNCTYPE, POINTER, c_char_p, c_int

from build_kernel import library_path

FIELD = CFUNCTYPE(None, c_char_p, c_char_p, c_int, c_int, c_int)
EMIT = CFUNCTYPE(None, *([c_int] * 7))
AWAY_LIMIT = 14 * 86400
# The order of Village::Scene and Village::Deed in ValeVillage.Model.h.
SCENE = ("day", "minute", "rain", "river", "closed", "debris", "bridge", "flour")
DEEDS = ("sleep", "rest", "tend", "fish", "mend", "sell", "bake", "work", "draw", "watch", "eat",
         "shelter", "follow", "wait")
SEASONS = ("spring", "summer", "autumn", "winter")
PLACES = ("home", "field", "mill", "bank", "market", "crossing", "bridge", "Snipe Fen", "Greenbank frame")


class Kernel:
    def __init__(self):
        if not library_path().is_file():
            raise SystemExit("Run build_kernel.py after changing the shared model or its bridge.")
        self.lib = CDLL(str(library_path()))
        self.lib.fields.argtypes = self.lib.previous_fields.argtypes = self.lib.first_fields.argtypes = [FIELD]
        self.lib.archived.argtypes = [c_int, POINTER(c_int), c_int, POINTER(c_int)]
        self.lib.checkpoint.argtypes = [c_int, POINTER(c_int), c_int, POINTER(c_int), c_int]
        self.lib.profile.argtypes = [c_int, c_int]
        self.lib.discuss_mill.argtypes = [c_int] * 8 + [POINTER(c_int)]
        self.lib.discuss_mill.restype = c_char_p
        self.lib.action.argtypes = self.lib.story.argtypes = self.lib.decision.argtypes = [c_int]
        self.lib.market.argtypes = [POINTER(c_int), c_int, POINTER(c_int)]
        self.lib.describe.argtypes = [POINTER(c_int), c_int, c_int, POINTER(c_int)]
        self.lib.change.argtypes = [POINTER(c_int), c_int, c_int, c_int, c_int, c_int, EMIT]
        self.lib.neighbour.argtypes = [c_int, c_int]
        self.lib.neighbour_age.argtypes = self.lib.season.argtypes = [c_int]
        self.lib.wish.argtypes = self.lib.spot.argtypes = [c_int]
        self.lib.errand.argtypes = [POINTER(c_int), c_int, POINTER(c_int)]
        for fn in (self.lib.profile, self.lib.action, self.lib.story, self.lib.describe, self.lib.change,
                   self.lib.market, self.lib.decision, self.lib.neighbour, self.lib.wish, self.lib.spot,
                   self.lib.errand):
            fn.restype = c_char_p
        self.defaults, self.bounds = {}, {}

        @FIELD
        def add(prefix, name, value, low, high):
            key = b".".join(filter(None, (prefix, name))).decode()
            self.defaults[key] = value
            self.bounds[key] = (low, high)

        self.first_version = self.lib.first_fields(add)
        self.first_keys = tuple(self.defaults)
        self.defaults.clear()
        self.previous_version = self.lib.previous_fields(add)
        self.previous_keys = tuple(self.defaults)
        self.defaults.clear()
        self.bounds.clear()
        self.version = self.lib.fields(add)
        self.words = c_int * len(self.defaults)
        self.schemas = {self.first_version: self.first_keys, self.previous_version: self.previous_keys,
                        self.version: tuple(self.defaults)}
        self.profiles = self._people(self.lib.profile)
        self.ids = tuple(self.profiles)
        # They hold no goods and are never part of a snapshot or a command
        # to the kernel. The game numbers them after its three residents.
        self.neighbours = self._people(self.lib.neighbour)
        self.wishes = self._strings(self.lib.wish)
        self.spots = self._strings(self.lib.spot)
        self.wish_minutes = self.lib.wish_minutes()
        if self.lib.deeds() != len(DEEDS):
            raise SystemExit("Update DEEDS in model.py to match ValeVillage.Model.h.")
        self.actions = self._strings(self.lib.action)
        self.stories = self._strings(self.lib.story)
        self.decisions = self._strings(self.lib.decision)

    @staticmethod
    def _people(lookup):
        keys, people = ("id", "name", "role", "home", "voice", "goal"), {}
        while lookup(len(people), 0):
            data = {k: lookup(len(people), i).decode() for i, k in enumerate(keys)}
            people[data["id"]] = data
        return people

    @staticmethod
    def _strings(lookup):
        values = []
        while (value := lookup(len(values))) is not None:
            values.append(value.decode())
        return tuple(values)

    def _pack(self, state):
        if state.keys() != self.defaults.keys():
            raise ValueError("Snapshot does not match the gameplay schema")
        for key, (low, high) in self.bounds.items():
            n = state[key]
            if type(n) is not int or not low <= n <= high:
                raise ValueError("Bad gameplay field " + key)
        return self.words(*(state[k] for k in self.defaults))

    def restore(self, version, fields, rows):
        """Strict local import. Only new keys get defaults. Never coerce stale network commands."""
        if type(version) is not int or version not in self.schemas:
            raise ValueError("Unsupported world version. Preserve the database for migration.")
        keys = self.schemas[version]
        if type(fields) is not dict or fields.keys() != set(keys):
            raise ValueError("Checkpoint does not match the saved schema")
        if not isinstance(rows, (list, tuple)) or len(rows) > 32:
            raise ValueError("Invalid history window")
        raw = []
        for row in rows:
            if (not isinstance(row, (list, tuple)) or len(row) != 7 or
                    any(type(v) is not int or not -(2 ** 31) <= v < 2 ** 31 for v in row)):
                raise ValueError("Invalid history record")
            raw.extend(row)
        state = self.defaults | fields
        self._pack(state)  # Reject bad types and overflow before crossing the ABI.
        values = (c_int * len(keys))(*(state[key] for key in keys))
        history = (c_int * len(raw))(*raw)
        if not self.lib.checkpoint(version, values, len(values), history, len(rows)):
            raise ValueError("Invalid world or inconsistent event history")
        return state

    def archive(self, version, state, rows):
        keys = self.schemas[version]
        values = (c_int * len(keys))(*(state[key] for key in keys))
        clock, count = 0, 0
        for row in rows:
            count += 1
            if (len(row) != 7 or any(type(v) is not int or not -(2 ** 31) <= v < 2 ** 31 for v in row)
                    or row[0] != count or row[1] < clock
                    or not self.lib.archived(version, values, len(keys), (c_int * 7)(*row))):
                raise ValueError(f"Unrecognized v{version} history record")
            clock = row[1]
        if count != state["serial"]:
            raise ValueError(f"Incomplete v{version} history")

    def apply(self, state, elapsed=0, person=None, proposal=None, meeting=0, *, question=False, protect=0):
        """Mutate a validated snapshot. Return dialogue/status and a causal event batch."""
        if (type(elapsed) is not int or not 0 <= elapsed <= AWAY_LIMIT or
                type(meeting) is not int or not 0 <= meeting <= state["serial"]):
            raise ValueError("Clock or meeting outside model bounds")
        values = self._pack(state)
        who = -1 if person is None else self.ids.index(person)
        if type(question) is not bool or (question and (person is None or proposal is not None)):
            raise ValueError("A question requires a resident and cannot include a proposal.")
        choice = -2 if question else -1 if proposal is None else self.actions.index(proposal)
        if type(protect) is not int or not 0 <= protect <= self.bounds["fen.trip"][1]:
            raise ValueError("Invalid wetland trip")
        if protect:
            if person != "nell" or question or meeting or proposal is not None:
                raise ValueError("Only a visitor beside Nell may mark a strip")
            meeting, choice = protect, -3
        events = []
        record = EMIT(lambda *e: events.append(e))
        result = self.lib.change(values, len(values), elapsed, who, choice, meeting, record)
        if result is None:
            raise ValueError("Rejected gameplay state or command")
        state.update(zip(self.defaults, values))
        return result.decode(), events

    def market(self, state):
        """Read the present speaker and provisional terms. No dialogue is stored."""
        values = self._pack(state)
        info = (c_int * 6)()
        words = self.lib.market(values, len(values), info)
        if words is None:
            raise ValueError("Invalid snapshot")
        if not words:
            return None
        turn, speaker, listener, result, plan, who = info
        return dict(turn=turn, speaker=self.ids[speaker], listener=self.ids[listener], words=words.decode(),
                    decision=self.decisions[result], action=self.actions[plan],
                    worker=None if who < 0 else self.ids[who])

    def describe_event(self, row):
        if row[2] == 18 and row[6] in range(1, len(self.decisions)):
            return self.decisions[row[6]]
        return self.stories[row[2]]

    def discuss_mill(self, view):
        """Use the same stock, memory and permission checks as local play."""
        supplies, action = view["local"], c_int()
        flour = supplies["flour"]
        words = self.lib.discuss_mill(
            supplies["debris"], view["ford_closed"], supplies["stock"], flour,
            view["personal"]["help"], view.get("day", 1), supplies.get("promised_sack", False),
            "grind" in view["permitted"], action)
        return words.decode().replace("{flour}", str(flour)), self.actions[action.value]

    def observe(self, state, person):
        """Limit model context to this person's own life and what they can observe."""
        values = self._pack(state)
        info = (c_int * 7)()
        job = self.lib.describe(values, len(values), self.ids.index(person), info)
        if job is None:
            raise ValueError("Invalid snapshot")
        day, minute, where, rain, temperature, age, allowed = info
        own = {key: state[person + "." + key] for key in ("met", "trust", "help", "hunger", "rapport")}
        partner = state[person + ".partner"]
        known = dict(zip(self.ids, (("grain", "wetness"), ("stock", "flour", "debris"), ("river", "debris"))))
        local = {key: state[key] for key in known[person]}
        # The cutters know where they put the peg. Only the farmer
        # tends the drying rail. Never give a model an actionable trip ID.
        if person in ("iona", "nell") and (state["fen.trip"] or state["fen.stake"]):
            local["nesting_strip"] = ("marked with red wool" if state["fen.stake"] else
                                      "cut" if state["fen.cut"] else "not yet marked")
            if state["fen.cut"]:
                local["bundles_cut"] = 4 if state["fen.stake"] else 6
        if person == "iona":
            if state["fen.rack"] and not state["fen.ready"]:
                local["rushes"] = "drying on the rail at Greenbank"
            elif state["fen.ready"] > state["fen.screen"]:
                local["rushes"] = "ready for weaving at Greenbank"
            if state["fen.screen"]:
                local["screen_edge"] = "red wool" if state["fen.border"] == 2 else "green"
        if person == "tom" and self.actions[state["tom.errand"]] == "grind":
            local["promised_sack"] = True
        if person in ("iona", "tom") and state["fen.saved"]:
            local["sheltered"] = "the red edge kept an extra sack dry"
        return {
            "identity": self.profiles[person], "age": age, "day": day,
            "hour": f"{minute // 60:02}:{minute % 60:02}", "place": PLACES[where],
            "activity": job.decode(), "rain": rain / 1000, "temperature_c": temperature / 10,
            "ford_closed": bool(state["closed"]), "personal": own,
            "bell_bridge": ("lantern route open" if state["bridge.opened"] else
                            "installing lamps" if state["bridge.funded"] else
                            "lamps requested" if state["bridge.requested"] else "unmarked"),
            "knows": None if partner < 0 else self.profiles[self.ids[partner]]["name"],
            "memory": self.stories[state[person + ".memory"]],
            "local": local,
            "permitted": [a for i, a in enumerate(self.actions) if allowed & (1 << i)],
        }

    def _sky(self, state):
        """Day, minute, rain and temperature. They are the same for everybody."""
        values = self._pack(state)
        info = (c_int * 7)()
        if self.lib.describe(values, len(values), 0, info) is None:
            raise ValueError("Invalid snapshot")
        return info[0], info[1], info[3], info[4]

    def scene(self, state):
        """The public facts that decide a neighbour's day."""
        day, minute, rain, _ = self._sky(state)
        return dict(zip(SCENE, (day, minute, rain, state["river"], state["closed"], state["debris"],
                                int(state["bridge.opened"] > 0), state["flour"])))

    def errand(self, scene, person):
        """Where the shared routine puts this neighbour, and what they may agree to."""
        info = (c_int * 4)()
        task = self.lib.errand((c_int * len(SCENE))(*(scene[key] for key in SCENE)),
                               tuple(self.neighbours).index(person), info)
        if task is None:
            raise ValueError("Invalid scene")
        until, spot, deed, allowed = info
        return dict(until=until, spot=self.spots[spot], deed=DEEDS[deed], task=task.decode(),
                    wishes=[w for i, w in enumerate(self.wishes) if allowed & (1 << i)])

    def season(self, day):
        return SEASONS[self.lib.season(day)]

    def observe_neighbour(self, state, person):
        """The same shape as observe(), limited to what this neighbour can see or hear."""
        scene = self.scene(state)
        now = self.errand(scene, person)
        until = min(now["until"], 1439)
        return {
            "identity": self.neighbours[person],
            "age": self.lib.neighbour_age(tuple(self.neighbours).index(person)), "day": scene["day"],
            "hour": f"{scene['minute'] // 60:02}:{scene['minute'] % 60:02}", "place": now["spot"],
            "activity": now["task"], "deed": now["deed"], "until": f"{until // 60:02}:{until % 60:02}",
            "rain": scene["rain"] / 1000, "temperature_c": self._sky(state)[3] / 10,
            "ford_closed": bool(scene["closed"]), "permitted": now["wishes"],
        }
