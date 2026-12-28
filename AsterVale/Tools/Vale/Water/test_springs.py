"""Source geometry and fluid contact tests. Runs without Unreal."""

import json
import math
import struct
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Water import springs as S, check_springs as audit
from Water.field import HydroField


def cooked(patches,lift,old=False):
    """Approximate LOD build with permuted order, half UVs and byte colours."""
    csv = [f"version,{1 if old else 2},{100.*lift:.3f},60.000"]
    def rounded(kind,value):
        return struct.unpack(kind,struct.pack(kind,value))[0]
    for patch in patches.values():
        s = patch.source
        x,y,z = s.origin
        mesh = "/Game/Vale/Water/"+patch.asset+"."+patch.asset.split("/")[-1]
        material = ("/Game/Vale/Water/M_BrokenWater.M_BrokenWater" if old else
                    "/Game/Vale/Water/Springs/M_Headwater.M_Headwater")
        csv.append(f"site,{mesh},{material},{len(patch.faces)},{len(patch.vertices)},"
                   f"{x*100.:.5f},{y*100.:.5f},{(z+lift)*100.:.5f},{s.yaw:.7f},0,0,1,1,1,0")
        for p in reversed(patch.vertices):
            position = [f"{rounded('f',v*100.):.6f}" for v in p[:3]]
            uv = [f"{rounded('e',v):.8f}" for v in p[6:8]]
            colours = [str(round(255.*v)) for v in p[8:(11 if old else 12)]]
            csv.append(",".join(["v",*position,*uv,*colours]))
    return "\n".join(csv)+"\n"


def scene(x=15.,grade=-.34,depth=.6):
    a = [(x,y,74.+grade*y,1.2,.97,.60) for y in range(9)]
    b = [(125.-u,150.,105.-.48*u,1.9,1.90,.84) for u in range(9)]
    water = HydroField({"River_Greywash":a,"River_Snowmelt":b},{})
    terrain = SimpleNamespace(water=water,ground=lambda x,y:water(x,y)[1]-depth)
    sections = {"River_Greywash":[[(x+r,y,z),(x-r,y,z)] for x,y,z,r,_,_ in a],
                "River_Snowmelt":[[(x,y+r,z),(x,y-r,z)] for x,y,z,r,_,_ in b]}
    return terrain,sections


class Grid:
    dx,dy = .25,.25
    reverse = False
    corrupt = False
    missing = False
    depth = .60
    lift = -.12

    def texel(self,x,y):
        return math.floor(x/self.dx),math.floor(y/self.dy)

    def world(self,i,j):
        return (i+.5)*self.dx,(j+.5)*self.dy

    def at(self,i,j):
        x,y = self.world(i,j)
        if x<70.:
            z,a,b = 74.-.34*y,0.,.97
        else:
            z,a,b = 105.-.48*(125.-x),-1.90,0.
        return a,b,z+self.lift+(.12 if self.corrupt else 0.),z-self.depth,0. if self.missing else 1.

    def velocity(self,a,b):
        return (-a,-b) if self.reverse else (a,b)


class SpringTests(unittest.TestCase):
    def test_sockets_rebase_translate_and_keep_positive_offsets_to_the_right(self):
        terrain,_ = scene()
        a = S.socket(terrain,"Greywash")
        self.assertEqual(a,S.socket(terrain.water,"River_Greywash"))
        self.assertEqual(a.xyz(3.,.5,.9),(14.5,3.,74.9))
        self.assertEqual(a.uv(*a.xy(3.,-4.)),(3.,-4.))
        self.assertAlmostEqual(a.grade,-.34)
        self.assertAlmostEqual(a.yaw,90.)
        self.assertAlmostEqual(a.level(3.,.5),74.-3.*.34)
        self.assertEqual(S.socket(terrain,"Snowmelt").right,(0.,-1.))
        shifted,_ = scene(x=33.)
        self.assertEqual(S.socket(shifted,"Greywash").lip[0],33.)

    def test_invalid_profiles_bad_grade_dry_receiver_and_missing_native_facet_fail(self):
        t,banks = scene()
        for profile in (S.Profile(.6,.9,.75,.72,.57),S.Profile(-.6,.9,.75,1.72,.57),
                        S.Profile(-.6,.9,12.,.72,.57),S.Profile(-.6,math.nan,.75,.72,.57)):
            with self.assertRaises(ValueError):
                S.socket(t,"Greywash",profile)
        with self.assertRaises(ValueError):
            S.socket(scene(grade=.01)[0],"Greywash")
        with self.assertRaises(ValueError):
            S.plan(scene(depth=.14)[0])
        banks["River_Snowmelt"] = banks["River_Snowmelt"][1:]
        with self.assertRaisesRegex(ValueError,"receiving"):
            S.plan(t,sections=banks)

    def test_gravity_columns_motion_and_cache_invalidation(self):
        t,banks = scene()
        patches = S.plan(t,sections=banks)
        report = S.describe(patches)
        self.assertEqual(report,S.describe(S.plan(t,sections=banks)))
        self.assertEqual((report["sections"],report["triangles"]),(2,6860))
        for key,p in patches.items():
            s = p.source
            self.assertLess(p.extent,s.half_open)
            self.assertEqual(len(p.landings),56)
            self.assertLess(max(p.speeds),3.7)
            self.assertGreater(min(p.speeds),2.5)
            for (x,y,z),speed,start in zip(p.landings,p.speeds,p.starts):
                along,_ = s.uv(x,y)
                self.assertAlmostEqual(z,start[2]-4.905*((along-s.lip_u)/speed)**2)
            self.assertLess(max(abs(s.uv(x,y)[1]) for x,y,z in p.starts),s.width*.41)
            self.assertGreater(max(p.starts,key=lambda q:q[2])[2]-min(p.starts,key=lambda q:q[2])[2],.013)
            self.assertEqual({round(v[11]*255.) for v in p.vertices},{round(s.skylight*255.)})
            hits = list(S.swept(p))
            self.assertEqual(len(hits),1344)
            self.assertGreater(len(set(hits)),1300)
            for x,y,z in hits:
                u,v = s.uv(x,y)
                self.assertGreater(u,0.)
                self.assertLess(abs(v),s.radius)
                self.assertAlmostEqual(z,s.level(u,v))
            for i,j,k in p.faces:
                a,b,c = (p.vertices[index] for index in (i,j,k))
                x,y,z = [b[n]-a[n] for n in range(3)]
                u,v,w = [c[n]-a[n] for n in range(3)]
                self.assertGreater(math.hypot(y*w-z*v,z*u-x*w,x*v-y*u),1.e-7)
        other,facets = scene(grade=-.29)
        altered = S.plan(other,sections=facets)
        self.assertNotEqual(altered["Greywash"].asset,patches["Greywash"].asset)
        self.assertEqual(altered["Snowmelt"].asset,patches["Snowmelt"].asset)

    def test_readback_verifies_the_low_gauge_motion_flow_depth_and_sample_count(self):
        t,banks = scene()
        patches = S.plan(t,sections=banks)
        report = S.describe(patches)
        gpu = Grid()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"Springs.samples.json"
            S.export_samples(patches,report,path)
            data = json.loads(path.read_text())
            good = audit.read(path,report,gpu,gpu.lift)
            self.assertFalse(good["findings"])
            self.assertEqual(good["checked"],good["wet"])
            self.assertGreater(good["wet"],3000)
            self.assertEqual(good["sites"]["Greywash"]["swept"]["min_depth_at_low_m"],.38)
            with self.assertRaisesRegex(ValueError,"differs"):
                audit.read(path,dict(report,instances=1),gpu,gpu.lift)
            for key,value,reason in (("depth",.19,"strand"),("reverse",True,"flow"),
                                     ("missing",True,"dry"),("corrupt",True,"surface error")):
                gpu = Grid()
                setattr(gpu,key,value)
                changes = audit.measure(data,gpu,gpu.lift)
                self.assertIn(reason,str(changes["findings"]))
            data["samples"]["Greywash"]["swept"].pop()
            with self.assertRaisesRegex(ValueError,"Missing swept"):
                audit.measure(data,gpu,gpu.lift)

    def test_platform_vertex_order_uv_colour_and_all_gauges(self):
        t,banks = scene()
        patches = S.plan(t,sections=banks)
        report = S.describe(patches)
        gpu = Grid()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"Springs.samples.json"
            runtime = path.with_suffix(".springs.csv")
            S.export_samples(patches,report,path)
            content = cooked(patches,gpu.lift)
            runtime.write_text(content)
            result = audit.read(path,report,gpu,gpu.lift,runtime)
            self.assertFalse(result["findings"])
            self.assertEqual(len(result["projected"]),31)
            self.assertEqual(sum(r["dry"] for r in result["projected"]),0)
            self.assertEqual(sum(r["matched"] for r in result["geometry"]["sites"].values()),4114)
            self.assertTrue(all(len(r["starts_m"])==56 for r in result["geometry"]["sites"].values()))
            self.assertEqual(result["projected"][-1]["min_depth_m"],.98)
            with self.assertRaisesRegex(ValueError,"gauge"):
                audit.read(path,report,gpu,.02,runtime)
            for wrong in (content.replace("M_Headwater","Default"),content.replace(",0,0,1,1,1,0",",0,0,1,1,1,12"),
                          content.replace(",41\n",",95\n"),content.replace("version,2","version,1"),
                          content.replace("v,","v,900",1),content[:-300]):
                runtime.write_text(wrong)
                with self.assertRaises(ValueError):
                    audit.read(path,report,gpu,gpu.lift,runtime)

    def test_cleft_anchors_across_flood_and_drought(self):
        from Water.check_spring_geometry import throats
        from Headwaters import jumble,section
        t,banks = scene()
        patches = S.plan(t,sections=banks)
        plan = S.describe(patches)
        cleft = dict(worst_corner_mm=.2,rivers={})
        geometry = dict(sites={})
        for key,p in patches.items():
            rows = jumble.layout(p.source)
            cleft["rivers"][key] = dict(pieces=len(rows),unsupported=0,
                                        back_at_lip_m=section.throat(p.source,rows))
            starts = [q[:3] for q in p.vertices if q[0]==round(p.source.lip_u-.55,6)][:56]
            geometry["sites"][key] = dict(starts_m=starts)
        data = throats(geometry,plan,t.water,cleft)
        self.assertFalse(data["findings"])
        self.assertEqual(sum(x["rays"] for x in data["sites"].values()),3472)
        self.assertGreater(min(x["min_overlap_m"] for x in data["sites"].values()),.19)
        row = geometry["sites"]["Snowmelt"]["starts_m"]
        row[0] = 0.,row[0][1],row[0][2]
        result = throats(geometry,plan,t.water,cleft)
        self.assertIn("Snowmelt gap",result["findings"][0])


if __name__=="__main__":
    unittest.main()
