"""Reproduce the two shore treatments without loading the editor or level."""

from math import floor, hypot
from pathlib import Path
from random import Random
import sys
from types import SimpleNamespace
import unittest

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Water import wrack
from Water.field import HydroField


RUNS = ((-5.8, 1.4, 1.1, 1), (-.4, .87, .85, 0), (3.4, 1.38, 1.06, -1))
LAKES = (wrack.Shore("Low", (0., 0.), (0., 0.), RUNS, 65),
         wrack.Shore("High", (100., 0.), (100., 0.), RUNS, 87))
DOCK = dict(deck=(-100., 0.), boat=(-97.9, 0.), yaw=0., span=7., width=1.6)


def terrain(shift=0., reverse=False):
    def contour(x, y):
        points = [(x-14., y), (x+14., y), (x+14., y-12.), (x-14., y-12.)]
        return points[::-1] if reverse else points

    def sample(x, y):
        return 2.+.24*(y-shift) if x < 50. else 62.+.16*y

    water = HydroField({}, dict(Low=(2., contour(0., shift)), High=(62., contour(100., 0.))))
    return SimpleNamespace(ground=sample, water=water, space=lambda x, y: 8., seed=593)


def identity(row):
    name, point, yaw, pitch, roll, scale = row
    return name, *(round(x, 6) for x in (*point, yaw, pitch, roll, *scale))


class WrackTests(unittest.TestCase):
    def test_move_one_contour_and_reverse_the_ring(self):
        baseline = list(wrack.plan(terrain(), LAKES, dock=DOCK))
        repeat = list(wrack.plan(terrain(), LAKES, dock=DOCK))
        reverse = list(wrack.plan(terrain(reverse=True), LAKES, dock=DOCK))
        shifted = list(wrack.plan(terrain(1.25), LAKES, dock=DOCK))
        self.assertEqual(baseline, repeat)
        self.assertEqual(len(baseline), len(shifted))
        self.assertGreater(len(baseline), 70)
        self.assertEqual([identity(r) for r, _ in baseline], [identity(r) for r, _ in reverse])
        for (row, meta), (next_row, next_meta) in zip(baseline, shifted):
            self.assertEqual(meta["lake"], next_meta["lake"])
            if meta["lake"] == "High":
                self.assertEqual(row, next_row)
            else:
                self.assertAlmostEqual(row[1][0], next_row[1][0])
                self.assertAlmostEqual(row[1][1]+1.25, next_row[1][1])
                self.assertAlmostEqual(row[1][2], next_row[1][2])

    def test_full_scan_extent_keeps_landing_and_boat_clear(self):
        t = terrain()
        dock = dict(DOCK, deck=(-5.8, -.3), boat=(-3.6, -.2), yaw=5.)
        records = list(wrack.plan(t, LAKES[:1], dock=dock))
        self.assertTrue(records)
        self.assertLess(len(records), len(list(wrack.plan(t, LAKES[:1], dock=DOCK))))
        for row, meta in records:
            for x, y, _ in wrack._corners(row):
                deck, boat = wrack._gap(x, y, dock)
                self.assertGreaterEqual(boat, 1.35)
                self.assertGreaterEqual(deck, .81)
                self.assertGreaterEqual(hypot(x, y), 1.24)
            self.assertGreaterEqual(meta["base"], .004-1.e-10)
            self.assertLessEqual(meta["wet"], .385)
        t.space = lambda x, y: .25
        self.assertFalse(list(wrack.plan(t, LAKES, dock=dock)))

    def test_empty_flat_dry_and_far_banks(self):
        with self.assertRaises(ValueError):
            wrack.Arc([], (0., 0.))
        with self.assertRaises(ValueError):
            list(wrack.plan(terrain(-7.), LAKES, dock=DOCK))
        arc = wrack.Arc([(0., 0.), (2., .1), (2., .1), (1., 4.)], (1., .05))
        self.assertIsNone(arc.frame(lambda x, y: 1.1, 1., 0.))
        self.assertIsNone(arc.frame(lambda x, y: .9, 1., 0.))
        self.assertAlmostEqual(arc.at(-arc.cumulative[-1])[0], 0.)

    def test_lowest_bed_inside_boxes_for_both_landscape_splits(self):
        rng = Random(621)
        grid = {(i, j): rng.uniform(-1., 1.) for i in range(-4, 6) for j in range(-4, 6)}

        def slope(x, y):
            i, j = floor(x), floor(y)
            u, v = x-i, y-j
            a, b, c, d = (grid[i, j], grid[i+1, j], grid[i, j+1], grid[i+1, j+1])
            if u >= v:
                p = (1.-u)*a+(u-v)*b+v*d
            else:
                p = (1.-v)*a+(v-u)*c+u*d
            if u+v <= 1.:
                q = (1.-u-v)*a+u*b+v*c
            else:
                q = (1.-v)*b+(1.-u)*c+(u+v-1.)*d
            return min(p, q)

        for _ in range(40):
            x, y = rng.uniform(-3., 1.), rng.uniform(-3., 1.)
            w, h = rng.uniform(.03, 2.8), rng.uniform(.04, 2.4)
            exact = wrack._bed_min(lambda u, v: grid[u, v], ((x, x+w), (y, y+h)))
            sampled = min(slope(x+w*i/88, y+h*j/88) for i in range(89) for j in range(89))
            self.assertLessEqual(exact, sampled+1.e-9)
            self.assertLess(sampled-exact, (w+h)/88)


if __name__ == "__main__":
    unittest.main(verbosity=2)
