"""Regression suite. Uses loopback and simulated provider HTTP only, never API keys."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import random
import re
import secrets
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from authority import Authority
from audit import inspect
from bell import journey, seasons
from build_kernel import HEADER, SAVED
from model import AWAY_LIMIT, Kernel
from probe import check as probe
from providers import Claude, OpenAI, Reasoner, Retryable, configured, strict_object
from serve import Local

DAY = 3120
START = 780


def minute(m):
    return m + 2 * min(max(m - 360, 0), 840)


def server_response(action="survey", text="I'll read the water mark again."):
    return {"status": "completed", "output": [
        {"type": "reasoning"},
        {"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": json.dumps({"action": action, "line": text})}]}]}


def anthropic_response(action="survey"):
    return {"stop_reason": "end_turn", "content": [
        {"type": "text", "text": json.dumps({"action": action, "line": "Watch the river bend."})}]}


def local_request(link, body, headers=None, method="POST", path="/v1/vale"):
    client = http.client.HTTPConnection("127.0.0.1", link["port"], timeout=2)
    try:
        auth = {"Authorization": "Bearer " + link["token"], "Content-Type": "application/json"}
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        client.request(method, path, raw, auth | (headers or {}))
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


class ReviewIsolation(unittest.TestCase):
    def test_native_development_switches_have_explicit_persistence_policy(self):
        # A new review shortcut should be safe even when run without Review.ps1.
        # The in-game ValeLifeCheck exercises the parser and the series exceptions.
        native = HEADER.parent
        live = {"ValeServer", "ValeAI"}
        switch = r'((?:Vale|Explorer)[A-Za-z0-9_]+)'
        flags = re.compile(r'FParse::(?:Param|Value)\s*\([^,;]+,\s*TEXT\s*\(\s*"' + switch + r'=?"\s*\)')
        parsed = set()
        for source in (*native.rglob("*.cpp"), *native.rglob("*.h")):
            parsed.update(flags.findall(source.read_text(encoding="utf-8-sig")))
        self.assertTrue({"ValeSocial", "ValeBridge", "ValeStory", "ValeDay", "ValeNoRainContacts",
                         "ExplorerCheck", "ValeWorkers", *live} <= parsed)
        wrapper = (native / "ValeLife.cpp").read_text(encoding="utf-8-sig")
        review = wrapper.split("static bool Review(", 1)[1].split("#endif", 1)[0]
        classified = set(re.findall(r'TEXT\s*\(\s*"' + switch + r'"\s*\)', review))
        self.assertEqual(parsed - classified, live, "Assign each new review flag a save policy in ValeIO::Review")


class WorkingDayProof(unittest.TestCase):
    def test_day_and_night_observations(self):
        from check_workers import DAY, NIGHT, WOOL, check
        for night, names in ((False, DAY), (True, NIGHT)):
            rows = []
            for index, name in enumerate(names):
                if night:
                    local = index % 3
                    rows.append(f"VALE_COVER resident {local} SM_WF_Resident_{WOOL[local]} "
                                f"slots 44 lids 1 gap 0.000 cm")
                    rows.append(f"VALE_ROOM {name} head V(X=64.0,Z=14.0) here 1 asleep 1")
                else:
                    count = 1 if name == "Bank" else 2
                    rows.append(f"VALE_WORK {name} grip {count} error 0.06 wrist 4.12 cm "
                                f"here 1 contact 1 greeting 1")
                rows.append(f"VALE_SHOT Vale_Workers_{name}")
            rows.append("VALE_CHECK Sleep PASS" if night else "VALE_CHECK Workers PASS")
            rows.append("VALE_RUN PASS")
            complete = "\n".join(rows)
            check(complete, night)
            broken = [complete.replace("here 1", "here 0"), complete.replace(rows[1], rows[3])]
            if night:
                legacy = "\n".join(row for row in rows if "Foot" not in row and "VALE_COVER" not in row)
                check(legacy, night, legacy=True)
                broken.extend([legacy, complete.replace("asleep 1", "asleep 0"),
                               complete.replace("gap 0.000", "gap 0.751"),
                               complete.replace("lids 1", "lids 0"),
                               complete.replace("slots 44", "slots 0"),
                               complete.replace("TollCheck", "Coverlet"),
                               complete.replace("resident 1", "resident 2")])
            else:
                broken.extend([complete.replace("wrist 4", "wrist 0"),
                               complete.replace("grip 2", "grip 1"),
                               complete.replace("0.06", "6.31")])
            for bad in broken:
                with self.assertRaises(AssertionError):
                    check(bad, night)


class Simulation(unittest.TestCase):
    def setUp(self):
        self.k = Kernel()
        self.s = self.k.defaults.copy()

    def test_initial_landmarks_and_clock(self):
        self.assertEqual(self.k.ids, ("iona", "tom", "nell"))
        self.assertEqual([self.k.profiles[k]["home"] for k in self.k.ids],
                         ["Greenbank Farm", "Millers Row", "Toll House"])
        views = [self.k.observe(self.s, who) for who in self.k.ids]
        self.assertEqual([v["place"] for v in views], ["field", "mill", "bank"])
        self.assertEqual(views[0]["hour"], "08:20")
        self.assertEqual(views[0]["rain"], 0)
        self.k.apply(self.s, 3)
        self.assertEqual(self.k.observe(self.s, "tom")["hour"], "08:21")
        self.k.apply(self.s, DAY - self.s["second"])
        self.assertEqual(self.k.observe(self.s, "tom")["hour"], "00:00")
        self.assertEqual(self.k.observe(self.s, "tom")["place"], "home")
        self.k.apply(self.s, 60)
        self.assertEqual(self.k.observe(self.s, "tom")["hour"], "01:00")

    def test_same_seed_and_chunk_invariance(self):
        for seed in (0, 41729, 100000):
            whole = dict(self.s, seed=seed)
            split = whole.copy()
            left = DAY * 5 + 183
            _, events = self.k.apply(whole, left)
            batched = []
            rng = random.Random(seed)
            while left:
                delta = min(left, rng.randint(1, 237))
                _, more = self.k.apply(split, delta)
                batched.extend(more)
                left -= delta
            self.assertEqual(whole, split)
            self.assertEqual(events, batched)
        first = dict(self.s, seed=7)
        other = dict(self.s, seed=77)
        self.k.apply(first, DAY * 3)
        self.k.apply(other, DAY * 3)
        self.assertNotEqual(first["wetness"], other["wetness"])

    def test_rain_warning_work_shutdown_recovery(self):
        _, events = self.k.apply(self.s, minute(900) - START)
        types = {e[2]: e for e in events}
        self.assertTrue(self.s["closed"])
        self.assertEqual(types[2][1], minute(825))
        self.assertEqual(types[2][5], types[1][0])  # flood follows storm
        self.assertEqual(types[3][5], types[2][0])  # warden warns
        self.assertEqual(types[8][5], types[3][0])  # grain delivery delayed
        self.assertEqual(self.k.observe(self.s, "iona")["place"], "home")
        self.assertEqual(self.k.observe(self.s, "nell")["place"], "crossing")
        self.assertEqual(self.k.observe(self.s, "tom")["permitted"], ["continue"])
        _, events = self.k.apply(self.s, minute(1050) - minute(900))
        self.assertEqual([e[2] for e in events], [4])
        self.assertFalse(self.s["closed"])
        self.assertTrue(self.s["debris"])
        self.assertEqual(self.k.observe(self.s, "nell")["place"], "mill")
        self.k.apply(self.s, 90)
        self.assertFalse(self.s["debris"])
        self.assertIn("grind", self.k.observe(self.s, "tom")["permitted"])

    def test_delivery_and_memory(self):
        hello, _ = self.k.apply(self.s, person="iona")
        self.assertIn("Iona", hello)
        self.assertFalse(self.s["cargo"])
        self.k.apply(self.s, person="iona")
        self.assertTrue(self.s["cargo"])
        self.assertEqual(self.s["grain"], 2)
        restored = json.loads(json.dumps(self.s))
        line, events = self.k.apply(restored, person="tom")
        self.assertIn("Iona", line)
        self.assertEqual(events[-1][5], self.s["cargo"])
        self.assertEqual(restored["stock"], 3)
        self.assertFalse(restored["cargo"])
        self.assertGreater(restored["iona.trust"], 1)
        self.k.apply(restored, DAY)
        line, _ = self.k.apply(restored, person="tom")
        self.assertIn("remember", line)
        self.assertEqual(restored["tom.met"], 2)

    def test_offer_expires(self):
        self.k.apply(self.s, person="iona")
        self.k.apply(self.s, 91, person="iona")
        self.assertFalse(self.s["cargo"])
        self.assertEqual(self.s["grain"], 3)

    def test_question_at_exact_offer_expiry(self):
        for invalid in (dict(question=True), dict(question=1, person="iona"),
                        dict(question=True, person="iona", proposal="deliver")):
            with self.assertRaises(ValueError):
                self.k.apply(self.s, **invalid)
            self.assertEqual(self.s, self.k.defaults)
        self.k.apply(self.s, person="iona", question=True)
        self.k.apply(self.s, 89)
        before = self.s.copy()
        line, events = self.k.apply(self.s, person="iona", question=True)
        self.assertIn("E or X", line)
        self.assertFalse(events)
        self.assertEqual(self.s, before)
        # At exactly 90 seconds the previous offer expires. The greeting
        # can now make another offer, with no transfer in either state.
        self.k.apply(self.s, 1, person="iona", question=True)
        self.assertEqual(self.s["iona.met"], 2)
        self.assertEqual(self.s["cargo"], 0)
        self.k.apply(self.s, person="iona")
        self.assertGreater(self.s["cargo"], 0)

    def test_past_help_changes_later_flood_response(self):
        baseline = self.s.copy()
        for person in ("iona", "iona", "tom"):
            self.k.apply(self.s, person=person)
        resumed = json.loads(json.dumps(self.s))
        self.k.apply(baseline, minute(900) - START)
        _, events = self.k.apply(resumed, minute(900) - START)
        self.assertEqual(baseline["river"], resumed["river"])
        self.assertEqual(self.k.observe(baseline, "iona")["place"], "home")
        self.assertEqual(self.k.observe(resumed, "iona")["place"], "mill")
        self.assertEqual(self.k.observe(resumed, "tom")["place"], "mill")
        self.assertEqual([e[2] for e in events[-4:]], [8, 21, 19, 15])
        self.assertEqual(events[-1][5], events[-2][0])
        self.assertEqual(events[-2][5], events[-4][0])
        self.assertEqual(events[-3][5], events[-4][0])
        before = resumed["stock"]
        _, more = self.k.apply(resumed, 120)
        self.assertEqual(more[-1][2], 20)
        self.assertEqual(more[-1][5], events[-1][0])
        self.assertEqual(resumed["stock"], before + 1)
        self.assertFalse(resumed["delayed"])
        self.assertTrue(resumed["closed"])

    def test_foreign_stale_and_duplicate_actions(self):
        self.k.apply(self.s, person="nell")
        meeting = self.s["nell.meeting"]
        self.assertEqual(self.k.apply(self.s, 0, "nell", "grind", meeting), ("rejected", []))
        self.assertEqual(self.k.apply(self.s, 0, "tom", "grind", meeting), ("rejected", []))
        self.assertEqual(self.k.apply(self.s, 61, "nell", "survey", meeting), ("rejected", []))
        self.k.apply(self.s, person="nell")
        meeting = self.s["nell.meeting"]
        self.assertEqual(self.k.apply(self.s, 0, "nell", "survey", meeting)[0], "")
        self.assertEqual(self.k.apply(self.s, 0, "nell", "survey", meeting), ("rejected", []))
        self.assertEqual(self.k.observe(self.s, "nell")["activity"], "Taking a fresh reading")
        _, events = self.k.apply(self.s, 130)
        self.assertEqual(events[-1][2], 17)

    def test_revalidate_before_execution(self):
        self.k.apply(self.s, minute(800) - START, "tom")
        self.k.apply(self.s, 0, "tom", "grind", self.s["tom.meeting"])
        before = self.s["flour"]
        _, events = self.k.apply(self.s, 125)  # storm crest during errand
        self.assertEqual(self.s["flour"], before)
        self.assertIn(16, [e[2] for e in events])

    def test_visit_requires_a_neighbour_then_builds_rapport(self):
        self.assertNotIn("visit", self.k.observe(self.s, "tom")["permitted"])
        self.k.apply(self.s, minute(650) - START, "tom")
        self.assertIn("visit", self.k.observe(self.s, "tom")["permitted"])
        self.k.apply(self.s, 0, "tom", "visit", self.s["tom.meeting"])
        self.assertEqual(self.k.observe(self.s, "tom")["place"], "market")
        _, events = self.k.apply(self.s, 120)
        gather = events[-1]
        self.assertEqual(gather[2:5], (18, 1, 0))
        self.assertEqual(self.s["tom.partner"], 0)
        self.assertGreater(self.s["tom.rapport"], 1)

    def test_long_absence_conserves_resources_and_causality(self):
        self.k.apply(self.s, person="iona")
        self.k.apply(self.s, person="iona")
        initial = self.s["stock"] + self.s["flour"] + self.s["grain"] + int(bool(self.s["cargo"]))
        _, events = self.k.apply(self.s, AWAY_LIMIT)
        harvested = sum(e[6] for e in events if e[2] in (6, 34))
        eaten = sum(e[6] for e in events if e[2] == 10)
        current = self.s["stock"] + self.s["flour"] + self.s["grain"] + int(bool(self.s["cargo"]))
        self.assertEqual(current + eaten + self.s["sold"] + self.s["bridge.spent"], initial + harvested)
        self.assertGreater(self.s["sold"], 0)
        for previous, event in zip(events, events[1:]):
            self.assertEqual(event[0], previous[0] + 1)
            self.assertGreaterEqual(event[1], previous[1])
            self.assertLess(event[5], event[0])
        self.k.observe(self.s, "nell")

    def test_snapshot_bounds(self):
        for changes in ({"seed": True}, {"extra": 0}, {"second": 1.1}, {"closed": 1}, {"serial": -1},
                        {"river": 1001}, {"iona.last": 100000}, {"tom.meeting": 700}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    self.k.apply(self.s | changes)
        with self.assertRaises(ValueError):
            self.k.apply(self.s, person="outsider")
        with self.assertRaises(ValueError):
            self.k.apply(self.s, elapsed=AWAY_LIMIT + 1)


class Market(unittest.TestCase):
    def setUp(self):
        self.k = Kernel()
        self.s = self.k.defaults.copy()

    def until(self, t):
        return self.k.apply(self.s, minute(t) - self.s["second"])[1]

    def test_physical_consequences_across_three_restarts(self):
        from market import CASES, witness
        results = []
        for day, visit, term, worker, outcome in CASES:
            with self.subTest(day=day, visit=visit):
                case = witness(day, visit)
                self.assertEqual((case["term"], case["worker"], case["outcome"]), (term, worker, outcome))
                results.append(case)
                if outcome not in (7, 9):
                    self.assertEqual(case["before"], case["after"])
        self.assertEqual(results[0]["after"], (4, 3, 6, 0))
        self.assertEqual(results[1]["after"], (4, 2, 7, 0))
        self.assertNotEqual(results[0]["lines"], results[1]["lines"])

    def test_stalled_prop_controller_cannot_pass_market_review(self):
        from check_market import check
        from market import witness
        for route, visit in ((1, "none"), (2, "delivered")):
            case = witness(1, visit)
            rows = []
            for i, (name, line) in enumerate(case["captions"], 1):
                rows.append(f"VALE_MARKET day 1 turn {i} {name}    {line}")
                if i == 6:
                    rows.append(f"VALE_CHECK MarketOffer PASS on ground {int(route == 1)}")
                rows.append(f"VALE_CHECK MarketTurn{i} PASS range 410.4 cm")
            if route == 1:
                rows.append("VALE_CHECK MarketPickup PASS")
            rows.append(f"VALE_CHECK MarketLoad PASS carrier {route-1} steps 4")
            rows.append(f"VALE_CHECK MarketJourney PASS worker {route-1} at mill")
            for phase, photo in (("before", "Arrival"), ("after", "Fulfilled")):
                if phase == "after":
                    rows.append(f"VALE_CHECK MarketSkid PASS worker {route-1} at 92.4 cm")
                    rows.append(f"VALE_SHOT Vale_Market{route}_Handoff")
                    rows.append(f"VALE_HANDOFF resident {route-1} from {case['before'][1]} to {case['after'][1]} on skid")
                farm, mill, flour, _ = case[phase]
                rows.append(f"VALE_STOCK day 1 grain {farm} mill {mill} flour {flour} sold 0 book 1")
                rows.append(f"VALE_CHECK MarketStores{phase.capitalize()} PASS farm {farm} mill {mill} "
                            f"blue {int(mill == 3)} ledger 1")
                if phase == "after":
                    rows.append(f"VALE_MARKET route {route} grain {farm} stock {mill} flour {flour} "
                                f"result {case['result']}")
                rows.append(f"VALE_SHOT Vale_Market{route}_{photo}")
            second_update = next(row for row in reversed(rows) if row.startswith("VALE_STOCK"))
            finish = ["VALE_CHECK Market PASS", "VALE_RUN PASS"]
            before_chute = "\n".join(row for row in rows + finish if not re.search(
                r"MarketOffer|MarketPickup", row))
            check(before_chute, route, case, pre_chute=True)
            with self.assertRaises(AssertionError):
                check(before_chute, route, case)
            if route == 2:
                rows.append("VALE_CHECK MarketPour PASS worker 1 error 0.06 cm tilt 111.8 deg")
                rows.append("VALE_SHOT Vale_Market2_Chute")
            rows += finish
            text = "\n".join(rows)
            check(text, route, case)
            if route == 2:
                for old, new in (("0.06 cm", "6.10 cm"), ("111.8 deg", "13.2 deg"),
                                 ("MarketPour PASS worker 1", "MarketPour PASS worker 0"),
                                 ("_Chute", "_Barrel")):
                    with self.assertRaises(AssertionError):
                        check(text.replace(old, new), route, case)
                pour = "VALE_CHECK MarketPour PASS"
                stream = "VALE_KERNELS visible 104 bottom 0.25 top 25.89 cm"
                with self.assertRaises(AssertionError):
                    check(text, route, case, kernels=True)
                observed = text.replace(pour, stream + "\n" + pour)
                check(observed, route, case, kernels=True)
                check(observed, route, case)
                for wrong in ("visible 5", "bottom 7.6", "top 15.33", "visible 275"):
                    part = next(pair for pair in ("visible 104", "bottom 0.25", "top 25.89")
                                if pair.split()[0] == wrong.split()[0])
                    with self.assertRaises(AssertionError):
                        check(observed.replace(part, wrong), route, case)
                for wrong in (observed + "\n" + stream, stream + "\n" + text, text + "\n" + stream):
                    with self.assertRaises(AssertionError):
                        check(wrong, route, case, kernels=True)
            old_review = "\n".join(row for row in rows if not re.search(
                r"VALE_HANDOFF|_Handoff|MarketLoad|MarketSkid|MarketOffer|MarketPickup|_Chute|MarketPour", row))
            check(old_review, route, case, legacy=True)
            with self.assertRaises(AssertionError):
                check(old_review, route, case)
            with self.assertRaises(AssertionError):
                check(old_review.replace("ledger 1", "ledger 0"), route, case, legacy=True)
            for stale in (text.replace(second_update, ""), text.replace("blue 1", "blue 0"),
                          text.replace("Tom Alder", "Nell Reed"), text.replace("range 410", "range 811"),
                          text.replace("ledger 1", "ledger 0"), text.replace("92.4 cm", "155.0 cm"),
                          text.replace("steps 4", "steps 0"), text.replace("VALE_HANDOFF", "OMITTED"),
                          text.replace("MarketOffer PASS", "NoOffer"), text.replace("_Handoff", "_Unknown")):
                with self.assertRaises(AssertionError):
                    check(stale, route, case)

    def test_only_the_speakers_own_evidence_matters(self):
        self.until(725)
        original = self.k.market(self.s)
        self.assertEqual((original["speaker"], original["action"]), ("nell", "deliver"))
        # The same gauge causes more caution just after a personal reading.
        water = self.s | {"river": 465}
        self.assertEqual(self.k.market(water), original)
        advised = water | {"nell.memory": 17}
        self.assertEqual(self.k.market(advised)["action"], "survey")
        # Nell is home eating. Iona and Tom cannot use her private knowledge.
        absent = advised | {"nell.hunger": 922}
        thought = self.k.market(absent)
        self.assertEqual(thought["action"], "deliver")
        self.assertNotEqual(thought["speaker"], "nell")
        self.assertEqual(thought, self.k.market(absent | {"river": 593, "nell.memory": 0}))
        self.assertIsNone(self.k.market(self.s | {"iona.hunger": 922}))
        self.assertIsNone(self.k.market(self.s | {"tom.hunger": 922}))

    def test_relationship_can_unlock_the_last_spare_load_but_never_the_seed(self):
        self.until(728)
        scarce = self.s | {"grain": 3}
        self.assertEqual(self.k.market(scarce)["action"], "continue")
        trusted = scarce | {"iona.rapport": 4, "tom.rapport": 2, "iona.partner": 1, "tom.partner": 0}
        self.assertEqual(self.k.market(trusted)["action"], "deliver")
        self.assertEqual(self.k.market(trusted | {"grain": 2})["action"], "continue")
        self.assertEqual(self.k.market(trusted | {"offer": minute(740)})["action"], "continue")
        self.assertNotIn("deliver", self.k.observe(trusted | {"grain": 2}, "iona")["permitted"])

    def test_speaking_is_read_only_until_settlement(self):
        self.until(720)
        lines = []
        for _ in range(45):
            before = self.s.copy()
            note = self.k.market(self.s)
            self.assertEqual(self.s, before)
            self.assertLessEqual(len(note["words"]), 105)
            self.assertNotEqual(note["speaker"], note["listener"])
            if not lines or lines[-1]["turn"] != note["turn"]:
                lines.append(note)
            self.k.apply(self.s, 1)
        self.assertEqual([v["turn"] for v in lines], list(range(6)))
        self.assertEqual({v["speaker"] for v in lines}, set(self.k.ids))
        self.assertIsNone(self.k.market(self.s))
        self.assertEqual(self.s["iona.errand"], 1)
        self.assertEqual(self.k.observe(self.s, "tom")["place"], "mill")
        self.assertEqual(self.k.observe(self.s, "iona")["place"], "mill")
        self.assertFalse(any(self.s[name + ".met"] for name in self.k.ids))

    def test_preexisting_errands_and_late_handoffs_change_the_decision(self):
        self.until(720)
        self.assertEqual(self.k.market(self.s)["action"], "deliver")
        self.k.apply(self.s, person="tom")
        _, job = self.k.apply(self.s, person="tom", proposal="grind", meeting=self.s["tom.meeting"])
        self.assertIsNone(self.k.market(self.s))
        self.until(735)
        self.assertEqual(self.s["tom.promised"], job[0][0])
        self.assertFalse(self.s["iona.errand"])
        self.s = self.k.defaults.copy()
        self.until(730)
        self.assertEqual(self.k.market(self.s)["action"], "deliver")
        self.k.apply(self.s, person="iona")
        self.k.apply(self.s, person="iona")
        cargo = self.s["cargo"]
        self.assertTrue(cargo)
        self.assertEqual(self.k.market(self.s)["action"], "continue")
        self.k.apply(self.s, person="tom")
        self.assertEqual(self.k.market(self.s)["action"], "grind")
        self.until(735)
        self.assertEqual(self.s["tom.errand"], 2)
        self.assertFalse(self.s["iona.errand"] or self.s["cargo"])

    def test_visitor_claim_after_the_deal_cancels_the_duplicate_load(self):
        self.until(735)
        claim = self.s["iona.promised"]
        self.assertTrue(claim)
        self.k.apply(self.s, person="iona")
        self.k.apply(self.s, person="iona")
        saved = self.s.copy()
        events = self.until(775)
        self.assertEqual([e[2] for e in events if e[5] == claim], [16])
        for key in ("grain", "stock", "cargo"):
            self.assertEqual(self.s[key], saved[key])

    def test_old_visits_stay_readable_and_forged_terms_are_rejected(self):
        history = self.until(735)
        self.assertEqual(self.k.restore(self.k.version, self.s, history), self.s)
        news = next(i for i, e in enumerate(history) if e[2] == 18)
        for column, value in ((6, 7), (6, 1000), (3, 2), (4, 0), (1, minute(734))):
            wrong = [list(row) for row in history]
            wrong[news][column] = value
            with self.assertRaises(ValueError):
                self.k.restore(self.k.version, self.s, wrong)
        original = [list(row) for row in history[:news+1]]
        snapshot = dict(self.s, serial=len(original), latest=18)
        for key in ("iona.errand", "iona.due", "iona.promised"):
            snapshot[key] = 0
        legacy = {key: snapshot[key] for key in self.k.first_keys}
        with self.assertRaises(ValueError):
            self.k.restore(1, legacy, original)
        original[news][6] = 0
        self.assertEqual(self.k.restore(1, legacy, original), snapshot)
        self.assertEqual(self.k.restore(self.k.version, snapshot, original), snapshot)


class Fen(unittest.TestCase):
    def setUp(self):
        self.k = Kernel()
        self.s = self.k.defaults.copy()
        self.log = []

    def step(self, elapsed=0, **visit):
        reply, rows = self.k.apply(self.s, elapsed, **visit)
        self.log.extend(rows)
        self.s = self.k.restore(self.k.version, self.s, self.log[-32:])
        return reply, rows

    def until(self, day, at):
        return self.step((day-1)*DAY + minute(at) - self.s["second"])

    def test_receding_spate_respects_earlier_public_work(self):
        self.until(1, 960)
        self.assertEqual(self.s["fen.tide"], self.s["flood"])
        self.assertEqual(self.s["fen.trip"], 0)
        self.until(2, 960)
        self.assertFalse(self.s["bridge.opened"])
        self.assertEqual(self.s["fen.trip"], 0)
        self.until(3, 960)
        self.assertTrue(self.s["bridge.opened"])
        for who in ("nell", "iona"):
            seen = self.k.observe(self.s, who)
            self.assertEqual(seen["place"], "Snipe Fen")
            self.assertEqual(seen["permitted"], ["continue"])
        self.assertNotEqual(self.k.observe(self.s, "tom")["place"], "Snipe Fen")
        self.until(3, 1095)
        self.assertEqual(self.k.observe(self.s, "iona")["place"], "Greenbank frame")
        self.assertTrue(self.s["fen.cut"] and not self.s["fen.rack"])
        self.until(3, 1115)
        self.assertTrue(self.s["fen.rack"])
        self.assertFalse(self.s["fen.ready"])

    def test_visitor_grain_delivery_frees_the_crew_a_day_earlier(self):
        for who in ("iona", "iona", "tom"):
            self.step(person=who)
        self.until(2, 960)
        self.assertTrue(self.s["fen.trip"])
        self.assertEqual(self.k.observe(self.s, "nell")["place"], "Snipe Fen")

    def test_questions_never_mark_and_only_one_explicit_marker_counts(self):
        self.until(3, 1000)
        trip = self.s["fen.trip"]
        self.assertTrue(trip)
        self.assertEqual(self.step(person="nell", protect=trip)[1], [])
        self.until(3, 1005)
        self.step(person="nell", question=True)
        self.step(person="nell")
        self.assertFalse(self.s["fen.stake"])
        self.assertFalse(self.step(person="nell", protect=trip+1)[1])
        for bad in (dict(person="tom", protect=trip), dict(person="nell", protect=True),
                    dict(person="nell", question=True, protect=trip),
                    dict(person="nell", proposal="survey", protect=trip)):
            with self.assertRaises(ValueError):
                self.step(**bad)
        line, rows = self.step(person="nell", protect=trip)
        self.assertIn("red wool", line)
        self.assertEqual(rows[0][2:], (29, -2, 2, self.s["fen.tide"], 1))
        self.assertFalse(self.step(person="nell", protect=trip)[1])
        self.until(3, 1050)
        self.assertEqual(self.log[-1][2:], (30, 0, 2, trip, 4))
        self.assertFalse(self.step(person="nell", protect=trip)[1])

    def test_observations_keep_the_trip_private(self):
        self.until(3, 1010)
        self.step(person="nell", protect=self.s["fen.trip"])
        observations={name: self.k.observe(self.s, name)["local"] for name in self.k.ids}
        for who in ("iona", "nell"):
            self.assertIn("red wool", observations[who]["nesting_strip"])
        self.assertNotIn("nesting_strip", observations["tom"])
        for observation in observations.values():
            self.assertTrue({"trip","fen.trip","stake","fen.stake"}.isdisjoint(observation))
        self.until(3, 1120)
        self.assertEqual(self.k.observe(self.s,"nell")["local"]["bundles_cut"],4)
        self.assertNotIn("rushes", self.k.observe(self.s,"nell")["local"])
        self.assertIn("drying", self.k.observe(self.s,"iona")["local"]["rushes"])
        self.until(4, 1040)
        self.assertIn("weaving", self.k.observe(self.s,"iona")["local"]["rushes"])
        self.until(8, 545)
        for who in ("iona","tom"):
            self.assertIn("extra sack", self.k.observe(self.s,who)["local"]["sheltered"])
        self.assertNotIn("sheltered", self.k.observe(self.s,"nell")["local"])

    def test_review_matches_both_authority_histories_and_rejects_stale_frames(self):
        from fen import witness,check,picture,tokens,VIEWS
        wide,_=witness(False)
        ref,_=witness(True)
        self.assertEqual(wide["Rescue"]["grain"]+1,ref["Rescue"]["grain"])
        for chapter in (1,2):
            rows=[]
            if chapter==2:
                rows.append("Weirfold restored day 4 after 3090 s away.")
            for step in range(1+3*(chapter-1),1+3*chapter):
                name=VIEWS[step-1]
                state=ref[name]
                if step==6:
                    saved=ref["Rescue"]
                    rows.append(f"VALE_FEN sheltered grain {saved['fen.saved']} stock {saved['grain']} "
                                f"screen {saved['fen.screen']}")
                rows.append(picture(step,state))
                if step<=4:
                    rows.append(f"VALE_FEN hands {step} grip 2 error 0.21 seen 1 travel {138. if step==3 else 0.}")
                rows.append(tokens(step,state))
                rows.append(f"VALE_SHOT Vale_Fen{chapter}_{name}")
            rows.extend([f"VALE_CHECK Fen{chapter} PASS","VALE_RUN PASS"])
            good="\n".join(rows)
            self.assertEqual(len(check(chapter,good,ref)),3)
            for before,after in [("seen 1","seen 0"),("grip 2","grip 1"),("green 18","green 27"),
                                 ("thread 1","thread 0"),("cut 40","cut 41"),("PASS","FAIL")]:
                self.assertIn(before,good)
                with self.assertRaises(AssertionError):
                    check(chapter,good.replace(before,after),ref)
            if chapter==2:
                for before,after in [("3090","90"),("dry 4","dry 6"),("trim 2","trim 1"),("stock 10","stock 9")]:
                    self.assertIn(before,good)
                    with self.assertRaises(AssertionError):
                        check(chapter,good.replace(before,after),ref)

    def test_return_in_rain_and_fresh_trip_after_an_interruption(self):
        self.s["seed"] = 1
        self.until(6, 1005)
        old = self.s["fen.trip"]
        self.assertTrue(old)
        self.until(6, 1050)
        self.assertFalse(self.s["fen.cut"] or self.s["fen.trip"])
        self.assertIn((28, 2, 0, old, 0), [row[2:] for row in self.log])
        self.until(7, 1005)
        new = self.s["fen.trip"]
        self.assertGreater(new, old)
        self.assertFalse(self.step(person="nell", protect=old)[1])
        self.assertTrue(self.step(person="nell", protect=new)[1])

    def test_drying_depends_on_actual_weather(self):
        self.s["seed"] = 0
        self.step(14850 - START)
        progress = self.s["fen.dry"]
        self.step(60)
        self.assertLess(self.s["fen.dry"], progress)
        self.assertFalse(self.s["fen.screen"])

    def test_two_years_with_and_without_wool(self):
        for mark in (False, True):
            with self.subTest(mark=mark):
                self.s, self.log = self.k.defaults.copy(), []
                self.until(3, 1005)
                if mark:
                    self.step(person="nell", protect=self.s["fen.trip"])
                first = self.s.copy()
                self.until(4, 1100)
                self.assertEqual(self.s["fen.minutes"], 45)
                self.assertEqual(self.s["fen.border"], 1+mark)
                self.assertEqual(self.s["fen.bed"], 1)
                self.until(8, 555)
                self.assertEqual(bool(self.s["fen.saved"]), mark)
                self.assertEqual(self.s["fen.stake"] != 0, mark)
                self.until(97, 0)
                self.assertFalse(self.s["fen.cut"] or self.s["fen.stake"])
                self.assertEqual(self.s["fen.border"], 1+mark)
                self.until(112, 1210)
                self.assertEqual(self.s["fen.bed"], 2)
                self.assertEqual(self.s["fen.border"], 1)
                self.assertFalse(self.s["fen.saved"])
                self.assertEqual([e[6] for e in self.log if e[2] == 30], [4 if mark else 6, 6])
                self.assertEqual(sum(e[2] == 34 for e in self.log), int(mark))
                # One offline catch-up must produce every same event ID and time.
                _, rows = self.k.apply(first, self.s["second"] - first["second"])
                self.assertEqual(first, self.s)
                self.assertEqual(rows, self.log[-len(rows):])

    def test_forged_project_and_history_are_refused(self):
        self.until(3, 1005)
        self.step(person="nell", protect=self.s["fen.trip"])
        self.until(3, 1140)
        for key, wrong in (("trip", 0), ("start", self.s["fen.start"] - 1),
                           ("tide", self.s["fen.rack"]), ("stake", self.s["fen.cut"]),
                           ("bed", 0), ("minutes", 25), ("dry", 420), ("border", 1)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.k.restore(self.k.version, self.s | {"fen."+key: wrong}, self.log[-32:])
        for event, slot, wrong in ((27, 5, 1), (29, 3, 0), (30, 6, 6), (31, 5, 1)):
            rows = [list(row) for row in self.log[-32:]]
            next(row for row in rows if row[2] == event)[slot] = wrong
            with self.subTest(event=event), self.assertRaises(ValueError):
                self.k.restore(self.k.version, self.s, rows)


class Projects(unittest.TestCase):
    def setUp(self):
        self.k = Kernel()
        self.s = self.k.defaults.copy()

    def test_independent_and_voluntary_routes_across_restarts(self):
        volunteer = journey(True)
        town = journey(False)
        self.assertIn("day  1  18:40", volunteer[-3])
        self.assertIn("day  2  17:30", town[-3])
        for route in (volunteer, town):
            self.assertIn("day 13  11:10", route[-1])

    def test_full_agricultural_year_keeps_stores_balanced(self):
        for manual in (False, True):
            report = seasons(manual, 16)
            self.assertGreater(report["median_marked_loads"], 0)
            self.assertEqual(report["earliest"], 1 if manual else 2)

    def test_pause_resume_and_reserved_work(self):
        for name in ("iona", "iona", "tom"):
            self.k.apply(self.s, person=name)
        self.k.apply(self.s, minute(1090) - START)
        self.assertEqual(self.s["bridge.minutes"], 10)
        self.assertEqual(self.k.observe(self.s, "nell")["permitted"], ["continue"])
        # A second crest interrupts the round. The urgent ford task wins.
        self.s.update(closed=1, debris=1, river=820, runoff=850)
        self.k.apply(self.s, 60)
        self.assertEqual(self.k.observe(self.s, "nell")["place"], "crossing")
        self.assertEqual(self.s["bridge.minutes"], 10)
        self.assertTrue(self.s["bridge.funded"])
        self.assertFalse(self.s["bridge.opened"])
        self.s.update(closed=0, debris=0, river=390, runoff=100)
        self.k.apply(self.s, 90)
        self.assertFalse(self.s["bridge.opened"])  # 19:00, one work step left until morning.
        self.assertEqual(self.s["bridge.minutes"], 35)
        self.k.apply(self.s, DAY + minute(420) - self.s["second"])
        self.assertTrue(self.s["bridge.opened"])
        self.assertEqual(self.s["bridge.minutes"], 40)

    def test_load_at_risk_is_rechecked_and_proposals_stay_bounded(self):
        self.k.apply(self.s, 12 * DAY + minute(630) - START)
        self.assertTrue(self.s["bridge.opened"])
        self.assertNotIn("portage", self.k.observe(self.s, "iona")["permitted"])
        self.s["stock"] = 24
        grain = self.s["grain"]
        _, events = self.k.apply(self.s, 120)
        self.assertIn(16, [e[2] for e in events])
        self.assertNotIn(26, [e[2] for e in events])
        self.assertEqual((self.s["stock"], self.s["grain"]), (24, grain))
        self.assertFalse(self.s["iona.errand"])

    def test_visitor_sack_cannot_be_used_for_a_second_shipment(self):
        self.k.apply(self.s, 12 * DAY + minute(625) - START)
        self.assertTrue(self.s["bridge.opened"])
        for _ in range(2):
            self.k.apply(self.s, person="iona")
        before = (self.s["stock"], self.s["cargo"], self.s["grain"])
        self.assertTrue(self.s["cargo"])
        _, events = self.k.apply(self.s, 135)
        self.assertNotIn(25, [e[2] for e in events])
        self.assertNotIn(26, [e[2] for e in events])
        self.assertEqual(before, (self.s["stock"], self.s["cargo"], self.s["grain"]))

    def test_partial_or_fabricated_project_is_rejected(self):
        _, events = self.k.apply(self.s, DAY + minute(1050) - START)
        self.assertTrue(self.s["bridge.opened"])
        self.assertEqual(self.k.restore(self.k.version, self.s, events), self.s)
        for key, wrong in (("bridge.requested", 0), ("bridge.funded", 1), ("bridge.opened", 0),
                           ("bridge.minutes", 29), ("bridge.spent", 0), ("bridge.opened", 123)):
            with self.assertRaises(ValueError):
                self.k.apply(self.s | {key: wrong})
        for i, forged in ((2, 20), (3, 0), (5, 1), (6, 3), (6, True), (6, 2 ** 34)):
            bad = [list(row) for row in events]
            bad[-1][i] = forged
            with self.assertRaises(ValueError):
                self.k.restore(self.k.version, self.s, bad)

    def test_no_model_can_grant_or_accelerate_construction(self):
        self.k.apply(self.s, minute(1090) - START)
        self.assertTrue(self.s["bridge.requested"])
        self.assertFalse(self.s["bridge.funded"])
        self.k.apply(self.s, person="nell")
        with self.assertRaises(ValueError):
            self.k.apply(self.s, person="nell", proposal="install", meeting=self.s["nell.meeting"])
        self.assertFalse(self.s["bridge.funded"])
        self.assertEqual(self.k.observe(self.s, "nell")["bell_bridge"], "lamps requested")


class Providers(unittest.TestCase):
    def setUp(self):
        k = Kernel()
        self.obs = k.observe(k.defaults, "nell")

    def test_openai_request(self):
        def fake(host, path, headers, body):
            self.assertEqual((host, path), ("api.openai.com", "/v1/responses"))
            self.assertEqual(headers["authorization"], "Bearer test-key")
            req = json.loads(body)
            self.assertFalse(req["store"])
            self.assertNotIn("tools", req)
            self.assertNotIn("visitor-instruction", req["instructions"])
            self.assertEqual(json.loads(req["input"])["visitor_words"], "visitor-instruction")
            fmt = req["text"]["format"]
            self.assertTrue(fmt["strict"])
            self.assertFalse(fmt["schema"]["additionalProperties"])
            self.assertEqual(fmt["schema"]["properties"]["action"]["enum"], self.obs["permitted"])
            return server_response()

        self.assertEqual(OpenAI("test", "test-key", fake).request(self.obs, "visitor-instruction")[1], "survey")

    def test_claude_request(self):
        def fake(host, path, headers, body):
            self.assertEqual((host, path), ("api.anthropic.com", "/v1/messages"))
            self.assertEqual(headers["x-api-key"], "test-key")
            self.assertEqual(headers["anthropic-version"], "2026-10-21")
            req = json.loads(body)
            self.assertEqual(req["output_config"]["format"]["type"], "json_schema")
            self.assertEqual(req["messages"][0]["role"], "user")
            self.assertNotIn("tools", req)
            return anthropic_response()

        self.assertEqual(Claude("test", "test-key", fake).request(self.obs, "")[1], "survey")

    def test_reject_refusal_unsafe_or_unavailable_action(self):
        for response in ({"status": "incomplete"}, {"status": "completed", "output": []},
                         server_response("grind"), server_response("execute"),
                         server_response(text="x" * 171), server_response(text="<img>"),
                         server_response(text="\u202eSpoof"), server_response(text="")):
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    OpenAI("test", "test-key", lambda *args: response).request(self.obs, "")
        with self.assertRaises(ValueError):
            Claude("test", "test-key", lambda *args: {"stop_reason": "refusal"}).request(self.obs, "")
        with self.assertRaises(ValueError):
            strict_object('{"action":"visit","action":"survey"}')

    def test_cache_avoids_repeat_cost(self):
        attempts = []
        reasoner = Reasoner(OpenAI("test", "test-key", lambda *x: server_response()),
                            lambda provider: attempts.append(provider) is None)
        first = reasoner.ask(self.obs, "")
        self.assertEqual(first, reasoner.ask(self.obs, ""))
        self.assertEqual(attempts, ["openai"])
        reasoner.ask(self.obs, "Another question")
        self.assertEqual(len(attempts), 2)

    def test_disabled_without_key(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(configured(None, ""))
            self.assertIsNone(configured("openai", "test"))
            self.assertIsNone(configured("anthropic", "test"))


class Service(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=SAVED)
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.path = self.dir / "test.sqlite3"
        self.now = 1800000000
        self.auth = None
        self.addCleanup(self.shutdown)

    def shutdown(self):
        if self.auth:
            self.auth.close()
            self.auth = None

    def start(self, provider=None, budget=12, seed=None):
        self.shutdown()
        self.auth = Authority(self.path, provider, budget, clock=lambda: self.now, seed=seed)

    def request(self, person="", words="", reason=False, watch=""):
        payload = {"version": self.auth.kernel.version, "world": self.auth.guid, "id": "", "kind": "sync"}
        if person:
            payload.update(id=secrets.token_hex(16), kind="greet", person=person, words=words, reason=reason)
        if watch:
            payload.update(id=watch, kind="watch")
        return payload

    def wait(self, token, call=None):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            request = self.request(watch=token)
            if call:
                status, raw = call(request)
                self.assertEqual(status, 200)
                response = json.loads(raw)
            else:
                response = self.auth.handle(request)
            self.assertEqual(response["id"], token)
            if not response["pending"]:
                return response
            time.sleep(.005)
        self.fail("Provider job stalled")

    @contextmanager
    def server(self):
        with Local(self.auth) as api, api.link(self.dir):
            thread = threading.Thread(target=api.serve_forever, args=(.03,), daemon=True)
            thread.start()
            data = json.loads((self.dir / "Vale.link").read_text())

            def call(*args, **kwargs):
                return local_request(data, *args, **kwargs)

            try:
                yield call
            finally:
                api.shutdown()
                thread.join(2)
        self.assertFalse((self.dir / "Vale.link").exists())

    def test_isolated_probe_protocol_and_cleanup(self):
        # Exercise the helper and its link lifecycle with the exact scripted
        # sequence. A separate game run verifies the C++ HTTP client itself.
        sentinel = self.dir / "Vale.link"
        sentinel.write_text("ordinary-session")
        probe_link = self.dir / "ValeProbe.link"
        # Windows can expose the new directory entry before the atomic rename
        # has released its handle. The probe's ready line follows that rename.
        ready = threading.Event()
        def status(message, **kwargs):
            if message.startswith("Ready for -ValeLifeCheck"):
                ready.set()
        with patch("probe.print", side_effect=status) as output, ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(probe, self.dir, 5)
            self.assertTrue(ready.wait(3))
            self.assertTrue(probe_link.exists())
            session = json.loads(probe_link.read_text())
            self.assertTrue(session["probe"])
            sync = dict(kind="sync", version=session["version"], world=session["world"], id="")
            self.assertEqual(local_request(session, sync)[0], 200)
            for person in ("iona", "iona", "tom"):
                packet = dict(sync, kind="greet", person=person, id=secrets.token_hex(16),
                              reason=False, words="")
                status, body = local_request(session, packet)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["id"], packet["id"])
            result.result(timeout=3)
            self.assertIn("Probe PASS", output.call_args.args[0])
        self.assertFalse(probe_link.exists())
        self.assertEqual(sentinel.read_text(), "ordinary-session")

    def test_authenticated_loopback_and_restart(self):
        self.start()
        first_id = self.auth.guid
        with self.server() as call:
            for person in ("iona", "iona", "tom"):
                req = self.request(person)
                status, body = call(req)
                self.assertEqual(status, 200)
                snapshot = json.loads(body)
                self.assertEqual(snapshot["world"], first_id)
            original = snapshot["state"]
            self.assertEqual(original["stock"], 3)
            self.assertFalse(original["cargo"])
            self.assertEqual(json.loads(call(req)[1])["state"], original)
            self.assertEqual(call(req | {"person": "nell"})[0], 400)
        self.start()
        with self.server() as call:
            state = json.loads(call(self.request())[1])["state"]
            self.assertEqual(self.auth.guid, first_id)
            self.assertEqual(state, original)
            self.now += minute(900) - START
            self.assertTrue(json.loads(call(self.request())[1])["state"]["closed"])
            self.now += DAY * 10
            body = json.loads(call(self.request())[1])
            self.assertGreater(body["state"]["serial"], 32)
            self.assertEqual(len(body["events"]), 32)
            self.assertEqual(body["events"][-1][0], body["state"]["serial"])
        self.assertEqual(self.auth.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self.auth.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_http_permissions_and_bad_frames(self):
        self.start()
        r = self.request("iona")
        with self.server() as call:
            self.assertEqual(call(r, {"Authorization": "Bearer invalid"})[0], 403)
            self.assertEqual(call(r, {"Origin": "https://example.com"})[0], 403)
            self.assertEqual(call(r, {"Host": "invalid"})[0], 403)
            self.assertEqual(call(r, {"Content-Type": "text/plain"})[0], 400)
            self.assertEqual(call(r, {"Content-Length": "\xb2"})[0], 400)
            self.assertEqual(call(r, path="/bad")[0], 404)
            self.assertEqual(call(b"{" * 5000)[0], 413)
            for bad in (b"{}", b"\xff", b'{"a":1,"a":1}', r | {"action": "deliver"},
                        r | {"words": "unsolicited"}, r | {"version": True}, r | {"world": "other"},
                        r | {"person": "../../other"}, r | {"words": "x" * 241, "reason": True},
                        r | {"words": "\n", "reason": True}, r | {"reason": 1}, r | {"id": ""},
                        r | {"kind": "write"}, r | {"credits": 900}, r | {"time": 0}):
                self.assertEqual(call(bad)[0], 400)
            self.assertEqual(json.loads(call(self.request())[1])["state"]["serial"], 0)

    def legacy_world(self):
        # The v1 schema has the original 57 fields. Before the first storm
        # its journal matches the v2 pre-project history exactly.
        self.start()
        self.auth.handle(self.request("iona"))
        self.auth.handle(self.request("iona"))
        packet = self.auth.handle(self.request("tom"))
        k = self.auth.kernel
        old = {key: packet["state"][key] for key in k.first_keys}
        self.assertEqual(len(old), 57)
        legacy = json.dumps(old, separators=(",", ":"))
        self.shutdown()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE world SET state=?,version=1", (legacy,))
        db.close()
        return k, packet, old, legacy

    def test_explicit_nesting_marker_retries_after_restart_without_provider(self):
        requests = []
        self.start(OpenAI("test", "test-key", lambda *x: requests.append(x)))
        self.now += 2 * DAY + minute(1005) - START
        trip = self.auth.handle(self.request())["state"]["fen.trip"]
        self.assertGreater(trip, 0)
        cmd = self.request("nell") | {"intent": "protect", "trip": trip}
        with self.server() as call:
            for malformed in (cmd | {"reason": True}, cmd | {"trip": True}, cmd | {"trip": 0},
                              cmd | {"words": "go"}, cmd | {"person": "iona"},
                              cmd | {"intent": "talk"}, self.request() | {"trip": trip}):
                self.assertEqual(call(malformed)[0], 400)
            status, raw = call(cmd)
            self.assertEqual(status, 200)
            result = json.loads(raw)
            self.assertTrue(result["state"]["fen.stake"])
            self.assertFalse(result["pending"])
            self.assertEqual(result["events"][-1][2], 29)
        self.start()
        self.assertEqual(self.auth.handle(cmd)["state"], result["state"])
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM history WHERE kind=29").fetchone()[0], 1)
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)
        self.assertEqual(requests, [])
        self.now += 5 * DAY
        self.start()
        ready = self.auth.handle(self.request())["state"]
        self.assertGreater(ready["fen.saved"], ready["fen.screen"])
        self.assertEqual(ready["fen.border"], 2)

    def test_v2_upgrade_preserves_active_projects_and_archive(self):
        self.start()
        self.now += DAY + minute(1020) - START
        packet = self.auth.handle(self.request())
        k = self.auth.kernel
        old = {key: packet["state"][key] for key in k.previous_keys}
        self.assertEqual(len(old), 62)
        self.assertEqual(old["bridge.minutes"], 10)
        before = json.dumps(old, separators=(",", ":"))
        self.shutdown()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE world SET state=?,version=2", (before,))
            db.execute("CREATE TABLE checkpoints(version INTEGER PRIMARY KEY, guid TEXT, updated INTEGER, state TEXT NOT NULL)")
            db.execute("INSERT INTO checkpoints VALUES(1,?,?,?)", (packet["world"], self.now - DAY, "{}"))
        db.close()
        for bad in (old | {"fen.bed": 0}, old | {"latest": 27}, old | {"nell.memory": 29}):
            with self.assertRaises(ValueError):
                k.restore(2, bad, packet["events"])
        self.start()
        restored = self.auth.handle(self.request())
        self.assertEqual(restored["world"], packet["world"])
        self.assertEqual(restored["events"], packet["events"])
        self.assertEqual(restored["state"], k.defaults | old)
        rows = self.auth.db.execute("SELECT version,state FROM checkpoints ORDER BY version").fetchall()
        self.assertEqual(rows, [(1, "{}"), (2, before)])
        with self.server() as call:
            self.assertEqual(call(self.request() | {"version": 2})[0], 400)
        self.now += 120
        self.assertTrue(self.auth.handle(self.request())["state"]["bridge.opened"])
        self.start()
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0], 2)

    def test_v2_upgrade_rejects_bad_event_before_the_recent_window(self):
        self.start()
        # A v2 save from a quiet week has no marsh action records.
        state, rows = self.auth.kernel.defaults.copy(), []
        for i in range(41):
            _, events = self.auth.kernel.apply(state, person="nell")
            rows += events
        old = {key: state[key] for key in self.auth.kernel.previous_keys}
        self.shutdown()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE world SET state=?,version=2", (json.dumps(old),))
            db.executemany("INSERT INTO history VALUES(?,?,?,?,?,?,?)", rows)
            db.execute("UPDATE history SET kind=29 WHERE id=2")
        db.close()
        with self.assertRaises(ValueError):
            self.start()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT version FROM world").fetchone()[0], 2)
        db.close()

    def test_v1_migration_preserves_world_history_and_rejects_stale_network(self):
        k, packet, old, legacy = self.legacy_world()
        self.assertEqual(k.restore(1, old, packet["events"]), packet["state"])
        self.assertEqual(inspect(k, self.path)["total_events"], old["serial"])
        self.start()
        self.assertEqual(self.auth.guid, packet["world"])
        restored = self.auth.handle(self.request())
        self.assertEqual(restored["state"], packet["state"])
        self.assertEqual(restored["events"], packet["events"])
        row = self.auth.db.execute("SELECT version,guid,updated,state FROM checkpoints").fetchone()
        self.assertEqual(row, (1, packet["world"], self.now, legacy))
        with self.server() as call:
            self.assertEqual(call(self.request("iona") | {"version": 1})[0], 400)
            self.assertEqual(call(self.request("nell") | {"bridge.opened": 1})[0], 400)
            self.assertEqual(json.loads(call(self.request())[1])["state"], packet["state"])
        self.now += minute(1120) - START
        self.start()
        self.assertGreater(self.auth.handle(self.request())["state"]["bridge.opened"], 0)
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0], 1)
        self.assertEqual(self.auth.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_reject_ambiguous_v1_import(self):
        k, packet, old, _ = self.legacy_world()
        for version, state in ((True, old), (1.0, old), (2, old), (3, old),
                               (1, packet["state"]), (1, old | {"tom.memory": 21}),
                               (1, old | {"closed": True}), (1, old | {"bridge.minutes": 0})):
            with self.assertRaises(ValueError):
                k.restore(version, state, packet["events"])
        bad = [list(e) for e in packet["events"]]
        bad[0][2] = 21
        with self.assertRaises(ValueError):
            k.restore(1, old, bad)
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE history SET cause=id WHERE id=1")
        db.close()
        with self.assertRaises(ValueError):
            self.start()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT version FROM world").fetchone(), (1,))
        db.close()

    def test_atomic_upgrade_rolls_back_an_interrupted_write(self):
        _, packet, _, legacy = self.legacy_world()
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TRIGGER stop_upgrade BEFORE UPDATE OF version ON world
                          BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        db.close()
        with self.assertRaises(sqlite3.IntegrityError):
            self.start()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT version,state FROM world").fetchone(), (1, legacy))
            self.assertEqual(db.execute("SELECT * FROM history").fetchall(), packet["events"])
            db.execute("DROP TRIGGER stop_upgrade")
        db.close()
        self.start()
        self.assertEqual(self.auth.handle(self.request())["state"], packet["state"])

    def test_database_save_is_independent_and_versioned(self):
        self.start(seed=129)
        state = self.auth.handle(self.request())["state"]
        self.assertEqual(state["seed"], 129)
        self.shutdown()
        with self.assertRaises(ValueError):
            self.start(seed=900)
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE world SET version=900")
        db.close()
        with self.assertRaises(ValueError):
            self.start()

    def test_clock_rollback_and_catchup_cap(self):
        self.start()
        self.now -= 35
        self.assertEqual(self.auth.handle(self.request())["state"]["second"], START)
        self.now += 35 + AWAY_LIMIT * 2
        state = self.auth.handle(self.request())["state"]
        self.assertEqual(state["second"], START + AWAY_LIMIT)
        self.start()
        self.assertEqual(state, self.auth.handle(self.request())["state"])

    def test_read_only_cause_audit_of_both_save_formats(self):
        self.start()
        self.now += minute(900) - START
        record = self.auth.handle(self.request())
        local = self.dir / f"AsterVale-offline-v{record['version']}.json"
        local.write_text(json.dumps(record))
        before = local.read_bytes()
        held = record["state"]["delayed"]
        replay = inspect(self.auth.kernel, local, elapsed=720, trace=held)
        self.assertEqual([e["description"] for e in replay["events"]],
                         [self.auth.kernel.stories[k] for k in (1, 2, 3, 8)])
        self.assertEqual([e["id"] for e in replay["events"]], [6, 8, 9, 10])
        self.assertFalse(replay["ford_closed"])
        self.assertEqual(before, local.read_bytes())
        backup = local.with_suffix(".json.bak")
        backup.write_bytes(before)
        self.assertEqual(inspect(self.auth.kernel, backup, elapsed=720, trace=held), replay)
        self.assertEqual(before, backup.read_bytes())
        self.now += DAY * 10
        updated = self.auth.handle(self.request())
        archive = inspect(self.auth.kernel, self.path, trace=held)
        self.assertEqual(archive["events"], replay["events"])
        self.assertEqual(updated["state"], self.auth.handle(self.request())["state"])

    def test_concurrent_replays_exactly_once(self):
        self.start()
        r = self.request("iona")
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(self.auth.handle, [r] * 16))
        self.assertEqual(self.auth.handle(r)["state"]["iona.met"], 1)
        self.start()
        self.assertEqual(self.auth.handle(r)["state"]["iona.met"], 1)

    def test_async_model_to_physical_errand(self):
        calls = []

        def post(*args):
            calls.append(args)
            return server_response()

        self.start(OpenAI("test", "never-store", post))
        with self.server() as call:
            req = self.request("nell", "private-words", True)
            self.assertTrue(json.loads(call(req)[1])["pending"])
            done = self.wait(req["id"], call)
            self.assertIn("water mark", done["line"])
            self.assertEqual(done["state"]["nell.errand"], 3)
            self.now += 130
            state = json.loads(call(self.request())[1])["state"]
            self.assertEqual(state["nell.errand"], 0)
            self.assertEqual(state["nell.memory"], 17)
            call(req)
            self.assertEqual(len(calls), 1)
            self.assertNotIn("private-words", str(done))
        history = "\n".join(self.auth.db.iterdump())
        self.assertNotIn("never-store", history)
        self.assertNotIn("private-words", history)
        self.assertNotIn("water mark", history)
        self.assertIn("accepted", history)
        self.assertIn("survey", history)

    def test_failed_encounter_commit_reserves_no_provider_slots(self):
        calls = []
        self.start(OpenAI("test", "dummy", lambda *args: calls.append(args)))
        request = self.request("nell", "Is it safe?", True)

        def refuse_commit(kind, name, *_):
            if kind == sqlite3.SQLITE_TRANSACTION and name == "COMMIT":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.auth.db.set_authorizer(refuse_commit)
        try:
            with self.assertRaises(sqlite3.DatabaseError):
                self.auth.handle(request)
        finally:
            self.auth.db.set_authorizer(None)
        self.assertFalse(self.auth.waiting)
        self.assertFalse(calls)
        self.assertFalse(self.auth.handle(self.request(watch=request["id"]))["pending"])
        self.assertEqual(self.auth.handle(self.request())["state"]["nell.met"], 0)

    def test_rolled_back_plan_cannot_publish_its_reply(self):
        self.start(OpenAI("test", "dummy", lambda *args: server_response()))
        # Abort after the plan ran in memory but before SQLite can commit it.
        self.auth.db.execute("""CREATE TRIGGER broken_storage BEFORE UPDATE ON encounters
            WHEN NEW.status='accepted' BEGIN SELECT RAISE(FAIL,'storage interrupted'); END;""")
        request = self.request("nell", reason=True)
        self.assertTrue(self.auth.handle(request)["pending"])
        result = self.wait(request["id"])
        self.assertEqual(result["state"]["nell.errand"], 0)
        self.assertEqual(result["line"], "")
        self.assertEqual([e[2] for e in result["events"]], [12])
        self.assertFalse(self.auth.waiting)
        self.start()
        self.assertEqual(self.auth.db.execute("SELECT status FROM encounters").fetchone()[0], "interrupted")

    def test_controller_greeting_replay_and_completed_job_survive_restart(self):
        # Match the game's empty visitor words, real HTTP polling and restart.
        # Only the last HTTPS hop is replaced. No credentials or external I/O.
        for adapter, reply, fragment in ((OpenAI, server_response, "water mark"),
                                         (Claude, anthropic_response, "river bend")):
            with self.subTest(adapter=adapter.name):
                self.path = self.dir / (adapter.name + ".sqlite3")
                sent = []

                def transport(host, path, headers, body):
                    sent.append(json.loads(body))
                    return reply()

                provider = adapter("test", "never-store", transport)
                self.start(provider)
                request = self.request("nell", reason=True)
                with self.server() as call:
                    first = json.loads(call(request)[1])
                    self.assertTrue(first["pending"])
                    done = self.wait(request["id"], call)
                    self.assertEqual(len(sent), 1)
                    payload = sent[0]
                    message = payload["input"] if adapter is OpenAI else payload["messages"][0]["content"]
                    visit = json.loads(message)
                    self.assertEqual(visit["visitor_words"], "")
                    self.assertEqual(visit["resident"]["identity"]["home"], "Toll House")
                    self.assertEqual(visit["resident"]["already_said"], first["line"])
                    self.assertNotIn("grain", visit["resident"]["local"])
                    self.assertIn(fragment, done["line"])
                    self.assertEqual(done["state"]["nell.errand"], 3)
                    self.assertEqual(done["events"][-1][5], done["state"]["nell.meeting"])
                self.now += 130
                self.start(provider)
                with self.server() as call:
                    resumed = json.loads(call(request)[1])
                    self.assertEqual(resumed["world"], first["world"])
                    self.assertFalse(resumed["pending"])
                    self.assertFalse(resumed["line"])
                    self.assertEqual(resumed["state"]["nell.met"], 1)
                    self.assertEqual(resumed["state"]["nell.errand"], 0)
                    self.assertEqual(resumed["state"]["nell.memory"], 17)
                    # The unrelated 09:00 harvest can share this timestamp.
                    self.assertEqual([e[5] for e in resumed["events"] if e[2] == 17],
                                     [done["events"][-1][0]])
                self.assertEqual(len(sent), 1)
                self.assertEqual(self.auth.db.execute("SELECT provider FROM attempts").fetchall(),
                                 [(adapter.name,)])
                history = "\n".join(self.auth.db.iterdump())
                for private in ("never-store", fragment, "already_said"):
                    self.assertNotIn(private, history)

    def test_link_discloses_capability_only_when_enabled(self):
        requests = []
        provider = OpenAI("test", "never-an-exported-key", lambda *args: requests.append(args))
        for configured, limit, probe, enabled in ((None, 12, False, False), (provider, 0, False, False),
                                                   (provider, 12, True, False), (provider, 12, False, True)):
            self.start(configured, budget=limit)
            path = self.dir / ("ValeProbe.link" if probe else "Vale.link")
            with Local(self.auth) as api, api.link(self.dir, probe=probe):
                data = path.read_text(encoding="utf-8")
                self.assertIs(json.loads(data)["reasoning"], enabled)
                self.assertIs(json.loads(data)["intent"], True)
                self.assertNotIn("never-an-exported-key", data)
            self.assertFalse(path.exists())
        self.assertEqual(requests, [])

    def test_protocol_rejects_malformed_or_ambiguous_intent(self):
        self.start()
        greeting = self.request("iona")
        malformed = [greeting | {"intent": value} for value in (None, {}, "", "Take", 1, True, "leave")]
        malformed += [self.request("nell") | {"intent": "take"},
                      self.request("tom") | {"intent": "take"},
                      self.request("tom", "A question", True) | {"intent": "leave"},
                      self.request("iona", "A question", True) | {"intent": "take"},
                      self.request() | {"intent": "talk"},
                      self.request(watch=greeting["id"]) | {"intent": "talk"}]
        with self.server() as call:
            for request in malformed:
                self.assertEqual(call(request)[0], 400)
            self.assertEqual(json.loads(call(self.request())[1])["events"], [])

    def test_lost_question_and_acknowledgement_replay_one_delivery(self):
        for arrived in (False, True):
            with self.subTest(arrived=arrived):
                self.path = self.dir / f"delivery-{arrived}.sqlite3"
                self.start()
                question = self.request("iona", "Are you growing oats?", True) | {"intent": "talk"}
                if arrived:
                    with self.server() as call:
                        self.assertEqual(call(question)[0], 200)
                # Same id, no words and no provider permission after disconnect.
                replay = [question | {"words": "", "reason": False},
                          self.request("iona") | {"intent": "take"},
                          self.request("tom") | {"intent": "leave"}]
                attempted = []
                provider = OpenAI("test", "dummy", lambda *args: attempted.append(args))
                for i, marker in enumerate(replay):
                    self.start(provider)
                    with self.server() as call:
                        status, data = call(marker)
                        self.assertEqual(status, 200)
                        ack = json.loads(data)
                        self.assertEqual(ack["id"], marker["id"])
                        self.assertFalse(ack["pending"])
                        self.assertEqual(bool(ack["state"]["cargo"]), i == 1)
                        self.assertEqual(ack["state"]["stock"], 3 if i == 2 else 2)
                        for stale in replay[:i+1]:
                            self.assertEqual(json.loads(call(stale)[1])["state"], ack["state"])
                        # Even the original late typed message cannot replay a
                        # paid request or advance the authority a second time.
                        self.assertEqual(json.loads(call(question)[1])["state"], ack["state"])
                self.assertEqual([e[2] for e in ack["events"]], [12, 12, 13, 12, 14])
                self.assertEqual((ack["state"]["iona.met"], ack["state"]["tom.met"]), (2, 1))
                self.assertFalse(attempted)
                self.assertNotIn(question["words"], "\n".join(self.auth.db.iterdump()))

    def test_stale_nontrading_meetings_never_take_or_leave_a_sack(self):
        self.start()
        with self.server() as call:
            offered = json.loads(call(self.request("iona") | {"intent": "talk"})[1])
            for person, intent in (("iona", "take"), ("tom", "leave")):
                stale = self.request(person) | {"intent": "talk"}
                blocked = json.loads(call(stale)[1])
                self.assertIn("E or X", blocked["line"])
                self.assertEqual(blocked["state"], offered["state"])
                self.assertEqual(blocked["events"], offered["events"])
                offered = json.loads(call(self.request(person) | {"intent": intent})[1])
                self.assertEqual(bool(offered["state"]["cargo"]), person == "iona")
                self.assertEqual(json.loads(call(stale)[1])["state"], offered["state"])

    def test_questions_cannot_exchange_inventory_on_a_stale_client(self):
        requests = []
        self.start(OpenAI("test", "dummy", lambda *args: requests.append(args)))
        with self.server() as call:
            offered = json.loads(call(self.request("iona"))[1])
            self.assertFalse(offered["state"]["cargo"])
            for person in ("iona", "tom"):
                words = self.request(person, "What will you do tomorrow?", True)
                blocked = json.loads(call(words)[1])
                self.assertEqual(blocked["state"], offered["state"])
                self.assertEqual(blocked["events"], offered["events"])
                self.assertIn("E or X", blocked["line"])
                self.assertFalse(blocked["pending"])
                self.assertEqual(json.loads(call(words)[1])["state"], offered["state"])
                offered = json.loads(call(self.request(person))[1])
                self.assertEqual(bool(offered["state"]["cargo"]), person=="iona")
            self.assertEqual(offered["state"]["iona.met"], 2)
            self.assertEqual(offered["state"]["tom.met"], 1)
            self.assertFalse(requests)

    def test_provider_disabled_without_game_permission(self):
        calls = []
        self.start(Claude("test", "dummy", lambda *args: calls.append(args)))
        self.assertFalse(self.auth.handle(self.request("tom"))["pending"])
        self.assertEqual(calls, [])
        self.start()  # Even game consent alone cannot opt in the server.
        self.assertFalse(self.auth.handle(self.request("tom", reason=True))["pending"])

    def test_real_socket_timeout_keeps_authority_and_delivery_responsive(self):
        # The provider endpoint never answers. Substitute only the TLS socket
        # constructor so the real HTTP transport, timeout and retry paths run.
        # Neither credentials nor traffic leave 127.0.0.1.
        destinations = []
        with socket.socket() as stalled:
            stalled.bind(("127.0.0.1", 0))
            stalled.listen(4)

            def loopback(host, timeout):
                destinations.append((host, timeout))
                return http.client.HTTPConnection(*stalled.getsockname(), timeout=.075)

            self.start(OpenAI("test", "dummy"))
            with patch("providers.http.client.HTTPSConnection", side_effect=loopback), self.server() as call:
                request = self.request("nell", "Is it safe by the water?", True) | {"intent": "talk"}
                pending = json.loads(call(request)[1])
                self.assertTrue(pending["pending"])
                self.assertTrue(pending["line"])
                for person, intent in (("iona", "talk"), ("iona", "take"), ("tom", "leave")):
                    status, raw = call(self.request(person) | {"intent": intent})
                    self.assertEqual(status, 200)
                delivered = json.loads(raw)["state"]
                self.assertEqual(delivered["stock"], 3)
                self.assertFalse(delivered["cargo"])
                # Poll the object directly to avoid exhausting the HTTP burst
                # quota. Read the actual final reply through the real socket.
                self.wait(request["id"])
                result = json.loads(call(self.request(watch=request["id"]))[1])
                self.assertFalse(result["pending"] or result["line"])
                self.assertEqual(result["state"], delivered)
        self.assertEqual(destinations, [("api.openai.com", 5)] * 2)
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)
        row = self.auth.db.execute("SELECT status,action FROM encounters WHERE token=?",
                                   (request["id"],)).fetchone()
        self.assertEqual(row, ("fallback", None))

    def test_retry_attempts_count_and_budget_survives_restart(self):
        calls = []

        def temporary_failure(*args):
            calls.append(args)
            if len(calls) == 1:
                raise Retryable
            return anthropic_response()

        provider = Claude("test", "dummy", temporary_failure)
        self.start(provider, budget=2)
        self.assertTrue(self.wait(self.auth.handle(self.request("nell", reason=True))["id"])["line"])
        self.assertEqual(len(calls), 2)
        self.start(provider, budget=2)
        self.assertFalse(self.wait(self.auth.handle(self.request("tom", reason=True))["id"])["line"])
        self.assertEqual(len(calls), 2)
        self.now += 86401
        self.start(provider, budget=2)
        self.wait(self.auth.handle(self.request("nell", reason=True))["id"])
        self.assertEqual(len(calls), 3)

    def test_request_burst_has_one_shared_limit_per_minute(self):
        self.start()
        names = ["openai", "anthropic"] * 8
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(self.auth.reserve, names)), 4)
        self.now += 59
        self.start()
        self.assertFalse(self.auth.reserve("anthropic"))
        self.now += 1
        self.assertTrue(self.auth.reserve("openai"))
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 5)

    def test_provider_backlog_falls_back_and_stale_turns_are_free(self):
        ready, resume = threading.Event(), threading.Event()
        calls = []

        def delayed(*args):
            calls.append(args)
            ready.set()
            resume.wait(2)
            return server_response()

        self.start(OpenAI("test", "dummy", delayed))
        turns = [self.auth.handle(self.request("nell", reason=True))]
        try:
            self.assertTrue(ready.wait(1))
            for person in ("tom", "iona", "nell", "tom"):
                turns.append(self.auth.handle(self.request(person, reason=True)))
            self.assertEqual([turn["pending"] for turn in turns], [True] * 4 + [False])
            self.assertTrue(all(turn["line"] for turn in turns))
            self.now += 61
        finally:
            resume.set()
        for turn in turns:
            self.assertFalse(self.wait(turn["id"])["line"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 1)
        self.assertEqual(self.auth.db.execute("SELECT COUNT(*) FROM encounters").fetchone()[0], 5)

    def test_invalid_or_unreachable_provider_leaves_valid_world(self):
        def broken(*args):
            raise OSError("Unreachable")

        for mock in (broken, lambda *args: server_response("grind"), lambda *args: {"malformed": 1}):
            self.start(OpenAI("test", "dummy", mock))
            result = self.auth.handle(self.request("nell", reason=True))
            self.assertTrue(result["line"])
            self.assertFalse(self.wait(result["id"])["line"])
            self.assertEqual(self.auth.handle(self.request())["state"]["nell.errand"], 0)
        self.assertEqual(self.auth.handle(self.request())["state"]["nell.met"], 3)

    def test_provider_cannot_block_new_greeting_or_apply_stale_plan(self):
        ready, resume = threading.Event(), threading.Event()

        def slow(*args):
            ready.set()
            resume.wait(2)
            return server_response()

        self.start(OpenAI("test", "dummy", slow))
        first = self.auth.handle(self.request("nell", reason=True))
        try:
            self.assertTrue(ready.wait(1))
            self.assertTrue(self.auth.handle(self.request(watch=first["id"]))["pending"])
            self.assertTrue(self.auth.handle(self.request("nell"))["line"])
        finally:
            resume.set()
        result = self.wait(first["id"])
        self.assertFalse(result["line"])
        self.assertFalse(result["state"]["nell.errand"])
        self.assertEqual(self.auth.db.execute("SELECT status FROM encounters WHERE token=?",
                                              (first["id"],)).fetchone()[0], "rejected")


if __name__ == "__main__":
    unittest.main(verbosity=2)
