"""Directional rides and field recovery, without an Unreal dependency."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, woodland
from Biomes.test_habitat import stream_region


class WoodlandTest(unittest.TestCase):
    def test_shelter_and_sight_line(self):
        region = stream_region()
        site = woodland.grove(region, (17., -10.), 90., (25., 19.))
        grove = site["woodland"]
        self.assertNotIn("woodland", region)
        along, gap = grove(17., -1.)
        self.assertGreater(along, .90)
        self.assertGreater(gap, .72)
        across, gap = grove(9., -8.)
        self.assertGreater(across, .90)
        self.assertEqual(gap, 0.)
        self.assertEqual(grove(-43., 43.), (0., 0.))
        base = habitat.sample(region)
        dense = habitat.sample(site)
        self.assertEqual(dense, habitat.sample(site))
        for layer in ("fern", "shrub", "sapling", "grass", "fallen"):
            self.assertGreater(sum(dense.channel(layer)), sum(base.channel(layer)), layer)
        for key in dense.pixels:
            self.assertEqual(base.pixels[key][-12*96*3:], dense.pixels[key][-12*96*3:])

    def test_protected_areas(self):
        region = stream_region()
        site = woodland.grove(region, (0., 0.), 90., (60., 55.))
        flooded = habitat.sample(dict(site, water=lambda x, y: (-2., .1)))
        settled = habitat.sample(dict(site, clearance=lambda x, y: -1.))
        field = habitat.sample(dict(site, crop=lambda x, y: 1.))
        for layer in ("fern", "shrub", "sapling", "grass", "flower", "canopy", "conifer", "fallen"):
            for area in (flooded, settled, field):
                self.assertFalse(any(area.channel(layer)), layer)

    def test_density_override(self):
        region = dict(stream_region(), density=dict(fern=1.5, shrub=0., canopy=1.2, grass=2.25))
        dense = woodland.greywood(region)
        self.assertAlmostEqual(dense["density"]["fern"], 1.5*2.78)
        self.assertAlmostEqual(dense["density"]["grass"], 2.85)
        self.assertEqual(dense["density"]["shrub"], 0.)
        self.assertEqual(region["density"], dict(fern=1.5, shrub=0., canopy=1.2, grass=2.25))
        with self.assertRaises(ValueError):
            woodland.grove(region, (2., 4.), 80., (12., -3.))

    def test_return_to_native_habitat(self):
        area = dict(stream_region(), crop=lambda x, y: float(x > 7.))
        planted = habitat.sample(area)
        stages = [habitat.sample(woodland.fallow(area, t)) for t in (0., 1., 8., 30.)]
        start, grass, thickets, forest = stages
        self.assertEqual(start, planted)
        self.assertEqual(forest, habitat.sample(dict(area, crop=lambda x, y: 0.)))
        self.assertTrue(any(start.channel("crop")))
        for field in stages[1:]:
            self.assertFalse(any(field.channel("crop")))
        self.assertGreater(sum(grass.channel("grass")), sum(forest.channel("grass")))
        self.assertGreater(sum(thickets.channel("sapling")), sum(forest.channel("sapling")))
        self.assertGreater(sum(thickets.channel("shrub")), sum(grass.channel("shrub")))
        self.assertGreater(sum(forest.channel("canopy")), sum(thickets.channel("canopy")))

    def test_village_and_parallel_farming(self):
        area = dict(stream_region(), crop=lambda x, y: 1., clearance=lambda x, y: -3.,
                    allow_crop_in_clearance=True)
        staged = woodland.fallow(area, lambda x, y: 9. if y > 0. else 0.)
        result = habitat.sample(staged)
        self.assertTrue(any(result.channel("crop")[:48*96]))
        for layer in ("crop", "grass", "shrub", "canopy", "sapling", "fern", "fallen"):
            self.assertFalse(any(result.channel(layer)[48*96:]), layer)
        with self.assertRaises(ValueError):
            woodland.fallow(area, -1.)
        with self.assertRaises(ValueError):
            woodland.fallow(stream_region(), 1.)


if __name__ == "__main__":
    unittest.main()

