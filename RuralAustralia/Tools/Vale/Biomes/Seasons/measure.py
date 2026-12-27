"""Verify the RGB measurements from paired scene-capture frames."""
from math import hypot


SITES = ("SaplingA", "SaplingB", "Elder", "Standard")


def check(rows):
    results = {}
    for site in SITES:
        r = {name: row[site] for name, row in rows.items()}
        full = r["Summer"]
        def distance(season):
            return hypot(full["red_green"]-r[season]["red_green"], full["blue_green"]-r[season]["blue_green"])
        if distance("Reference") > .022 or abs(full["pixels"]/r["Reference"]["pixels"]-1.) > .02:
            raise ValueError(f"{site} midsummer no longer matches the original leaf colour and coverage")
        if r["Autumn"]["red_green"] < full["red_green"]+.10:
            raise ValueError(f"{site} did not turn ochre")
        if r["Winter"]["red_green"] < full["red_green"]+.07:
            raise ValueError(f"{site} retained the summer colour through winter")
        if r["Rain"]["mean_luminance"] > full["mean_luminance"]*.99:
            raise ValueError(f"{site} rain response absent")
        # A cool leaf in the original sample can already have a high B/G.
        # Measure the shift in both chromatic axes and require net cooling.
        cool = (full["red_green"]-r["Budbreak"]["red_green"] +
                r["Budbreak"]["blue_green"]-full["blue_green"])
        if distance("Budbreak") < .03 or cool < .02:
            raise ValueError(f"{site} spring response absent")
        results[site] = dict(reference_delta=round(distance("Reference"), 5),
                             spring_delta=round(distance("Budbreak"), 5),
                             red_gain=round(r["Autumn"]["red_green"]-full["red_green"], 5),
                             rain_ratio=round(r["Rain"]["mean_luminance"]/full["mean_luminance"], 5))
    return results
