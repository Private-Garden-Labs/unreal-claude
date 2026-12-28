"""Dry geometry, spacing, disturbance and replay checks for the trail margins."""
from math import hypot
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes import margins
from Biomes.Botany import shoulders, trail_plants as flora, turf, yard
from Biomes.Botany.forms import cross, length, sub
from Biomes.inventory import POINT


LINE = (1., [(-22.,0.), (0.,0.), (22.,0.)], False)


def fixture(**settings):
    base = dict(id="Footpath", seed=7877, bounds=(-24.,-24.,24.,24.), paths=[LINE],
                height=lambda x,y:.08*x+.1*y, wear=lambda x,y:max(0.,1.16-abs(y)),
                herb_space=lambda x,y:abs(y)-1.25, water=lambda x,y:(56.,-9.))
    return dict(base,**settings)


def root(x,y):
    return "grass",POINT.pack(round(1000.*x),round(1000.*y),0, 0,0,0,10000, 10000,10000,10000)


class TrailTests(unittest.TestCase):
    def test_geometry(self):
        for kind in flora.SPECIES:
            length_m,width_m,top = flora.envelope(kind)
            self.assertTrue(.055<top<.16 and .1<width_m<length_m<.27)
            previous = 250
            for lod in range(3):
                mesh = flora.model(kind,lod)
                self.assertGreater(len(set(mesh.positions)),30)
                self.assertTrue(15<=len(mesh.triangles)<previous)
                previous = len(mesh.triangles)
                self.assertTrue(any(c[3]>.01 for c in mesh.colors))
                for p,n,c in zip(mesh.positions,mesh.normals,mesh.colors,strict=True):
                    self.assertAlmostEqual(length(n),1.)
                    self.assertTrue(all(0.<=v<=1. for v in c))
                    if p[2]<=0.:
                        self.assertEqual(c[3],0.)
                for face in mesh.triangles:
                    a,b,c = (mesh.positions[i] for i in face)
                    self.assertGreater(length(cross(sub(b,a),sub(c,a))),.005)

    def test_seating_and_track(self):
        region = fixture()
        rows = shoulders.sample(region,[])
        self.assertGreater(len(rows),360)
        self.assertEqual({p["kind"] for p in rows},set(flora.SPECIES))
        self.assertGreater(sum(p["gap_m"]<.47 for p in rows),45)
        self.assertGreater(sum(p["gap_m"]>1.2 for p in rows),45)
        self.assertEqual(len(rows),len({shoulders.fingerprint(p) for p in rows}))
        for item in rows:
            x,y,z = item["p"]
            self.assertAlmostEqual(region["height"](x,y)-z,.0085)
            self.assertGreaterEqual(item["clearance_m"],.008)
            self.assertGreater(abs(y),1.08)
            self.assertAlmostEqual(hypot(*item["q"]),1.)

    def test_preserve_tread_if_extra_exclusion(self):
        shifted = shoulders.sample(fixture(herb_space=lambda x,y:abs(y)-1.6),[])
        self.assertTrue(shifted)
        self.assertTrue(all(p["gap_m"]>1.03 for p in shifted))
        for change in (dict(wear=lambda x,y:.56),dict(height=lambda x,y:y*.68),
                       dict(water=lambda x,y:(.32,-2.)),dict(paths=[(*LINE[:2],True)])):
            self.assertEqual(shoulders.sample(fixture(**change),[]),[])
        with self.assertRaises(ValueError):
            shoulders.sample(fixture(wear=None),[])

    def test_nearby_roots_control_gaps(self):
        planted = shoulders.sample(fixture(),[])
        grass = [root(*p["p"][:2]) for p in planted[::2]]
        first = shoulders.sample(fixture(),grass)
        second = shoulders.sample(fixture(asset_scope="Trial"),reversed(grass))
        self.assertEqual(first,second)
        self.assertLess(len(first),len(planted)*.75)
        self.assertTrue({p["p"] for p in planted[::2]}.isdisjoint({p["p"] for p in first}))
        stamps = [("shoulders",shoulders.fingerprint(p)[1]) for p in first]
        base = turf.raster(grass,None,64)
        mixed = turf.raster(grass+stamps,None,64)
        self.assertNotEqual(base[0],mixed[0])
        self.assertEqual(base[0][20::4],mixed[0][20::4])
        self.assertEqual(mixed[1]["shoulders"],len(first))
        self.assertEqual(mixed,turf.raster(stamps+grass,None,64))

    def test_edit_has_local_effect(self):
        old = shoulders.sample(fixture(),[])
        small_change = lambda x,y: (-3.,3.) if abs(x)<2. else (56.,-9.)
        edited = shoulders.sample(fixture(water=small_change),[])
        self.assertLess(len(edited),len(old))
        self.assertTrue(all(abs(p["p"][0])>=2. for p in edited))
        def fixed(rows):
            return [p for p in rows if abs(p["p"][0])>4.]
        self.assertEqual(fixed(old),fixed(edited))

    def test_crossroads_farm_and_door(self):
        crossroad = (.8, [(0.,-13.),(0.,13.)], False)
        plan = yard.Plan([yard.Pad("Byre","shed",-7.,2.8,1.,0.,1.7,1.4,.95)],[],
                         [(-7.,-2.,1.1)],None)
        region = fixture(paths=[LINE,crossroad],fields=[(8.,-2.,1.,0.,2.1,1.5)],herb_space=None)
        route = margins.verges(dict(palette={}),region["paths"],region["fields"])["margins"]
        rows = shoulders.sample(region,[],plan)
        self.assertTrue(rows)
        self.assertEqual(rows,shoulders.sample(dict(region,paths=[crossroad,LINE]),[],plan))
        for row in rows:
            x,y,z = row["p"]
            road,field = route(x,y)
            pad = plan.pads[0]
            self.assertGreater(min(road,field,pad.margin(x,y),pad.portal(x,y),hypot(x+7.,y+2.)-1.1),.08)

    def test_reserved_summit(self):
        soft = lambda x,y:min(abs(y)-1.25,hypot(x,y-6.)-2.2)
        hard = lambda x,y:min(abs(y)-1.25,hypot(x,y-6.)-5.2)
        rows = shoulders.sample(fixture(viewpoints=[(0.,6.)],herb_space=soft,clearance=hard),[])
        self.assertGreater(sum(p["rim"] for p in rows),40)
        self.assertTrue(all(hypot(x,y-6.)>2.2 for x,y,z in (p["p"] for p in rows)))


if __name__=="__main__":
    unittest.main()
