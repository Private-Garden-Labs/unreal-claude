from pathlib import Path
import unittest

from Hamlet import weirfold
import settlement


class Layout(unittest.TestCase):
    def setUp(self):
        self.recipe, self.sites = settlement.read(Path(__file__).with_name("alderwick.json"))

    def test_repeatable_plots_and_clear_street(self):
        self.assertEqual(self.sites, settlement.plan(self.recipe))
        self.assertEqual(6, len(set(map(weirfold.site_tag, self.sites))))
        for side in (-1, 1):
            previous = -float("inf")
            for site in self.sites:
                if site["x"] * side <= 0:
                    continue
                depth, span = weirfold.FOOTPRINT[site["kind"]]
                self.assertGreaterEqual(abs(site["x"]) - depth, self.recipe["lane_width_m"] / 2)
                self.assertGreater(site["y"] - span, previous)
                previous = site["y"] + span

    def test_reject_invalid_recipes_before_rendering(self):
        for extra in (dict(name="../map"), dict(lane_width_m=True), dict(lane_width_m=1),
                      dict(north=[]), dict(north=["mill"]), dict(south=["house"] * 12),
                      dict(north=["xyz"]), dict(population=12)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                settlement.plan(self.recipe | extra)


if __name__ == "__main__":
    unittest.main()
