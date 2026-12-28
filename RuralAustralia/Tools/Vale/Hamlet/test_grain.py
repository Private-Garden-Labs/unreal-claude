"""Verify the miller's measured trajectory against the generated receiver in centimetres."""
from collections import Counter
from math import cos, sin, sqrt, radians, dist, hypot
from pathlib import Path
import sys
import unittest

if __name__=="__main__":
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import exchange
from Hamlet import weirfold, millfeed

KERNELS=176


def throat(mesh,box):
    cloth=mesh.sections['cloth']
    # Select the centre of the twenty-two linen triangles inside the open hem.
    centres=[p for p,n in Counter(cloth.positions).items() if n==22 and box(*p)]
    if len(centres)!=1:
        raise ValueError(f"Expected a single gathered mouth, got {centres}")
    p=centres[0]
    ring=[]
    for tri in cloth.triangles:
        points=[cloth.positions[i] for i in tri]
        if p in points:
            ring.extend(a for a in points if a!=p)
    if len({tuple(round(a,8) for a in v) for v in ring})!=22:
        raise ValueError("Missing or repeated pleats on the throat")
    return tuple(a*100 for a in p),min(dist(a,p) for a in ring)*100*cos(radians(180/22))


def opening():
    # ValeResidentFreight::Delivery tilted shoulder. UE +pitch raises local +X
    # and +roll tilts +Z into the positive Y half-plane.
    x,y,z=1.05,-.76,61.4
    p,r=radians(2.),radians(112.)
    X=x*cos(p)+y*sin(p)*sin(r)-z*sin(p)*cos(r)
    Y=y*cos(r)+z*sin(r)
    Z=x*sin(p)-y*cos(p)*sin(r)+z*cos(p)*cos(r)
    return 58.4-(X-3.3)*.976,-83.-(Y+26)*.976,32.+(Z+117)*.976


def falling(h,elapsed):
    # Independent high-resolution sample of a complete review interval.
    x,y,z=h
    for i in range(KERNELS):
        push=37.+(i*41)%21
        span=(sqrt(push*push+2*980*z)-push)/980
        part=(elapsed/span+.61803399*i)%1
        age=part*span
        phase=i*2.39996323
        radius=(.41+1.82*sqrt((.5+i)/KERNELS))*(1+.27*part)
        if 0<=elapsed-age<=.81-.006*(i%11):
            yield (x*(1-part)+radius*cos(phase),
                   y*(1-part)+radius*sin(phase),
                   z-age*(push+490*age))


class MillGrain(unittest.TestCase):
    def test_installed_shapes(self):
        parts=exchange.Design("ExchangeFurniture",617)
        exchange.barrier(parts)
        exchange.ledger(parts)
        exchange.freight(parts)
        (x,y,z),width=throat(parts.meshes["SackSeed"],lambda a,b,c:c>.1)
        self.assertLess(dist((x,y,z),(.95,-3.53,56.52)),.01)
        self.assertGreater(width,3.2)
        receiver=weirfold.design('mill').meshes["Mill_Interior"]
        target,width=throat(receiver,lambda a,b,c:abs(a)<.2 and abs(b+1.68)<.15 and c>.6)
        # A separate cloth spout fits the receiving bag at the millstone.
        nozzle=tuple(100*x for x in millfeed.NOZZLE)
        self.assertLess(dist(target[:2],nozzle[:2])+2.7,width)
        self.assertTrue(.1<target[2]-nozzle[2]<.4)
        # The incoming stream must pass through the grate and fall inside
        # the timber hopper. Each bar has a radius of four millimetres.
        lip=(58.4+1.71,-83.-80.24,32.+66.55)
        self.assertLess(dist(tuple(100*x for x in receiver.mounts["Vale_Feed"]),lip),.1)
        finish=(lip[0],lip[1],lip[2]-15.)
        half_gap=min(abs(x) for x in millfeed.GRATE)*100.-.4
        head=tuple(a-b for a,b in zip(opening(),finish))
        self.assertLess(hypot(*head[:2]),1.2)
        self.assertTrue(40.<head[2]<42.)
        for t in range(1081):
            flow=list(falling(head,t/1000.))
            if 260<=t<750:
                # Only the steady interval can be used to frame a full fall.
                self.assertEqual(len(flow),KERNELS)
                self.assertLess(min(z for x,y,z in flow),5.)
                self.assertGreater(max(z for x,y,z in flow),32.)
            self.assertLess(max((abs(x) for x,y,z in flow if z<12.),default=0.)+.81,half_gap)
        self.assertFalse(list(falling(head,1.08)))


if __name__=="__main__":
    unittest.main()
