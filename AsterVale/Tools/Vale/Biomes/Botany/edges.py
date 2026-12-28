"""Short-lived verge openings, dark rush colonies and scuffed outer blades."""
from math import cos, hypot, sin, tau

from . import sward
from ..habitat import ramp, saturate


def shape(region, survey, tangent, clearance):
    water, height = region["water"], region["height"]
    phase = (region["seed"]%1499)*tau/1499.
    fine, shaded = sward.path("FineBent"), sward.path("Woodrush")

    def pose(mesh, x, y, size, normal):
        track, plot = survey(x, y)
        bank, level = water(x, y)
        distance = min(track, plot)
        band = "track" if track < plot else "headland"
        nx, ny = normal
        shade = saturate(.5+1.5*nx+1.2*ny)
        damp = ramp(12., .45, bank)*ramp(2.15, .16, height(x, y)-level)
        near_water = bank < distance and bank < 3.4 and damp > .02
        if near_water:
            band = "bank"
            distance = bank
        if band != "bank" and distance > 4.:
            return None

        # A long pulse of shade and exposure, shorter colonies, then
        # individual variation. All three are in continuous world space.
        patch = saturate(.5+.18*sin(.31*x-.17*y+phase)+.17*cos(.63*x+.56*y-phase)
                         +.18*sin(1.43*y-.85*x+1.7*sin(.51*x))+.12*cos(3.21*x+1.41*y))
        jitter = .5+.5*sin(37.17*x+63.71*y+185.1*sin(17.91*x-19.75*y))
        leaf = .5+.5*sin(161.82*x+371.13*y+phase)
        resource = saturate(.23+.35*shade+.59*damp+.36*(patch-.5))
        mixed = saturate(.09+.71*patch+.21*leaf)
        gap = min(clearance(x, y), bank)
        small = mesh in (fine, shaded)
        if small:
            # Woodrush favours north-facing slopes and the moist band beside
            # water. Fine bent survives scuffed, open patches nearer the tread.
            if mesh == shaded and leaf > .51+.72*resource:
                return None
            if mesh == fine and leaf < .64*resource-.21:
                return None
            a = tau*jitter
            lift = .71+.53*mixed+.09*resource
            footprint = min(.30, sward.TUFT_RADIUS+sward.TUFT_HEIGHT*hypot(nx, ny))
            free = gap-footprint*max(1., size)*max(1., lift)
            return (cos(a), sin(a), 1., lift, free, band) if free > 0. else None

        if near_water:
            # Local normal to the signed-distance isoline. Do not orient a
            # riparian strip along an unrelated distant road.
            dx = water(x+.33, y)[0]-water(x-.33, y)[0]
            dy = water(x, y+.33)[0]-water(x, y-.33)[0]
            extent = hypot(dx, dy)
            if extent < .02 or jitter < .34:
                return None
            tx, ty = -dy/extent, dx/extent
        else:
            tx, ty = tangent(x, y)

        # Gradually break alignment and vary height across gaps in the tall
        # strip. Smaller shoots keep some of that space close to the tread.
        worn = ramp(1.65, .25, distance)
        spread = (.57-.28*worn)*(2.*jitter-1.)+.30*(patch-.5)
        c, s = cos(spread), sin(spread)
        tx, ty = c*tx-s*ty, s*tx+c*ty
        lift = (.58+.63*mixed)*(1.-.24*worn)
        width = .77+.23*mixed
        thinned = .23*ramp(.68, .21, patch)*worn
        for scale in (width, .57):
            step = (sward.HALF_LENGTH-.08)*scale*size+.08
            cross = sward.HEIGHT*abs(ty*nx-tx*ny)*lift*size
            across = (sward.HALF_WIDTH-.08)*scale*size+.08
            bottom = gap
            for k in (-1., -.5, .5, 1.):
                qx, qy = x+tx*k*step, y+ty*k*step
                bottom = min(bottom, clearance(qx, qy), water(qx, qy)[0])
            free = bottom-cross-across
            if free > thinned:
                return tx, ty, scale, lift, free, band
        return None

    return pose
