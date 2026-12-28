"""Geometry and clearance checks for the optional pasture profile."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import plants, sward
from Biomes.Botany.forms import cross, length, sub
from Biomes.Botany.survey_sward import geometry


class SwardTest(unittest.TestCase):
    def test_short_dark_tufts(self):
        palette = sward.palette(frayed=True)
        self.assertAlmostEqual(sum(row["weight"] for row in palette["verge"]), 1.)
        self.assertEqual(len(palette["verge"]), 5)
        self.assertEqual(sward.palette()["grass"], palette["grass"])
        for name in sward.FRINGE:
            for lod in range(3):
                mesh = sward.model(name, lod)
                self.assertEqual(mesh, sward.model(name, lod))
                self.assertLessEqual(len(mesh.triangles), (200, 36, 6)[lod])
                self.assertLessEqual(max(length(p) for p in mesh.positions)+8., 30.)
                self.assertLessEqual(max(math.hypot(*p[:2]) for p in mesh.positions)+8., sward.TUFT_RADIUS*100.)
                self.assertLessEqual(max(p[2] for p in mesh.positions), sward.TUFT_HEIGHT*100.)
                self.assertLess(min(p[2] for p in mesh.positions), 0.)
                self.assertTrue(all(0 <= c <= 1 for color in mesh.colors for c in color))
                self.assertTrue(all(abs(length(n)-1.) < 1.e-6 for n in mesh.normals))
                self.assertTrue(all(color[3] == 0. for p, color in zip(mesh.positions, mesh.colors) if p[2] <= 0.))
                for face in mesh.triangles:
                    a, b, c = [mesh.positions[i] for i in face]
                    self.assertGreater(length(cross(sub(b, a), sub(c, a))), .0001)

    def test_arched_silhouette(self):
        def green(m):
            tips = [color[1] for color, point in zip(m.colors, m.positions) if point[2] > 7.]
            return sum(tips)/len(tips)
        for name in sward.FIELDS:
            for lod in range(3):
                original = sward.model(name, lod, arched=False)
                m = sward.model(name, lod, arched=True)
                self.assertLessEqual(len(m.triangles), len(original.triangles))
                if lod == 0:
                    self.assertLess(green(m), green(original)*.94)
                    # The ends of a fraction of the leaves turn back toward
                    # the ground, while adjacent younger shoots keep rising.
                    tops = [m.positions[i][2]-m.positions[i-1][2] for i, uv in enumerate(m.uv)
                            if uv == (.5, 1.) and i >= 4 and 0. < m.uv[i-1][1] < 1.]
                    self.assertGreater(sum(x < 0. for x in tops), len(tops)*.25)
                    self.assertGreater(sum(x > 0. for x in tops), len(tops)*.20)
                size = max(length(p) for p in m.positions)+8.
                self.assertLessEqual(size, 100.*(sward.RADIUS if name in sward.FIELD else sward.HALF_LENGTH))
                if name in sward.EDGE:
                    self.assertLessEqual(max(abs(p[1]) for p in m.positions)+8., sward.HALF_WIDTH*100.)
                    self.assertLessEqual(max(abs(p[2]) for p in m.positions), sward.HEIGHT*100.)

    def test_geometry(self):
        palette = sward.palette()
        for layer, rows in palette.items():
            self.assertAlmostEqual(sum(entry["weight"] for entry in rows), 1.)
            self.assertTrue(all(not r["collision"] for r in rows))
            for entry in rows:
                for lod in range(3):
                    m = geometry(entry["mesh"], lod)
                    size = len(m.positions)
                    self.assertEqual(len(m.normals), size)
                    self.assertEqual(len(m.colors), size)
                    self.assertEqual(len(m.uv), size)
                    self.assertTrue(all(abs(length(n)-1.) < 1.e-6 for n in m.normals))
                    self.assertTrue(all(0 <= c <= 1 for color in m.colors for c in color))
                    self.assertTrue(all(math.isfinite(x) for p in m.positions for x in p))
                    self.assertTrue(all(color[3] == 0. for p, color in zip(m.positions, m.colors) if p[2] <= 0.))
                    self.assertGreater(max(c[3] for c in m.colors), .08)
                    self.assertLessEqual(m.bounds()[0][2], -3.)
                    self.assertEqual(m, sward.model(entry["mesh"].rsplit("SM_Vale_", 1)[1], lod))
                    for face in m.triangles:
                        self.assertTrue(all(0 <= i < size for i in face))
                        a, b, c = [m.positions[i] for i in face]
                        self.assertGreater(length(cross(sub(b, a), sub(c, a))), .0001)
                    extent = max(length(p) for p in m.positions)
                    if layer == "verge":
                        self.assertLessEqual(max(abs(p[1]) for p in m.positions)+8., sward.HALF_WIDTH*100.)
                        self.assertLessEqual(max(abs(p[2]) for p in m.positions), sward.HEIGHT*100.)
                        self.assertLessEqual(extent+8., sward.HALF_LENGTH*100.)
                    else:
                        self.assertLessEqual(extent+8., sward.RADIUS*100.)

    def test_tuft_distribution_and_cost(self):
        original = dict(grass=plants.palette()["grass"], verge=plants.roadside())
        for key, rows in sward.palette().items():
            for lod in range(3):
                def counts(options, metric):
                    return sum(len(getattr(geometry(r["mesh"], lod), metric))*r["weight"] for r in options)
                self.assertLess(counts(rows, "triangles"), counts(original[key], "triangles"))
                self.assertLess(counts(rows, "positions"), 1.12*counts(original[key], "positions"))
            for row in rows:
                m = geometry(row["mesh"], 0)
                # Each side of the swath needs roots and green tips, not a
                # bare ring surrounding a single dense tuft in the middle.
                for sign in (-1., 1.):
                    outside = [z for x, y, z in m.positions if x*sign > (44 if key == "grass" else 31)]
                    self.assertLess(min(outside), 0.)
                    self.assertGreater(max(outside), 13.)


if __name__ == "__main__":
    unittest.main()
