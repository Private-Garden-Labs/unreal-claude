"""Run with plain Python to test local reach editing and GPU audit logic."""

import json
from datetime import datetime, timezone
from math import dist, hypot
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest


if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Water import riffles as R, check_riffles as audit
from Water.field import HydroField


def channel(x, speed):
    return [(x,y,10.-y*.1,3.,speed,1.) for y in range(-83,84)]


def scene(speed=2.24, level=.61):
    curves = {"Fast": channel(-70.,speed), "Tributary": channel(70.,2.15)}
    t = SimpleNamespace(water=HydroField(curves,{}), half=160.,
                        ground=lambda x,y:10.-y*.1-level)
    banks = {key:[[(x-r,y,z),(x+r,y,z)] for x,y,z,r,_,_ in values]
             for key,values in curves.items()}
    return t, banks


class RiffleTests(unittest.TestCase):
    def test_scour_keeps_crests_off_a_registered_rock_chute(self):
        t,_ = scene()
        original = list(R.select(t))
        target = next(s for s in original if s.stream=="Fast")
        t.rock_chutes = ((*target.xyz[:2],4.2),)
        changed = list(R.select(t))
        self.assertNotIn(target,changed)
        self.assertFalse(any(dist(s.xyz[:2],target.xyz[:2])<=4.2 for s in changed))
        self.assertEqual([s for s in original if s.stream=="Tributary"],
                         [s for s in changed if s.stream=="Tributary"])
        t.rock_chutes = ((-70.,0.,-1.),)
        with self.assertRaises(ValueError):
            list(R.select(t))

    def test_older_and_newer_waterinfo_files_are_rejected(self):
        from Water.check_reaches import captured
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)
            run = {"backend":"Editor","started":datetime.now(timezone.utc).isoformat()}
            (path/"Run.json").write_text(json.dumps(run))
            log = path/"Game.log"
            log.write_text("ValeWater audit time=4.5 lift_cm=-10.0 rain=0.1\n"
                           "ValeWater pixels saved=1 count=1 path=D:/Saved/ValeWater/WaterZone_0")
            directory = path/"Saved"/"ValeWater"
            directory.mkdir(parents=True)
            csv = directory/"WaterZone_0.csv"
            csv.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                           "1,1,0,0,50,50,-400,2000,-10\n")
            pixels = csv.with_suffix(".rgba16f")
            pixels.write_bytes(bytes(8))
            match, grid, lift = captured(path)
            self.assertEqual(match,csv)
            self.assertEqual(grid.width,1)
            self.assertEqual(lift,-.10)
            run["backend"] = "Win64 Development"
            (path/"Run.json").write_text(json.dumps(run))
            self.assertEqual(captured(path)[0],csv)
            for offset in (-5.,10.):
                time = log.stat().st_mtime+offset
                os.utime(pixels,(time,time))
                with self.assertRaises(ValueError):
                    captured(path)

    def test_spatial_search_preserves_exhaustive_winners(self):
        t,_ = scene()
        for spacing in (10.,22.,49.,90.):
            profile = R.Profile(separation=spacing)
            sites = list(R._candidates(t,profile))
            winners = [site for site in sites
                       if not any((s.score,s.seed) > (site.score,site.seed)
                                  and dist(s.xyz[:2],site.xyz[:2]) < spacing for s in sites)]
            self.assertEqual(list(R.select(t,profile)),winners)

    def test_surface_matches_triangle_diagonal_and_takes_uppermost_fold(self):
        sections = [[(-2.,0.,6.),(2.,0.,6.)], [(-2.,4.,4.),(2.,2.,4.)]]
        face = R.Surface(sections)
        self.assertIsNone(face.sample(0.,-.001))
        self.assertIsNone(face.sample(0.,3.001))
        self.assertAlmostEqual(face.sample(0.,3.)[0],4.)
        self.assertAlmostEqual(face.sample(0.,1.)[0],5.)
        self.assertAlmostEqual(face.sample(0.,.75)[0],5.25)
        self.assertAlmostEqual(face.sample(0.,2.)[0],4.5)
        for xy in ((0.,.05),(1.,2.),(-1.,2.5)):
            height,normal = face.sample(*xy)
            self.assertAlmostEqual(hypot(*normal),1.)
            self.assertGreater(normal[2],0.)
        more = [[(-2.,4.,8.),(2.,2.,8.)],[(-2.,0.,10.),(2.,0.,10.)]]
        self.assertAlmostEqual(R.Surface(sections+more).sample(0.,1.)[0],9.5)

    def test_crest_chirality_bounds_and_lod(self):
        t,banks = scene()
        plan = R.plan(t,sections=banks)
        self.assertGreaterEqual(len(plan),4)
        self.assertEqual(R.describe(R.plan(t,sections=banks)),R.describe(plan))
        for patch in plan.values():
            self.assertGreaterEqual(patch.strands,2)
            for x,y,z,nx,ny,nz,u,v,r,g,b,a in patch.vertices:
                self.assertAlmostEqual(z,R.BIAS-.1*y,delta=.00002)
                self.assertAlmostEqual(hypot(nx,ny,nz),1.,places=4)
                self.assertAlmostEqual(4.*g,patch.site.speed,delta=.00004)
                self.assertTrue(all(0. <= q <= 1. for q in (r,g,b,a)))
                self.assertGreater(nz,0.)
            for triangle in patch.faces:
                a,b,c = (patch.vertices[k] for k in triangle)
                self.assertLess((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]),-.00001)
        budget = R.budget(plan)
        for x in range(-180,181,4):
            visible = [patch for patch in plan.values()
                       if hypot(x-patch.origin[0],patch.origin[1]) < R.CUTOFF]
            self.assertLessEqual(len(visible),budget["max_visible_sections"])
            self.assertLessEqual(sum(len(p.faces) for p in visible),budget["max_visible_triangles"])

    def test_only_edited_reach_replaced_or_retired(self):
        def rows(speed):
            t,banks = scene(speed)
            return R.describe(R.plan(t,sections=banks))["sites"]
        before = rows(2.15)
        after = rows(2.78)
        quiet = rows(.22)
        reach = (-78.,-86.,-63.,86.)
        other = (62.,-86.,79.,86.)
        changed = R.reconcile(after,before,reach)
        self.assertTrue(changed["place"])
        self.assertTrue(changed["retain"])
        self.assertTrue(all(k.startswith("Tributary_") for k in changed["retain"]))
        self.assertFalse(R.reconcile(after,after,reach)["place"])
        self.assertEqual(len(R.reconcile(after,{},reach)["place"]),len(after))
        cleared = R.reconcile(quiet,after,reach)
        self.assertTrue(cleared["remove"])
        self.assertFalse(cleared["place"])
        self.assertEqual(set(cleared["retain"]),set(quiet))
        with self.assertRaises(RuntimeError):
            R.reconcile(after,before,other)
        with self.assertRaises(RuntimeError):
            R.reconcile(quiet,after,other)
        with self.assertRaises(ValueError):
            R.reconcile(quiet,after,(0.,0.,-5.,1.))

    def test_sheltered_dry_deep_or_steeply_offset_water_is_rejected(self):
        for depth in (-1.,.28,2.4):
            self.assertEqual(R.plan(scene(level=depth)[0]),{})
        t,banks = scene()
        self.assertEqual(R.plan(t,R.Profile(streams=("Elsewhere",))),{})
        self.assertEqual(R.plan(t,R.Profile(grade=.21)),{})
        lifted = {k:[[(x,y,z+.9) for x,y,z in edge] for edge in v] for k,v in banks.items()}
        self.assertEqual(R.plan(t,sections=lifted),{})

    def test_rendered_crest_validation(self):
        class Grid:
            dx = dy = 1.
            lift, speed, depth = .34,2.,.61
            def world(self,i,j):
                return i+.5,j+.5
            def texel(self,x,y):
                return int(x//1.),int(y//1.)
            def at(self,i,j):
                h = 10.-.1*(j+.5)
                return .5,.6,h+self.lift,h-self.depth,.6
            def velocity(self,u,v):
                return 0.,self.speed
        t,banks = scene()
        plan = R.plan(t,sections=banks)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"samples.json"
            R.export_samples(plan,R.describe(plan),path)
            data = json.loads(path.read_text())
        grid = Grid()
        report = audit.measure(data,grid,.34)
        self.assertEqual(report["findings"],[])
        self.assertGreater(report["wet"],500)
        self.assertLess(report["worst_error_cm"],.015)
        self.assertTrue(audit.measure(data,grid)["findings"])
        for speed,depth in ((0.,.61),(2.,.2),(2.,-.8)):
            grid.speed,grid.depth = speed,depth
            self.assertTrue(audit.measure(data,grid,.34)["findings"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
