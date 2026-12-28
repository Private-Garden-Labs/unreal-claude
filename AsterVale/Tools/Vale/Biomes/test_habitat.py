"""Run with the UE bundled Python or regular CPython, without the editor."""
from math import hypot, sin
from pathlib import Path
from statistics import mean
import sys
import unittest

if __package__:
    from . import habitat
else:
    import habitat


def stream_region(shift=0., seed=36):
    def center(y):
        # Leave an unchanged margin wider than the 10 m PCG tile halo.
        return 2.5*sin(y/7) + shift*habitat.ramp(22, 39, y)

    def water(x, y):
        return abs(x-center(y))-3., .015*y

    def height(x, y):
        bank, level = water(x, y)
        return level + (.28*bank if bank < 3. else .84+.05*(bank-3.))

    return {
        "id": "FieldTest", "bounds": (-48., -48., 48., 48.), "seed": seed,
        "height": height, "water": water, "datum": 0.,
        "clearance": lambda x, y: hypot(x+18, y+5)-5.,
    }


class HabitatTest(unittest.TestCase):
    def test_exact_seed(self):
        a = habitat.sample(stream_region())
        b = habitat.sample(stream_region())
        self.assertEqual(a, b)
        self.assertNotEqual(a.pixels, habitat.sample(stream_region(seed=37)).pixels)

    def test_local_edit(self):
        a, b = [habitat.sample(stream_region(offset)) for offset in (0., 12.)]
        self.assertNotEqual(a.marsh, b.marsh)
        self.assertNotEqual(a.channel("reed"), b.channel("reed"))
        for key in a.pixels:
            self.assertEqual(a.pixels[key][:3*a.width*48], b.pixels[key][:3*a.width*48])
        self.assertEqual(a.window((-58., -58., 58., 10.)), b.window((-58., -58., 58., 10.)))
        self.assertNotEqual(a.window((-58., -10., 58., 58.)), b.window((-58., -10., 58., 58.)))

    def test_lowest_point_does_not_change_climate_in_other_tiles(self):
        region = stream_region()
        region.pop("datum")
        z = region["height"]
        old = habitat.sample(region)
        new = habitat.sample(dict(region, height=lambda x, y: z(x, y)-50. if y > 45 else z(x, y)))
        self.assertNotEqual(old.z_range, new.z_range)
        for key in old.pixels:
            self.assertEqual(old.pixels[key][:3*old.width*48], new.pixels[key][:3*old.width*48])

    def test_infrastructure_and_hydrology(self):
        region = stream_region()
        a = habitat.sample(region)
        self.assertTrue(a.marsh)
        layers = {k: a.channel(k) for name in a.pixels for k in habitat.CHANNELS[name]}
        near, dry = [], []
        for j in range(a.height):
            for i in range(a.width):
                x, y = i-47.5, j-47.5
                index = j*a.width + i
                bank, _ = region["water"](x, y)
                if region["clearance"](x, y) <= 0.:
                    for key, values in layers.items():
                        if key != "moisture":
                            self.assertEqual(values[index], 0, key)
                if bank < 0:
                    self.assertEqual(layers["canopy"][index], 0)
                    self.assertEqual(layers["grass"][index], 0)
                if bank > 7:
                    self.assertEqual(layers["reed"][index], 0)
                if abs(bank) < 1:
                    near.append(layers["moisture"][index])
                elif bank > 35:
                    dry.append(layers["moisture"][index])
        self.assertGreater(mean(near), mean(dry)+20)
        self.assertGreater(sum(layers["reed"]), 0)
        self.assertGreater(sum(layers["canopy"]), 0)

    def test_meadow_and_stony_slope(self):
        region = stream_region()
        a = habitat.sample(region)
        b = habitat.sample(dict(region, meadow=lambda x, y: 1.))
        self.assertEqual(sum(b.channel("canopy")), 0)
        self.assertGreater(sum(b.channel("grass")), sum(a.channel("grass")))
        c = habitat.sample(dict(region, height=lambda x, y: 1.5*x+100))
        self.assertGreater(sum(c.channel("rock")), sum(a.channel("rock")))
        self.assertEqual(sum(c.channel("canopy")), 0)

    def test_boundary_validation(self):
        with self.assertRaises(ValueError):
            habitat.sample(dict(stream_region(), cell=0))
        with self.assertRaises(ValueError):
            habitat.sample(dict(stream_region(), height=lambda x, y: float('nan')))
        with self.assertRaises(ValueError):
            habitat.sample(dict(stream_region(), water=lambda x, y: (float('nan'), 0.)))
        with self.assertRaises(ValueError):
            habitat.sample(dict(stream_region(), tree_line=0.))

    def test_crop_clearance_is_explicit(self):
        area = dict(stream_region(), crop=lambda x, y: float(-23. < x < -13. and -9. < y < -1.),
                    clearance=lambda x, y: -1.)
        self.assertEqual(sum(habitat.sample(area).channel("crop")), 0)
        fields = habitat.sample(dict(area, allow_crop_in_clearance=True))
        self.assertGreater(sum(fields.channel("crop")), 0)
        self.assertEqual(sum(fields.channel("grass")), 0)
        self.assertEqual(sum(fields.channel("canopy")), 0)

    def test_windthrow_tracks_measured_wood(self):
        area = dict(stream_region(), windthrow=True)
        first, a, b = [habitat.sample(area) for _ in range(3)]
        trunks = [(17., 6., 21., 9.), (22., 9., 20., 4.), (-26., 9., -21., 13.)]
        touched = habitat.windthrow(a, trunks, 5.)
        self.assertGreater(touched, 10)
        self.assertEqual(touched, habitat.windthrow(b, list(reversed(trunks))+trunks, 5.))
        self.assertEqual(a, b)
        for layer in ("canopy", "conifer"):
            self.assertLess(sum(a.channel(layer)), sum(first.channel(layer)))
        for layer in ("fern", "moisture", "grass", "flower", "sapling"):
            self.assertGreater(sum(a.channel(layer)), sum(first.channel(layer)))
        for layer in ("rock", "scree", "fallen", "reed"):
            self.assertEqual(a.channel(layer), first.channel(layer))
        # A patch far from every trunk is byte-identical.
        for key in a.pixels:
            length = 20*a.width*3
            self.assertEqual(a.pixels[key][:length], first.pixels[key][:length])

    def test_windthrow_preserves_exclusions(self):
        protected = habitat.sample(dict(stream_region(), clearance=lambda x, y: -2.))
        self.assertEqual(habitat.windthrow(protected, [(10., 4., 15., 8.)], 4.), 0)
        with self.assertRaises(ValueError):
            habitat.windthrow(protected, [], -3.)

    def test_freshwater_parity_and_mixed_estuary(self):
        area = dict(stream_region(), crop=lambda x, y: float(-4. < y < 4.))
        normal = habitat.sample(area)
        fresh = habitat.sample(dict(area, salinity=lambda x, y: 0., sea_exposure=lambda x, y: .91))
        self.assertEqual(normal.marsh, fresh.marsh)
        for key in normal.pixels:
            self.assertEqual(normal.pixels[key], fresh.pixels[key])
        self.assertFalse(any(fresh.pixels["Tide"]))
        estuary = habitat.sample(dict(area, salinity=lambda x, y: float(y >= 0.),
                                     sea_exposure=lambda x, y: .95))
        for key in fresh.pixels:
            self.assertEqual(fresh.pixels[key][:3*48*48*2], estuary.pixels[key][:3*48*48*2])
        for key in ("dune", "wrack", "spray", "scree"):
            self.assertGreater(sum(estuary.channel(key)), sum(fresh.channel(key)), key)
        for key in ("reed", "sapling", "fern", "crop", "flower", "canopy"):
            self.assertLess(sum(estuary.channel(key)), sum(fresh.channel(key)), key)
        for key in ("dune", "wrack"):
            self.assertFalse(any(estuary.channel(key)[44*96:52*96]))
        for bad in (-1., float("nan"), 1.1):
            with self.assertRaises(ValueError):
                habitat.sample(dict(area, salinity=lambda x, y: bad))

    def test_marine_fetch_and_rising_tributary(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        try:
            from Biomes import coast
            from Water.field import HydroField
        finally:
            sys.path.pop(0)
        contour = [(-60., 0.), (60., 0.), (60., 80.), (-60., 80.)]
        sea = {"Bay": (0., contour, (-170., -110., 170., 190.))}
        streams = {"Burn": [(0., -12., 0., 2.), (0., 17., .2, 1.8), (0., 28., 4., 1.)]}
        survey = HydroField(streams, {}, oceans=sea)
        shore = coast.survey(survey, swell_from=(0., -1.))
        salt, wave = shore["salinity"], shore["sea_exposure"]
        self.assertEqual(salt(0., -8.), 1.)
        self.assertGreater(salt(0., 3.), salt(0., 15.))
        self.assertEqual(salt(0., 27.), 0.)
        self.assertGreater(wave(19., 2.), wave(19., 78.))
        reverse = coast.survey(survey, swell_from=(0., 1.))["sea_exposure"]
        self.assertGreater(reverse(19., 78.), reverse(19., 2.))
        with self.assertRaises(ValueError):
            coast.survey(HydroField(streams, {}))


if __name__ == "__main__":
    unittest.main()
