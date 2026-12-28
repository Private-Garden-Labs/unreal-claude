"""Compare both Development game observations with private SQLite replays.

Run after Proof.ps1 -Group Market or People. Nothing is written to either
review folder. A missing stock refresh must fail even if the kernel passed.
"""
import argparse
import re
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from bell import require
from build_kernel import PROJECT
from check_workers import canvas
from market import witness


def check(text, route, case, *, legacy=False, pre_chute=False, kernels=False):
    require(sum((legacy, pre_chute, kernels)) <= 1, "Use only one capture format")
    require(route in (1, 2), "Unknown market route")
    require("VALE_RUN PASS" in text and "VALE_RUN FAIL" not in text, "Incomplete game observation")
    require(not re.search(r"VALE_CHECK \S+ FAIL", text), "A game assertion failed")
    spoken = re.findall(r"VALE_MARKET day 1 turn (\d+) (.+?)    (.+)$", text, re.M)
    expected = [(str(i), name, words) for i, (name, words) in enumerate(case["captions"], 1)]
    require(spoken == expected, "The six on-site speakers or lines differed from the negotiation")
    turns = re.findall(r"VALE_CHECK MarketTurn(\d+) PASS range ([\d.]+) cm", text)
    require([int(i) for i, _ in turns] == list(range(1, 7)), "Missing turn or facing check")
    require(all(315 <= float(r) <= 770 for _, r in turns), "The observer was outside earshot")
    worker = {"iona": 0, "tom": 1}[case["worker"]]
    require(f"VALE_CHECK MarketJourney PASS worker {worker} at mill" in text, "Wrong worker at mill")
    if not legacy:
        require(re.search(rf"VALE_CHECK MarketLoad PASS carrier {worker} steps [1-9]\d*", text),
                "No visible carrier with planted steps")
        skid = re.search(rf"VALE_CHECK MarketSkid PASS worker {worker} at ([\d.]+) cm", text)
        require(skid and 88.8 <= float(skid.group(1)) <= 95.3, "Missing or displaced work position")
        transfer = f"VALE_HANDOFF resident {worker} from {case['before'][1]} to {case['after'][1]} on skid"
        require(text.count(transfer) == 1, "Delivery was skipped, repeated or credited to the wrong worker")
        require(text.find(f"VALE_SHOT Vale_Market{route}_Arrival") < skid.start() <=
                text.find(f"VALE_SHOT Vale_Market{route}_Handoff") < text.find(transfer) <
                text.find(f"VALE_SHOT Vale_Market{route}_Fulfilled"), "Unexpected physical delivery order")
    if not legacy and not pre_chute:
        offer = f"VALE_CHECK MarketOffer PASS on ground {int(route == 1)}"
        require(text.count(offer) == 1 and text.find(offer) < text.find("VALE_CHECK MarketTurn6 PASS"),
                "Market sample inconsistent with the final terms")
        pickup = "VALE_CHECK MarketPickup PASS"
        require(text.count(pickup) == int(route == 1), "Incorrect pickup or duplicate journey")
        if route == 1:
            require(text.find(offer) < text.find(pickup) < text.find("VALE_CHECK MarketLoad PASS"),
                    "The sample must be lifted before departure")
    if route == 2 and not legacy and not pre_chute:
        observed = re.findall(r"VALE_CHECK MarketPour PASS worker 1 error ([\d.]+) cm tilt ([\d.]+) deg", text)
        require(len(observed) == 1, "Missing or repeated pour at the chute")
        error, tilt = map(float, observed[0])
        require(0 <= error <= 2.5 and 104 <= tilt <= 117, "Miller lost contact or missed the receiver")
        require(text.find("VALE_SHOT Vale_Market2_Fulfilled") < text.find("VALE_CHECK MarketPour PASS") <
                text.find("VALE_SHOT Vale_Market2_Chute") < text.find("VALE_CHECK Market PASS"),
                "Pour should follow the exchange and precede the camera restore")
        if kernels or "VALE_KERNELS" in text:
            streams = list(re.finditer(r"VALE_KERNELS visible (\d+) bottom ([\d.]+) top ([\d.]+) cm", text))
            require(len(streams) == text.count("VALE_KERNELS") == 1, "Missing or repeated flow at the chute")
            number, bottom, top = map(float, streams[0].groups())
            require(52 <= number <= 104 and 0 <= bottom <= 5 and 17 <= top <= 42,
                    "Flow missed the receiver or emptied too soon")
            require(text.find("VALE_SHOT Vale_Market2_Fulfilled") < streams[0].start() <
                    text.find("VALE_CHECK MarketPour PASS"), "The stream must coincide with the tipped sack")
    else:
        require("VALE_KERNELS" not in text, "Unexpected kernel stream")
    a, b, flour, _ = case["after"]
    result = f"VALE_MARKET route {route} grain {a} stock {b} flour {flour} result {case['result']}"
    require(result in text, "Final game inventory or event differs from the SQLite replay")

    # The book and prop controller print a fresh VALE_STOCK record only when
    # their physical account changes. Match the last entry before each photo.
    stock = list(re.finditer(r"VALE_STOCK day 1 grain (\d+) mill (\d+) flour (\d+) .*? book 1", text))
    last = -1
    for phase, photo in (("before", "Arrival"), ("after", "Fulfilled")):
        end = text.find(f"VALE_SHOT Vale_Market{route}_{photo}")
        require(end > last, f"Missing or misordered {photo} capture")
        updates = [s for s in stock if last < s.start() < end]
        require(updates, f"No physical inventory update before {photo}")
        counts = tuple(map(int, updates[-1].groups()))
        require(counts == case[phase][:3], f"Stale exchange board before {photo}")
        last = end
    for phase, photo in (("before", "Arrival"), ("after", "Fulfilled")):
        farm, mill, _, _ = case[phase]
        visible = (f"VALE_CHECK MarketStores{phase.capitalize()} PASS farm {farm} mill {mill} "
                   f"blue {int(mill >= 3)} ledger 1")
        start = text.find(visible)
        end = text.find(f"VALE_SHOT Vale_Market{route}_{photo}")
        require(0 <= start < end, f"Actual visible sacks or ledger unverified at {photo}")
    require("VALE_CHECK Market PASS" in text, "Missing end-of-observation camera check")


def run(folder, route, *, legacy=False, pre_chute=False, kernels=False):
    case = witness(1, "none" if route == 1 else "delivered")
    text = (folder / "Game.log").read_text(encoding="utf-8-sig", errors="replace")
    check(text, route, case, legacy=legacy, pre_chute=pre_chute, kernels=kernels)
    names = [f"Turn{i}" for i in range(1, 7)] + ["Departure", "Arrival"]
    if not legacy:
        names.append("Handoff")
    names.append("Fulfilled")
    if route == 2 and not legacy and not pre_chute:
        names.append("Chute")
    unique = set()
    sizes = set()
    for shot in names:
        filename = f"Vale_Market{route}_{shot}.png"
        require(filename.removesuffix(".png") in text, f"Missing capture marker for {shot}")
        files = list(folder.rglob(filename))
        require(len(files) == 1 and files[0].stat().st_size > 64, f"Expected one capture for {shot}")
        dims, digest = canvas(files[0].read_bytes())
        require(digest not in unique, f"Repeated screenshot for {shot}")
        unique.add(digest)
        sizes.add(dims)
    require(len(sizes) == 1, "Market observation resolution changed")
    print(f"{folder.name} PASS. Six turns, {case['worker']} arrived. "
          f"Farm, mill, flour {case['before'][:3]} -> {case['after'][:3]}. "
          f"{len(names)} captures" + (" (legacy, no handoff)." if legacy else
                                     " (before the chute camera)." if pre_chute else "."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="The -Tag prefix supplied to Proof.ps1")
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--legacy", action="store_true", help="Older nine-frame review without handoff")
    layout.add_argument("--pre-chute", action="store_true", help="Ten frames per route, handoff only")
    layout.add_argument("--kernels", action="store_true", help="Require a measured stream in the grind capture")
    opts = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", opts.tag):
        parser.error("Expected a proof tag")
    for route in (1, 2):
        folder = PROJECT / "Saved" / "Vale" / "Review" / f"{opts.tag}Market{route}"
        try:
            run(folder, route, legacy=opts.legacy, pre_chute=opts.pre_chute, kernels=opts.kernels)
        except (OSError, ValueError, AssertionError) as error:
            raise SystemExit(f"{folder.name} FAILED. {error}") from None
