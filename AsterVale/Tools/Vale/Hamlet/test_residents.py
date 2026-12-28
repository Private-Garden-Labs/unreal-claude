"""Portable checks of the resident library. Use resident_study for Unreal sweeps."""
from pathlib import Path
import math
import sys
import unittest

if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import implements
from Hamlet.joinery import dot,cross,length,sub


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design=implements.library()

    def mesh(self,name):
        return self.design.meshes["Resident_"+name]

    def test_solid_shading(self):
        for name,m in self.design.meshes.items():
            total=0
            for s in m.sections.values():
                for buf in (s.positions,s.normals,s.uv,s.colours):
                    self.assertTrue(all(math.isfinite(v) for p in buf for v in p),name)
                    self.assertEqual(len(buf),len(s.positions))
                total+=len(s.triangles)
                for i,j,k in s.triangles:
                    a,b,c=(s.positions[g] for g in (i,j,k))
                    n=cross(sub(c,a),sub(b,a))
                    self.assertGreater(length(n),1.e-8,name)
                    self.assertGreater(dot(n,s.normals[i]),0.,name)
            self.assertGreater(total,400)
            self.assertLess(total,8400 if name.endswith("Oats") else 6800)
            self.assertFalse(m.collision,name)
        self.assertEqual(len(self.design.parts),6)
        self.assertTrue(all(p.movable for p in self.design.parts))

    def test_grip_and_footprint(self):
        def points(name):
            return [p for s in self.mesh(name).sections.values() for p in s.positions]

        staff=points("SoundingStaff")
        self.assertEqual(min(p[2] for p in staff),0.)
        self.assertAlmostEqual(max(p[2] for p in staff),1.684)
        self.assertTrue(any(1.165<z<1.225 and .02<math.hypot(x,y)<.022 for x,y,z in staff))
        sieve=points("Riddle")
        for side in (-1,1):
            self.assertTrue(any(min(abs(z-.079),abs(z+.079))<.001 and
                                abs(x-.266*side)<.015 and abs(y)<.016 for x,y,z in sieve))
        oats=points("Oats")
        self.assertLess(max(math.hypot(y,z) for x,y,z in oats if abs(x)<.03),.124)
        # At both open ends, many individual fine stems fill the bundle.
        # A capped core with a single flat circular face would fail this.
        for point in (-.295,.286):
            hits=0
            for surface in self.mesh("Oats").sections.values():
                for tri in surface.triangles:
                    xs=[surface.positions[n][0] for n in tri]
                    hits+=min(xs)<point<max(xs)
            self.assertGreater(hits,250)
        for surface in self.mesh("Oats").sections.values():
            for tri in surface.triangles:
                p,q,r=[surface.positions[n] for n in tri]
                if max(p[0],q[0],r[0])<-.3 or min(p[0],q[0],r[0])>.28:
                    self.assertLess(abs(cross(sub(q,p),sub(r,p))[0]),.00029)

    def test_household_throws_cover_the_existing_folded_blanket(self):
        def height(tri,x,y):
            a,b,c=tri
            u,v=sub(b,a),sub(c,a)
            k=cross(u,v)[2]
            if abs(k)<1e-10:
                return -100.
            p=(x-a[0],y-a[1],0.)
            f=cross(p,v)[2]/k
            g=cross(u,p)[2]/k
            if min(f,g,1.-f-g)<-1.e-6:
                return -100.
            return a[2]+f*u[2]+g*v[2]

        fabrics=[]
        for name in ("Coverlet","MillersPlaid","TollCheck"):
            wool=self.mesh(name).sections["cloth"]
            fabrics.append(wool.colours)
            self.assertTrue(all(-1.19<x<.60 and abs(y)<.73 and -.38<z<.34
                                for x,y,z in wool.positions))
            faces=[[wool.positions[n] for n in tri] for tri in wool.triangles]
            for i in range(32):
                x=-1.005+i*.049
                crossing=[f for f in faces if min(v[0] for v in f)<=x<=max(v[0] for v in f)]
                for j in range(25):
                    y=(j-12)*.049
                    h=max(height(f,x,y) for f in crossing)
                    self.assertGreater(h,.052,(name,x,y))
                    if abs(y)<.16 and -.89<x<.36:
                        self.assertGreater(h,.151,(name,x,y))
        for i,colours in enumerate(fabrics):
            for other in fabrics[:i]:
                self.assertGreater(sum(length(sub(c,d))>.025 for c,d in zip(colours,other)),
                                   len(colours)*.48)

    def test_repeatable(self):
        for name,m in implements.library().meshes.items():
            ref=self.design.meshes[name]
            for key,part in m.sections.items():
                self.assertEqual(ref.sections[key].positions,part.positions)
                self.assertEqual(ref.sections[key].colours,part.colours)


if __name__=="__main__":
    unittest.main()
