"""Portable pasture geometry and siting. fold_study.py covers the real surface."""
from dataclasses import replace
from math import isfinite
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import basin
from Hamlet import drystone, folds
from Hamlet.joinery import REPEAT, add, cross, dot, length, sub
from landform import Grid, Parcels


def place():
    # A gentle synthetic plane independent of the installed hydrology file.
    t=SimpleNamespace(ground=lambda x,y:10.+x*.013+y*.032,water=lambda x,y:(20.,4.8),
                      parcels=Parcels(basin.SITES,basin.FIELDS),
                      paths=[(width,[(*p,0.) for p in points],False) for width,points in basin.roads()])
    return t


class Pasture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library=drystone.recipe().meshes
        cls.terrain=place()
        cls.plan=folds.aster(cls.terrain)

    def test_solid_sections(self):
        total=0
        for key,m in self.library.items():
            self.assertTrue(m.collision)
            self.assertIn("gneiss",m.sections)
            for label,s in m.sections.items():
                self.assertIn(label,REPEAT)
                total+=len(s.triangles)
                self.assertTrue(len(s.positions)==len(s.normals)==len(s.colours)==len(s.uv))
                self.assertTrue(all(isfinite(v) for p in s.positions+s.uv for v in p))
                self.assertTrue(all(0.<=v<=1. for c in s.colours for v in c))
                for i,j,k in s.triangles:
                    p,q,r=s.positions[i],s.positions[j],s.positions[k]
                    n=cross(sub(r,p),sub(q,p))
                    self.assertGreater(length(n),1.e-10,key)
                    self.assertGreater(dot(n,add(s.normals[i],add(s.normals[j],s.normals[k]))),0.,key)
        self.assertLess(total,31000)
        self.assertEqual(set(self.library),{item.mesh for item in self.plan})

    def test_reuse_and_local_seed(self):
        isolated=drystone.recipe(["Fold_Ridge"]).meshes
        self.assertEqual(isolated["Fold_Ridge"].sections["gneiss"].positions,
                         self.library["Fold_Ridge"].sections["gneiss"].positions)
        self.assertNotEqual(self.library["Fold_Rake"].sections["gneiss"].positions,
                            self.library["Fold_Ridge"].sections["gneiss"].positions)
        for key in folds.BROKEN:
            self.assertLess(folds.dimensions()[key][2][1],.937)

    def test_transformed_envelopes(self):
        for item in self.plan:
            boxes=list(folds.boxes(item))
            points={p for s in self.library[item.mesh].sections.values() for p in s.positions}
            for p in points:
                x,y,_=item.local(*p)
                self.assertLessEqual(min(b.distance(x,y) for b in boxes),1.e-6,item.name)
            if item.mesh in folds.BOWLS+folds.PINS:
                self.assertEqual(item.pitch,0.)
            else:
                for x in (-1.2,0.,1.2):
                    a,b,z=item.local(x,0.)
                    self.assertAlmostEqual(z,self.terrain.ground(a,b))

    def test_footing_and_dry_gates(self):
        report=folds.inspection(self.terrain)
        self.assertEqual(len(report),30)
        self.assertGreater(min(r["grazing"] for r in report.values()),.23)
        self.assertGreater(min(r["path"] for r in report.values()),.341)
        self.assertGreater(min(r["approach"] for r in report.values()),.065)
        self.assertEqual(len(set(item.tag.casefold() for item in self.plan)),len(self.plan))
        post=next(m for m in self.plan if m.mesh=="Fold_Gate")
        x,y,_=post.local(drystone.GATE*.5,0.)
        self.assertGreater(min(b.distance(x,y) for b in folds.boxes(post)),1.0)

    def test_working_wall_contacts_and_lamb_hole(self):
        # Each stone is three rings of eight corners, split into 48 facets.
        # Check the shoulder of every upper course bears on a stone below.
        for key in (*folds.SOUND,*folds.BROKEN,"Fold_Creep"):
            points=self.library[key].sections["gneiss"].positions
            self.assertEqual(len(points)%144,0)
            shapes=[tuple((min(v),max(v)) for v in zip(*points[i:i+144]))
                    for i in range(0,len(points),144)]
            for (x,y,z) in shapes:
                if z[0]<.025:
                    continue
                def overlap(a,b):
                    return min(a[1],b[1])-max(a[0],b[0])
                self.assertTrue(any(c[0]<z[0]-.03 and c[1]>z[0]+.015
                                    and min(overlap(x,a),overlap(y,b))>.026
                                    for a,b,c in shapes),key)
                if key=="Fold_Creep" and z[0]<.46:
                    self.assertTrue(x[0]>.16 or x[1]<-.16)
        gate=next(m for m in self.plan if m.mesh=="Fold_Gate")
        tip=gate.local(-2.,1.,.139)
        self.assertGreater(tip[2]-self.terrain.ground(*tip[:2]),.081)

    def test_moving_a_flock_requires_rechecking_the_survey(self):
        from unittest.mock import patch
        with patch.object(basin,"PASTURES",(("Close",-13.,-31.5,4.,1.1,3),)):
            with self.assertRaisesRegex(ValueError,"grazing"):
                folds.inspection(self.terrain)

    def test_another_layout(self):
        # The example in README.md, on an independent plot with no paths.
        t=place()
        t.paths=[]
        plan=folds.run(t.ground,"West",[(-5.,0.),(-.19,0.)])
        plan.append(folds.gate(t.ground,"Gate",(0.,0.),0.))
        plan+=folds.run(t.ground,"East",[(2.75,0.),(7.5,0.),(7.5,5.)])
        plan.append(folds.basin(t.ground,"Pool",(5.7,3.9),0.))
        report=folds.inspection(t,plan,pastures=[(-3.,6.,4.,2.)],
                    walks=[("Approach",.73,[(1.28,-3.),(1.28,4.)])])
        self.assertEqual(len(report),8)
        self.assertTrue(all(m.mesh in self.library for m in plan))
        self.assertLessEqual(max(abs(e["pitch"]) for e in report.values()),3.)

    def test_unsafe_placements(self):
        t=place()
        t.paths=[]
        line=folds.run(t.ground,"Ordinary",[(2.,7.),(4.5,7.)])
        self.assertTrue(folds.inspection(t,line))
        for kw in (dict(walks=[("Lane",1.,[(1.,7.),(6.,7.)])]),
                   dict(pastures=[(3.,7.,1.,1.)]),dict(trees=[(3.,7.,1.1)])):
            with self.assertRaises(ValueError):
                folds.inspection(t,line,**kw)
        t.water=lambda x,y:(.17,10.)
        with self.assertRaises(ValueError):
            folds.inspection(t,line)
        for point in ((2.65,7.),(float("nan"),3.)):
            with self.assertRaises(ValueError):
                folds.run(t.ground,"Short",[(2.,7.),point])
        slope=lambda x,y:x*.54+y*.44
        with self.assertRaises(ValueError):
            folds.run(slope,"Scarp",[(2.,7.),(4.7,7.)])
        with self.assertRaises(ValueError):
            folds.gate(slope,"Steep",(1.,2.),0.)
        with self.assertRaises(ValueError):
            folds.basin(slope,"Canted",(1.,2.),30.)

    def test_names_and_scales(self):
        first=self.plan[0]
        for kw in (dict(name=first.name.upper()),dict(mesh="Fold_Unknown"),dict(name=""),
                   dict(yaw=float("nan")),dict(stretch=.32),dict(stretch=1.61),dict(pitch=-31.)):
            with self.assertRaises(ValueError):
                list(folds.checked([first,replace(first,**{"name":"Other",**kw})]))

    def test_mask_is_local_monotone_and_stable(self):
        t=place()
        t.space=Grid(48)
        t.herb_space=Grid(48)
        for g in (t.space,t.herb_space):
            for x,y,k in g.rect(-48,-48,48,48):
                g.data[k]=41.1 if y!=21 else -2.
        plan=[p for p in self.plan if p.name.startswith("Greenbank.")]
        folds.reserve(t,plan)
        after=t.space.data[:],t.herb_space.data[:]
        folds.reserve(t,plan)
        self.assertEqual(after,(t.space.data,t.herb_space.data))
        self.assertEqual(t.space(1.,21.),-2.)
        self.assertGreater(t.space(11.,-8.),40.)
        self.assertGreater(t.space(-9.,-26.),.71)
        self.assertLess(t.space(-14.5,-31.58),.15)
        self.assertGreater(t.herb_space(-13.2,-31.51),.61)
        self.assertLess(t.herb_space(6.,-28.68),.34)


if __name__=="__main__":
    unittest.main()
