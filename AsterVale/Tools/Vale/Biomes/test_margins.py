"""Verify track and parcel ecology independently of the editor."""
from math import hypot, sqrt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, margins
from Biomes.Botany import sward


PATH = (1.35, [(-42., -13.), (-4., -13.), (35., -13.)], False)
PLOT = (9., 12., .8, .6, 8., 7.)
BRIDGE = (1.5, [(-13., 23.), (10., 23.)], True)


def meadow():
    return dict(id="Margins", seed=547, bounds=(-48., -48., 48., 48.), palette={},
                height=lambda x, y: 1.+.014*x, water=lambda x, y: (40., 0.),
                clearance=lambda x, y: hypot(x+24., y+11.)-4.,
                meadow=lambda x, y: 1.)


class MarginTest(unittest.TestCase):
    def test_survey(self):
        area = meadow()
        site = margins.verges(area, [PATH, BRIDGE], [PLOT])
        self.assertNotIn("verge", area["palette"])
        self.assertIn("verge", site["palette"])
        survey = site["margins"]
        self.assertAlmostEqual(survey(-3., -13.)[0], -1.35)
        self.assertAlmostEqual(survey(37., -12.)[0], sqrt(5.)-1.35)
        self.assertGreater(survey(-9., 23.)[0], 5.)
        self.assertAlmostEqual(survey(9., 12.)[1], -7.)
        self.assertAlmostEqual(survey(9.+.8*11.-.6*11., 12.+.6*11.+.8*11.)[1], 5.)
        self.assertEqual(site["clearance"](-24., -11.), -4.)
        self.assertEqual(area, margins.verges(area, [BRIDGE]))
        for path in ((0., [(1., 1.), (1., 2.)], False), (1., [(1., 1.), (1., 1.)], False)):
            with self.assertRaises(ValueError):
                margins.verges(area, [path])
        with self.assertRaises(ValueError):
            margins.verges(area, [], [(0., 0., 1., 1., 4., 4.)])

    def test_constrained_growth(self):
        site = margins.verges(meadow(), [PATH, BRIDGE], [PLOT])
        field = habitat.sample(site)
        plain = habitat.sample(dict(site, margins=None))
        verge = field.channel("verge")
        for layer in ("track", "headland", "verge"):
            self.assertGreater(sum(field.channel(layer)), 0)
        for layer in ("grass", "flower"):
            self.assertGreater(sum(field.channel(layer)), sum(plain.channel(layer)))
        for layer in ("canopy", "conifer", "reed", "rock", "moisture"):
            self.assertEqual(field.channel(layer), plain.channel(layer))
        for j in range(96):
            for i in range(96):
                x, y = i-47.5, j-47.5
                if site["clearance"](x, y) <= 0. or min(site["margins"](x, y)) >= 3.43:
                    self.assertFalse(verge[j*96+i])
        self.assertTrue(field.window((-42., -17., -6., -8.), "verge")[1])
        self.assertFalse(field.window((-42., 28., 30., 44.), "verge")[1])
        self.assertFalse(field.window(site["bounds"])[1])
        for change in (dict(water=lambda x, y: (-2., 4.)), dict(crop=lambda x, y: 1.),
                       dict(height=lambda x, y: 1.53*x), dict(clearance=lambda x, y: -2.)):
            result = habitat.sample(dict(site, **change))
            self.assertFalse(any(result.channel("verge")))

    def test_regraded_road(self):
        area = meadow()
        old = habitat.sample(margins.verges(area, [PATH], [PLOT]))
        rerouted = (1.35, [(-42., -13.), (-4., -13.), (35., -2.)], False)
        new = habitat.sample(margins.verges(area, [rerouted], [PLOT]))
        self.assertNotEqual(old.channel("verge"), new.channel("verge"))
        for lane in old.pixels:
            for j in range(96):
                left = j*96*3
                sl = slice(left, left+30*3)
                self.assertEqual(old.pixels[lane][sl], new.pixels[lane][sl])

    def test_survey_preserves_farming(self):
        area = meadow()
        area["crop"] = lambda x, y: float(abs(x-9.) <= 7. and abs(y-12.) <= 7.)
        planted = margins.verges(area, [PATH], [(9., 12., 1., 0., 7., 7.)])
        original = habitat.sample(area)
        result = habitat.sample(planted)
        self.assertTrue(any(result.channel("crop")))
        self.assertEqual(result.channel("crop"), original.channel("crop"))
        for crop, verge in zip(result.channel("crop"), result.channel("verge")):
            self.assertFalse(crop and verge)

    def test_pasture_respects_centres_and_hard_clearance(self):
        area = meadow()
        protected = area["clearance"]
        area["herb_space"] = lambda x, y: min(protected(x, y), abs(y+13.)-1.6)
        area["clearance"] = lambda x, y: min(area["herb_space"](x, y), hypot(x, y+13.)-2.36)
        unchanged = margins.verges(area, [PATH], [PLOT])
        improved = margins.verges(area, [PATH], [PLOT], pasture=True)
        original = habitat.sample(unchanged)
        trial = habitat.sample(improved)
        self.assertNotIn("pasture_clearance", unchanged)
        self.assertNotIn("pasture_strip", area)
        self.assertLess(improved["clearance"](0., -11.), 0.)
        self.assertGreater(improved["pasture_clearance"](0., -11.), .5)
        self.assertLess(improved["pasture_clearance"](-24., -11.), 0.)
        self.assertLess(improved["pasture_clearance"](0., -13.), 0.)
        self.assertLess(improved["pasture_clearance"](9., 12.), 0.)
        for layer in ("canopy", "sapling", "reed", "shrub", "rock", "fern", "fallen", "flower"):
            self.assertEqual(original.channel(layer), trial.channel(layer))
        for ix in range(12, 72):
            self.assertFalse(trial.channel("verge")[ix+96*35])
        strip = improved["pasture_strip"]
        self.assertEqual(strip(0., -11., 1.)[:3], (1., 0., 1.))
        self.assertFalse(strip(0., -12., 1.)[2])
        self.assertFalse(strip(-24., -11., 1.)[2])
        self.assertFalse(strip(0., -11.2, 1., (0., .6))[2])

    def test_pasture_follows_a_bend(self):
        path = (1., [(-21., 0.), (0., 0.), (0., 22.)], False)
        area = margins.verges(meadow(), [path], pasture=True)
        strip = area["pasture_strip"]
        self.assertFalse(strip(-1.4, 1.4, 1.)[2])
        self.assertAlmostEqual(strip(-1.86, 1.6, 1.)[2], .57)
        self.assertEqual(strip(-8., 1.52, 1.)[:3], (1., 0., 1.))
        self.assertEqual(strip(-1.6, 8., 1.)[:3], (0., 1., 1.))

    def test_frayed_tread(self):
        trial = margins.verges(meadow(), [PATH], [PLOT], pasture="frayed")
        shape = trial["pasture_shape"]
        counts = {}
        for name in tuple(sward.EDGE)+tuple(sward.FRINGE):
            headings, heights = [], []
            mesh = sward.path(name)
            for k in range(100):
                point = (-8.+k*.22, -11.1)
                pose = shape(mesh, *point, 1., (0., 0.))
                self.assertEqual(pose, shape(mesh, *point, 1., (0., 0.)))
                if not pose:
                    continue
                tx, ty, scale, lift, gap, band = pose
                self.assertEqual(band, "track")
                self.assertAlmostEqual(hypot(tx, ty), 1.)
                self.assertGreater(gap, 0.)
                self.assertGreater(min(scale, lift), .35)
                headings.append(ty)
                heights.append(lift)
            self.assertGreater(len(heights), 35)
            self.assertGreater(max(headings)-min(headings), .34)
            self.assertGreater(max(heights)-min(heights), .22)
            counts[name] = len(heights)
            self.assertIsNone(shape(mesh, -3., -13., 1., (0., 0.)))
            self.assertIsNone(shape(mesh, -3., -11.6, 1., (0., 0.)))
        self.assertNotEqual(counts["FineBent"], counts["Woodrush"])

    def test_fresh_moist_bank(self):
        region = meadow()
        region.update(water=lambda x, y: (y, .93), height=lambda x, y: 1.+.21*y)
        site = margins.verges(region, [], pasture="frayed")
        field = habitat.sample(site)
        bank = field.channel("verge")
        self.assertTrue(any(bank))
        for j in range(96):
            if j<48 or j>50:
                self.assertFalse(any(bank[j*96:j*96+96]))
        for lane in ("grass", "flower", "canopy", "shrub", "rock", "reed"):
            plain = habitat.sample(dict(site, pasture_shape=None))
            self.assertEqual(plain.channel(lane), field.channel(lane))
        pose = site["pasture_shape"]
        results = [pose(sward.path("Woodrush"), x*.5, .76, 1., (0., .2)) for x in range(-9, 9)]
        self.assertGreater(sum(bool(r and r[-1] == "bank") for r in results), 9)


if __name__ == "__main__":
    unittest.main()
