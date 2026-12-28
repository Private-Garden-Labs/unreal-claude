"""Audit wet surface contacts from a -ValeWeather or Headwaters game log.

Use the output of Measure-Rain.ps1 for the image comparison. Counts here
describe admitted contact sites, not visible pixels or the Niagara solver.
"""
import argparse
import json
import math
from pathlib import Path
import re
from statistics import median


def sediment(source):
    """Audit the actual River MID separately from the contact geometry.

    The Water material decodes optical coefficients from the two vectors.
    Inverse lengths here are in cm^-1. Scattering / extinction is unitless.
    """
    samples, errors = [], []
    for line in source.splitlines():
        if "ValeWater sediment=MI_River " not in line:
            continue
        fields = dict(re.findall(r"(\w+)=([\d.,+\-eE]+)", line.split("ValeWater sediment=", 1)[1]))
        try:
            row = {key: float(fields[key]) for key in
                   ("gauge", "fines", "rain", "wind", "near", "flatness", "roughness")}
            s, a = [[float(v) for v in fields[key].split(",")] for key in ("scatter", "absorb")]
        except (KeyError, ValueError):
            errors.append("incomplete silt readback")
            continue
        if (len(s) != 4 or len(a) != 4 or not all(math.isfinite(v) for v in (*row.values(), *s, *a))
                or min(s+a) <= 0. or not all(0. <= v <= 1. for v in row.values())):
            errors.append("invalid surface coefficients")
            continue
        scattering = [v*s[3]*.001 for v in s[:3]]
        extinction = [q+1./(v*a[3]) for q, v in zip(scattering, a)]
        samples.append(dict(row, sequence=len(samples), scatter=s, absorb=a,
                            lengths_cm=[round(1./v, 3) for v in extinction],
                            albedo=[round(q/v, 5) for q, v in zip(scattering, extinction)]))

    dry = [r for r in samples if r["fines"] <= .001 and r["rain"] < .01]
    swell = [r for r in samples if r["fines"] >= .98 and r["rain"] > .7]
    drain = [r for r in samples if r["fines"] <= .03 and r["rain"] < .01]
    if not (dry and swell and drain and dry[0]["sequence"] < swell[0]["sequence"] < drain[-1]["sequence"]):
        errors.append("expected clear, flooded and receding River material samples")
    else:
        clear, crest, after = dry[0], swell[-1], drain[-1]
        if (math.dist(clear["scatter"], (.52, .87, .78, .96)) > .002
                or math.dist(clear["absorb"], (32., 73., 61., 6.)) > .01):
            errors.append("clear River material changed")
        for start, peak, end in zip(clear["lengths_cm"], crest["lengths_cm"], after["lengths_cm"]):
            if not (start*.15 < peak < start*.94 and abs(end-start) < start*.08):
                errors.append("sediment must shorten transmission and clear on recession")
                break
        r, g, b = crest["albedo"]
        if not (.05 < b < g < r < .33 and r-b < .14):
            errors.append("expected muted warm suspended material at high stage")
        if not (crest["near"] > clear["near"] and crest["flatness"] < clear["flatness"]):
            errors.append("no storm ripple response")
    return dict(count=len(samples), dry=dry[:1], crest=swell[-1:], recession=drain[-1:], findings=errors)


def measure(source, fixture=False):
    expected = (525., -1880., 729.) if fixture else (-2780., -2020., 963.)
    required = ("amount", "attempts", "sheltered", "contacts", "active", "crowns",
                "waves", "farthest_cm", "samples", "p50_us", "p95_us")
    rows, findings = [], []
    for line in source.splitlines():
        if "ValeWater rain eye_cm=" not in line:
            continue
        fields = dict(re.findall(r"(\w+)=([\d.,+\-eE]+)", line.split("ValeWater rain ", 1)[1]))
        try:
            row = {key: float(fields[key]) for key in required}
            eye = tuple(float(value) for value in fields["eye_cm"].split(","))
        except (KeyError, ValueError):
            findings.append("incomplete rain report")
            continue
        if not (len(eye) == 3 and all(math.isfinite(q) for q in (*eye, *row.values())) and
                0 <= row["amount"] <= 1 and 0 <= row["active"] <= 384
                and 0 <= row["crowns"] <= min(row["active"], 128)
                and 0 <= row["waves"] <= row["active"] and 0 <= row["farthest_cm"] <= 2500.
                and 0 <= row["contacts"] + row["sheltered"] <= row["attempts"] <= 36*row["samples"]
                and 0 < row["p50_us"] <= row["p95_us"]):
            findings.append("rain bounds, position or timing violated")
            continue
        rows.append(dict(row, eye_cm=eye, sequence=len(rows)))

    wet = [r for r in rows if r["amount"] > .70 and math.dist(r["eye_cm"], expected) < .75]
    working = [r for r in wet if r["active"] > 20 and r["crowns"] >= 2]
    stopped = [r for r in rows if r["amount"] == 0 and not r["active"] and not r["crowns"]]
    if len(working) < 2:
        findings.append("no sustained wet impacts at the expected lens")
    if not stopped or not working or stopped[-1]["sequence"] <= working[-1]["sequence"]:
        findings.append("contacts did not drain after rain")
    if fixture and not any(r["waves"] >= 15 for r in rows):
        findings.append("no Gerstner wave contacts")
    if fixture and not any(r["sheltered"] for r in rows):
        findings.append("no landing rejection under shelter")
    if "Failed to compile Material" in source or "Fatal error" in source:
        findings.append("material or engine error")
    if not fixture:
        observations = {int(i): float(rate) for i, rate in re.findall(
            r"VALE_WEATHER (\d+) hour [^\n]*? rain ([.\d]+) wet ", source)}
        if ("VALE_RUN PASS" not in source or set(observations) != set(range(1, 10))
                or any(observations[i] < .70 for i in range(2, 6)) or observations[6] != 0.):
            findings.append("missing complete storm, recession and game confirmation")
    worst = max((row["p95_us"] for row in wet), default=0.)
    return dict(reports=len(rows), lens_cm=expected, storm_windows=len(wet),
                active_windows=len(working), drained=bool(stopped),
                storm_contacts=int(sum(r["contacts"] for r in wet)),
                storm_sheltered=int(sum(r["sheltered"] for r in wet)),
                median_active=median(r["active"] for r in wet) if wet else 0,
                max_active=int(max((r["active"] for r in wet), default=0.)),
                max_crowns=int(max((r["crowns"] for r in wet), default=0.)),
                max_wave_contacts=int(max((r["waves"] for r in rows), default=0.)),
                max_distance_cm=max((r["farthest_cm"] for r in rows), default=0.),
                max_storm_window_p95_us=worst,
                median_storm_window_p50_us=median(r["p50_us"] for r in wet) if wet else 0.,
                findings=findings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--fixture", action="store_true", help="Headwaters capture with swim and runoff")
    parser.add_argument("--silt", action="store_true", help="check the regional River material across the storm")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    source = args.log.read_text(encoding="utf-8-sig", errors="replace")
    result = measure(source, args.fixture)
    if args.silt:
        result["sediment"] = sediment(source)
        result["findings"].extend(result["sediment"]["findings"])
    report = json.dumps(result, indent=2)
    if args.report:
        args.report.write_text(report+"\n", encoding="utf-8")
    print(report)
    raise SystemExit(1 if result["findings"] else 0)
