"""Run with stock Python. See rush_plan.py for the separate region audit."""
from pathlib import Path
from math import hypot, sin, cos, radians
import unittest
import sys
if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import rushes
from Hamlet.joinery import dot,cross,length,sub


class Rushes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes=rushes.library().meshes

    @classmethod
    def points(cls,name):
        return [v for s in cls.meshes["Rush_"+name].sections.values() for v in s.positions]

    def test_isolated_geometry_and_budget(self):
        self.assertEqual(len(self.meshes),7)
        counts=0
        for key,m in self.meshes.items():
            self.assertEqual(m.collision,key=="Rush_Frame")
            for s in m.sections.values():
                self.assertEqual(len(s.positions),len(s.normals))
                self.assertEqual(len(s.positions),len(s.uv))
                counts+=len(s.triangles)
                for i,j,k in s.triangles:
                    a,b,c=(s.positions[g] for g in (i,j,k))
                    n=cross(sub(c,a),sub(b,a))
                    self.assertGreater(length(n),1.e-8)
                    self.assertGreater(dot(n,s.normals[i]),0.)
        self.assertLess(counts,47500)

    def test_grip_and_rail(self):
        # UValeResidentMesh publishes the bound waist along local +X.
        # 81.45° pitch and 180° yaw lean it into the two rails.
        a=radians(81.45)
        for key in ("Binding","Seasoned"):
            pts=self.points(key)
            grip=[]
            s=self.meshes["Rush_"+key].sections["cloth"]
            for tri in s.triangles:
                for i,j in zip(tri,tri[1:]+tri[:1]):
                    x,y,z=s.positions[i]
                    u,v,w=s.positions[j]
                    if x<0.<u:
                        t=-x/(u-x)
                        grip.append(hypot(y+t*(v-y),z+t*(w-z)))
            self.assertTrue(.061<max(grip)<.078)
            self.assertGreater(len(grip),50)
            tilt=[(2.671-x*cos(a)+z*sin(a),-y,.62+x*sin(a)+z*cos(a)) for x,y,z in pts]
            self.assertTrue(-.045<min(z for x,y,z in tilt)<.01)
            self.assertLess(max(z for x,y,z in tilt),1.46)
            self.assertLess(max(abs(y) for x,y,z in tilt),.209)
            for px,pz in ((2.676,1.139),(2.81,.248)):
                self.assertLess(min(hypot(x-px,z-pz) for x,y,z in tilt),.208)
                # Full stalk segments, not just vertices, touch the rail.
                x=2.671-(pz-.62)*cos(a)/sin(a)
                self.assertTrue(.061<px-x<.115)

    def test_shelter_and_farm_access(self):
        for key in ("Plain","Madder"):
            pts=self.points(key)
            self.assertGreater(max(abs(x) for x,y,z in pts),1.79)
            self.assertLess(min(y for x,y,z in pts),-.90)
            self.assertGreater(max(y for x,y,z in pts),.71)
            mouth=[z for x,y,z in pts if y>-.63 and abs(x)<1.675]
            self.assertGreater(min(mouth),1.96)
        for i in range(6):
            pos=(i-2.5)*.51
            for x,y,z in self.points("Frame"):
                if z<=1.94:
                    self.assertGreater(hypot(x-pos,y-1.),.48)
                    self.assertGreater(hypot(x-1.99,y-1.28),.49)

    def test_marker_and_cut(self):
        stem=self.points("Stubble")
        peg=self.points("Marker")
        self.assertLess(min(z for x,y,z in stem),-.09)
        self.assertGreater(max(z for x,y,z in stem),.26)
        self.assertGreater(max(z for x,y,z in peg),1.52)
        self.assertLess(min(z for x,y,z in peg),-.21)


if __name__=="__main__":
    unittest.main()
