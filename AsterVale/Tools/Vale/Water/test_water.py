"""Pure-Python survey and proximity regressions. Run with the bundled Python."""

import math
import random
import tempfile
import unittest
from pathlib import Path

if __package__:
    from . import check_river, check_waterinfo, field, survey
else:
    import check_river
    import check_waterinfo
    import field
    import survey


def stream(dx=0.):
    return dict(name="Tor", points=[
        (-28., -63., 18., 5., 1.7, 2.), (-10., -46., 15., 4., 1.4, 2.8),
        (4. + dx, -29., 11.6, 8., 2.1, 1.2), (7., -18., 11.6, 9.5, 2.3, .92),
        (2., -4., 11.55, 11., 2.8, .73),
    ])


def shore():
    return dict(name="Lake", points=[(-14., -8.), (-9., 7.), (-2., 11.),
                                    (8., 12.), (14., -7.), (-14., -8.)], level=11.55, depth=4.)


def raster(dx=0., **kw):
    points = [(x, y, z, width / 2., speed, depth)
              for x, y, z, width, depth, speed in stream(dx)["points"]]
    lake = survey.normalize("Lake", shore())
    return field.HydroField({"Tor": points}, {"Lake": (lake["level"], lake["points"])}, **kw)


class SurveyTests(unittest.TestCase):
    def test_swimmer_wake_projects_clears_and_meets_budget(self):
        row = check_river.observations(
            "wake passive=0 vertices=440 active=67 aligned=64 worst_cm=2.78 "
            "reach_cm=142.36 samples=76 p50_us=88.3 p95_us=157.4")
        end = check_river.observations("wake_decay submerged=0 matched=1")
        self.assertEqual(check_river.wake_findings(row,end),[])
        for key,value in {"passive":1, "vertices":441, "active":12, "aligned":59,
                          "worst_cm":float("nan"), "reach_cm":340., "samples":8,
                          "p50_us":200., "p95_us":1524.}.items():
            with self.subTest(key=key):
                self.assertTrue(check_river.wake_findings(dict(row,**{key:value}), end))
        for damage in ({}, dict(matched=1,submerged=14), dict(matched=0,submerged=0)):
            self.assertTrue(check_river.wake_findings(row,damage))

    def test_silt_pair_keeps_both_underwater_views_on_the_same_pocket(self):
        detail = check_river.observations(
            "Silt_Fen lens_cm=62.41 water_cm=61.1 error_cm=.000 "
            "eye=X=-9581.13 Y=9227.9 Z=454 mesh=SM_Silt_Snipe_ea0a348c00873c3c")
        frames = {f"Silt_Fen_0{j}": dict(width=1600, height=900, camera_depth_cm=d,
                                        position_cm=[-9581.13, 9227.9, 454.])
                  for j, d in ((1, 62.37), (2, 62.41))}

        def verify(data, rows):
            return check_river.detail_findings("Silt_Fen", data, rows)

        self.assertEqual(verify(detail, frames), [])
        self.assertTrue(verify({}, {}))
        for key, value in {"error_cm": .15, "lens_cm": 80., "water_cm": 96.,
                           "mesh": "SM_Silt_Packway_662dc06a0d01d736"}.items():
            with self.subTest(key=key):
                self.assertTrue(verify(dict(detail, **{key: value}), frames))
        for key, value in {"position_cm": [1., 2., 3.], "width": 1280, "camera_depth_cm": -1.}.items():
            with self.subTest(key=key):
                first = dict(frames["Silt_Fen_01"], **{key: value})
                self.assertTrue(verify(detail, dict(frames, Silt_Fen_01=first)))

    def test_sloping_bank_validation(self):
        row = check_river.observations(
            "banks samples=1768 bounded=1 grade_rms_cm=.84 curved_rms_cm=.25 p95_cm=.6 "
            "worst_cm=2.2 batches=27 p95_64_us=215.4")
        self.assertEqual(check_river.bank_findings(row), [])
        self.assertTrue(check_river.bank_findings({}))
        for key, value in {"samples": 450, "bounded": 0, "p95_cm": 3, "worst_cm": .3,
                           "batches": 25, "grade_rms_cm": float("nan"), "p95_64_us": 2000}.items():
            with self.subTest(key=key):
                self.assertTrue(check_river.bank_findings(dict(row, **{key: value})))

    def test_river_samples(self):
        header = "x_cm,y_cm,i,j,survey_cm,surface_cm,ground_cm,bed_cm,r,g,masked\n"
        wet = "0,-600,201,304,726,722,593,590,.94,.87,0\n"
        dry = "100,-450,202,313,719,717,752,626,0,0,1\n"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "RiverSamples.csv"
            path.write_text(header + wet + dry, encoding="utf-8")
            result = check_river.bed_table(path)
            self.assertEqual((result["masked"], result["stagnant"], result["mismatch"]), (1, 1, 0))
            self.assertEqual(result["water_depth_min_cm"], -35)
            self.assertEqual(result["bed_depth_min_cm"], 93)
            self.assertEqual(result["heights"], 2)
            for bad in (wet, dry.replace(",752,", ",nan,"), dry.replace(",626,", ",700,"),
                        dry.replace("-450", "-250"), dry.replace("0,0,1", "0,0,0")):
                path.write_text(header + wet + bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    check_river.bed_table(path)

    def test_river_run_rejects_missing_telemetry(self):
        camera = check_river.observations("rock_site=2 eye=X=100.25 Y=-355.07 Z=945.8 centre=X=-85.54 Y=21 Z=811.2")
        self.assertEqual(camera, {"rock_site": 2, "eye_cm": [100.25, -355.07, 945.8],
                                  "centre_cm": [-85.54, 21., 811.2]})
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "Game.log").write_text("LogTemp: Display: VALE_RUN PASS\n", encoding="utf-8")
            result = check_river.collect(folder)
            self.assertIn("incomplete gameplay sequence", result["findings"])
            self.assertIn("duplicate or missing frames", result["findings"])

    def test_surface_profiles_match_body_type(self):
        examples = {"River": stream(), "Ocean": shore(), "Lake": shore()}
        all_styles = {style for styles in survey.SURFACES.values() for style in styles}
        self.assertEqual(len(all_styles), 10)
        for kind, specimen in examples.items():
            standard = survey.normalize(kind, specimen)
            for style in all_styles:
                choice = dict(specimen, style=style)
                with self.subTest(kind=kind, style=style):
                    if style in survey.SURFACES[kind]:
                        prepared = survey.normalize(kind, choice)
                        self.assertEqual(prepared["points"], standard["points"])
                        self.assertEqual(prepared["style"], style)
                    else:
                        with self.assertRaises(ValueError):
                            survey.normalize(kind, choice)

    def test_island_wet_exterior_and_inlet(self):
        coast = dict(shore(), name="Spray", level=0., offshore=120.)
        records = survey.prepare([], [], ocean=coast)
        plan = survey.zone_plan(records)
        self.assertGreaterEqual(plan["extent"][0], 268.)
        bank = records["Ocean_Spray"][1]["points"]
        ocean = {"Spray": (0., bank, (-160., -140., 160., 140.))}
        inlet = {"Tor": [(0., -3., .15, 2.), (0., -10., 0., 3.)]}
        water = field.HydroField(inlet, {}, oceans=ocean)
        self.assertGreater(water(0., 5.)[0], 0.)
        self.assertAlmostEqual(water(0., -4.)[0], -2.142857142857)
        self.assertLess(water(0., -9.)[0], 0.)
        self.assertEqual(water(86., 3.), (-56., 0.))
        self.assertEqual(water(161., 3.), (56., 0.))
        with tempfile.TemporaryDirectory() as folder:
            copy = field.HydroField.load(water.dump(Path(folder) / "shelf.json"))
            self.assertIsNone(water.changed_bounds(copy))
            self.assertEqual(copy(86., 3.), water(86., 3.))
        with self.assertRaises(ValueError):
            survey.prepare([], [], ocean=dict(coast, offshore=-2.))

    def test_ring_orientation_and_identity(self):
        source = shore()
        a = survey.normalize("Lake", source)
        b = survey.normalize("Lake", dict(source, points=source["points"][-2::-1]))
        self.assertEqual(len(source["points"]), 6)
        self.assertEqual(len(a["points"]), 5)
        self.assertEqual(survey.digest(a), survey.digest(b))
        self.assertEqual(survey.digest(a), survey.digest(dict(reversed(list(a.items())))))

    def test_reject_invalid_geometry_before_spawn(self):
        duplicate = [stream(), dict(stream(), name="tor")]
        with self.assertRaises(ValueError):
            survey.prepare(duplicate, [])
        with self.assertRaises(ValueError):
            survey.prepare([], [])
        for item in (dict(stream(), points=list(reversed(stream()["points"]))),
                     dict(stream(), points=[(0, 0, 1, 2, 1, 0), (0, 0, 0, 2, 1, 1)]),
                     dict(stream(), points=[(0, 0, 1, 2, 1, 0), (1, 0, 0, 2, 1, math.nan)]),
                     dict(stream(), style="Lake"), dict(stream(), dilation=-4.)):
            with self.assertRaises(ValueError):
                survey.prepare([item], [])
        for item in (dict(shore(), points=[(0, 0), (9, 4), (0, 6), (9, 0)]),
                     dict(shore(), points=[(0, 0), (5, 0), (5, 5), (2, 0), (0, 5)]),
                     dict(shore(), points=[(0, 0), (5, 0), (4, 0), (4, 5), (0, 5)]),
                     dict(shore(), points=[(0, 0), (1, 0), (2, 0)]),
                     dict(shore(), depth=0.)):
            with self.assertRaises(ValueError):
                survey.prepare([], [item])
        with self.assertRaises(ValueError):
            survey.prepare([stream()], [], falls=[dict(name="Mist", lip=(0, 0, 1), pool=(2, 0, 2), width=4)])

    def test_spline_has_no_uphill_reaches(self):
        p = stream()["points"]
        tangents = [survey.river_tangent(p, i) for i in range(len(p))]
        self.assertTrue(all(math.hypot(*v[:2]) > 1 for v in tangents))
        prev = p[0][2]
        for i, (a, b) in enumerate(zip(p, p[1:])):
            for step in range(1, 101):
                t = step / 100
                z = ((2*t-3)*t*t+1)*a[2] + t*(1-t)**2*tangents[i][2]
                z += (3-2*t)*t*t*b[2] + t*t*(t-1)*tangents[i+1][2]
                self.assertLessEqual(z, prev + 1.e-10)
                prev = z

    def test_zone_has_gutter_and_power_of_two_targets(self):
        plan = survey.zone_plan(survey.prepare([stream()], [shore()]))
        for i in range(2):
            self.assertGreaterEqual(plan["resolution"][i], 512)
            self.assertLessEqual(plan["resolution"][i], 4096)
            self.assertEqual(plan["resolution"][i] & (plan["resolution"][i]-1), 0)
            for point in stream()["points"]:
                margin = plan["extent"][i] * .5 - abs(point[i] - plan["location"][i]) - point[3] * .5
                self.assertGreaterEqual(margin, 43.9)


class FieldTests(unittest.TestCase):
    def test_channel_velocity_terminal_caps_and_inlet(self):
        samples = [(0., 0., 8., 3., 1., .7), (0., 10., 6., 4., 2., 1.7),
                   (0., 22., 6., 6., .6, 2.)]
        water = field.HydroField({"Creek": samples}, {"Lagoon": (6., [(-7., 13.), (8., 13.), (1., 40.)])})
        c = water.channel(1., 5.)
        self.assertEqual((c.name, c.stage, c.width, c.depth, c.speed, c.bank),
                         ("Creek", 7., 7., 1.2, 1.5, -2.5))
        self.assertAlmostEqual(math.hypot(*c.velocity), c.speed)
        self.assertLess(c.velocity[2], 0.)
        self.assertIsNone(water.channel(6., 5.))
        self.assertIsNone(water.channel(0., -.2))
        self.assertIsNone(water.channel(0., 23.))
        self.assertGreater(water.channel(0., 20.).velocity[1], 0.)
        self.assertLess(water(0., 23.)[0], 0.)

    def test_decoded_gpu_heights_and_connected_holes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Zone.csv"
            path.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                            "4,3,-200,-100,200,200,0,1000,-1000\n", encoding="utf-8")
            def sample(k):
                b = 0. if k in (3, 5, 6, 9) else .5
                return check_waterinfo.WaterInfo.pixel.pack(.44, .68, b, .5)

            path.with_suffix(".rgba16f").write_bytes(b"".join(sample(k) for k in range(12)))
            captured = check_waterinfo.WaterInfo(path)
            self.assertEqual(captured.at(0, 0)[2:4], (5., 0.))
            self.assertEqual(captured.world(1, 1), (-.5, .5))
            self.assertEqual(captured.at(1, 1)[2], -2.56)
            result = check_waterinfo.inspect(captured, lambda x, y: (-5., 5.), step=1)
            self.assertEqual(result["totals"]["missing"], 4)
            self.assertEqual([x["samples"] for x in result["largest"]["missing"]], [3, 1])
            sample = check_waterinfo.transect(captured, lambda x, y: (-5., 5.), -1.5, .5, 1.5, .5)
            self.assertEqual((sample["texels"], sample["wet"], sample["missing"]), (4, 2, 2))
            self.assertEqual(sample["maximum_depth_m"], 5.)
            self.assertEqual(sample["steepest_step_m"], 0.)
            with self.assertRaises(ValueError):
                check_waterinfo.transect(captured, lambda x, y: (-5., 5.), 0., 0., 0., 0.)

    def test_gpu_downstream_speed_still_overlap_and_reverse(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Zone.csv"
            path.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                            "5,1,-250,-50,250,50,0,1000,-1000\n", encoding="utf-8")
            values = [(.625, .5), (.375, .5), (0., 0.), (.5, .5), (.5, .5)]
            path.with_suffix(".rgba16f").write_bytes(
                b"".join(check_waterinfo.WaterInfo.pixel.pack(u, v, .5, .5) for u, v in values))
            lake = {"Bay": (5., [(1.6, -1.), (3., -1.), (3., 1.), (1.6, 1.)])}
            survey_field = field.HydroField({"Ford": [(x, 0., 5., .3, 1., 1.) for x in range(-2, 3)]}, lake)
            grid = check_waterinfo.WaterInfo(path, max_flow=4.)
            self.assertEqual(grid.probe(-2., 0., survey_field)["velocity_xy_m_s"], [1., 0.])
            self.assertEqual(grid.probe(2., 0., survey_field)["velocity_xy_m_s"], [0., 0.])
            self.assertIsNone(grid.probe(0., 0., survey_field)["velocity_xy_m_s"])
            flow = check_waterinfo.channels(grid, survey_field)["reaches"]["Ford"]["flow"]
            self.assertEqual((flow["wet"], flow["moving"], flow["reversed"]), (5, 2, 1))
            self.assertEqual((flow["missing"], flow["still"], flow["still_in_lake_or_sea"]), (1, 2, 1))
            self.assertEqual(flow["direction_error_deg"]["maximum"], 180.)
            self.assertEqual(flow["speed_error_m_s"]["median"], 0.)
            self.assertEqual([p["index"] for p in flow["review"]], [1, 2, 3])
            with self.assertRaises(ValueError):
                check_waterinfo.WaterInfo(path, max_flow=0.)
            with self.assertRaises(ValueError):
                grid.velocity(float("nan"), .42)

    def test_open_gap_or_full_obstruction(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Zone.csv"
            path.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                            "3,3,-150,-150,150,150,0,1000,-1000\n", encoding="utf-8")
            def sample(k):
                # Centre rock in column 0, dry sill in column 1, missing flow data in column 2.
                a = .84 if k in (3, 1, 4, 7) else .5
                return check_waterinfo.WaterInfo.pixel.pack(.44, .68, 0. if k == 5 else .5, a)
            path.with_suffix(".rgba16f").write_bytes(b"".join(sample(k) for k in range(9)))
            captured = check_waterinfo.WaterInfo(path)
            river = field.HydroField({"Crossing": [(x, 0., 5., 1., 1., 1.) for x in (-1., 0., 1.)]}, {})
            result = check_waterinfo.channels(captured, river)["reaches"]["Crossing"]
            self.assertEqual((result["stations"], result["dry_centre"], result["no_centre_data"]), (3, 2, 1))
            self.assertEqual(result["blocked"], 1)
            self.assertFalse(result["wet_paths"][0]["connected"])
            self.assertEqual(result["shallowest"]["xy"], [0., 0.])
            last = check_waterinfo.channels(captured, river, (.5, -.5, 1.5, .5))["reaches"]["Crossing"]
            self.assertEqual((last["stations"], last["blocked"]), (1, 0))
            with self.assertRaises(ValueError):
                check_waterinfo.channels(captured, river, columns=4)
            with self.assertRaises(ValueError):
                check_waterinfo.channels(captured, river, minimum=float("nan"))

    def test_depth_path_rejects_corner_only_contact(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Zone.csv"
            path.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                            "5,3,-250,-150,250,150,0,1000,-1000\n", encoding="utf-8")
            river = field.HydroField({"Creek": [(x, 0., 5., 1., 1., 1.) for x in range(-2, 3)]}, {})
            def sample(pixels):
                path.with_suffix(".rgba16f").write_bytes(b"".join(
                    check_waterinfo.WaterInfo.pixel.pack(.56, .5, .5, .5 if k in pixels else .84)
                    for k in range(15)))
                grid = check_waterinfo.WaterInfo(path)
                return check_waterinfo.channels(grid, river, clearance=True)["reaches"]["Creek"]

            corner = {5, 6, 2, 8, 9}
            isolated = sample(corner)
            self.assertEqual(isolated["blocked"], 0)
            self.assertFalse(isolated["wet_paths"][0]["connected"])
            self.assertEqual(isolated["wet_paths"][0]["reached_pixels"], 2)
            self.assertIsNone(isolated["wet_paths"][0]["bottleneck"])
            self.assertLess(isolated["wet_paths"][0]["below_minimum"]["depth_m"],0.)
            open_path = sample(corner | {1, 3})["wet_paths"][0]
            self.assertTrue(open_path["connected"])
            self.assertEqual(open_path["reached_pixels"], 7)
            self.assertAlmostEqual(open_path["bottleneck"]["depth_m"],5.)
            self.assertNotIn("below_minimum",open_path)

    def test_strict_minimum_distinguishes_a_thin_sheet_from_missing_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Sill.csv"
            path.write_text("width,height,xmin_cm,ymin_cm,xmax_cm,ymax_cm,stage_min_cm,stage_max_cm,ground_min_cm\n"
                            "5,3,-250,-150,250,150,0,1000,-1000\n", encoding="utf-8")
            rows = [(x,0.,5.,1.,1.,1.) for x in range(-2,3)]
            for stage in (.5,0.):
                path.with_suffix(".rgba16f").write_bytes(b"".join(
                    check_waterinfo.WaterInfo.pixel.pack(.56,.5,stage,.7475) if i%5==2 else
                    check_waterinfo.WaterInfo.pixel.pack(.56,.5,.5,.5) for i in range(15)))
                grid = check_waterinfo.WaterInfo(path)
                result = check_waterinfo.wet_path(grid,rows,0,4,.08,clearance=True)
                self.assertFalse(result["connected"])
                self.assertIsNone(result["bottleneck"])
                if stage:
                    self.assertAlmostEqual(result["below_minimum"]["depth_m"],.05,delta=.005)
                    self.assertEqual(result["below_minimum"]["xy"][0],0.)
                    self.assertTrue(check_waterinfo.wet_path(grid,rows,0,4,0.)["connected"])
                else:
                    self.assertIsNone(result["below_minimum"])

    def test_wet_path_selects_deeper_detour_around_a_shallow_sill(self):
        # A shallow central bar is bypassed by a deeper opening in row 0.
        # A second sill downstream is shared by every possible route.
        class Profile:
            bed = (2., .55, 1.8, .65, .78, 4., .1, 2., .7, 3.)
            def at(self,x,y):
                return 0.,0.,6.,6.-self.bed[5*y+x],1.
            def world(self,x,y):
                return x,y
        mask = bytearray([0]*7+[0,1,1,1,1,1,0]*2+[0]*7)
        grid = Profile()
        def find():
            return check_waterinfo.bottleneck(grid,mask,7,0,0,(15,),(19,))
        self.assertAlmostEqual(find()["depth_m"],.55)
        self.assertEqual(find()["xy"],(1,0))
        grid.bed = (2.,1.4,1.8,.65,.78,4.,.1,2.,.7,3.)
        self.assertAlmostEqual(find()["depth_m"],.7)
        self.assertEqual(find()["xy"],(3,1))
        for k in (9,16):
            mask[k] = 0
        self.assertIsNone(find())

    def test_portable_field(self):
        source = raster(band=33., cell=5.)
        with tempfile.TemporaryDirectory() as root:
            path = source.dump(Path(root) / "survey" / "test.json")
            copy = field.HydroField.load(path)
            self.assertIsNone(copy.changed_bounds(source))
            self.assertEqual(copy.cell, source.cell)
            for point in ((4., -25.), (-3., 1.), (11., 4.), (22., 14.), (108., -29.)):
                self.assertEqual(copy(*point), source(*point))
            small = field.HydroField.load(path, band=16.)
            self.assertEqual(small(800., 91.)[0], 16.)

    def test_wet_dry_and_edit(self):
        a, b = raster(), raster(16.)
        self.assertEqual(a(4., -29.), (-4., 11.6))
        self.assertGreater(b(4., -29.)[0], 0.)
        self.assertEqual(a(0., 4.), b(0., 4.))
        self.assertLess(a(0., 4.)[0], 0.)
        self.assertEqual(a(1000., 1000.), (56., 11.55))
        self.assertIsNone(a.changed_bounds(raster()))
        self.assertEqual(a.changed_bounds(b, margin=2.), (-14., -50., 26., -11.25))

    def test_sparse_index_matches_full_edge_search(self):
        rng = random.Random(391)
        for band, cell in ((14., 3.), (20., 12.), (75., 5.)):
            f = raster(band=band, cell=cell)
            points = f.stations["rivers"]["Tor"]
            lake_level, bank = f.stations["lakes"]["Lake"]
            for _ in range(4000):
                x, y = rng.uniform(-75., 75.), rng.uniform(-90., 44.)

                def along(a, b):
                    u, v = b[0]-a[0], b[1]-a[1]
                    return max(0., min(1., ((x-a[0])*u + (y-a[1])*v) / (u*u+v*v)))

                def nearest(a, b, t):
                    return math.hypot(x-a[0]-(b[0]-a[0])*t, y-a[1]-(b[1]-a[1])*t)

                depth, stage = band, lake_level
                for a, b in zip(points, points[1:]):
                    t = along(a, b)
                    d = nearest(a, b, t) - (a[3] + t * (b[3] - a[3]))
                    if d < depth:
                        depth, stage = d, a[2] + (b[2] - a[2]) * t
                shore_d = band
                crossings = 0
                for a, b in zip(bank, bank[1:] + bank[:1]):
                    shore_d = min(shore_d, nearest(a, b, along(a, b)))
                    if (a[1] <= y < b[1]) or (b[1] <= y < a[1]):
                        crossings += x < a[0] + (b[0]-a[0])*(y-a[1])/(b[1]-a[1])
                if crossings % 2:
                    shore_d = -shore_d
                if shore_d < depth:
                    depth, stage = shore_d, lake_level
                actual = f(x, y)
                self.assertAlmostEqual(actual[0], depth)
                self.assertAlmostEqual(actual[1], stage)


if __name__ == "__main__":
    unittest.main()
