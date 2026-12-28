"""Exercise outlet checks without starting Unreal."""

from math import floor
from pathlib import Path
import sys
import unittest

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Water import check_lakes
from Water.field import HydroField


class Soundings:
    width,height = 9,7
    dx = dy = 1.
    def __init__(self):
        self.opening = .23
        self.lift = 0.
        self.cap = 0.

    def at(self,i,j):
        depth = self.opening if i==4 and j==1 else (-.15 if i==4 else 3.)
        shift = self.cap if i==4 else 0.
        z = 5.-depth
        return .5,.5,5.+self.lift+shift,z,1.

    def world(self,i,j):
        return i+.5,j+.5

    def texel(self,x,y):
        return floor(x),floor(y)


RING = [(1.,0.),(8.,0.),(8.,7.),(1.,7.)]


def field(start=6.5):
    rows = lambda xs:[(x,3.5,5.,2.4,.8,1.) for x in xs]
    return HydroField({"Upper":rows((.5,2.5)),"Lower":rows((start,8.5))},
                      {"Reservoir":(5.,RING)})


class LakeNetwork(unittest.TestCase):
    def test_ring_orientation_and_concave_slot(self):
        ring = RING[:3]+[(6.,7.),(6.,4.),(2.,4.),(2.,7.),RING[3]]
        def raster(shape):
            return {(i,j) for j,a,b in check_lakes.spans(Soundings(),shape) for i in range(a,b)}
        pixels = raster(ring)
        self.assertEqual(pixels,raster(ring[::-1]))
        self.assertEqual(len(pixels),49-12)
        self.assertIn((3,3),pixels)
        self.assertNotIn((3,4),pixels)

    def test_measures_the_limiting_sill_between_gates(self):
        gpu = Soundings()
        audit = check_lakes.measure(gpu,field())
        self.assertFalse(audit["findings"])
        self.assertEqual(audit["summary"]["connected"],2)
        self.assertEqual(audit["summary"]["linked_gate_pixels"],6)
        [outlet] = [r for r in audit["lakes"]["Reservoir"]["mouths"] if r["kind"]=="outlet"]
        self.assertAlmostEqual(outlet["least_depth_m"],.23)
        self.assertAlmostEqual(outlet["best_depth_m"],.23)
        blocked = check_lakes.measure(gpu,field(),minimum=.25)
        self.assertEqual(blocked["summary"]["connected"],1)
        self.assertTrue(blocked["findings"])

    def test_wrong_level_and_missing_outlet(self):
        gpu = Soundings()
        gpu.cap = .42
        self.assertTrue(check_lakes.measure(gpu,field())["findings"])
        gpu.cap = 0.
        gpu.lift = -.15
        self.assertTrue(check_lakes.measure(gpu,field())["findings"])
        self.assertFalse(check_lakes.measure(gpu,field(),gpu.lift,minimum=.05)["findings"])
        expected = [("Reservoir","outlet","Lower")]
        moved = check_lakes.measure(gpu,field(8.1),gpu.lift,expected=expected)
        self.assertIn("Missing Reservoir outlet Lower in the surveyed network",moved["findings"])


if __name__=="__main__":
    unittest.main()
