"""Drainage, palette and local regeneration checks without an Unreal editor."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import habitat, hillside, woodland


def fixture(curve=.013):
    return dict(seed=36, bounds=(-48., -48., 48., 48.), height=lambda x, y: 29.+.82*x+curve*y*y,
                water=lambda x, y: (32., -21.), clearance=lambda x, y: 8., palette={})


class HillsideTest(unittest.TestCase):
    def test_drainage(self):
        gutter = hillside.Hillside(fixture())
        planar = hillside.Hillside(fixture(0.))
        ridge = hillside.Hillside(fixture(-.045))
        self.assertGreater(gutter.shelter(0., 0.), planar.shelter(0., 0.))
        self.assertLess(ridge.shelter(0., 0.), .08)
        p = (0., 0., 29., .82, 32., 8.)
        self.assertEqual(ridge.weights(*p), hillside.ZERO)
        self.assertEqual(ridge.surface(*p, .83, .4), (.83, .4))
        self.assertLess(gutter.surface(*p, .83, .4)[0], .6)
        # Low cover persists across a break in the woody layer.
        high, scrub, moss = gutter.weights(*p)
        self.assertGreater(min(scrub, moss), 0.)
        self.assertGreater(gutter.weights(6., 0., 33.92, .82, 32., 8.)[0], high)
        self.assertEqual(hillside.Hillside(fixture()).map, gutter.map)

    def test_open_ground(self):
        profile = hillside.Hillside(fixture())
        for z, grade, bank, space in ((120., .08, 12., 3.8), (32., 3.5, 19., 5.), (270., .89, 11., 6.),
                                      (28., .87, 2.5, 9.9), (24., .96, 7.5, 1.41)):
            self.assertEqual(profile.weights(0., 0., z, grade, bank, space), hillside.ZERO)
            self.assertEqual(profile.surface(0., 0., z, grade, bank, space, .45, .73), (.45, .73))
        for grade in (.52, 1.02, 1.66, 2.46):
            high, bush, low = profile.weights(0., 0., 16., grade, 20., 4.)
            if grade >= 1.6:
                self.assertEqual(high, 0.)
            if grade >= 2.4:
                self.assertEqual(bush, 0.)
            self.assertGreater(low, 0.)

    def test_option_and_exclusions(self):
        site = fixture()
        original = habitat.sample(woodland.greywood(site))
        active = woodland.greywood(site, hills=True)
        field = habitat.sample(active)
        self.assertEqual(site["palette"], {})
        self.assertEqual(set(active["palette"]), set(hillside.NAMES))
        self.assertEqual(habitat.CHANNELS["Hills"], hillside.NAMES)
        self.assertEqual(set(active["palette"]), set(hillside.RATES))
        self.assertEqual(set(active["palette"]), set(hillside.DRAW))
        for key in original.pixels:
            self.assertEqual(original.pixels[key], field.pixels[key])
        for key in hillside.NAMES:
            self.assertTrue(any(field.channel(key)))
        for options in (dict(water=lambda x, y: (-1., 32.)), dict(clearance=lambda x, y: -3.),
                        dict(crop=lambda x, y: 1.)):
            self.assertFalse(any(habitat.sample(dict(active, **options)).pixels["Hills"]))

    def test_local_edit(self):
        region = fixture()
        h = region["height"]
        def gouge(x, y):
            return h(x, y)-2.4*habitat.ramp(3., .1, math.hypot(x, y))
        original = hillside.Hillside(region)
        modified = hillside.Hillside(dict(region, height=gouge))
        cropped = hillside.Hillside(dict(region, bounds=(-22., -21., 19., 24.)))
        self.assertNotEqual(original.map, modified.map)
        for y in range(-48, 48):
            for x in range(-48, 48):
                if max(abs(x), abs(y)) > 24:
                    self.assertEqual(original.shelter(x, y), modified.shelter(x, y))
                if -22 <= x <= 19 and -21 <= y <= 24:
                    self.assertAlmostEqual(original.shelter(x, y), cropped.shelter(x, y), places=6)

    def test_survey_readback(self):
        from Biomes.inventory import POINT
        from Biomes.survey_hills import verify
        # Exercise every mesh's draw, footprint and clearance checks before
        # running the expensive editor pass. Use the actual sidecar encoding.
        water = dict(lakes={"Mere": (1., [(8., -3.), (11., -3.), (9., 2.)])}, rivers={})
        source = dict(water=water, tiles={"0": 1}, batches=[])
        data, groups = bytearray(), dict(tiles=source["tiles"], meshes={}, layers={})
        for key, choices in hillside.palette().items():
            groups["layers"][key] = len(choices)
            groups["meshes"][key] = {}
            for entry in choices:
                path = entry["mesh"]
                groups["meshes"][key][path] = dict(collision_enabled=0, cull_cm=[
                    [hillside.DRAW[key]*84, hillside.DRAW[key]*100]])
                source["batches"].append(dict(layer=key, mesh=path, group="biome",
                                              offset=len(data), instances=1))
                data.extend(POINT.pack(0, 0, 1000, 0, 0, 0, 10000, 10000, 10000, 12000))
        def replay(gap=2.4):
            return verify(source, data, {"clearance": lambda x, y: gap}, {"biomes": groups})

        measured = replay()
        self.assertEqual(measured["counts"], dict(thicket=4, scrub=5, moss=7))
        self.assertAlmostEqual(measured["closest_clearance_m"]["thicket"], 2.4-1.63*1.2)
        self.assertAlmostEqual(measured["closest_clearance_m"]["moss"], 2.4-1.98*1.2)
        with self.assertRaisesRegex(ValueError, "clearance"):
            replay(1.91)
        groups["meshes"][key][path]["collision_enabled"] = 1
        with self.assertRaisesRegex(ValueError, "collision"):
            replay()
        groups["meshes"][key][path]["collision_enabled"] = 0
        groups["meshes"][key][path]["cull_cm"][0][1] += 100
        with self.assertRaisesRegex(ValueError, "cull"):
            replay()
        groups["tiles"] = {}
        with self.assertRaisesRegex(ValueError, "Stale"):
            replay()

    def test_texture_replay(self):
        from hashlib import sha256
        from Biomes.survey_hills import replay_masks

        region = woodland.greywood(dict(fixture(), windthrow={"radius": 4.8}), hills=True)
        field = habitat.sample(region)
        bake = dict(region="Test", asset_scope="Study", assets=[],
                    windthrow=dict(segments=[(1., -2., 4., 1.)]))
        def capture(key, branch=""):
            path = "/Game/Vale/Biomes/Study/"+branch+"T_Vale_"+key
            bake["assets"].append(dict(path=path, rgb=list(habitat.CHANNELS[key]),
                                       sha256=sha256(field.tga(key)).hexdigest()))

        capture("Ground", "Deadwood/")
        radius = region["windthrow"]["radius"]
        log = bake["windthrow"]
        log["affected_texels"] = habitat.windthrow(field, log["segments"], radius)
        self.assertGreater(log["affected_texels"], 0)
        for key in field.pixels:
            capture(key)
        actual = replay_masks(habitat.sample(region), bake, region["windthrow"])
        self.assertIn("T_Vale_Hills", actual)
        self.assertNotEqual(actual["Deadwood/T_Vale_Ground"], actual["T_Vale_Ground"])
        # A changed drainage mask must fail even when the saved tile count is the same.
        bad = habitat.sample(region)
        bad.pixels["Hills"][512] ^= 1
        with self.assertRaisesRegex(ValueError, "T_Vale_Hills"):
            replay_masks(bad, bake, region["windthrow"])


if __name__ == "__main__":
    unittest.main()
