"""Pure geometry. Check the drive again after cooking with the Miller proof."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Hamlet import millfeed as mill, weirfold
from Hamlet.joinery import Design, add, sub, dot, length, cross


def vertices(mesh):
    return [p for section in mesh.sections.values() for p in section.positions]


class Millworks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site=weirfold.design("mill")
        cls.moving=mill.kit()
        cls.room=cls.site.meshes["Mill_Interior"]

    def test_sockets_in_placed_frames(self):
        m=Design("sample",83).mesh("Socket")
        with m.frame((0.,-2.,1.),90.):
            with m.frame((.5,0.,.2),90.):
                m.mount("Vale_Centre",(.2,.2,1.))
        self.assertLess(length(sub(m.mounts["Vale_Centre"],(-.2,-1.7,2.2))),1.e-6)
        for key in ("Vale_Centre","Other"):
            with self.assertRaises(ValueError):
                m.mount(key,(0,0,0))

    def test_hood_boot_and_belt(self):
        foot,head,rim=[self.room.mounts["Vale_Elevator"+key] for key in ("Foot","Head","Radius")]
        self.assertEqual(foot[:2],head[:2])
        radius=length(sub(foot,rim))
        cups=vertices(self.moving.meshes["Scoop"])+vertices(self.moving.meshes["Charge"])
        sweep=max(math.hypot(radius+y,z) for x,y,z in cups)
        self.assertGreater(min(mill.BOOT,mill.HOOD)-sweep,.009)
        self.assertLess(max(abs(x) for x,y,z in cups),.101)
        pitch=(2*(head[2]-foot[2])+math.tau*radius)/26
        self.assertGreater(pitch,2*max(abs(z) for x,y,z in cups)+.05)
        # Faces of the same bucket on adjacent points of the pulley.
        self.assertLess(max(math.atan2(abs(z),radius+y) for x,y,z in cups)*2,pitch/radius)
        self.assertGreater(foot[2]-sweep,.32+.05)
        # Test the chute itself. Raising its outlet clears the receiving
        # hopper, but still needs a continuous fall from the discharge.
        dx,dy,dz=sub(mill.DISCHARGE,mill.RACE)
        self.assertGreater(dz/math.hypot(dx,dy),.60)
        self.assertLess(mill.DISCHARGE[2]+.14,head[2]+mill.HOOD)

    def test_slate_is_square_to_its_post(self):
        slate=self.room.mounts["Vale_Slate"]
        face=sub(self.room.mounts["Vale_SlateFace"],slate)
        self.assertAlmostEqual(length(face),.1)
        self.assertAlmostEqual(slate[2],1.98)
        self.assertAlmostEqual(math.degrees(math.atan2(face[1],face[0])),113.)
        self.assertAlmostEqual(face[2],0.)

    def test_visitor_and_miller_clearances(self):
        # The two destinations used by UValeResidentMesh are in centimetres
        # from the exterior threshold 6.6 m west of the mill's origin.
        tip=(7.184-6.6,-.83,.32)
        lip=add(tip,(.0171,-.8024,.6655))
        self.assertLess(length(sub(lip,self.room.mounts["Vale_Feed"])),.001)
        for hand in ("+Y","-Y"):
            site=dict(x=21.,y=-13.,z=10.,yaw=107.,wheel_side=hand)
            goal=weirfold.position(site,tip)
            entry=weirfold.position(site,(tip[0],0.,.32))
            receiver=weirfold.position(site,mill.FEED)
            self.assertAlmostEqual(length(sub(goal,entry)),.83)
            self.assertLess(length(sub(receiver,weirfold.position(site,lip))),.001)
        for name in ("Mill_Interior","Mill_Walls"):
            # Head, hips and feet stay clear along the 83 cm approach.
            clearance=min(math.hypot(x-tip[0],y-min(0.,max(y,tip[1]))) for
                          x,y,z in vertices(self.site.meshes[name]) if .338<z<2.23)
            self.assertGreater(clearance,.48)
        self.assertGreater(length(sub(mill.OUTLET,mill.FEED)),.5)
        self.assertLess(length(sub(mill.OUTLET,mill.NOZZLE)),.15)

    def test_no_degenerate_or_colliding_moving_parts(self):
        self.assertEqual(set(self.moving.meshes),{"Nut","PitWheel","Runner","Drum","Scoop","Charge"})
        second=mill.kit()
        for name,mesh in self.moving.meshes.items():
            self.assertFalse(mesh.collision)
            self.assertEqual(vertices(mesh),vertices(second.meshes[name]))
            for key,section in mesh.sections.items():
                self.assertEqual(section.uv,second.meshes[name].sections[key].uv)
                for i,j,k in section.triangles:
                    a,b,c=(section.positions[x] for x in (i,j,k))
                    self.assertGreater(length(cross(sub(b,a),sub(c,a))),1.e-8)
            self.assertLess(sum(len(s.triangles) for s in mesh.sections.values()),1500)
        # The vertical shaft passes through the millstone's eye.
        stone=self.room.mounts["Vale_Runner"]
        self.assertAlmostEqual(stone[0],.60)
        self.assertAlmostEqual(stone[1],-3.04)
        self.assertLess(abs(mill.RACE[0]-stone[0]),.41)
        self.assertLess(abs(mill.RACE[1]-stone[1]),.41)
        self.assertGreater(mill.RACE[2],2.85)

    def test_pitch_planes_use_actual_hoist_frames(self):
        roof=self.site.meshes["Mill_Roof"]
        self.assertFalse(roof.collision)
        self.assertEqual(roof.pitches,4)
        self.assertEqual(len(roof.mounts),12)
        for index in range(roof.pitches):
            a,b,c=(roof.mounts[f"Vale_Eave{index:02}"+side] for side in "ABC")
            self.assertAlmostEqual(dot(sub(b,a),sub(c,a)),0.)
            self.assertGreater(a[2]-b[2],1.)
            self.assertGreater(length(cross(sub(b,a),sub(c,a))),4.)
            if index>1:
                self.assertLess(c[0],-5.6)


if __name__=="__main__":
    unittest.main()
