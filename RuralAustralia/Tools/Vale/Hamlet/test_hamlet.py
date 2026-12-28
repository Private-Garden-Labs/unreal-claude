"""Portable kit checks. Test actual UE collision separately with fixture.py."""
from copy import deepcopy
from math import hypot, isclose, isfinite
from pathlib import Path
import json
import sys
import unittest
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from Hamlet import weirfold, dwellings, millwright, headwear, waterfowl, survey, patina, dressing
from Hamlet.joinery import Design, length, sub, cross, dot, add, REPEAT


def site(kind="farm",**values):
    return dict(dict(name="Greenbank",kind=kind,x=32.,y=17.,z=9.,yaw=0.),**values)


class Plots(unittest.TestCase):
    def test_variant_and_input_immutability(self):
        sites=[site(),site("shed",name="A",x=45.),site("shed",name="B",x=73.),
               site("cabin",name="C",z=58.),site("cabin",name="D",z=58.,variant="cabin")]
        before=deepcopy(sites)
        self.assertEqual(["farm","barn","shed","upland","cabin"],
                         [s["variant"] for s in weirfold.validate(sites)])
        self.assertEqual(before,sites)

    def test_validation(self):
        for bad in ([site(),site(name="GREENBANK")],[site(name="  ")],[site("inn")],
                    [site("mill",water=.3)],[site(x=float("nan"))],[site(variant="shed")]):
            with self.assertRaises(ValueError):
                weirfold.validate(bad)
        for bad in (site("mill",wheel_side="+X"),site("farm",wheel_side="+Y")):
            with self.assertRaises(ValueError):
                weirfold.validate([bad])

    def test_local_frame(self):
        s=weirfold.validate([site(yaw=90.)])[0]
        threshold,step,approach=survey.entrance(s)
        self.assertAlmostEqual(threshold[0],32.)
        self.assertAlmostEqual(threshold[1],17.-3.8)
        self.assertAlmostEqual(step[2],9.16)
        self.assertAlmostEqual(approach[2],9.)
        self.assertLess(approach[1],step[1])
        self.assertLess(step[1],threshold[1])

    def test_detail_envelopes_block_an_offset_route(self):
        for hand in ("+Y","-Y"):
            s=site("mill",wheel_side=hand,yaw=32.)
            a,b,_=weirfold.position(s,(-4.,1.723,0.))
            crowded=[("Quay",.45,[(a-2.,b),(a+2.,b)])]
            clear=[("Quay",.45,[(a-2.,b+22.),(a+2.,b+22.)])]
            overlap=survey.fittings([s],lambda x,y: 9.,crowded)
            self.assertLess(next(p["minimum_gap_m"] for p in overlap if p["detail"]=="Yard_MillSign"),0.)
            self.assertTrue(all(p["minimum_gap_m"]>0. for p in survey.fittings([s],None,clear)))

    def test_grade_and_route_overlap(self):
        path=[("ford",.71,[(22.,17.),(54.,17.)])]
        report=survey.inspect([site()],lambda x,y:(5.,7.),lambda x,y:9.06,path)["Greenbank"]
        self.assertAlmostEqual(report["grade_m"][1],.06)
        self.assertAlmostEqual(report["freeboard_m"],2.)
        self.assertLess(report["path_margin_m"],0.)

    def test_independent_tags(self):
        self.assertEqual(weirfold.site_tag(site()),weirfold.site_tag(site(name="GREENBANK",x=13)))
        self.assertNotEqual(weirfold.site_tag(site()),weirfold.site_tag(site(name="Greenbank Barn")))


class Banks(unittest.TestCase):
    def test_reversed_mill(self):
        from Water.field import HydroField
        from landform import Grid
        field=HydroField({"Spool":[(x,0.,4.,8.,1.,1.4) for x in (40.,0.,-40.)]}, {})
        anchors=[]
        for side in ("-Y","+Y"):
            s=millwright.anchored_mill(field,"Middle","Spool",(0.,1.2),wheel_side=side)
            self.assertAlmostEqual(s["yaw"],0.)
            p=weirfold.position(s,millwright.axle(s["water"]))
            self.assertAlmostEqual(p[0],0.)
            self.assertAlmostEqual(p[2],5.99)
            self.assertAlmostEqual(field(*p[:2])[0],-.79)
            self.assertGreater(s["y"]*p[1],0.)
            self.assertGreater(abs(s["y"]),abs(p[1]))
            anchors.append(p)
            g=Grid(48)
            for x,y,k in g.rect(-48,-48,48,48):
                g.data[k]=4.
            millwright.cut_race(g,s)
            self.assertAlmostEqual(g(p[0],round(p[1])),3.32,places=5)
            self.assertLess(g(*p[:2]),3.4)
            self.assertEqual(g(p[0],-p[1]),4.)
            self.assertGreater(survey.wheel_race(s,field,g)["bed_clearance_m"],.17)
        self.assertAlmostEqual(anchors[0][1],-anchors[1][1])
        self.assertLess(anchors[1][1],0.)

    def test_existing_threadmill_cut(self):
        from Biomes.habitat import ramp
        from landform import Grid
        before=Grid(72)
        after=Grid(72)
        for x,y,k in before.rect(50,0,66,21):
            before.data[k]=8.17-x*.003+y*.071
        after.data[:]=before.data
        for x,y,k in before.rect(52,3,59,7):
            w=ramp(3.25,1.52,abs(x-55.6))*ramp(1.48,.5,abs(y-5.8))
            z=before.data[k]
            before.data[k]=z+(min(7.48,z)-z)*w
        millwright.cut_race(after,site("mill",x=55.,y=12.45,z=8.77,water=-.61))
        self.assertEqual(before.data,after.data)

    def test_actual_low_water_if_surveyed(self):
        from Hamlet import lower_weir
        import basin
        try:
            survey.source_file()
        except RuntimeError as err:
            self.skipTest(str(err))
        original=deepcopy(basin.SITES)
        plan=lower_weir.survey_plan()
        self.assertEqual(original,basin.SITES)
        self.assertEqual(len(plan["sites"]),8)
        self.assertEqual(plan["sites"][0]["wheel_side"],"+Y")
        self.assertEqual(plan["checks"]["Lint Mill"]["wheel"]["channel"]["name"],"River_Low_Water")
        self.assertGreater(min(r["path_margin_m"] for r in plan["checks"].values()),.4)


class Rooms(unittest.TestCase):
    def test_room_refresh_preflights_the_whole_group(self):
        from Hamlet import room_study
        from tempfile import TemporaryDirectory
        from unittest.mock import MagicMock,patch
        with TemporaryDirectory() as temp:
            fake=MagicMock()
            fake.SAVED=Path(temp)/"Saved"
            fake.STAMP="study"
            fake.PROJECT=Path(temp)
            fake.mesh_path.side_effect=lambda n:f"/Game/Vale/Hamlet/Meshes/{n}"
            meshes={name:Design(name,7).mesh(name) for name in room_study.TARGETS.values()}
            root=Path(temp)/"Content/Vale/Hamlet/Meshes"
            backup=fake.SAVED/"Backups/study/Meshes"
            root.mkdir(parents=True)
            backup.mkdir(parents=True)
            for name in meshes:
                (root/(name+".uasset")).write_bytes(b"before")
                (backup/(name+".uasset")).write_bytes(b"before")
            last=backup/"Exchange_Wares.uasset"
            last.write_bytes(b"stale")
            writer=fake.Writer.return_value
            with patch("Hamlet.workshop",fake,create=True):
                with self.assertRaisesRegex(RuntimeError,"Exchange_Wares"):
                    room_study.install(meshes)
                writer.bake.assert_not_called()
                last.write_bytes(b"before")
                writer.bake.side_effect=lambda n,m:(root/(n+".uasset")).write_bytes(b"after")
                writer.written=4
                room_study.install(meshes)
            log=json.loads((fake.SAVED/"RoomChanges-study.json").read_text())
            self.assertEqual(set(log),set(meshes))
            for record in log.values():
                self.assertNotEqual(record["before"],record["after"])
                self.assertEqual(Path(record["backup"]).read_bytes(),b"before")

    def test_fill_fits_walls_roof_and_reflected_mill(self):
        from Hamlet import daylight
        for kind,h in dwellings.HOMES.items():
            shape=site(kind,variant=kind,x=0.,y=0.,z=0.)
            points=daylight.plan([shape])[1]
            self.assertEqual(len(points),3 if kind=="mill" else 2)
            for b in points:
                x,y,z=b.point
                width=h.y-abs(y) if h.ridge_x else h.x-abs(x)
                self.assertGreaterEqual(h.x-abs(x)-b.radius,.08)
                self.assertGreaterEqual(h.y-abs(y)-b.radius,.08)
                self.assertGreater((h.eave+h.pitch*width-z)/hypot(1.,h.pitch)-b.radius,.08)
                self.assertTrue(0.<b.cd<10.)
                self.assertTrue(2.1<=b.radius<=3.21)
            self.assertEqual(daylight.plan([dict(shape,occupied=False)])[1],[])
            if kind=="mill":
                other=daylight.plan([dict(shape,wheel_side="+Y")])[1]
                for a,b in zip(points,other):
                    self.assertEqual((a.point[0],-a.point[1],a.point[2]),b.point)

    def test_daylight_targets_retain_detail(self):
        # A geometric, on-axis inverse-square check for light placement. Real
        # exposure, angle, shadows and the sun are evaluated in the game.
        from Hamlet import daylight
        probes={
            "farm":[(-2.87,-1.815,1.292),(-2.506,-3.92,1.254),(-2.206,-3.772,.612),(-.58,3.449,1.254)],
            "keeper":[(-.59,-3.34,1.1),(-.617,2.105,1.161),(-.15,-3.34,1.75)],
            "mill":[(.6,-2.61,2.48),(-.399,-2.94,1.98),(2.811,-.894,.74),(.039,-1.686,.69),
                    (.601,-1.632,.986),(1.564,-1.706,2.093)],
            "cottage":[(-.047,2.751,1.28),(-.58,2.449,1.254),(-.198,2.333,1.19)],
        }
        for kind,samples in probes.items():
            lamps=daylight.plan([site(kind,x=0.,y=0.,z=0.)])[1]
            for p in samples:
                estimate=0.
                for lamp in lamps:
                    d=length(sub(lamp.point,p))
                    estimate+=lamp.cd*max(0.,1.-(d/lamp.radius)**4)**2/max(.01,d*d)
                with self.subTest(kind=kind,position=p):
                    self.assertGreater(estimate,.16)
                    self.assertLess(estimate,2.)

    def test_turned_cord_seams_and_painted_surfaces(self):
        from math import tau, cos, sin
        from Hamlet import baking,handwork,supper
        kit=Design("Supper",17)
        m=kit.mesh("Thread")
        route=[(.1*cos(k*tau/20.),0.,.1*sin(k*tau/20.)) for k in range(20)]
        handwork.cord(m,route,.011,(1.,.51,.49),sides=6,loop=True)
        s=m.sections["cloth"]
        self.assertEqual(len(s.triangles),20*6*2)
        origins={}
        for i,p in enumerate(s.positions):
            normal=origins.setdefault(p,s.normals[i])
            self.assertEqual(normal,s.normals[i])
        self.assertEqual(len(origins),20*6)
        for label,fn,budget in (("Cut",baking.loaf,3000),("Market",baking.bakery,4400),
                                ("Farm",lambda mesh:supper.table(mesh,True),14000)):
            obj=kit.mesh(label)
            fn(obj)
            self.assertIn("lime",obj.sections)
            crust=obj.sections["slate"]
            self.assertGreater(len(set(crust.colours)),120)
            self.assertGreater(max(u for u,v in crust.uv)-min(u for u,v in crust.uv),1.)
            self.assertLess(sum(len(s.triangles) for s in obj.sections.values()),budget)

    def test_new_props_clear_sills_neighbours_and_middle_aisle(self):
        from Hamlet import loom,tollhouse,supper
        kit=Design("Furnishings",71)
        farm=dwellings.HOMES["farm"]
        def points(fn,*args):
            m=kit.mesh(str(len(kit.parts)))
            fn(m,*args)
            return [p for s in m.sections.values() for p in s.positions]
        for x,y,z in points(loom.workshop,farm,.324):
            self.assertLess(y,-1.)
            self.assertGreater(x,-farm.x+.3)
            self.assertGreaterEqual(z,.324)
            if y>-2.73:
                self.assertLess(x,-2.36)
                self.assertGreater(y,farm.front_windows[0]+.59)
        for x,y,z in points(tollhouse.rack):
            self.assertLess(abs(x),dwellings.HOMES["keeper"].side_windows[1]-.59)
            self.assertLess(y,.31)
            self.assertGreater(z,.08)
        for x,y,z in points(tollhouse.desk):
            self.assertTrue(abs(x)<.872 and abs(y)<.458 and z>=0.)
        for farm,half in ((True,1.2045),(False,.873)):
            for x,y,z in points(supper.table,farm):
                self.assertTrue(abs(x)<half and abs(y)<.496)
                if z<0.:
                    self.assertGreater(abs(y),.46)
                    self.assertGreater(z,-.217)

    def test_measured_chart_and_private_detail_seed(self):
        import basin
        from Hamlet import tollhouse
        from random import Random
        self.assertEqual(tollhouse.FORD,basin.NODES["Ford"])
        self.assertEqual(tollhouse.BELL,basin.NODES["Crown"])
        for x,y in (tollhouse.FORD,tollhouse.BELL):
            _,bank,half=min(tollhouse.ASTER,key=lambda v:abs(v[0]-x))
            self.assertLess(abs(y-bank),half)
        kit=Design("Room",31)
        m=kit.mesh("Footstool")
        control=Random(31)
        with m.detail(73,legacy_draws=12):
            tollhouse.desk(m)
        for _ in range(12):
            control.random()
        self.assertEqual(m.rng.getstate(),control.getstate())
        self.assertIs(m.rng,kit.rng)


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library=weirfold.library()
        cls.kits={name:weirfold.design(name) for name in weirfold.FOOTPRINT}
        cls.hats=headwear.collection()
        cls.birds=waterfowl.library()
        cls.details=dressing.recipe()

    def test_all_mesh_sections(self):
        names=set()
        for d in [self.library,self.hats,self.birds,self.details,*self.kits.values()]:
            for key,m in d.meshes.items():
                with self.subTest(mesh=key):
                    self.assertNotIn(key,names)
                    names.add(key)
                    self.assertTrue(m.sections)
                    for tag,s in m.sections.items():
                        self.assertIn(tag,REPEAT)
                        self.assertTrue(s.triangles)
                        self.assertEqual(len(s.positions),len(s.normals))
                        self.assertEqual(len(s.positions),len(s.uv))
                        self.assertEqual(len(s.positions),len(s.colours))
                        self.assertTrue(all(isfinite(v) for p in s.positions for v in p))
                        self.assertTrue(all(isfinite(v) for p in s.uv for v in p))
                        self.assertTrue(all(len(p) in (3,4) for p in s.colours))
                        self.assertTrue(all(0.<=v<=1. for p in s.colours for v in p))
                        self.assertTrue(all(isclose(length(n),1.,abs_tol=1.e-6) for n in s.normals))
                        for i,j,k in s.triangles:
                            p,q,r=s.positions[i],s.positions[j],s.positions[k]
                            # UE's triangle order is reversed from the mathematical normal.
                            n=cross(sub(r,p),sub(q,p))
                            dn=add(s.normals[i],add(s.normals[j],s.normals[k]))
                            if length(n)<1.e-10 or dot(n,dn)<-1.e-10:
                                self.fail(f"Invalid {tag} face at {p}")

    def test_dense_surfaces_match_the_cold_audit(self):
        from importlib.util import module_from_spec,spec_from_file_location
        from unittest.mock import MagicMock,patch
        with patch.dict(sys.modules,{"unreal":MagicMock()}):
            spec=spec_from_file_location("workshop_flags",Path(__file__).with_name("workshop.py"))
            kit=module_from_spec(spec)
            spec.loader.exec_module(kit)
        from crossings import arch
        bridge=Design("Crossings",3375)
        arch(bridge)
        names=set()
        sources, finishes=set(),set()
        for d in [self.library,self.hats,self.birds,self.details,bridge,*self.kits.values()]:
            folder="Wardrobe" if d is self.hats else "Meshes"
            for name,m in d.meshes.items():
                count=sum(len(buf.triangles) for buf in m.sections.values())
                if not kit.nanite_recipe(count,m.sections,folder):
                    continue
                names.add(name)
                for key in m.sections:
                    if key in kit.BASE:
                        sources.add(kit.BASE[key])
                    else:
                        finishes.add(key.capitalize())
        self.assertIn("Crossing_Bell",names)
        self.assertEqual(len(names),37)
        self.assertEqual(sources,set(kit.DENSE_SOURCES))
        self.assertEqual(finishes,set(kit.DENSE_FINISHES))

    def test_filled_sack_traffic_and_fibre(self):
        from Hamlet import wares
        samples={}
        for compact,suspended in ((False,False),(True,False),(False,True)):
            d=Design("Linen",721)
            bag=d.mesh("Trial")
            wares.sack(bag,0.,0.,0.,.93,compact=compact,suspended=suspended)
            count=sum(len(buf.triangles) for buf in bag.sections.values())
            self.assertLessEqual(count,730 if compact else 1999)
            sample=bag.sections["cloth"]
            # The 4.8 mm rolled hem has a half-round below the sole.
            self.assertTrue(all(hypot(x,y)<.255 and z>=-.0048 for x,y,z in sample.positions))
            self.assertGreaterEqual(sum(abs(p[2])<.00001 for p in sample.positions),14)
            self.assertGreater(len(set(sample.colours)),120)
            seam=[p[2] for p in sample.positions if p[2]>.61]
            if suspended:
                self.assertGreater(max(seam)-min(seam),.042)
                knot=bag.sections["wood"]
                self.assertTrue(any(abs(z-.616*.93)<.005 for x,y,z in knot.positions))
            samples[compact,suspended]=d.rng.getstate()
        # A low-poly pile or a hanging sack cannot move its neighbours.
        self.assertEqual(len(set(samples.values())),1)

    def test_exchange_variants_clear_the_next_pallet_slot(self):
        import exchange
        from Hamlet.joinery import rotate
        d=Design("ExchangeFurniture",617)
        exchange.barrier(d)
        exchange.ledger(d)
        exchange.freight(d)
        sacks=[m for k,m in d.meshes.items() if k.startswith("Sack")]
        self.assertGreaterEqual(len(sacks),2)
        for part in sacks:
            for j in range(6):
                offsets=(rotate(p,13.*j-32.)[1] for buf in part.sections.values() for p in buf.positions)
                self.assertLess(max(map(abs,offsets)),.255)

    def test_references(self):
        for name,plan in self.kits.items():
            assets={**self.library.meshes,**plan.meshes}
            for p in plan.parts:
                self.assertIn(p.name,assets)
            if name in dwellings.HOMES:
                self.assertTrue(any(p.name.startswith("Door_") for p in plan.parts))
                self.assertIn(len(plan.lamps),(1,2))
                self.assertEqual(sum(p.movable for p in plan.parts),int(name=="mill"))

    def test_occupancy_and_fitted_shutters(self):
        plan=self.kits["farm"]
        before=deepcopy(plan.parts)
        empty=site(occupied=False,shutters="Bare")
        names=[p.name for p in weirfold.parts(empty,plan)]
        self.assertNotIn("Laundry",names)
        self.assertNotIn("SmokeStack",names)
        self.assertNotIn("FlowerBox",names)
        self.assertNotIn("Casement_Green",names)
        self.assertEqual(names.count("Casement_Bare"),8)
        self.assertFalse(weirfold.lamps(empty,plan))
        self.assertTrue(weirfold.lamps(site(),plan))
        self.assertEqual(plan.parts,before)
        with self.assertRaises(ValueError):
            weirfold.validate([site(shutters="Purple")])

    def test_wheel_and_bank(self):
        plan=self.kits["mill"]
        wheel=plan.meshes["Wheel"]
        self.assertFalse(wheel.collision)
        points=[p for section in wheel.sections.values() for p in section.positions]
        self.assertLessEqual(max(hypot(x,z) for x,y,z in points),millwright.RADIUS+.01)
        self.assertGreater(max(hypot(x,z) for x,y,z in points),millwright.RADIUS-.017)
        for level in (-.98,-.61,-.08):
            pair=[p for p in weirfold.parts(site("mill",water=level),plan) if p.name in ("Wheel","Bearings")]
            self.assertEqual(pair[0].position,pair[1].position)
            self.assertEqual(pair[0].position,millwright.axle(level))
            self.assertEqual(pair[0].position[:2],(.6,-6.55))
            self.assertTrue(pair[0].movable)
            self.assertFalse(pair[1].movable)

    def test_stable_assembly(self):
        self.assertEqual(len(self.library.meshes)+sum(len(p.meshes) for p in self.kits.values()),52)
        self.assertEqual(sum(len(p.parts)+len(p.lamps) for p in self.kits.values()),146)
        self.assertIn("wash",self.library.meshes["Laundry"].sections)
        self.assertIn("joinery",self.library.meshes["Casement_Green"].sections)
        self.assertIn("ember",self.kits["farm"].meshes["Farm_Interior"].sections)

    def test_runoff_and_waterline(self):
        def wear(x,h):
            return patina.exposure(x,h,(1.82,),4.2)
        self.assertLess(wear(.1,2.1),.01)
        self.assertGreater(wear(-3.98,2.1),.5)
        self.assertGreater(wear(1.82+.638,.84),wear(1.82,.84)+.34)
        for site,key,finish in [("farm","Farm_Walls","gneiss"),("mill","Wheel","millwood"),
                                ("mill","Bearings","gneiss")]:
            section=self.kits[site].meshes[key].sections[finish]
            values=[c[3] for c in section.colours]
            self.assertLess(min(values),.23)
            self.assertGreater(max(values),.72)
            if key=="Wheel":
                self.assertLess(max(v for (x,y,z),v in zip(section.positions,values) if hypot(x,z)>2.),.23)
            else:
                lowest,highest=sorted(zip(section.positions,values),key=lambda p:p[0][2])[::len(values)-1]
                self.assertLess(lowest[1],highest[1])

    def test_farm_lane_clearance(self):
        # The barrow projects beyond the building plot at Greenbank. Check
        # the actual shell vertices against both trail widths and NPC routes.
        import basin
        greenbank=next(s for s in weirfold.validate(basin.SITES) if s["kind"]=="farm")
        wall=self.kits["farm"].meshes["Farm_Walls"]
        stock={weirfold.position(greenbank,p) for row in wall.sections.values()
               for p in row.positions if p[0]<-4.1 and abs(p[1])>1.61 and -.2<p[2]<.94}
        self.assertTrue(stock)
        paths=[(str(i),r,pts) for i,(r,pts) in enumerate(basin.TRAILS)]
        paths.extend((line,.98,[basin.NODES[k] for k in line.split()]) for line in basin.LINKS)
        west,east=min(p[0] for p in stock),max(p[0] for p in stock)
        south,north=min(p[1] for p in stock),max(p[1] for p in stock)
        for trail,x,y,radius in survey.path_samples(paths):
            pad=radius+.165
            if west-pad<x<east+pad and south-pad<y<north+pad:
                gap=min(hypot(u-x,v-y) for u,v,z in stock)-radius
                self.assertGreater(gap,.14,trail)

    def test_wardrobe_size(self):
        self.assertEqual(set(self.hats.meshes),{"MillCap","FieldHat","KeeperBonnet"})
        for hat,m in self.hats.meshes.items():
            self.assertFalse(m.collision)
            p=m.sections["cloth"].positions
            self.assertGreater(max(v[2] for v in p),.187)
            self.assertLess(max(v[2] for v in p),.23)
            self.assertLess(max(abs(v[0]) for v in p),.24)
            self.assertTrue(all(abs(v[1])<.245 for v in p))

    def test_dress_only_one_site(self):
        sites=[site("farm"),site("mill",name="Rill"),site("keeper",name="Quay")]
        planned=list(dressing.schedule(sites))
        keys={piece.key for _,piece,p in planned}
        self.assertIn("Yard_RiverStaff",keys)
        self.assertIn("Yard_WorkApron",keys)
        self.assertIn("Yard_HangingBasket",keys)
        self.assertIn("Yard_ClimbingBeans",keys)
        self.assertEqual(len(keys),len(planned))
        self.assertFalse(list(dressing.schedule([site("farm",dress=False)])))
        self.assertFalse(list(dressing.schedule([site("farm",occupied=False)])))
        self.assertTrue(list(dressing.schedule([site("farm",occupied=False,garden=True)])))
        self.assertFalse(list(dressing.schedule([site("farm")],lambda x,y:x)))
        mill=site("mill",wheel_side="+Y",occupied=False,water=-.72)
        quiet={piece.key:p for _,piece,p in dressing.schedule([mill])}
        self.assertEqual(set(quiet),{"Yard_RiverStaff","Yard_MillSign"})
        self.assertAlmostEqual(quiet["Yard_RiverStaff"][2],mill["z"]-.72)
        self.assertGreater(quiet["Yard_RiverStaff"][1],mill["y"]+7.61)
        single=dressing.recipe(["Yard_WorkApron"]).meshes["Yard_WorkApron"]
        for key,row in single.sections.items():
            full=self.details.meshes["Yard_WorkApron"].sections[key]
            self.assertEqual(row.colours,full.colours)
            self.assertEqual(row.positions,full.positions)

    def test_dress_clear_entrances(self):
        from Hamlet.joinery import rotate
        seen=set()
        for kind,b in dwellings.HOMES.items():
            for s,piece,p in dressing.schedule([site(kind)]):
                seen.add(piece.key)
                mesh=self.details.meshes[piece.key]
                for section in mesh.sections.values():
                    for point in section.positions:
                        x,y,z=add(piece.pivot,rotate(point,piece.yaw))
                        if x<-b.x+.125 and z<2.32:
                            self.assertGreater(abs(y),1.01,piece.key)
        self.assertIn("Yard_Creel",seen)

    def test_baked_repeatability(self):
        a,b=self.kits["keeper"],weirfold.design("keeper")
        self.assertEqual(a.parts,b.parts)
        self.assertEqual(a.lamps,b.lamps)
        for name,m in a.meshes.items():
            for section,buf in m.sections.items():
                other=b.meshes[name].sections[section]
                self.assertEqual(buf.positions,other.positions)
                self.assertEqual(buf.colours,other.colours)
                self.assertEqual(buf.uv,other.uv)

    def test_no_degenerate_stock(self):
        with self.assertRaises(ValueError):
            Design("check",15).mesh("fixture").box("wood",0,0,0,1,1,0)


class Characters(unittest.TestCase):
    def setUp(self):
        private=Path(__file__).resolve().parents[3] / "Plugins/RuralExplorer/Source/RuralExplorer/Private"
        table=(private/"ValeOutfit.Palette.inl").read_text(encoding="utf-8").splitlines()
        self.rows=[json.loads("["+line[1:-2]+"]") for line in table if line.startswith("{") and line.endswith("},")]

    def test_identity_overrides(self):
        self.assertEqual({0,1,2},{row[0] for row in self.rows})
        self.assertEqual(len(self.rows),len(set(tuple(row[:3]) for row in self.rows)))
        self.assertTrue(all(len(row) in (4,6,7) for row in self.rows))
        self.assertTrue(all(isfinite(v) for row in self.rows for v in row[3:]))
        self.assertEqual(len({tuple(row[3:]) for row in self.rows if row[1:3]==["MI_Head_Echo","Tint"]}),2)
        self.assertTrue(any(row[0]==1 and row[2]=="LensTint" for row in self.rows))

    def test_character_parameters_if_surveyed(self):
        path=survey.OUT/"Portrait.json"
        if not path.exists():
            self.skipTest("Run tailor -HamletPortrait to inspect the installed characters")
        data=json.loads(path.read_text(encoding="utf-8"))
        for who,surface,name,*values in self.rows:
            models=["SKM_TwinBlast_ActionHero"] if who==1 else ["SKM_Echo","SKM_Echo_Hair"]
            slots={m["name"]:m for key in models for m in data[key]["materials"].values()}
            self.assertIn(surface,slots)
            self.assertIn(name,slots[surface]["scalar" if len(values)==1 else "vector"])
        for name in ("browDownLeft","cheekSquintLeft","mouthDimpleLeft","eyeBlinkRight","eyeBlinkLeft",
                     "mouthSmileLeft","mouthSmileRight","jawOpen","mouthFunnel"):
            self.assertIn(name,data["SKM_Echo"]["morphs"])


class Backup(unittest.TestCase):
    def test_cross_system_refresh_keeps_the_first_original(self):
        # A crossing writer can set refresh after construction. A house
        # refresh in the same process must see the complete pre-edit kit.
        from importlib.util import module_from_spec,spec_from_file_location
        from tempfile import TemporaryDirectory
        from unittest.mock import MagicMock,patch
        with TemporaryDirectory() as temp:
            fake=MagicMock()
            fake.Paths.convert_relative_path_to_full.return_value=temp
            with patch.dict(sys.modules,{"unreal":fake}):
                spec=spec_from_file_location("workshop_backup",Path(__file__).with_name("workshop.py"))
                kit=module_from_spec(spec)
                spec.loader.exec_module(kit)
                source=Path(temp)/"Content/Vale/Hamlet"
                before=kit.SAVED/"Backups"/kit.STAMP
                crossing=Path("Meshes/SM_WF_Crossing_Bell.uasset")
                surface=Path("Finishes/Stone.uasset")
                for name in (crossing,surface):
                    (source/name).parent.mkdir(parents=True,exist_ok=True)
                    (source/name).write_bytes(b"original")
                path="/Game/Vale/Hamlet/Meshes/SM_WF_Crossing_Bell"
                kit.backup(path)
                self.assertEqual((before/surface).read_bytes(),b"original")
                (source/crossing).write_bytes(b"updated geometry")
                kit.protect_kit()
                kit.backup(path)
                self.assertEqual((before/crossing).read_bytes(),b"original")
                (before/surface).write_bytes(b"bad copy")
                with self.assertRaises(RuntimeError):
                    kit._verified_copy(source/surface,before/surface)


class Lightworks(unittest.TestCase):
    def test_pier_lights_clear_the_walk_and_face_the_deck(self):
        from Hamlet import lightworks
        from Hamlet.joinery import rotate
        from Hamlet.wares import lantern
        stock=Design("Lantern",23)
        model=stock.mesh("Lantern",False)
        lantern(model)
        parts=list(lightworks.plan((0.,0.,0.)))
        self.assertEqual(len([s for s in parts if s.light]),2)
        self.assertEqual(len([s for s in parts if not s.light]),4)
        self.assertEqual(len(set(s.label for s in parts)),6)
        for part in parts:
            self.assertAlmostEqual(abs(part.point[1]),8.62)
            if part.light:
                self.assertAlmostEqual(abs(part.point[0]),1.604-.216*1.76)
                continue
            for section in model.sections.values():
                for p in section.positions:
                    offset=rotate(tuple(k*n for k,n in zip(p,lightworks.SCALE)),part.yaw)
                    x,y,z=add(part.point,offset)
                    self.assertGreater(abs(x),.936)
                    self.assertGreater(z,.56)
            # Lamp faces the centre of the passage and leaves the solid post intact.
            pane=model.sections["lamp"]
            for p in pane.positions:
                offset=rotate(tuple(k*n for k,n in zip(p,lightworks.SCALE)),part.yaw)
                self.assertLess(abs(add(part.point,offset)[0]),1.475)
        moved=list(lightworks.plan((2.,-3.,8.),90.))
        for a,b in zip(parts,moved):
            self.assertEqual(add((2.,-3.,8.),rotate(a.point,90.)),b.point)
        with self.assertRaises(ValueError):
            list(lightworks.plan(width=1.))

class Occupations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from Hamlet import outwork
        cls.work=outwork
        cls.stock=outwork.recipe()

    def test_surface_integrity_and_density(self):
        from Hamlet import weathering
        total=0
        self.assertIn("mooring",weathering.MOVING)
        for key,m in self.stock.meshes.items():
            self.assertEqual(self.work.STOCK[key][2],m.collision)
            with self.subTest(key=key):
                for mat,s in m.sections.items():
                    self.assertIn(mat,REPEAT)
                    n=len(s.positions)
                    self.assertEqual(n,len(s.normals))
                    self.assertEqual(n,len(s.uv))
                    self.assertEqual(n,len(s.colours))
                    self.assertTrue(all(isfinite(q) for data in (s.positions,s.normals,s.uv) for p in data for q in p))
                    self.assertTrue(all(0.<=q<=1. for c in s.colours for q in c))
                    total+=len(s.triangles)
                    for i,j,k in s.triangles:
                        p,q,r=s.positions[i],s.positions[j],s.positions[k]
                        face=cross(sub(r,p),sub(q,p))
                        self.assertGreater(length(face),1.e-10)
                        self.assertGreater(dot(face,add(s.normals[i],add(s.normals[j],s.normals[k]))),0.)
        self.assertLess(total,55000)
        self.assertEqual(len(self.stock.meshes),10)

    def test_skiff_and_net_follow_surveyed_piles(self):
        from Hamlet import moorings as b
        from Hamlet.joinery import rotate
        from crossings import timber
        deck=Design("Pier",1115)
        mesh=timber(deck,"Jetty",b.SPAN,b.WIDTH,False)
        boat,net,rope=self.work.wharf((0.,0.,0.),0.)
        self.assertFalse(self.stock.meshes[boat.mesh].collision)
        assert len(self.stock.meshes[boat.mesh].sections)==1
        hull=self.stock.meshes[boat.mesh].sections["mooring"]
        fixed=[boat.local(p) for p,c in zip(hull.positions,hull.colours) if len(c)==4 and c[3]==0.]
        self.assertGreater(len(fixed),1000)
        free=[boat.local(p) for p,c in zip(hull.positions,hull.colours) if len(c)<4 or c[3]==1.]
        self.assertGreater(min(p[0] for p in free)-b.WIDTH/2,.095)
        for side in (-1,1):
            x,y,z=boat.local(b.pinned(side))
            self.assertAlmostEqual(x,b.POST)
            self.assertGreater(z,.034)
            self.assertLess(z,.16)
            crown=[p for p in mesh.sections["wood"].positions if abs(p[2]-.23)<.0001]
            self.assertAlmostEqual(min(hypot(p[0]-x,p[1]-y) for p in crown),.098)
            loops=[p for p in fixed if abs(p[1]-y)<.145]
            self.assertGreater(len(loops),480)
            self.assertTrue(all(.10<hypot(p[0]-x,p[1]-y)<.139 for p in loops))
        for item in (net,rope):
            part=self.stock.meshes[item.mesh]
            for s in part.sections.values():
                for p in s.positions:
                    x,y,z=item.local(p)
                    self.assertLess(x,-.694)
                    self.assertGreater(x,-b.WIDTH/2)
                    self.assertLess(abs(y),b.SPAN/2)
        moved=self.work.wharf((3.,14.,8.),63.)
        for old,new in zip((boat,net,rope),moved):
            self.assertEqual(new.point,add((3.,14.,8.),rotate(old.point,63.)))

    def test_water_and_storm_margin(self):
        from types import SimpleNamespace
        from Hamlet import moorings
        boat,_,_=self.work.wharf((0.,0.,5.51),0.)
        self.assertAlmostEqual(moorings.stage(.38),0.)
        self.assertAlmostEqual(moorings.stage(1.),.38)
        self.assertAlmostEqual(moorings.stage(-.4),-.22)
        t=SimpleNamespace(water=lambda x,y:(-2.,4.8),ground=lambda x,y:3.)
        self.assertGreater(self.work.at_water(boat,t),1.)
        t.ground=lambda x,y:4.372
        with self.assertRaises(ValueError):
            self.work.at_water(boat,t)
        t.water=lambda x,y:(-.173,4.8)
        with self.assertRaises(ValueError):
            self.work.at_water(boat,t)

    def test_gate_leaves_the_original_farm_gap(self):
        from Hamlet.joinery import rotate
        plot=(8.,15.,13.,13.,-4.)
        layout=self.work.headland(lambda x,y:7.,plot)
        for item in layout:
            part=self.stock.meshes.get(item.mesh) or dressing.recipe([item.mesh]).meshes[item.mesh]
            for section in part.sections.values():
                for p in section.positions:
                    x,y,z=rotate(sub(item.local(p),(8.,15.,7.)),4.)
                    self.assertFalse(.2<x<2.367 and 12.14<y<16.15)
                    self.assertGreater(y,12.919)
        with self.assertRaises(ValueError):
            self.work.headland(lambda x,y:x+y,plot)
        with self.assertRaises(ValueError):
            self.work.headland(lambda x,y:0.,(0.,0.,7.,6.,0.))

    def test_plan_is_repeatable_and_guards_routes(self):
        from types import SimpleNamespace
        terrain=SimpleNamespace(ground=lambda x,y:8.,
                                water=lambda x,y:(-10.,4.8),paths=[])
        layout=self.work.aster(terrain)
        self.assertEqual(layout,self.work.aster(terrain))
        self.assertEqual(len(layout),13)
        self.assertEqual(len(set(a.identity for a in layout)),len(layout))
        self.assertTrue(all(x.identity.startswith("Vale.Work.") for x in layout))
        with self.assertRaises(ValueError):
            self.work.validate([*layout,layout[0]])
        p=layout[1].point
        terrain.paths=[(1.38,[add(p,(-1.,0.,0.)),add(p,(1.,0.,0.))],False)]
        with self.assertRaisesRegex(ValueError,"path clearance"):
            self.work.inspection(terrain,layout)
        # Reordering unrelated recipes never changes plank and rope wear.
        for key in ("Work_Cart","Work_Skiff"):
            alone=self.work.recipe([key]).meshes[key]
            together=self.stock.meshes[key]
            for k,section in alone.sections.items():
                self.assertEqual(section.positions,together.sections[k].positions)
                self.assertEqual(section.colours,together.sections[k].colours)


class Habitat(unittest.TestCase):
    def setUp(self):
        self.colonies=[dict(name="reach",x=0.,y=-1.811,count=4,radius=8.)]

    def test_sheltering_margin(self):
        seats=waterfowl.habitat(lambda x,y:(y,8.),self.colonies,ground=lambda x,y:8.+.29*y)
        self.assertEqual(len(seats),4)
        for i,bird in enumerate(seats):
            self.assertLess(bird.y,-1.29)
            self.assertGreater(bird.depth,.33)
            self.assertLess(bird.depth,1.05)
            for other in seats[i+1:]:
                self.assertGreaterEqual(hypot(bird.x-other.x,bird.y-other.y),1.86)

    def test_absence_when_unsafe(self):
        self.assertFalse(waterfowl.habitat(lambda x,y:(1.,5.),self.colonies))
        self.assertFalse(waterfowl.habitat(lambda x,y:(y,8.+x*.42),self.colonies))
        self.assertFalse(waterfowl.habitat(lambda x,y:(y,8.),self.colonies,lambda x,y:8.1))
        self.assertFalse(waterfowl.habitat(lambda x,y:(y,8.),self.colonies,lambda x,y:5.1))

    def test_flow_and_exclusions(self):
        class Race:
            stations={"rivers":{"creek":[(x,-3.,8.,3.,1.92,.82) for x in range(-10,11)]}}
            def __call__(self,x,y):
                return abs(y+3.)-3.,8.
        self.assertFalse(waterfowl.habitat(Race(),self.colonies))
        seats=waterfowl.habitat(lambda x,y:(y,8.),[dict(self.colonies[0],exclude=[(0,-1.81,4.)])])
        self.assertTrue(seats)
        self.assertTrue(all(hypot(p.x,p.y+1.81)>=4. for p in seats))


if __name__=="__main__":
    unittest.main()
