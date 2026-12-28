"""Volume geometry, depth and paired-camera regressions in ordinary Python."""

import math
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Water import check_river, plume


SITE = dict(name="Fixture",lip=(149.,-18.,28.1),pool=(144.,-17.5,11.8),
            width=6.15,entrainment=True)


class Grid:
    dx,dy = .243,.177
    bed = 8.3
    offset = 0.
    cover = .86

    def texel(self,x,y):
        return math.floor(x/self.dx),math.floor(y/self.dy)

    def world(self,i,j):
        return (i+.5)*self.dx,(j+.5)*self.dy

    def at(self,i,j):
        return .4,.51,11.8+self.offset,self.bed,self.cover


def terrain(h=7.6):
    return SimpleNamespace(water=lambda x,y:(-3.,11.8),ground=lambda x,y:h)


class PlumeTests(unittest.TestCase):
    def test_disablement_and_fit(self):
        self.assertEqual(plume.plan(terrain(),[dict(SITE,entrainment=False)]),{})
        with self.assertRaises(ValueError):
            plume.plan(terrain(),[SITE,SITE])
        a = plume.plan(terrain(),[SITE])["Fixture"]
        b = plume.plan(terrain(10.55),[SITE])["Fixture"]
        self.assertEqual(len(a.cores),9)
        self.assertLessEqual(len(a.faces),1550)
        self.assertNotEqual(a.asset,b.asset)
        self.assertGreaterEqual(min(b.clearances),.16)
        self.assertEqual(a.asset,plume.plan(terrain(),[SITE])["Fixture"].asset)
        with self.assertRaises(ValueError):
            plume.plan(terrain(11.5),[SITE])
        with self.assertRaises(ValueError):
            plume.decode((0,0,0,0))

    def test_closed_shell_covers_every_analytic_ray(self):
        patch = plume.plan(terrain(),[SITE])["Fixture"]
        centres = set()
        for i,j,k in patch.faces:
            p,q,r = (patch.vertices[n] for n in (i,j,k))
            self.assertEqual(p[8:],q[8:])
            self.assertEqual(q[8:],r[8:])
            centre,radii = plume.decode(tuple(round(x*255.) for x in p[8:]))
            centres.add(centre)
            a,b,c = (tuple((v[t]-centre[t])/radii[t] for t in range(3)) for v in (p,q,r))
            u,w = (tuple(x-y for x,y in zip(z,a)) for z in (b,c))
            normal = tuple(u[n-2]*w[n-1]-u[n-1]*w[n-2] for n in range(3))
            support = sum(x*y for x,y in zip(a,normal))/math.hypot(*normal)
            self.assertGreater(support,1.001)
        self.assertEqual(len(centres),len(patch.cores))

    def test_whole_volume_and_gauge(self):
        record = plume.describe(plume.plan(terrain(),[SITE]))
        grid = Grid()
        for lift in range(-22,39,2):
            grid.offset = lift*.01
            result = plume.measure(record,grid,grid.offset)
            self.assertFalse(result["findings"])
            self.assertGreater(result["checked"],100)
            self.assertEqual(result["checked"],result["wet"])
            self.assertAlmostEqual(result["sites"]["Fixture"]["cover_m"],.12)
        grid.bed = 10.77
        self.assertTrue(plume.measure(record,grid,.38)["findings"])
        grid.bed = 8.3
        grid.offset -= .098
        self.assertTrue(plume.measure(record,grid,.38)["findings"])
        grid.offset += .098
        grid.cover = 0.
        self.assertTrue(plume.measure(record,grid,.38)["findings"])
        grid.cover = 1.
        grid.bed = math.nan
        with self.assertRaises(ValueError):
            plume.measure(record,grid,.38)
        record["sites"]["Fixture"]["cores"][2][0] -= 5
        with self.assertRaises(ValueError):
            plume.measure(record,Grid(),0.)

    def test_close_pair_requires_fixed_illumination_and_real_toggle(self):
        def capture(site,frames):
            text = (f"VALE_RIVER Sun_{site} aligned=1 off_samples=96 on_samples=96 "
                    "off_p50_ms=10.4 on_p50_ms=10.49 off_p95_ms=11 on_p95_ms=11.2 delta_ms=.09\n")
            for index,active in enumerate((0,1,1,0),1):
                shot = f"Vale_River_Sun_{site}_{index:02}.png"
                light = 1 if site=="Air" else active
                air = active if site=="Air" else -1
                text += (f"VALE_SHOT {shot} camera_depth_cm=87.1 position=X=3.0 Y=4.0 Z=5.0 "
                         f"light={light} focus=.72 air={air}\n")
                # Only the parser's identifying header, size and sentinel
                # are relevant here. No actual image decodes in this test.
                data = (b"\x89PNG\r\n\x1a\n"+bytes(8)+struct.pack(">II",256,256)+shot.encode()
                        +bytes(16000)+b"IEND"+bytes(4))
                (frames/shot).write_bytes(data)
            return text

        with tempfile.TemporaryDirectory() as work:
            frames = Path(work)
            old = capture("Lake",frames)+capture("Pool",frames)
            self.assertFalse(check_river.sunlight(old,frames)[1])
            marked = old+"VALE_RIVER aeration_budget=1\n"
            self.assertTrue(check_river.sunlight(marked,frames)[1])
            experiment = marked+capture("Air",frames)
            self.assertFalse(check_river.sunlight(experiment,frames)[1])
            for failure in (experiment.replace("air=0","air=1"),experiment.replace("light=1","light=0"),
                            experiment.replace("aeration_budget=1",""),experiment.replace("aligned=1","aligned=0")):
                self.assertTrue(check_river.sunlight(failure,frames)[1])


if __name__=="__main__":
    unittest.main()
