"""Verify short pasture geometry, site selection and replay."""
from math import hypot
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import runtime_meshes
from Biomes.Botany import pasture, regrowth
from Biomes.Botany.forms import cross, length, sub


class RegrowthTest(unittest.TestCase):
    def test_silhouette_and_budgets(self):
        for kind in regrowth.SPECIES:
            for lod in range(3):
                mesh = regrowth.model(kind, lod)
                self.assertEqual(mesh, regrowth.model(kind, lod))
                self.assertLessEqual(len(mesh.triangles), (550, 90, 20)[lod])
                lo, hi = mesh.bounds()
                self.assertLess(lo[2], 0.)
                self.assertLess(hi[2], 14.)
                self.assertGreater(hi[2], 10.)
                self.assertLess(max(length(p) for p in mesh.positions)+8., regrowth.RADIUS[kind]*100.)
                for a, b, c in mesh.triangles:
                    u, v, w = [mesh.positions[i] for i in (a, b, c)]
                    self.assertGreater(length(cross(sub(v, u), sub(w, u))), .001)
                self.assertEqual(len(mesh.colors), len(mesh.normals))
                self.assertTrue(all(f < .085 for r, g, b, f in mesh.colors))

    def test_footprint(self):
        left, right = ("Low", 0., 0., 6., 3., 4), ("Hill", 45., 2., 4., 3., 5)
        region = dict(seed=81, height=lambda x, y: 1.+.04*x, pastures=(left, right),
                      water=lambda x, y: (3.-abs(y), 0.), herb_space=lambda x, y: abs(y-.5))
        hosts = [(x+dx, y+dy) for _, x, y, *_ in region["pastures"]
                 for dx in range(-5, 6) for dy in range(-3, 4)]
        placements = pasture.sample(region, hosts)
        self.assertEqual(placements, pasture.sample(region, reversed(hosts)))
        self.assertEqual(placements, pasture.sample(region, hosts+hosts))
        self.assertGreater(len(placements), 120)
        self.assertEqual({p["kind"] for p in placements}, set(regrowth.SPECIES))
        for p in placements:
            x, y, z = p["p"]
            s = p["scale"]
            radius = s[0]*regrowth.RADIUS[p["kind"]]
            self.assertLess(radius, region["herb_space"](x, y))
            self.assertLess(radius+.169, region["water"](x, y)[0])
            self.assertAlmostEqual(z+.004, region["height"](x, y), places=5)
            self.assertAlmostEqual(hypot(*p["q"]), 1., places=6)
            self.assertLess(s[2]*.136, .15)
        self.assertEqual([p for p in placements if p["plot"] == "Low"],
                         pasture.sample(dict(region, pastures=(left,)), hosts))
        self.assertEqual(pasture.sample(dict(region, crop=lambda x, y: 1.), hosts), [])
        self.assertEqual(pasture.sample(dict(region, pastures=()), hosts), [])
        self.assertEqual(pasture.sample(dict(region, pastures=[(*left[:-1], 0)]), hosts), [])
        with self.assertRaisesRegex(ValueError, "Duplicate pasture"):
            pasture.sample(dict(region, pastures=[left, left]), hosts)
        with self.assertRaisesRegex(ValueError, "Invalid paddock"):
            pasture.sample(dict(region, pastures=[(*left[:-1], -2)]), hosts)
        with self.assertRaisesRegex(ValueError, "No PCG grass hosts"):
            pasture.sample(region, [])

    def test_only_occupied_meshes(self):
        paths = {regrowth.path(k) for k in regrowth.SPECIES}
        result = runtime_meshes(dict(biomes=dict(meshes={}), regrowth=dict(meshes=sorted(paths))))
        self.assertEqual(result, paths)


if __name__ == "__main__":
    unittest.main()
