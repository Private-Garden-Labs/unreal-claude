"""Geometry, ecology, clearance and repeat checks independent of Unreal."""
from math import hypot, isfinite
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import support
from Biomes.Botany import aquatic, audit_aquatic, submerged
from Biomes.Botany.forms import cross, sub
from Water.field import HydroField


def fixture():
    mere = [(-28., -15.), (-1., -15.), (-1., 15.), (-28., 15.)]
    fen = [(1., -15.), (25., -15.), (25., 15.), (1., 15.)]
    water = HydroField({}, dict(Lake_Mere=(4.8, mere), Lake_Snipe_Fen=(5.15, fen)))
    def ground(x, y):
        return (3.2+.36*x if x < 0. else 4.12-.014*y)
    return dict(id="Deep", seed=72319, height=ground, bounds=(-30., -16., 30., 16.), water=water)


class UnderwaterTest(unittest.TestCase):
    def test_geometry(self):
        for kind in submerged.SPECIES:
            for v in submerged.VARIANTS:
                count = []
                for lod, limit in enumerate((1800, 340, 70)):
                    mesh = submerged.model(kind, v, lod)
                    self.assertEqual(mesh, submerged.model(kind, v, lod))
                    self.assertLessEqual(len(mesh.triangles), limit)
                    count.append(len(mesh.triangles))
                    self.assertTrue(all(isfinite(a) for p in mesh.positions for a in p))
                    self.assertTrue(all(abs(hypot(*n)-1.) < 1.e-6 for n in mesh.normals))
                    self.assertTrue(all(0. <= a <= 1. for c in mesh.colors for a in c))
                    self.assertTrue(all(col[3] == 0. for col, p in zip(mesh.colors, mesh.positions)
                                        if p[2] <= 0.))
                    self.assertLess(min(p[2] for p in mesh.positions), -1.)
                    self.assertGreater(max(c[3] for c in mesh.colors), .11)
                    for face in mesh.triangles:
                        a, b, c = [mesh.positions[i] for i in face]
                        normal = cross(sub(b, a), sub(c, a))
                        average = [sum(x) for x in zip(*(mesh.normals[i] for i in face))]
                        self.assertGreater(hypot(*normal), 1.e-5)
                        self.assertLessEqual(sum(a*b for a, b in zip(normal, average)), 1.e-8)
                self.assertGreater(count[0], count[1])
                self.assertGreater(count[1], count[2])

    def test_bands(self):
        def choices(depth, fen):
            _, weights = aquatic.habitat(depth, .18, .05, .32, .03, fen)
            return dict(zip(aquatic.KINDS, weights))
        shallow = choices(1., False)
        deep = choices(10., False)
        fen = choices(1.42, True)
        self.assertGreater(shallow["Quillwort"], shallow["LakeMoss"])
        self.assertGreater(deep["LakeMoss"], deep["Stonewort"])
        self.assertEqual(deep["Quillwort"]+deep["Milfoil"]+deep["Pondweed"], 0.)
        self.assertGreater(fen["Milfoil"], fen["Quillwort"])
        self.assertEqual(aquatic.habitat(1., 1.2, 0., 0., 0., False)[0], 0.)

    def test_stable_exclusions(self):
        r = fixture()
        options = dict(reserves=[(18., 2., 3.)], lanes=[(2., [(-2., -4.), (8., -4.), (10., 3.)])])
        masks = aquatic.protection(r, **options)
        free = aquatic.distance(r, masks)
        plain = aquatic.sample(r)
        rows = aquatic.sample(r, **options)
        self.assertEqual(rows, aquatic.sample(r, **options))
        self.assertLess(len(rows), len(plain))
        def planting(items):
            return [(p["p"], p["kind"], p["variant"], p["q"], p["scale"], p["speed_xy"]) for p in items]
        self.assertEqual(planting(rows), planting(p for p in plain if free(*p["p"][:2]) >= p["reach_m"]+.01))
        self.assertEqual({p["kind"] for p in rows}, set(submerged.SPECIES))
        self.assertEqual(aquatic.sample(r, density=0.), [])
        self.assertEqual(aquatic.sample(r, beds=dict(Lake_Mere="loch")),
                         [p for p in plain if p["lake"] == "Lake_Mere"])
        for p in rows:
            x, y, z = p["p"]
            self.assertLess(z, r["height"](x, y))
            self.assertGreater(p["surface_m"], aquatic.WATER_MARGIN)
            self.assertGreater(-r["water"](x, y)[0], p["reach_m"])
            self.assertGreater(free(x, y), p["reach_m"])
            self.assertAlmostEqual(hypot(*p["q"]), 1.)
            self.assertGreaterEqual(p["free_m"], .01)
        self.assertFalse(aquatic.sample(r, clearance=lambda x, y: -3.))
        with self.assertRaises(ValueError):
            aquatic.sample(r, beds={"missing": "fen"})
        with self.assertRaises(ValueError):
            aquatic.sample(r, reserves=[(0., 2., -5.)])

    def test_slope_and_anchor(self):
        for kind in submerged.SPECIES:
            q, tilt = aquatic.orientation(.52, -.24, 1.3, kind)
            radius, height = aquatic.size(kind, "B")
            for i in range(3):
                m = submerged.model(kind, "B", i)
                for p in m.positions:
                    point = support.bounds((0., 0., 0., *q, 1., 1., 1.), (p, p))[:3]
                    self.assertLessEqual(point[2], height+radius*tilt)
                    self.assertLessEqual(hypot(*point[:2]), radius+height*tilt)

    def test_triangle_fallback(self):
        ground = support.Grid([0., 0., 0., 0., 3., 0., 0., 0., 0.], 1)
        self.assertAlmostEqual(aquatic._bed(ground, .4, .4), .6, places=5)
        self.assertAlmostEqual(aquatic._bed(ground, .4, -.4), .6, places=5)

    def test_survey_replay(self):
        r = fixture()
        source = dict(region=r["id"], seed=r["seed"], bounds=r["bounds"], water=r["water"].stations,
                      tiles={}, batches=[], sha256="synthetic")
        grids = dict(height=r["height"])
        protection = aquatic.protection(r, lanes=[(2., [(-2., -4.), (8., -4.)])])
        rows = aquatic.sample(r, **protection)
        counts = {}
        for row in rows:
            name = row["kind"]+"_"+row["variant"]
            counts[name] = counts.get(name, 0)+1
        report = dict(region=r["id"], groups=dict(instances=len(rows), counts=counts),
                      placements=rows, protection=protection)
        self.assertEqual(audit_aquatic.verify(source, b"", grids, report)["measured"], len(rows))
        self.assertEqual(audit_aquatic.replay(source, grids, report), len(rows))
        for key, changed in (("speed_xy", (0., 0.)), ("scale", 1.45), ("q", (0., 0., 0., 1.))):
            stale = dict(report, placements=[dict(rows[0], **{key: changed})]+rows[1:])
            with self.assertRaisesRegex(ValueError, "Changed "+key):
                audit_aquatic.replay(source, grids, stale)
        for key, changed in (("reach_m", .01), ("depth_m", 15.), ("surface_m", 0.)):
            stale = dict(report, placements=[dict(rows[0], **{key: changed})]+rows[1:])
            with self.assertRaises(ValueError):
                audit_aquatic.verify(source, b"", grids, stale)

    def test_colonies(self):
        r = fixture()
        protection = aquatic.protection(r, lanes=[(2., [(-2., -4.), (8., -4.)])])
        plain = aquatic.sample(r, **protection)
        full = aquatic.sample(r, colonies=True, **protection)
        self.assertEqual(full[:len(plain)], plain)
        self.assertEqual(full, aquatic.sample(r, colonies=True, **protection))
        children = full[len(plain):]
        self.assertTrue(children)
        self.assertEqual({p["lake"] for p in children}, set(r["water"].stations["lakes"]))
        parents = {p["p"][:2]: p for p in plain}
        free = aquatic.distance(r, protection)
        for p in children:
            host = parents[p["parent_xy"]]
            self.assertEqual((p["lake"], p["kind"]), (host["lake"], host["kind"]))
            self.assertLess(p["scale"], host["scale"])
            self.assertGreaterEqual(p["scale"], .55)
            self.assertGreater(p["surface_m"], aquatic.WATER_MARGIN)
            self.assertGreaterEqual(free(*p["p"][:2]), p["reach_m"]+.01)
            self.assertLess(hypot(*(x-y for x, y in zip(p["p"], p["parent_xy"]))), 1.24)
        def untouched(rows):
            return [p for p in rows if p["lake"] == "Lake_Snipe_Fen"]
        partial = aquatic.sample(r, colonies=True, lanes=protection["lanes"], reserves=[(-16., 0., 8.)])
        self.assertLess(len(partial), len(full))
        self.assertEqual(untouched(full), untouched(partial))

    def test_juveniles_avoid_existing_stems(self):
        for x in (-97., 97.):
            h = dict(kind="Pondweed", p=(x, 0., 0.), scale=1.)
            near = dict(h, p=(x+.1, .05, .01))
            far = dict(h, p=(x+.4, .05, .01))
            self.assertEqual(list(aquatic._thin([h], [near, far])), [far])


if __name__ == "__main__":
    unittest.main()
