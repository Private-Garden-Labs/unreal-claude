"""Regressions for coefficient readback across the flood and recession."""

from pathlib import Path
import sys
import unittest

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Water.check_rain import sediment


CLEAR = ("ValeWater sediment=MI_River gauge=0.38 fines=0 rain=0 wind=.2 "
         "scatter=.52,.87,.78,.96 absorb=32,73,61,6 near=.18 flatness=.65 roughness=.09")
FLOOD = ("ValeWater sediment=MI_River gauge=.95 fines=1 rain=.93 wind=.85 "
         "scatter=.73364,.65329,.51607,1.73 absorb=25.7268,23.6638,20.8797,6 "
         "near=.54 flatness=.32 roughness=.138")


class RainTests(unittest.TestCase):
    def test_silt_adds_extinction_but_does_not_accumulate(self):
        test = sediment("\n".join((CLEAR, FLOOD, CLEAR)))
        self.assertFalse(test["findings"])
        self.assertEqual(test["count"], 3)
        red, green, blue = test["crest"][0]["lengths_cm"]
        self.assertAlmostEqual(red, 129.1, delta=.15)
        self.assertAlmostEqual(green, 122.3, delta=.15)
        self.assertAlmostEqual(blue, 112.7, delta=.15)

    def test_green_cast_paused_swell_or_stuck_sediment_fail(self):
        for sample in (FLOOD.replace("25.7268,23.6638,20.8797", "32,73,61"),
                       FLOOD.replace(".32 ", ".65 "), FLOOD.replace(".54 ", ".12 "),
                       FLOOD.replace("=.73364,", "=-.117,"), FLOOD.replace("absorb", "unknown")):
            self.assertTrue(sediment("\n".join((CLEAR, sample, CLEAR)))["findings"])
        self.assertTrue(sediment("\n".join((CLEAR, FLOOD)))["findings"])
        self.assertTrue(sediment("\n".join((FLOOD, CLEAR)))["findings"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
