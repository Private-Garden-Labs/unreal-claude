"""Reproduce the wet-to-dry transitions without an editor or regional packages."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, rapids
from Water.field import HydroField


def fixture():
    # One continuous upstream rapid, a deep slow pool and an open lake.
    stations = [(x, 0., max(-x*.28, 0.), 2.2, 1.6 if x <= -2. else .34, 1.1)
                for x in range(-24, 19, 2)]
    field = HydroField({"One": stations}, {"Lake": (0., [(19., -8.), (30., -8.),
                                                        (30., 8.), (19., 8.)])})
    def ground(x, y):
        return max(0., -.28*x)-.18+.074*abs(y)+1.4*max(0., abs(y)-3.)*(x < -3.)
    return dict(seed=68, bounds=(-31., -13., 32., 13.), height=ground, water=field)


class Banks(unittest.TestCase):
    def test_quiet_pool_survives(self):
        site = rapids.apply(fixture())
        current = site["rapids"]
        for kind in ("reed", "lily"):
            self.assertEqual(current.weight(-18., -1.7, kind), 0.)
            self.assertEqual(current.weight(-18., 2.8, kind), 0.)
            self.assertEqual(current.weight(6., 0., kind), 1.)
            self.assertEqual(current.weight(24., 0., kind), 1.)
        self.assertEqual(current.weight(-18., 17.), 1.)
        self.assertEqual(current.weight(-29., 0.), 1.)
        weights = [current.weight(-18., y*.1) for y in range(90)]
        self.assertEqual(weights, sorted(weights))
        self.assertTrue(any(0. < w < 1. for w in weights))

    def test_one_lane_preserves_the_sampling_spline(self):
        baseline = fixture()
        site = rapids.apply(baseline)
        old, revised = habitat.sample(baseline), habitat.sample(site)
        self.assertNotIn("rapids", baseline)
        self.assertEqual(old.marsh, revised.marsh)
        for x in (-30., -17., -10., 0., 10.):
            tile = (x, -11., x+16., 11.)
            self.assertEqual(old.window(tile), revised.window(tile))
        p, q = old.channel("reed"), revised.channel("reed")
        self.assertGreater(sum(p), sum(q))
        self.assertTrue(all(left >= right for left, right in zip(p, q)))
        self.assertTrue(site["rapids"].tally["One"]["excluded"])
        for k, (left, right) in enumerate(zip(p, q)):
            if k % old.width >= 32:
                self.assertEqual(left, right)
        for key in old.pixels:
            for name in habitat.CHANNELS[key]:
                if name != "reed":
                    self.assertEqual(old.channel(name), revised.channel(name))
        self.assertEqual(habitat.sample(baseline).pixels, old.pixels)
        with self.assertRaises(ValueError):
            site["rapids"].filter(revised)

    def test_grade_flow_and_rock_interact(self):
        def q(slope, speed, rock, kind="reed"):
            return rapids.Reach("bend", -.2, slope, speed, rock, 1.).weight(kind)
        self.assertEqual(q(.34, .18, 1.), 1.)
        self.assertEqual(q(.0, 1.65, 1.), 1.)
        self.assertLess(q(.10, 1.38, 1.), q(.10, 1.38, 0.))
        self.assertLess(q(.04, 1.21, .5, "lily"), q(.04, 1.21, .5))

    def test_missing_velocity_raises(self):
        site = fixture()
        site["water"] = HydroField({"Bad": [(0., 0., 0., 2.), (1., 0., 0., 2.)]}, {})
        with self.assertRaises(ValueError):
            rapids.apply(site)


if __name__ == "__main__":
    unittest.main()
