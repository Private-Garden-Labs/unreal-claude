"""Plant geometry and placement contract tests. No Unreal dependency."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import plants
from Biomes.Botany.forms import cross, length, mix, sub
from Biomes.Botany.specimens import model, SPECIES, ALL_SPECIES


class PlantTest(unittest.TestCase):
    def test_geometry(self):
        for species in ALL_SPECIES:
            for v in ("A", "B"):
                for lod in range(3):
                    with self.subTest(species=species, variation=v, lod=lod):
                        m = model(species, v, lod)
                        size = len(m.positions)
                        self.assertEqual(len(m.normals), size)
                        self.assertEqual(len(m.colors), size)
                        self.assertEqual(len(m.uv), size)
                        self.assertTrue(all(abs(length(n)-1.) < 1.e-6 for n in m.normals))
                        self.assertTrue(all(0 <= c <= 1 for color in m.colors for c in color))
                        self.assertTrue(all(math.isfinite(x) for p in m.positions for x in p))
                        self.assertTrue(all(color[3] == 0. for p, color in zip(m.positions, m.colors)
                                            if p[2] <= 0.))
                        if species == "Bracket":
                            self.assertEqual(max(c[3] for c in m.colors), 0.)
                        else:
                            self.assertGreater(max(c[3] for c in m.colors), .08)
                        self.assertLessEqual(m.bounds()[0][2], -3.)
                        for face in m.triangles:
                            self.assertTrue(all(0 <= i < size for i in face))
                            a, b, c = [m.positions[i] for i in face]
                            self.assertGreater(length(cross(sub(b, a), sub(c, a))), .0001)

    def test_determinism_and_lods(self):
        for species in ALL_SPECIES:
            self.assertNotEqual(model(species, "A", 0), model(species, "B", 0))
            for variant in ("A", "B"):
                near, mid, far = [model(species, variant, i) for i in range(3)]
                self.assertEqual(near, model(species, variant, 0))
                self.assertLess(len(near.triangles), 3800)
                self.assertLess(len(mid.triangles), len(near.triangles)*.45)
                self.assertLess(len(far.triangles), len(near.triangles)*.145)
                self.assertLess(abs(near.bounds()[1][2]-far.bounds()[1][2]), 15.)

    def test_palette(self):
        keys = set(plants.crops())
        for entries in plants.palette().values():
            self.assertAlmostEqual(sum(e["weight"] for e in entries), 1.)
            self.assertTrue(all(not e["collision"] for e in entries))
            keys.update(e["mesh"] for e in entries)
        self.assertEqual(keys, {plants.path(s, v) for s in SPECIES for v in ("A", "B")})
        fringe = plants.roadside()
        self.assertAlmostEqual(sum(e["weight"] for e in fringe), 1.)
        self.assertEqual({e["mesh"] for e in fringe}, {plants.path("Verge", v) for v in ("A", "B")})
        self.assertTrue(all(not e["collision"] and e["clearance_radius"] < .4 for e in fringe))

    def test_path_shoulders(self):
        # Grass follows the terrain normal, so its full sphere must fit.
        # Upright flowers and reeds can tilt by up to four degrees per axis.
        for species, margin in plants.MARGINS.items():
            for v in ("A", "B"):
                for lod in range(3):
                    m = model(species, v, lod)
                    if species in ("Grass", "Verge"):
                        extent = max(length(p) for p in m.positions)
                    else:
                        tilt = math.sqrt(2.)*math.sin(math.radians(4.))
                        extent = max(math.hypot(x, y)+abs(z)*tilt for x, y, z in m.positions)
                    self.assertLessEqual(extent+8., 100.*margin, (species, v, lod))

    def test_interlocking_grass(self):
        # Clip leaves against the 1 cm planting depth. A tall central bunch by
        # itself can meet the height target yet expose much of the soil.
        for variant in ("A", "B"):
            for lod in range(3):
                mesh = model("Grass", variant, lod)
                total = outer = 0.
                for face in mesh.triangles:
                    vertices = [mesh.positions[i] for i in face]
                    clipped = []
                    for a, b in zip(vertices, vertices[1:] + vertices[:1]):
                        if a[2] >= 1.:
                            clipped.append(a)
                        if (a[2] >= 1.) != (b[2] >= 1.):
                            clipped.append(mix(a, b, (1.-a[2])/(b[2]-a[2])))
                    for b, c in zip(clipped[1:], clipped[2:]):
                        a = clipped[0]
                        area = length(cross(sub(b, a), sub(c, a))) / 20000.
                        total += area
                        x, y, _ = [sum(axis)/3. for axis in zip(a, b, c)]
                        if math.hypot(x, y) > 30.:
                            outer += area
                self.assertGreater(total, (.20, .11, .047)[lod])
                self.assertGreater(outer, (.09, .04, .014)[lod])

    def test_fringe_preserves_path_and_stems(self):
        for variant in ("A", "B"):
            for lod in range(3):
                normal = model("Grass", variant, lod)
                edge = model("Grass", variant, lod, with_fringe=True)
                self.assertEqual(normal.positions, edge.positions[:len(normal.positions)])
                self.assertEqual(normal.triangles, edge.triangles[:len(normal.triangles)])
                radius = max(length(p) for p in edge.positions)
                self.assertLessEqual(radius+8., 100.*plants.MARGINS["Grass"])
                self.assertLess(len(edge.triangles), (1600, 360, 60)[lod])
                self.assertGreater(len(edge.triangles), len(normal.triangles))
                for face in edge.triangles[len(normal.triangles):]:
                    a, b, c = [edge.positions[i] for i in face]
                    self.assertGreater(length(cross(sub(b, a), sub(c, a))), .0001)


if __name__ == "__main__":
    unittest.main()

