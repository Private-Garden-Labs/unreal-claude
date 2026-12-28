"""Directional woodland profiles for the habitat and PCG Biome passes.

Coordinates are world metres and bearings are Unreal yaw angles in degrees.
"""
from math import cos, hypot, isfinite, radians, sin

from .habitat import ramp, saturate


def grove(region, centre, yaw, radii, density=None):
    """Raise cover inside an irregular old stand, retaining two lighter rides.

    Stand strength changes the potential woodland. The ordinary slope, water,
    meadow, crop, road and settlement constraints still decide where it survives.
    A ride is a ribbon of intermittent light, not a hard path exclusion.
    """
    x0, y0 = centre
    along, across = radii
    if not all(map(isfinite, (x0, y0, along, across, yaw))) or min(radii) <= 0.:
        raise ValueError("Invalid grove location, orientation or radii")
    previous = region.get("woodland")
    angle = radians(yaw)
    c, s = cos(angle), sin(angle)
    radius = 1.28*max(radii)

    def profile(x, y):
        old = previous(x, y) if previous else (0., 0.)
        x, y = x-x0, y-y0
        if abs(x) > radius or abs(y) > radius:
            return old
        u, v = c*x+s*y, -s*x+c*y
        edge = hypot(u/along, v/across)+.079*sin(.139*u+.076*v)+.05*cos(.11*v-.047*u)
        strength = ramp(1.09, .43, edge)
        if strength <= 0.:
            return old
        # A sight line under high boughs, plus a wider diagonal glade behind it.
        lane = v-1.6*sin(.21*u)
        opening = ramp(1., .32, hypot((u-9.)/15., lane/3.2))
        clearing = ramp(1., .45, hypot((u+.3*v+21.)/21., (v-.45*u-9.)/6.))
        gaps = strength*max(.91*opening, .85*clearing)
        return max(old[0], strength), max(old[1], gaps)

    steps = dict(region.get("density", {}))
    for layer, gain in (density or {}).items():
        if not isfinite(gain) or gain < 0.:
            raise ValueError(f"Invalid woodland density for {layer}")
        steps[layer] = steps.get(layer, 1.)*gain
    return dict(region, woodland=profile, density=steps)


def greywood(region, *, paths=(), fields=(), pasture=False, hills=False):
    """Aster Vale's shelter belt along the Greywash, facing the wooded trail."""
    # Bring Aster's meadow budget from 2.25 to 2.85 while still respecting
    # deliberate regional overrides, including a zero density.
    site = grove(region, (14., -130.), 139., (105., 72.),
                 density=dict(canopy=1.26, sapling=1.53, shrub=1.48, fern=2.78, fallen=1.92,
                              grass=2.85/2.25))
    if paths or fields or pasture == "frayed":
        from .margins import verges
        site = verges(site, paths, fields, pasture=pasture)
    if site.get("pasture_clearance") and region.get("pastures"):
        from .Botany.grazing import Grazing
        site["grazing"] = Grazing(region["pastures"])
    if hills:
        from .hillside import apply
        site = apply(site)
    return site


def fallow(region, years, maturity=30.):
    """Reclaim farmland on an authoring bake. Use the original region each time.

    The age can be a number or a years(x, y) function. Zero retains agriculture.
    Existing clearances still apply to all returning wild plants.
    """
    parcel = region.get("crop")
    if not callable(parcel):
        raise ValueError("A field in recovery requires the original crop(x, y) mask")
    if not isfinite(maturity) or maturity <= 3.:
        raise ValueError("The mature habitat must take more than three years to return")
    if not callable(years) and (not isfinite(years) or years < 0.):
        raise ValueError("Years since cultivation must be a nonnegative finite value")

    def stage(x, y):
        covered = saturate(parcel(x, y))
        if not covered:
            return 0., 0.
        elapsed = years(x, y) if callable(years) else years
        if not isfinite(elapsed) or elapsed < 0.:
            raise ValueError(f"Invalid field age at {x}, {y}")
        return covered, elapsed

    def crop(x, y):
        covered, elapsed = stage(x, y)
        return covered*ramp(1., 0., elapsed)

    def recovery(x, y):
        covered, elapsed = stage(x, y)
        return covered, saturate(elapsed/maturity)

    return dict(region, crop=crop, recovery=recovery)

