"""Offline checks for projected jet profiles and Custom expression syntax.

Run with ordinary Python. Set VALE_DXC to an installed Shader Model 6.6
compiler for an additional syntax check. Unreal material and gameplay checks
still need an editor game run.
"""

import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Water import spill, suspension, water_shaders as shader

FALLS = (spill.Fall(4., 13., 6.), spill.Fall(round(math.hypot(5., .5), 3), 16.3, 6.15))


class SpillTests(unittest.TestCase):
    def test_wave_front_keeps_the_impact_grid_and_opacity_band(self):
        self.assertIn(shader.PRESSURE_FRONT, shader.MOTION)
        self.assertIn(shader.PRESSURE_FRONT, shader.FALL)
        self.assertNotIn("Texture2DSample", shader.PRESSURE_FRONT)
        nx, ny = spill.IMPACT_GRID
        self.assertEqual(nx*ny*2, 4392)
        for fall in FALLS:
            for i in range(nx+1):
                last = -math.inf
                for j in range(ny+1):
                    (x, y, z), n, (u, v), (a, _, _) = fall.impact(i/nx, j/ny)
                    self.assertAlmostEqual(x, fall.throw*.96+v+24.)
                    self.assertAlmostEqual(y, u)
                    self.assertTrue(-31. < v < -15.)
                    self.assertGreater(v, last)
                    last = v
                    self.assertTrue(-.007 < z+fall.drop < .109)
                    self.assertEqual(n, (0.,0.,1.))
                    self.assertTrue(0. <= a <= 1.)
                    if i in (0, nx) or j in (0, ny):
                        self.assertEqual(a, 0.)

    def test_pressure_projection_tracks_bearing_and_detects_a_dry_cell(self):
        from Water.check_suspension import prove_pressure

        class Profile:
            dry = None
            plane = 7.
            def texel(self, x, y):
                return round(x*5.), round(y*5.)

            def at(self, x, y):
                return .5, .61, self.plane, 7.24 if (x,y) == self.dry else 5., 1.

        profile = Profile()
        for q in (0., .84, 1.57, 2.78, 4.712):
            s, c = math.sin(q), math.cos(q)
            spec = dict(name="Test fall", lip=(0., 0., 20.), pool=(c*4., s*4., 7.), width=6.)
            baseline = prove_pressure(spec, profile)
            self.assertGreater(baseline["wet_texels"], 200)
            self.assertAlmostEqual(baseline["min_low_water_m"], 2.+suspension.LOW)
            profile.dry = profile.texel(c*6., s*6.)
            self.assertRaises(ValueError, prove_pressure, spec, profile)
            profile.dry = None
            profile.plane = 7.21
            self.assertRaises(ValueError, prove_pressure, spec, profile)
            self.assertEqual(prove_pressure(spec, profile, .21), baseline)
            profile.plane = 7.

    def test_plunge_trains_are_finite_local_and_leave_original_geometry_alone(self):
        from Water import survey
        spec = dict(lip=(149., -18., 28.1), pool=(144., -17.5, 11.8), width=6.15)
        old = spill.Fall.from_site(spec)
        new = spill.Fall.from_site(dict(spec, entrainment=True))
        self.assertEqual(old.parameters(), (5.025, 16.3, 6.15, 5049))
        self.assertNotEqual(survey.digest(new.parameters()), survey.digest(old.parameters()))
        with self.assertRaises(ValueError):
            spill.Fall.from_site(dict(spec, entrainment="False"))

        def drops(fall):
            rows = []
            def quad(nx, ny, sample):
                self.assertEqual((nx, ny), (1, 1))
                rows.append((sample(.5, .5), sample(.5, 1.)[0]))
            fall.air(quad)
            return rows
        before, after = drops(old), drops(new)
        self.assertEqual(after[:len(before)], before)
        self.assertEqual(after, drops(new))
        extra = after[len(before):]
        self.assertTrue(88 <= len(extra) <= 136)
        self.assertEqual(len(set(extra)),len(extra))
        for ((x,y,z), n, uv, color), top in extra:
            self.assertLess(abs(x-new.throw), new.throw*.25)
            self.assertLess(abs(y), new.width*.31)
            self.assertGreater(n[0], .7)
            self.assertAlmostEqual(math.hypot(*n), 1.)
            self.assertTrue(all(0. <= q <= 1. for q in color))
            self.assertLess(top[2]-z, .015)
            self.assertLess(top[2]+.14+.135*math.floor(uv[0]*.5), -new.drop-.10)

    def test_rain_contact_bounds_and_recession(self):
        from Water.check_rain import measure

        def row(rain=.84, contacts=365, active=216, crowns=71, waves=0):
            return (f"ValeWater rain eye_cm=525.0,-1880.0,729.0 amount={rain} attempts=642 sheltered=8 "
                    f"contacts={contacts} active={active} crowns={crowns} waves={waves} "
                    f"farthest_cm=1960.1 samples=24 p50_us=88.80 p95_us=164.23\n")

        rain = row(waves=51) + row()
        dry = row(0., 0, 0, 0)
        self.assertEqual(measure(rain+dry, True)["findings"], [])
        self.assertTrue(measure(dry+rain, True)["findings"])
        self.assertTrue(measure(rain+dry, False)["findings"])
        for invalid in (row(crowns=129), row(waves=217), row(contacts=642), row(active=385),
                        row().replace("1960.1", "2501.0"), row().replace("samples=24", "samples=10")):
            self.assertTrue(measure(rain+invalid+dry, True)["findings"])

    def test_apron_separates_dilated_rock_caps_from_pool(self):
        from Water.check_suspension import check_apron
        spec = dict(lip=(0., 0., 20.), pool=(0., 4., 7.), width=6.)

        class Profile:
            cover = (7., 13.64)

            def texel(self, x, y):
                return round(x*4), round(y*4)

            def world(self, x, y):
                return x/4., y/4.

            def at(self, x, y):
                if (x, y) in ((0, 4), (0, 10)):
                    return .5, .61, self.cover[0]+.2, self.cover[1]+.2, 1.
                return .5, .61, 7.2, 2., 1.

        capture = Profile()
        self.assertEqual(check_apron(spec, capture, .2)["elevated_dilation"], 0)
        capture.cover = (13., 13.64)
        problem = check_apron(spec, capture, .2)
        self.assertEqual(problem["elevated_dilation"], 1)
        self.assertEqual(problem["highest_xy"], [0., 2.5])
        self.assertEqual(problem["highest_above_pool_m"], 6.)
        capture.cover = (4., 4.64)
        problem = check_apron(spec, capture, .2)
        self.assertEqual(problem["elevated_dilation"], 0)
        self.assertEqual(problem["submerged_dilation"], 2)
        self.assertEqual(problem["lowest_below_pool_m"], 3.)
        capture.cover = (4., 8.6)
        self.assertEqual(check_apron(spec, capture, .2)["submerged_dilation"], 0)

    def test_links_use_the_real_upstream_and_receiving_levels(self):
        from Water.check_suspension import check_links
        spec = dict(lip=(0., 0., 20.), pool=(0., 4., 7.), width=6.)

        class Profile:
            bed = 18.
            outlet = 7.

            def texel(self, x, y):
                return x, y

            def at(self, x, y):
                # The readback is 20 cm high and the channel faces +Y.
                if y < 1.:
                    return .5, .61, 20.2, self.bed, 1.
                return .5, .61, self.outlet+.2, 4., 1.

        scene = Profile()
        runs = check_links(spec, scene, .2)
        self.assertEqual([r["stage_m"] for r in runs], [suspension.LOW, 0., suspension.HIGH])
        for r in runs:
            self.assertEqual(r["feeds"], [19]*5)
            self.assertEqual(r["unfed"], [])
        scene.bed = 19.91
        low, nominal, high = check_links(spec, scene, .2)
        self.assertEqual(low["linked"], 0)
        self.assertGreater(nominal["linked"], 0)
        self.assertGreater(high["linked"], 0)
        scene.outlet = 6.
        high = check_links(spec, scene, .2)[-1]
        self.assertEqual(high["linked"], 0)
        self.assertGreater(high["misses"], 0)

    def test_dimensions_and_determinism(self):
        for value in (0., -1., math.inf, math.nan):
            for axis in range(3):
                dims = [3., 12., 5.]
                dims[axis] = value
                with self.assertRaises(ValueError):
                    spill.Fall(*dims)
        jets = list(spill.jets(5049))
        self.assertEqual(list(spill.jets(5049)), jets)
        self.assertNotEqual(list(spill.jets(391)), jets)
        self.assertGreater(sum(item.fine for item in jets), len(spill.FEEDS))

    def test_ballistics_and_normal_direction(self):
        for fall in (*FALLS, spill.Fall(.2, 1.65, 1.2), spill.Fall(8., 26., 14.)):
            for jet in spill.jets(fall.seed):
                for s in (0., .3, .7, 1.):
                    p0 = fall.vertex(jet, s, 0.)[0]
                    self.assertLessEqual(abs(p0[2]), .0361)
                    for t in (fall.lead, 0., .25*fall.flight, .82*fall.flight, fall.flight):
                        p, n, uv, c = fall.vertex(jet, s, t)
                        self.assertAlmostEqual(p0[2] - p[2], 4.905*max(t, 0.)**2)
                        self.assertAlmostEqual(math.hypot(*n), 1.)
                        self.assertAlmostEqual(uv[1], t+.18*jet.phase)
                        self.assertTrue(all(0. <= v <= 1. for v in c))
                        self.assertTrue(all(math.isfinite(v) for v in p+n+uv))
                        self.assertGreater(n[2], 0.)
                        if t == fall.lead or s in (0., 1.):
                            self.assertEqual(c[0], 0.)

    def test_gaps_open_and_streams_merge_again(self):
        for fall in FALLS:
            def limits(fraction):
                t = math.sqrt(fraction)*fall.flight
                edges = [(fall.vertex(j, .075, t)[0][1], fall.vertex(j, .925, t)[0][1])
                         for j in spill.FEEDS]
                return [q[0]-p[1] for p, q in zip(edges, edges[1:])]

            self.assertLess(max(limits(0.)), .06*fall.width)
            # At 5 pixels per metre the two largest openings remain distinct.
            half = sorted(limits(.5))
            self.assertGreater(half[-1], 1.25)
            self.assertGreater(half[-2], .84)
            self.assertLess(min(limits(.93)), -.10)

    def test_submerged_sheet_dissolves_before_any_terminal_edge(self):
        for fall in FALLS:
            def sheet(cols, rows, point):
                for i in range(1, cols):
                    tail = [point(i/cols, j/rows) for j in range(rows-4, rows+1)]
                    alphas = [q[3][0] for q in tail]
                    self.assertAlmostEqual(tail[0][0][2], -fall.drop, delta=.0361)
                    self.assertGreater(alphas[0], alphas[1])
                    self.assertGreater(alphas[1], 0.)
                    self.assertEqual(alphas[-1], 0.)
                    self.assertEqual(alphas, sorted(alphas, reverse=True))
            fall.sheets(sheet)

    def test_sheet_resolution_and_bubble_depth(self):
        for fall in FALLS:
            vertices = triangles = bubbles = 0

            def sheet(cols, rows, point):
                nonlocal vertices, triangles
                vertices += (cols+1)*(rows+1)
                triangles += 2*cols*rows
                for j in range(rows+1):
                    last = -math.inf
                    for i in range(cols+1):
                        pos, _, uv, _ = point(i/cols, j/rows)
                        self.assertGreater(pos[1], last)
                        self.assertGreater(uv[1], -15.)
                        last = pos[1]

            def air(cols, rows, point):
                nonlocal bubbles
                self.assertEqual((cols, rows), (1, 1))
                bubbles += 1
                for u, v in ((0., 0.), (0., 1.), (1., 1.), (1., 0.)):
                    pos, n, uv, colour = point(u, v)
                    self.assertLess(uv[1], -63.)
                    band = math.floor(uv[0]*.5)
                    self.assertEqual(uv[0] - 2*band, u)
                    self.assertAlmostEqual(math.hypot(*n), 1.)
                    self.assertTrue(all(0. <= c <= 1. for c in colour))
                    # The pixel shader reaches zero visibility before age 1.
                    self.assertLess(pos[2]+.99*(.14+.135*band), -fall.drop)

            fall.sheets(sheet)
            fall.air(air)
            self.assertGreater(bubbles, 120)
            self.assertLess(vertices, 10000)
            self.assertLess(triangles, 18000)


class DetritusTests(unittest.TestCase):
    def test_enlarged_corner_excursions_stay_in_authoring_sweep(self):
        for largest, gain in ((4, 1.92), (7, 1.52)):
            diagonal = math.sqrt(2.)*(.32+.15*largest)*gain
            self.assertLess(math.hypot(9.3+2.2, 5.4+1.4)+diagonal, 100.*suspension.SIDE)
            self.assertLess(3.2+1.4+diagonal, 100.*suspension.RISE)

    class Pool:
        def __call__(self, x, y):
            return -9., 7.

        def channel(self, x, y):
            return None

    def test_reopened_and_runtime_mesh_identity(self):
        from Water import check_suspension, survey
        import basin
        placements, saved, shots = {}, {}, {}
        for label, site in zip(("Silt_Packway", "Silt_Fen"), suspension.sites()):
            class Survey(self.Pool):
                def __call__(self, x, y):
                    return -10., site.origin[2]
            points, report = suspension.plan(site, Survey(), lambda x, y: -4.)
            placements[site.name] = report
            mesh = "SM_Silt_" + site.name + "_" + report["sha"]
            shots[label] = dict(mesh=mesh)
            saved[site.name] = dict(report, mesh=mesh, triangles=2*len(points))
        spec = basin.hydrology()["falls"][0]
        params = spill.Fall.from_site(spec).parameters()
        shots["Silt_Air"] = dict(mesh="SM_Cascade_" + survey.digest(params))
        check_suspension.compare_placements(placements, saved, shots)
        other = dict(spec, entrainment=not spec.get("entrainment",False))
        with self.assertRaises(ValueError):
            check_suspension.compare_placements(placements, saved, shots, spec=other)
        for label in shots:
            with self.assertRaises(ValueError):
                check_suspension.compare_placements(placements, saved, dict(shots, **{label: {"mesh": "old"}}))
        saved["Packway"]["fibres"] += 1
        with self.assertRaises(ValueError):
            check_suspension.compare_placements(placements, saved)

    def test_saturated_ground_and_dry_rejection(self):
        area = suspension.Pocket("Backwater", (6., 5., 7.), 60., (2., 1.), (.4, .9), 34, 3)
        p, a = suspension.plan(area, self.Pool(), lambda x, y: 5.3)
        self.assertEqual(len(p), a["count"])
        self.assertEqual((p, a), suspension.plan(area, self.Pool(), lambda x, y: 5.3))
        self.assertGreater(a["min_bed_m"], .18)
        self.assertGreater(a["min_surface_m"], .10)
        with self.assertRaises(ValueError):
            suspension.plan(area, self.Pool(), lambda x, y: 6.7)
        with self.assertRaises(ValueError):
            suspension.Pocket("Dry", (6., 5., 7.), 60., (2., 1.), (.12, .9), 34, 3)
        moving = self.Pool()
        moving.channel = lambda x, y: ("Current", 1.)
        with self.assertRaises(ValueError):
            suspension.plan(area, moving, lambda x, y: 2.)

    def test_vertex_packing_and_motion_bounds(self):
        max_radius = (.32+.15*7)*math.sqrt(2.)
        self.assertLess(math.hypot(9.3+2.2, 5.4+1.4)+max_radius, suspension.SIDE*100.)
        self.assertLess(3.2+1.4+max_radius, suspension.RISE*100.)
        for size in range(8):
            for kind in (0, 1):
                p = suspension.Fleck((1., 2., 3.), size, kind, (.17, .85, .3))
                for (x,y,z), (u,v) in p.vertices():
                    i, j = math.floor((u+.25)*.5), math.floor((v+.25)*.5)
                    self.assertEqual((i,j), (size,kind))
                    self.assertEqual(x, 1.)
                    self.assertAlmostEqual((y-2.)*100., (2*(u-2*i)-1)*(.32+.15*i))
                    self.assertAlmostEqual((z-3.)*100., (2*(v-2*j)-1)*(.32+.15*i))

    def test_both_pockets_clear_gauge_and_pack_bridge(self):
        arch, fen = suspension.sites()
        self.assertGreater(math.dist(arch.origin, fen.origin), 2.*suspension.CUTOFF)
        for site in (arch, fen):
            class Survey(self.Pool):
                def __call__(self, x, y):
                    return -10., site.origin[2]
            p, a = suspension.plan(site, Survey(), lambda x, y: -4.)
            self.assertEqual(len(p), site.count)
            self.assertGreater(a["fibres"], 12)
            if site.arch:
                self.assertGreater(a["within_arch"], 40)
                self.assertGreater(suspension.check_masonry(site, p)["min_masonry_m"], .08)


DXC = os.getenv("VALE_DXC") or shutil.which("dxc")


@unittest.skipUnless(DXC, "Supply the path to dxc in VALE_DXC to check shader syntax")
class ShaderTests(unittest.TestCase):
    def test_custom_material_syntax(self):
        header = """Texture2D Foam:register(t0);
SamplerState FoamSampler:register(s0);
Texture2D Atlas:register(t1);
SamplerState AtlasSampler:register(s1);
cbuffer Values:register(b0) { float Time; };
#define Texture2DSample(T,S,UV) T.Sample(S,UV)
#define Texture2DSampleLevel(T,S,UV,L) T.SampleLevel(S,UV,L)
"""
        shader_inputs = (
            ("Riffle", shader.RIFFLE, "float2 UV,float3 C,float Clock,float Depth", 4,
             "uv.xy,c.rgb,Time,p.z"),
            ("Swell", shader.SWELL, "float2 UV,float3 C,float Clock", 3, "uv.xy,c.rgb,Time"),
            ("Wake", shader.WAKE, "float3 P,float4 C,float2 Velocity,float Clock", 4,
             "p.xyz,c,uv.xy,Time"),
            ("Fall", shader.FALL, "float2 UV,float3 C,float Clock,float Depth", 4,
             "uv.xy,c.rgb,Time,p.z"),
            ("Glow", shader.GLOW, "float3 Tint,float2 UV", 3, "c.rgb,uv.xy"),
            ("SourceGlow", shader.SOURCE_GLOW, "float3 Tint,float2 UV,float4 C", 3, "c.rgb,uv.xy,c"),
            ("Motion", shader.MOTION, "float2 UV,float3 C,float Clock,float3 N", 3,
             "uv.xy,c.rgb,Time,p.xyz"),
            ("WetUV", shader.WET_UV, "float3 Pos", 2, "p.xyz"),
            ("Level", shader.LEVEL, "float3 Pos,float3 Anchor,float3 Grade,float Bias", 1,
             "p.xyz,uv.xyz,c.rgb,Time"),
            ("Sun", shader.CAUSTICS, "float3 Pos,float3 Anchor,float3 Grade,float Depth,float3 Current,"
             "float2 UV,float Frame,float3 Layout", 1, "p.xyz,uv.xyz,c.rgb,p.w,c.bgr,uv.xy,Time,p.wzy"),
            ("Wet", shader.WET, "float3 Pos,float3 Origin,float3 Grade,float Width,float3 Bed", 4,
             "p.xyz,c.rgb,uv.xyz,c.w,p.xyz"),
            ("Drift", shader.DRIFT, "float2 UV,float3 C,float3 Eye,float3 Stage,float3 P,float3 N,float Clock",
             3, "uv.xy,c.rgb,uv.xyz,p.zyx,p.xyz,c.zyx,Time"),
            ("Sediment", shader.SEDIMENT, "float2 UV,float3 C,float3 Eye,float3 Stage,float Depth",
             4, "uv.xy,c.rgb,uv.xyz,p.zyx,p.z"),
            ("Breath", shader.BREATH, "float2 UV,float4 C,float Depth", 4, "uv.xy,c,p.z"),
            ("Rain", shader.RAIN, "float2 UV,float4 C,float Depth,float3 Sight", 4, "uv.xy,c,p.z,p.xyz"),
            ("Plume", shader.PLUME,
             "float3 P,float3 Eye,float3 Pool,float Depth,float Scene,float4 C,float Clock", 4,
             "p.xyz,p.wyz,uv.xyz,p.z,uv.w,c,Time"),
        )
        with tempfile.TemporaryDirectory() as work:
            for name, body, args, size, call in shader_inputs:
                with self.subTest(name=name):
                    vertex = name in ("Motion", "Drift", "Swell")
                    stage, target = ("vs", "SV_Position") if vertex else ("ps", "SV_Target")
                    expand = {1: ",0.,0.,1.", 2: ",0.,1.", 3: ",1.", 4: ""}[size]
                    text = header + f"float{size} effect({args}){{\n{body}\n}}\n"
                    text += f"float4 main(float4 p:TEXCOORD0,float4 c:COLOR0,float4 uv:TEXCOORD1):{target}"
                    text += f"{{return float4(effect({call}){expand});}}\n"
                    path = Path(work)/(name + ".hlsl")
                    path.write_text(text, encoding="utf-8")
                    result = subprocess.run([DXC, "-E", "main", "-T", stage+"_6_6", "-WX", "-HV", "2021",
                                             "-Fo", str(path.with_suffix(".dxil")), str(path)],
                                            text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
