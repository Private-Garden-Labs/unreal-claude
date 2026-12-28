"""Short pasture below grazing flocks, retaining the existing grass footprints."""
from math import cos, hypot, isfinite, sin

from ..habitat import ramp


class Grazing:
    """Axis-aligned pasture ellipses shared with the regional livestock survey."""
    EDGE = 3.2

    def __init__(self, pastures):
        self.plots = tuple(tuple(row) for row in pastures)
        if len({row[0] for row in self.plots}) != len(self.plots):
            raise ValueError("Duplicate pasture name")
        for key, x, y, a, b, animals in self.plots:
            if not all(map(isfinite, (x, y, a, b, animals))) or min(a, b) <= 0. or animals < 0:
                raise ValueError(f"Invalid paddock {key}")

    def touches(self, bounds):
        left, low, right, high = bounds
        return any(count and x+a+self.EDGE > left and x-a-self.EDGE < right and
                   y+b+self.EDGE > low and y-b-self.EDGE < high for _, x, y, a, b, count in self.plots)

    def edge(self, x, y):
        """A conservative external distance from the local supporting tangent."""
        best = self.EDGE
        for _, u, v, a, b, count in self.plots:
            if not count or abs(x-u) > a+self.EDGE or abs(y-v) > b+self.EDGE:
                continue
            px, py = (x-u)/a, (y-v)/b
            r = hypot(px, py)
            if r <= 1.:
                return 0.
            best = min(best, (r-1.)*r/hypot(px/a, py/b))
        return best

    def cover(self, x, y):
        """Short shoots still form a dense turf on a grazed slope."""
        gap = self.edge(x, y)
        if gap >= 1.61:
            return 0.
        return ramp(1.61, .26, gap)*(.86+.08*cos(.88*x+.57*y)+.06*sin(.55*x-1.11*y))

    def clip(self, x, y, radius, height, scale):
        """Cap local Z only. Leave X, Y, material and wind response intact."""
        sx, sy, sz = scale
        gap = self.edge(x, y)
        reach = radius*max(1., abs(sx), abs(sy))
        if gap >= self.EDGE or gap > reach+1.35:
            return sz
        cap = .135+.023*sin(1.13*x-.21*y)+.019*cos(.33*x+.89*y)+.014*sin(2.42*x+1.09*y)
        limit = min(sz, cap/max(.01, height))
        # A tuft centred outside the pen can still reach inward. Start the
        # transition to full height only beyond its wind-expanded footprint.
        return limit+(sz-limit)*ramp(reach, reach+1.35, gap)
