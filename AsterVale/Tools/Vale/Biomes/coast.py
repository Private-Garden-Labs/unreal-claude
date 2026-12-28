"""Optional PCG shore authoring from a surveyed WaterBodyOcean and its tributaries."""
from math import hypot, isfinite

from . import habitat


def survey(field, swell_from=(0., -1.), penetration=32.):
    """Provide optional salinity and sea_exposure functions for habitat.sample.

    The artist controls the upstream extent of salt and the incoming swell.
    The values drive distributions in the editor and are not fluid measurements.
    """
    from Water.field import HydroField

    seas = field.stations.get("oceans", {})
    if not seas:
        raise ValueError("A WaterBodyOcean survey is required")
    if not isfinite(penetration) or not 1. < penetration <= field.band:
        raise ValueError("Set penetration over one metre and within the Water survey band")
    ax, ay = swell_from
    length = hypot(ax, ay)
    if not isfinite(length) or length < 1.e-6:
        raise ValueError("swell_from must be a nonzero horizontal direction")
    ux, uy = ax/length, ay/length
    sea = HydroField({}, {}, oceans=seas, band=field.band, cell=field.cell)

    def salinity(x, y):
        shore, datum = sea(x, y)
        if shore <= 0.:
            return 1.
        if shore >= field.band:
            return 0.
        distance, stage = field(x, y)
        if shore <= distance:
            return 1.
        # Near sea level, mix progressively up the inlet. A high stream above
        # a cliff remains fresh even when horizontal separation is small.
        return habitat.ramp(penetration, .5, shore)*habitat.ramp(2.4, .18, stage-datum)

    def exposure(x, y):
        # A short fetch test distinguishes a sheltered backshore from a beach
        # facing the prevailing swell. Count open water along the incident ray.
        total = 0.
        for d in (6., 14., 23., 36., 52.):
            separation, _ = sea(x+ux*d, y+uy*d)
            total += habitat.ramp(2.2, -2.2, separation)
        return total*.2

    return dict(salinity=salinity, sea_exposure=exposure)

