"""Offline tests for the surveyed stone coatings, including SM6 syntax."""

import os
from pathlib import Path
from random import Random
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Water import deposits as d


def ground(x, y):
    return -2.+.013*x-.017*y


def sample(survey, x, y):
    a, b = ((v-q)*d.SIDE/d.METRES for v, q in zip((x, y), survey.origin))
    i, j = int(a), int(b)
    if not (0 <= i < d.SIDE-1 and 0 <= j < d.SIDE-1):
        raise ValueError(f"{x} {y} falls outside {survey.origin}")
    u, v = a-i, b-j
    def value(index):
        offset = 4*index
        blue, green, red, alpha = survey.data[offset:offset+4]
        return (red*256+green)*32./65535.+survey.origin[2]-16.
    k = i+d.SIDE*j
    return ((1.-v)*((1.-u)*value(k)+u*value(k+1))+
            v*((1.-u)*value(k+d.SIDE)+u*value(k+d.SIDE+1)))


class DepositTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = d.atlas(ground)

    def test_linear_bed_projection_wrap_and_precision(self):
        product = self.atlas.tga()
        self.assertEqual(len(product), d.SIDE*d.SIDE*4+18)
        self.assertEqual(product[16:18], bytes((32, 40)))
        self.assertEqual(product[18:], self.atlas.data)
        rng = Random(555)
        for _ in range(3300):
            x, y = (q+rng.uniform(1., d.METRES-1.) for q in self.atlas.origin[:2])
            self.assertLessEqual(abs(sample(self.atlas, x, y)-ground(x, y)), 16./65535.+1.e-8)
        self.assertRaises(ValueError, sample, self.atlas, 0., 0.)

    def test_local_bed_revision_preserves_colonies(self):
        def raised(x, y):
            return ground(x, y)+(.27 if abs(x+202.) < 2. and abs(y+12.) < 2. else 0.)
        self.assertEqual(self.atlas.tag, d.atlas(ground).tag)
        moved = d.atlas(raised)
        self.assertNotEqual(self.atlas.tag, moved.tag)
        self.assertAlmostEqual(sample(moved, -202., -12.)-sample(self.atlas, -202., -12.), .27, delta=.0005)
        self.assertEqual(sample(moved, -210., -12.), sample(self.atlas, -210., -12.))
        for channel in (0, 3):
            self.assertEqual(self.atlas.data[channel::4], moved.data[channel::4])

    def test_microstructure_is_sparse_tileable_and_band_limited(self):
        noise = d._noise(Random(51), 5)
        for x, y in ((-2.21, .463), (.981, -3.2), (.1, 0.), (0., .54)):
            self.assertAlmostEqual(noise(x, y), noise(x-12., y+5.))
        dust = self.atlas.data[3::4]
        self.assertTrue(.012 < sum(k > 191 for k in dust)/len(dust) < .09)
        islands = self.atlas.data[::4]
        self.assertTrue(.11 < sum(k > 163 for k in islands)/len(islands) < .42)

    def test_derivatives_invalidate_only_when_their_inputs_change(self):
        slate = b"original gneiss"
        def source(path):
            return slate if path.stem.endswith("_Gneiss") else b"original rock"
        with patch.object(Path, "read_bytes", source):
            first = d.finishes(self.atlas)
            self.assertEqual(first, d.finishes(self.atlas))
            slate = b"revised gneiss"
            second = d.finishes(self.atlas)
            self.assertEqual(first["Rock"], second["Rock"])
            self.assertNotEqual(first["Gneiss"], second["Gneiss"])
            with patch.object(d, "FILM", d.FILM+"\n"):
                third = d.finishes(self.atlas)
            self.assertTrue(all(second[k] != third[k] for k in second))

    def test_dry_toll_stones_metal_timber_and_trees_are_controls(self):
        import oldspan
        import presshouse
        t = SimpleNamespace(ground=lambda x, y: -3.42)
        kits = {**oldspan.design().meshes, **presshouse.design().meshes}
        rows = list(d.placements(t))
        self.assertEqual(len(rows), len({row[0] for row in rows}))
        names = {name for _, name, *_ in rows}
        self.assertTrue(d.TARGETS <= names)
        self.assertTrue({"Pack_Vow", "Perry_Ladder", "Perry_Bole0"} <= names-d.TARGETS)
        self.assertEqual(set(d.SOURCES), {"Gneiss", "Rock"})
        self.assertTrue(all({"gneiss", "rock"} & set(kits[k].sections) for k in d.TARGETS))
        for _, name, (x, y, _), *_ in rows:
            if name in d.TARGETS:
                self.assertAlmostEqual(sample(self.atlas, x, y), ground(x, y), delta=.00025)

    def test_three_samples_and_unchanged_colour_above_high_water(self):
        self.assertEqual(d.FILM.count("Texture2DSample"), 3)
        self.assertEqual(d.FILM.count("Texture2DSampleLevel"), 1)
        self.assertIn("lerp(Stone.rgb,worn,soak)", d.FILM)
        self.assertIn("lerp(Rough,gloss,soak)", d.FILM)
        self.assertNotIn("Time", d.FILM)

    @unittest.skipUnless(os.getenv("VALE_DXC") or shutil.which("dxc"), "Supply VALE_DXC for SM6")
    def test_material_syntax(self):
        source = """
Texture2D Reef:register(t0);
SamplerState ReefSampler:register(s0);
#define Texture2DSample(T,S,UV) T.Sample(S,UV)
#define Texture2DSampleLevel(T,S,UV,L) T.SampleLevel(S,UV,L)
cbuffer Scalars {float Span, Side; float3 Survey,Gauge;};
float4 main(float3 World:TEXCOORD0,float3 Normal:NORMAL,float3 Stone:COLOR0,float Rough:TEXCOORD1):SV_Target {
"""+d.FILM+"}"
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"deposits.hlsl"
            path.write_text(source)
            result = subprocess.run([os.getenv("VALE_DXC") or shutil.which("dxc"),
                "-E", "main", "-T", "ps_6_6", "-WX", "-HV", "2021",
                "-Fo", str(path.with_suffix(".dxil")), str(path)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
