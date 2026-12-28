"""Verify pasture collars, trail protection and localized changes."""
from math import cos, hypot, sin
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import habitat, woodland
from Biomes.Botany.grazing import Grazing


PLOTS = (("Home", -9., 7., 13., 4.35, 10), ("Hill", 34., -16., 8.5, 4.5, 7))


class GrazingTest(unittest.TestCase):
    def test_limit(self):
        test = Grazing(PLOTS)
        self.assertTrue(test.touches((-75., -50., 0., 0.)))
        self.assertFalse(test.touches((44., 12., 56., 29.)))
        self.assertEqual(test.edge(-9., 7.), 0.)
        self.assertEqual(test.clip(60., 55., 1.13, .72, (1., 1., 1.15)), 1.15)
        for _, u, v, a, b, _ in PLOTS:
            for i in range(90):
                x, y = u+a*cos(i), v+b*sin(i)
                for j in range(15):
                    # A patch can spill across the edge by one wind-blown radius.
                    px, py = x+1.12*cos(j), y+1.12*sin(j)
                    z = test.clip(px, py, 1.13, .72, (1., 1., 1.15))
                    self.assertLess(.72*z, .192)
                    self.assertGreater(.72*z, .078)
                    self.assertLessEqual(test.clip(px, py, 1.13, .07, (1., 1., .62)), .62)

    def test_reserved_margins(self):
        def reserve(x, y):
            return min(min(a,b)*(hypot((x-u)/a, (y-v)/b)-1.)-.4 for _, u, v, a, b, _ in PLOTS)
        base = dict(id="Testing", seed=36, bounds=(-48., -48., 48., 48.),
                    height=lambda x, y: 8., water=lambda x, y: (32., 0.),
                    clearance=reserve, herb_space=lambda x, y: 30., focus_radius=12., palette={})
        paths = [(1., [(-29., 7.), (62., 7.)], False)]
        trial = woodland.greywood(dict(base, pastures=PLOTS), paths=paths, pasture="frayed")
        previous = woodland.greywood(base, paths=paths, pasture="frayed")
        self.assertNotIn("grazing", previous)
        first, second = habitat.sample(previous), habitat.sample(trial)
        for key in ("canopy", "shrub", "rock", "flower", "verge", "reed", "scree"):
            self.assertEqual(first.channel(key), second.channel(key))
        grass, raw = second.channel("grass"), first.channel("grass")
        self.assertGreater(sum(grass), sum(raw))
        for i, (before, after) in enumerate(zip(raw, grass)):
            x, y = i%96-47.5, i//96-47.5
            if before != after:
                self.assertLess(trial["grazing"].edge(x, y), 1.61)
                self.assertGreater(abs(y-7.), 1.)
            if abs(y-7.) < 1. and x > -29.:
                self.assertEqual(after, 0)
        with self.assertRaises(ValueError):
            Grazing(PLOTS+PLOTS)
        with self.assertRaises(ValueError):
            Grazing([("Empty", 0., 0., -5., 3., 1)])

    def test_patch_readback(self):
        from Biomes.inventory import POINT
        from Biomes.Botany import sward
        from Biomes.Botany.audit_grazing import pasture
        from Biomes.Botany.survey_sward import geometry

        plot = ("Home", 0., 0., 4., 3., 2)
        path = sward.path("Bent")
        blades = geometry(path, 0).positions
        box = [tuple(f(coord) for coord in zip(*blades)) for f in (min, max)]
        row = dict(owner="Tile", layer="grass", mesh=path, offset=0, instances=1)
        source = dict(batches=[row], meshes_cm={path: box})
        grids = dict(height=lambda x, y: 1.)
        def pack(z):
            return POINT.pack(0, 0, 1000, 0, 0, 0, 10000, 10000, 10000, round(z*10000))

        trial = pasture(source, pack(1.), grids, plot, project=True)
        with self.assertRaisesRegex(ValueError, "Check the grazing survey"):
            pasture(source, pack(1.), grids, plot)
        clipped = Grazing([plot]).clip(0., 0., sward.RADIUS, box[1][2]*.01, (1., 1., 1.))
        installed = pasture(source, pack(clipped), grids, plot)
        self.assertEqual(installed["patches"], 1)
        self.assertGreater(installed["projected_vertices"], 200)
        self.assertLess(installed["percentiles_cm"][-1], 19.2)
        for expected, actual in zip(trial["percentiles_cm"], installed["percentiles_cm"]):
            self.assertAlmostEqual(expected, actual, delta=.02)
        source["batches"].append(dict(row, layer="shrub"))
        with self.assertRaisesRegex(ValueError, "shrub"):
            pasture(source, pack(clipped), grids, plot)


if __name__ == "__main__":
    unittest.main()
