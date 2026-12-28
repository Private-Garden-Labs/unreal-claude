"""Six photographic sight lines, including non-colliding herbs outside UE traces."""
from math import tan,radians
from pathlib import Path
import sys
import unittest
if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import weirfold,bedside
from Hamlet.joinery import Design,dot,sub,add,Z,cross,length,unit


def eyes(house):
    # As in ValeResidentReview.cpp, expressed on the bedroom floor.
    toe=(-2.25,.65,1.721) if house=="Farm" else (-2.33,-.57,1.571)
    return (((-.96,1.97,1.461),(.22,0.,.881)),(toe,(-.09,0.,.871)))


def projected(eye,aim,point):
    forward=unit(sub(aim,eye))
    right=unit(cross(Z,forward))
    up=unit(cross(forward,right))
    v=sub(point,eye)
    scale=800/(dot(v,forward)*tan(radians(57/2)))
    return 800+dot(v,right)*scale,450-dot(v,up)*scale


def cuts(origin,target,a,b,c):
    direction=sub(target,origin)
    e,f=sub(b,a),sub(c,a)
    perp=cross(direction,f)
    det=dot(e,perp)
    if abs(det)<1.e-11: return False
    start=sub(origin,a)
    u=dot(start,perp)/det
    if u<0 or u>1.: return False
    q=cross(start,e)
    v=dot(direction,q)/det
    if v<0 or v>1.-u: return False
    return 0.<dot(f,q)/det<1.


def faces(mesh,offset=(0.,0.,0.)):
    for s in mesh.sections.values():
        pv=[add(p,offset) for p in s.positions]
        for tri in s.triangles:
            yield tuple(pv[i] for i in tri)


class Keepsakes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.goods={}
        for house in ("Farm","Cottage","Keeper"):
            m=Design("Fitting",0).mesh("fixture")
            bedside.install(m,house)
            cls.goods[house]=m

    def test_shelf_only(self):
        for house,m in self.goods.items():
            self.assertLess(sum(len(s.triangles) for s in m.sections.values()),5000)
            for s in m.sections.values():
                for x,y,z in s.positions:
                    self.assertTrue(.925<x<1.185 and abs(y)<.641 and .98<z<1.44,house)
                for i,j,k in s.triangles:
                    a,b,c=(s.positions[g] for g in (i,j,k))
                    n=cross(sub(c,a),sub(b,a))
                    self.assertGreater(length(n),1.e-9)
                    self.assertGreater(dot(n,s.normals[i]),0.)
        m=Design("Fitting",0).mesh("fixture")
        bedside.install(m,"Shepherd")
        self.assertFalse(m.sections)

    def test_framing(self):
        for house,m in self.goods.items():
            for eye,aim in eyes(house):
                view=[projected(eye,aim,p) for s in m.sections.values() for p in s.positions]
                for x,y in view:
                    self.assertTrue(40.<x<1560. and 40.<y<554.,(house,x,y))
                # A useful silhouette, not detail too small to see at 1600 px.
                cap=[projected(eye,aim,p) for s in m.sections.values() for p in s.positions if p[2]>1.15]
                self.assertGreater(max(x for x,y in cap)-min(x for x,y in cap),210.)

    def test_pillow_lines_and_old_obstruction(self):
        rail=weirfold.library().meshes["Measures"]
        for house,m in self.goods.items():
            boards=list(faces(m))
            if house!="Keeper":
                # Hanging measures have no collision. The old Greenbank toe
                # lens sat inside these herbs despite passing every line trace.
                x=2.16 if house=="Farm" else 1.56
                boards+=list(faces(rail,(-x,-.775,0.)))
            spots=[(.65+ax,ay,.877+az)
                   for ax,ay in ((0.,0.),(.094,.085),(-.108,-.113),(.074,-.071),(-.118,.11))
                   for az in (0.,.063)]
            spots+= [(-.21,0.,.893),(-.93,.218,.861),(-.82,-.24,.878)]
            def blocked(lens):
                return any(cuts(lens,target,*tri) for tri in boards for target in spots)
            for eye,_ in eyes(house):
                self.assertFalse(blocked(eye),(house,eye))
            if house=="Farm":
                self.assertTrue(blocked((-2.33,-.57,1.571)))


if __name__=="__main__":
    unittest.main()
