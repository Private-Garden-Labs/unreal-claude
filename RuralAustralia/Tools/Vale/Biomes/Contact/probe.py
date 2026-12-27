"""Independent contact-field model and geometric checks for the editor fixture."""
from math import hypot

OFF = (0., 0., 0., 0.)


def gate(touches):
    """Build the minimal axis-aligned world XY rectangle covering active slots."""
    if len(touches) != 7:
        raise ValueError("Seven pressure inputs required")
    lo = [float("inf")]*2
    hi = [-float("inf")]*2
    for i, t in enumerate(touches):
        if not t[3]:
            continue
        r = 46. if i < 3 else 15. if t[3] < 0. else 34.
        for axis in range(2):
            lo[axis] = min(lo[axis], t[axis]-r)
            hi[axis] = max(hi[axis], t[axis]+r)
    if lo[0] > hi[0]:
        return OFF
    return tuple(.5*(a+b) for a, b in zip(lo, hi))+tuple(.5*(b-a)+.1 for a, b in zip(lo, hi))


def deflect(p, flex, touches, drift=(0., 0., 0.), damp=.18, frost=0., z_scale=1.):
    """Evaluate the response without the engine's final grass flutter."""
    x = y = z = peak = 0.
    if not flex:
        return drift
    for i, (a, b, h, strength) in enumerate(touches):
        if not strength:
            continue
        r = 46. if i < 3 else 15. if strength < 0. else 34.
        tx, ty, tz = p[0]-a, p[1]-b, p[2]-h
        if strength > 0.:
            tz = max(0., -tz-4., tz-84.)*(r/20.)
        t = 1.-(tx*tx+ty*ty+tz*tz)/(r*r)
        if t <= 0.:
            continue
        w = t*t*(3.-2.*t)*abs(strength)
        x += w*tx/r
        y += w*ty/r
        z -= w*(.76 if strength < 0. else .31)
        peak = max(peak, w)
    weight = peak*(.89+.10*damp)*(1.-.43*frost)
    length = max(.01, hypot(x, y, z))
    scale = 7.24*min(1., flex*12.5*min(1., z_scale))/length
    return tuple((1.-weight)*u+weight*v*scale for u, v in zip(drift,(x, y, z)))
