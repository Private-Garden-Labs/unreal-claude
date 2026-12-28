"""Run with plain Python to test wet-scarp contact and gauge clearances."""

from itertools import product
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import basin
from Water import talus


def ledge(x,y):
    # A trough under water, a 1 m lattice, then a short, steep wall.
    return (8.55+.24*abs(y+18.)+.13*(148.-x)+18.3*max(0.,x-148.)
            +.34*max(0.,y+17.)*max(0.,x-146.))


def pocket():
    [seven] = [s for s in basin.hydrology()["falls"] if s["name"]=="Seven Veils"]
    return SimpleNamespace(ground=ledge,water=lambda x,y:(-6.,seven["pool"][2]))


class WetScarp(unittest.TestCase):
    def test_lower_surface_matches_both_diagonals(self):
        for h in (-8.,8.):
            g = lambda i,j: 2.*i-j+h*i*j
            for u,v in product((0.,.17,.54,.91,1.),repeat=2):
                front = 2.*u-v+h*min(u,v)
                back = 2.*u-v+h*max(0.,u+v-1.)
                self.assertAlmostEqual(talus._lower(g,u,v),min(front,back))

    def test_instanced_layout_and_clearances(self):
        t = pocket()
        rows = list(talus.placements(t))
        self.assertEqual(rows,list(talus.placements(t)))
        audit = talus.survey(t,rows)
        self.assertEqual(audit["instances"],len(rows))
        self.assertEqual(audit["groups"],len(talus.BOUNDS))
        self.assertGreater(audit["contacts"],8000)
        self.assertGreater(audit["landings"],600)
        self.assertGreater(audit["bubbles"],100)
        margins = audit["clearance_m"]
        self.assertGreater(margins["surface"],.10)
        self.assertGreater(margins["base"],.05)
        self.assertGreater(margins["lane"],.70)
        self.assertGreater(margins["jets"],.20)
        self.assertGreater(margins["bubbles"],1.)

    def test_shoulder_and_submerged_surveys_can_be_replayed_in_either_order(self):
        t = pocket()
        prior = talus.survey(t,record={})
        contact = talus.survey(t,record={"entrainment":True})
        self.assertEqual(prior["instances"],10)
        self.assertEqual(prior["bubbles"],159)
        self.assertNotIn("entrainment",prior)
        self.assertEqual(contact["instances"],prior["instances"]+2)
        self.assertEqual(contact["groups"],prior["groups"])
        self.assertEqual(contact["shoulders"],2)
        self.assertGreater(contact["bubbles"],prior["bubbles"]+85)
        self.assertGreater(contact["swept_quads"],800)
        self.assertGreater(contact["clearance_m"]["sheets"],.05)
        self.assertGreater(contact["clearance_m"]["shoulder"],.20)
        self.assertGreater(contact["clearance_m"]["bubbles"],1.)
        self.assertEqual(prior,talus.survey(t,record=prior))
        self.assertEqual(contact,talus.survey(t,record=contact))
        spec = dict(name="Seven Veils",entrainment=True)
        self.assertFalse(talus.recorded_site(spec,prior)["entrainment"])
        self.assertTrue(talus.recorded_site(spec,contact)["entrainment"])
        self.assertTrue(spec["entrainment"])

    def test_sheet_envelope_rejects_a_moving_jet_even_if_its_landing_clears(self):
        t = pocket()
        mode = {"entrainment":True}
        rows = list(talus.placements(t,record=mode))
        # Widen only the deep toe of the first shoulder into the oscillating sheet.
        n,p,yaw,pitch,roll,(sx,sy,sz) = rows[1]
        rows[1] = n,p,yaw,pitch,roll,(sx+.09,sy,sz)
        with self.assertRaisesRegex(ValueError,"sheets"):
            talus.survey(t,rows,record=mode)

    def test_rejects_repeated_suspended_or_blocking_instances(self):
        t = pocket()
        rows = list(talus.placements(t))
        r = rows[-1]
        x,y,z = r[1]
        for point in (r[1],(x,y,z+1.),(143.,-17.5,6.)):
            changed = r[0],point,*r[2:]
            with self.assertRaises(ValueError):
                talus.survey(t,rows+[changed])

    def test_rejects_an_outdated_water_survey(self):
        t = pocket()
        t.water = lambda x,y:(0.,28.)
        with self.assertRaises(ValueError):
            list(talus.placements(t))

    def test_registered_relief_and_deep_lane_are_measured_separately(self):
        class Capture:
            rock = False
            shoal = False
            def texel(self,x,y):
                return int(x*10),int(y*10)
            def world(self,i,j):
                return i*.1,j*.1
            def at(self,i,j):
                x,y = self.world(i,j)
                bed = ledge(x,y)
                if self.rock and abs(x-147.5)<.2 and abs(y+18.)<.2:
                    bed=10.4
                if self.shoal and abs(x-142.)<.2:
                    bed=11.
                return .5,.5,11.8,bed,1.
        t = pocket()
        gpu = Capture()
        record = talus.survey(t)
        empty = talus.measure(t,gpu,record=record)
        with self.assertRaises(ValueError):
            talus.measure(t,gpu,record=dict(record,instances=record["instances"]+1))
        self.assertEqual(empty["relief_texels"],0)
        gpu.rock = True
        raised = talus.measure(t,gpu)
        self.assertGreater(raised["submerged"],0)
        self.assertEqual(empty["lane_depth_m"],raised["lane_depth_m"])
        gpu.shoal = True
        self.assertLess(talus.measure(t,gpu)["lane_depth_m"],1.38)


if __name__=="__main__":
    unittest.main()
