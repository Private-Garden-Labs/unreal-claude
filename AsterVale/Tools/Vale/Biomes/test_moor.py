"""Test water, elevation, route, geometry and triangle budget constraints."""
from math import hypot
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, hillside, moor, survey_moor
from Biomes.Botany import heath
from Biomes.Botany.forms import cross, length, sub
from Biomes.test_hillside import fixture


class UplandTest(unittest.TestCase):
    def test_inherited_survey_lens(self):
        original = ((0., 0., 0.), 0., 0., 80., ())
        wider = survey_moor.calibrated(original)
        direct = survey_moor.calibrated(original, 1.)
        self.assertAlmostEqual(wider[3], 96.418343, places=5)
        self.assertAlmostEqual(direct[3], original[3])
        # A patch 45 degrees right of camera is only in the inherited 16:9 view.
        patch = [(90., 90., 0., 1., 0.)]
        self.assertEqual(survey_moor.project(direct, patch)["estimated_triangles"], 0)
        self.assertEqual(survey_moor.project(wider, patch)["estimated_triangles"], 14)
        self.assertRaises(ValueError, survey_moor.calibrated, original, 0.)

    def test_existing_masks_and_reservations(self):
        baseline = hillside.apply(fixture())
        extended = moor.apply(baseline)
        first, second = habitat.sample(baseline), habitat.sample(extended)
        self.assertEqual(set(second.pixels)-set(first.pixels), {"Moor"})
        self.assertEqual(set(extended["palette"])-set(baseline["palette"]), set(moor.NAMES))
        for key in first.pixels:
            self.assertEqual(first.pixels[key], second.pixels[key])
        for key in ("heath", "bracken", "humus"):
            self.assertTrue(any(second.channel(key)))
        for blocked in (dict(water=lambda x, y: (-2., 42.)),
                        dict(water=lambda x, y: (1.69, 20.)),
                        dict(clearance=lambda x, y: 1.53),
                        dict(crop=lambda x, y: 1.)):
            self.assertFalse(any(habitat.sample(dict(extended, **blocked)).pixels["Moor"]))

    def test_sun_and_lee(self):
        def slope(grade):
            survey = dict(fixture(), height=lambda x, y: 50.+grade*x, focus=(0., 0.))
            m = moor.apply(hillside.apply(survey))["moor"]
            return [sum(row) for row in zip(*(m.weights(x, y, 50., abs(grade), 16., 9.)
                                               for x in range(-38, 38) for y in range(-38, 38)))]
        exposed, lee = slope(.77), slope(-.77)
        self.assertGreater(exposed[0], lee[0])
        self.assertGreater(lee[1], exposed[1])
        self.assertEqual(slope(2.1)[1], 0.)
        self.assertEqual(slope(3.8), [0., 0., 0.])
        self.assertEqual(slope(.07), [0., 0., 0.])

    def test_cropped_survey_and_surface(self):
        source = dict(fixture(), focus=(0., 0.))
        a = moor.Moorland(hillside.Hillside(source))
        b = moor.Moorland(hillside.Hillside(dict(source, bounds=(-22., -21., 19., 24.))))
        for x in range(-22, 20, 2):
            for y in range(-21, 25, 2):
                p = (x, y, source["height"](x, y), .84, 15., 7.)
                for actual, expected in zip(a.weights(*p), b.weights(*p)):
                    self.assertAlmostEqual(actual, expected, places=6)
                q, r = a.surface(*p, .83, .4)
                self.assertTrue(0. <= q <= .83 and 0. <= r <= 1.)
        for z, grade in ((309., .62), (42., 3.8), (12., .05)):
            self.assertEqual(a.surface(1., 1., z, grade, 24., 7., .77, .44), (.77, .44))
        self.assertRaises(TypeError, moor.apply, fixture())

    def test_mesh_bounds_and_budgets(self):
        profile = moor.palette()
        names = {item["mesh"].removeprefix(moor.ROOT): (name, item["clearance_radius"])
                 for name, items in profile.items() for item in items}
        self.assertEqual(set(names), set(heath.SPECIES))
        for kind, (layer, clear) in names.items():
            budget, radius, lod = survey_moor.FORMS[layer]
            self.assertEqual(lod, heath.SCREENS[kind][1:])
            points = []
            for i, triangles in enumerate(budget):
                mesh = heath.model(kind, i)
                points.extend(mesh.positions)
                self.assertLessEqual(len(mesh.triangles), triangles)
                self.assertGreater(max(p[2] for p in mesh.positions), 43.)
                self.assertLess(min(p[2] for p in mesh.positions), -10.)
                for p, q, r in mesh.triangles:
                    a, b, c = (mesh.positions[n] for n in (p, q, r))
                    self.assertGreater(length(cross(sub(b, a), sub(c, a))), .01)
                for n, p, color in zip(mesh.normals, mesh.positions, mesh.colors, strict=True):
                    self.assertAlmostEqual(length(n), 1., places=6)
                    if p[2] <= 0.:
                        self.assertEqual(color[3], 0.)
            self.assertLess(.08+.01*max(hypot(*p) for p in points), clear)
            extents = [.005*(max(a)-min(a))+v for a, v in zip(zip(*points), (.07, .06, .01))]
            self.assertLess(hypot(*extents)*(1.38 if layer == "heath" else 1.23), radius)


if __name__ == "__main__":
    unittest.main()
