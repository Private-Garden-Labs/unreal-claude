"""Verify the relationship between each ED attachment and its river bed."""
from math import cos, radians, sin
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import contacts
from Biomes.Dreams import footings


def lake(depth=1.2):
    return SimpleNamespace(seed=41729, water=lambda x, y: (-2., 4.),
                           ground=lambda x, y: 4.-depth)


def ledge(kind, x=0., y=0., yaw=0.):
    return dict(name="Study"+kind, kind=kind, x=x, y=y, z=3.78, yaw=yaw, scale=.68)


class BearingTest(unittest.TestCase):
    def test_bed(self):
        t = lake()
        t.ground = lambda x, y: 2.75+.051*x-.038*y
        samples = []
        for kind in footings.SEATS:
            rows = list(footings.fit(t, ledge(kind, yaw=-79.)))
            self.assertTrue(rows)
            for key, p, yaw, pitch, roll, scale in rows:
                self.assertEqual((pitch, roll), (0., 0.))
                angle = .5*radians(yaw)
                tf = (*p, 0., 0., sin(angle), cos(angle), *scale)
                cm = [[q*100. for q in v] for v in footings.SCANS[key]]
                (x, y, z), _, reach = contacts.oriented(tf, cm)
                self.assertLessEqual(z+reach[2], 3.960001)
                self.assertLess(z-reach[2], t.ground(x, y)-.1)
                self.assertLess(max(scale)/min(scale), 2.05)
            samples.extend(rows)
        self.assertEqual(samples, list(footings.placements(t, [ledge(k, yaw=-79.) for k in footings.SEATS])))
        self.assertEqual(len(samples), len(set(samples)))

    def test_footprint(self):
        t = lake()
        for kind in footings.SEATS:
            original = list(footings.fit(t, ledge(kind)))
            moved = list(footings.fit(t, ledge(kind, x=5., y=-9., yaw=90.)))
            self.assertEqual(len(original), len(moved))
            for a, b in zip(original, moved):
                self.assertEqual((a[0], a[3:]), (b[0], b[3:]))
                self.assertAlmostEqual(b[1][0], 5.-a[1][1])
                self.assertAlmostEqual(b[1][1], -9.+a[1][0])
                self.assertAlmostEqual(b[2], a[2]+90.)
            self.assertEqual([], list(footings.fit(lake(depth=.22), ledge(kind))))
            self.assertEqual([], list(footings.fit(lake(depth=14.), ledge(kind))))
        self.assertEqual([], list(footings.fit(t, ledge("Tor"))))


if __name__ == "__main__":
    unittest.main()
