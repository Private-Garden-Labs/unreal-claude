"""Ordinary CPython geometry tests. Use the editor's saved river station survey.

    python -B RuralAustralia/Tools/Vale/Headwaters/test_headwaters.py
"""
from itertools import chain
from math import dist
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Headwaters import boarding,cradle,daylight,gneiss,jumble,pilgrim,section
from Water import springs
from Water.field import HydroField
from landform import OUT,Terrain
import walks


class BlockChecks(unittest.TestCase):
    def test_all_closed(self):
        for k,r in zip(gneiss.KEYS,gneiss.RESOLUTION):
            with self.subTest(key=k):
                stats=gneiss.survey(k)
                self.assertEqual(stats["triangles"],12*r*r)
                self.assertGreater(stats["unit_m3"],3.4)
                self.assertLess(stats["unit_m3"],7.)
                self.assertGreater(section.radius(k),.5)

    def test_pencil_of_rays(self):
        shape=jumble.Piece("source","Mullion",(0.,.1,1.),(1.,1.,1.),-2.,31.,45.)
        seat=shape.against(0,1.12,False)
        self.assertAlmostEqual(max(u for u,v,w in seat.points()),1.12)
        self.assertGreater(section.inside(seat,[seat.p]),.45)
        self.assertLess(section.inside(shape,[(4.,0.,0.)]),-1.)

    def test_floating_cluster_is_rejected(self):
        t=SimpleNamespace(ground=lambda x,y:0.)
        local=SimpleNamespace(xy=lambda u,v:(u,v),origin=(0.,0.,0.))
        def stone(at):
            return jumble.Piece("test","Spur",at,(1.,1.,1.))
        items=[stone((0.,0.,.32)),stone((3.,3.,5.)),stone((3.,3.,6.))]
        clouds=[list(r.points())[::9] for r in items]
        grounded,joints,missing=section.support(t,local,items,clouds)
        self.assertIn(0,grounded)
        self.assertSequenceEqual(missing,[1,2])
        self.assertFalse(joints)

    def test_timber(self):
        # A tapering bole, with a much smaller detached twig in the scan.
        def log(x,y):
            if .32<x<.36:
                return -.67
            width=.151+.011*y
            return -.33-(width*width-x*x)**.5 if abs(x)<width else None
        profiles=cradle.profiles(log,boarding.SPAN)
        self.assertEqual(len(profiles),8)
        proof=cradle.evidence(profiles)
        self.assertGreater(proof["max_drop"]-proof["min_drop"],.08)
        self.assertLess(proof["max_drop"],.61)
        board=boarding.boarding(profiles).meshes[boarding.KEY]
        deck=board.sections["boards"]
        self.assertEqual(len(deck.triangles),42*12)
        self.assertAlmostEqual(max(z for x,y,z in deck.positions),0.)
        self.assertTrue(board.collision)
        # A strip no more than one board thickness below the two edges
        # at every centre-line gap, including the middle of the span.
        bearer={(round(abs(x),3),round(abs(y),3),round(z,3)) for x,y,z in board.sections["wood"].positions}
        self.assertTrue(any(x<.084 and y>4.47 and -.100<z<-.089 for x,y,z in bearer))
        indices=[v for part in board.sections.values() for tri in part.triangles for v in tri]
        self.assertGreater(len(indices),30000)

    def test_strap_needs_bark(self):
        with self.assertRaises(ValueError):
            cradle.profiles(lambda x,y: None,pilgrim.SPAN)


@unittest.skipUnless((OUT/"Aster.json").is_file(),"Export the regional water survey first")
class SurveyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t=Terrain(HydroField.load(OUT/"Aster.json"))

    def test_support(self):
        stats=section.survey(self.t)
        self.assertEqual(set(stats),{"Greywash","Snowmelt"})
        for name,record in stats.items():
            with self.subTest(river=name):
                self.assertEqual(record["grounded"]+record["jointed"],record["pieces"])
                self.assertGreater(record["roof_above_grade_m"],2.9)
                self.assertGreater(record["right_bank_m"],2.95)
                self.assertLess(record["back_at_lip_m"][1],0.)
                self.assertGreater(record["back_at_lip_m"][0],-.55)

    def test_repeatable(self):
        a,b=jumble.rows(self.t),jumble.rows(self.t)
        self.assertEqual(a,b)
        for k,items in a.items():
            self.assertEqual(len(set(items)),len(items))
            batches=jumble.batches(springs.socket(self.t,k),items)
            self.assertEqual(len(batches),8)
            self.assertEqual(sum(map(len,batches.values())),len(items))

    def test_no_dry_bed(self):
        status=self.t.report()
        self.assertFalse(status["dry"])
        self.assertFalse(status["difficult"])
        for item in springs.plan(self.t).values():
            self.assertLess(item.extent,item.source.half_open)
            self.assertEqual(len(list(springs.swept(item))),len(item.landings)*springs.PHASES)

    def test_walking_line(self):
        track,span=pilgrim.approaches(self.t)
        visits,edge=walks.pilgrim(self.t)
        self.assertAlmostEqual(dist(*span),pilgrim.SPAN)
        self.assertTrue(all(abs(z-self.t.ground(x,y))<.12 for x,y,z in span))
        self.assertLess(max(dist(p[1:],q[1:]) for p,q in zip(visits,visits[1:])),1.42)
        self.assertGreater(min(z-self.t.water(x,y)[1] for x,y,z in edge),.06)
        self.assertEqual(sum(stop>0 for stop,x,y in visits),8)
        self.assertLess(dist(visits[-1][1:],springs.socket(self.t,"Greywash").origin[:2]),4.)
        for x,y,z in chain(track,edge):
            self.assertLess(self.t.space(x,y),-.004)

    def test_bounces_above_bed(self):
        s=springs.socket(self.t,"Greywash")
        for _,(x,y,z),cd,r,_ in daylight.plan(s):
            self.assertGreater(z-self.t.ground(x,y),.8)
            self.assertGreater(z-self.t.water(x,y)[1],.95)
            self.assertLess(cd,20.)
            self.assertLess(r,6.)


if __name__=="__main__":
    unittest.main()
