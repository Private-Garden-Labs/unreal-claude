"""Dry and wet foundation surveys, plus near and far wetland silhouettes."""
from collections import Counter
from math import hypot
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import runtime_meshes
from Biomes.Botany import plants, plumes, regrowth, specimens, sward, yard
from Biomes.Botany.forms import cross, length, sub


class YardTest(unittest.TestCase):
    def setUp(self):
        self.watch = yard.Pad("Watch", "tower", 0., 0., 1., 0., 2.45, 2.45, 0., 1.46)
        self.porch = yard.Pad("Home", "farm", 42., 6., 0., -1., 3.25, 4.25, 1.6)
        parts = [self.watch, self.porch]
        self.plan = yard.Plan(parts, parts, [(-1., 3., .43)], lambda x, y: (abs(y+4.)-.72, 39.-x+9.))
        self.region = dict(seed=37, height=lambda x, y: 1.+x*.05, water=lambda x, y: (9., 0.))

    def test_shelter_and_portals(self):
        rows = yard.sample(self.region, self.plan)
        self.assertGreater(len(rows), 170)
        self.assertEqual(set(r["kind"] for r in rows), set(yard.MESHES))
        self.assertEqual(rows, yard.sample(self.region, self.plan))
        self.plan.sites = list(reversed(self.plan.sites))
        self.assertEqual(rows, yard.sample(self.region, self.plan))
        reaches = [min(abs(r["p"][1]) for r in rows if r["plot"] == "Watch" and r["p"][0]*sign > 0)
                   for sign in (-1., 1.)]
        self.assertGreater(min(reaches), self.watch.entry)
        for row in rows:
            x, y, z = row["p"]
            self.assertAlmostEqual(hypot(*row["q"]), 1., places=6)
            self.assertAlmostEqual(z+.006, self.region["height"](x, y))
            self.assertGreater(row["clearance_m"], .01)
            size, _, lift = row["scale"]
            radius = yard.reach(row["kind"], size, lift, .049)
            self.assertGreater(hypot(x+1., y-3.)-.43, radius)
            self.assertGreater(abs(y+4.)-.72, radius)
            self.assertGreater(48.-x, radius)
            for pad in self.plan.pads:
                self.assertGreater(pad.margin(x, y), radius)
                self.assertGreater(pad.portal(x, y), radius)
        self.assertGreater(len(set(round(row["scale"][2], 2) for row in rows)), 55)

    def test_regeneration_is_local(self):
        initial = yard.sample(self.region, self.plan)
        wet = dict(self.region, water=lambda x, y: (x, 0.))
        changed = yard.sample(wet, self.plan)
        self.assertLess(len(changed), len(initial))
        self.assertGreater(Counter(r["plot"] for r in changed)["Watch"], 0)
        self.assertTrue(all(r["p"][0] > .44 for r in changed))
        self.assertEqual([r for r in initial if r["plot"] == "Home"],
                         [r for r in changed if r["plot"] == "Home"])
        self.assertEqual(yard.sample(dict(self.region, water=lambda x, y: (-5., 8.)), self.plan), [])
        self.assertEqual(yard.sample(dict(self.region, height=lambda x, y: x+.2*y), self.plan), [])

    def test_storm_bound(self):
        for key in yard.MESHES:
            model = regrowth.model if key in regrowth.SPECIES else sward.model
            span, top = yard.EXTENT[key]
            for i in range(3):
                points = model(key, i).positions
                self.assertLess(max(hypot(x, y) for x, y, z in points), 100.*span)
                self.assertLess(max(abs(z) for x, y, z in points), 100.*top)
            self.assertGreaterEqual(yard.reach(key, 1., 1., 0.)-span, .0799)


class PlumeTest(unittest.TestCase):
    def test_roots_and_area(self):
        for v in plumes.VARIANTS:
            for i in range(3):
                m = plumes.model(v, i)
                original = specimens.model("Reed", v, i)
                self.assertEqual(m, plumes.model(v, i))
                self.assertLessEqual(len(m.triangles), 1.17*len(original.triangles))
                self.assertLess(abs(m.bounds()[1][2]-original.bounds()[1][2]), 4.5)
                self.assertEqual([p for p in m.positions if p[2] < -5.],
                                 [p for p in original.positions if p[2] < -5.])
                self.assertLess(max(hypot(x, y) for x, y, z in m.positions)+8., plants.MARGINS["Reed"]*100.)
                for a, b, c in m.triangles:
                    u, v1, w = [m.positions[j] for j in (a, b, c)]
                    self.assertGreater(length(cross(sub(v1, u), sub(w, u))), .0001)
                self.assertTrue(all(.999 < length(n) < 1.001 for n in m.normals))

    def test_host_palette(self):
        original = plants.palette()
        updated = plumes.palette(original)
        self.assertEqual(original, plants.palette())
        self.assertEqual(updated, plumes.palette(updated))
        self.assertEqual(updated["reed"][2:], original["reed"][2:])
        self.assertEqual(updated["flower"], original["flower"])
        for i, v in enumerate(plumes.VARIANTS):
            self.assertEqual(updated["reed"][i], dict(original["reed"][i], mesh=plumes.path(v)))
        # An older export without yard plants remains valid.
        region = dict(biomes=dict(meshes={"reed": {plants.path("Reed", "A"): {}}}))
        self.assertEqual(runtime_meshes(region), {plants.path("Reed", "A")})
        region["biomes"]["meshes"]["reed"] = {plumes.path("B"): {}}
        region["yard"] = dict(meshes=list(yard.MESHES.values()))
        self.assertEqual(runtime_meshes(region), set(yard.MESHES.values()) | {plumes.path("B")})


if __name__ == "__main__":
    unittest.main()
