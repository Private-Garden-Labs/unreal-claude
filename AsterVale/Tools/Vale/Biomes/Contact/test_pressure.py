"""Exercise the contact profile on actual authoring meshes in ordinary Python."""
from math import hypot, isclose
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import regrowth, specimens, sward
from Biomes.Contact import pressure
from Biomes.Contact.probe import OFF, deflect, gate


class ContactTest(unittest.TestCase):
    def test_collection_layout(self):
        self.assertEqual(len(set(pressure.PARAMETERS)), 16)
        self.assertEqual(pressure.PARAMETERS[8:], tuple("Last"+k for k in pressure.NAMES))
        self.assertEqual(pressure.OFF, OFF)
        self.assertEqual(pressure.PRESSURE.count("rsqrt"), 1)
        for key in pressure.NAMES:
            self.assertIn(key, pressure.PRESSURE)
        path = (Path(__file__).resolve().parents[4]/"Plugins"/"RuralExplorer"/"Source"/
                "RuralExplorer"/"Private"/"ValeMeadow.cpp")
        runtime = path.read_text(encoding="utf-8-sig")
        self.assertIn('"'+pressure.COLLECTION+'"', runtime)
        channels = runtime.partition("static const FName Keys[Slots]")[2].partition("auto* Targets")[0]
        self.assertEqual(tuple(re.findall(r'TEXT\("([A-Za-z]+)"\)', channels)), pressure.PARAMETERS)

    def test_empty_and_local(self):
        wind = (.6, -.2, -.1)
        touches = [OFF]*7
        self.assertEqual(gate(touches), OFF)
        self.assertEqual(deflect((0., 0., 0.), 1., touches, wind), wind)
        touches[0] = (120., -310., 72., .94)
        touches[1] = (92., -315., 73., .44)
        touches[3] = (-75., 203., 45., -.9)
        touches[6] = (4., -103., 52., .5)
        x, y, a, b = gate(touches)
        self.assertTrue(a > 0. and b > 0.)
        for hh in (-100, 0, 60, 110, 150, 360):
            for xx in range(-120, 209, 10):
                for yy in range(-420, 270, 10):
                    point = (xx, yy, hh)
                    bent = deflect(point, .23, touches, wind)
                    if abs(xx-x) >= a or abs(yy-y) >= b:
                        self.assertEqual(bent, wind)
                    if hh in (-100, 0, 360):
                        self.assertEqual(bent, wind)
                    self.assertLess(hypot(*bent), 7.25)
        self.assertEqual(deflect(touches[0][:3], 0., touches, wind), wind)
        self.assertRaises(ValueError, gate, touches[:3])

    def test_weather_and_overlap(self):
        plant = (21., 0., 27.)
        slots = [(0., 0., 0., 1.)]+[OFF]*6
        ordinary = deflect(plant, .18, slots, damp=0.)
        wet = deflect(plant, .18, slots, damp=1.)
        ice = deflect(plant, .18, slots, damp=1., frost=1.)
        self.assertGreater(ordinary[0], 4.)
        self.assertLess(ordinary[2], 0.)
        self.assertGreater(hypot(*wet), hypot(*ordinary))
        self.assertLess(hypot(*ice), hypot(*ordinary))
        self.assertTrue(all(isclose(a, b) for a, b in zip(
            ordinary, deflect(plant, .18, [slots[0]]*3+[OFF]*4, damp=0.))))
        slots[1] = (42., 0., 0., 1.)
        self.assertAlmostEqual(deflect(plant, .18, slots)[0], 0.)
        for d in (0., .05, -.05, 2.):
            self.assertGreaterEqual(deflect((46.+d, 0., 23.), .18, slots[:1]+[OFF]*6)[0], 0.)

    def test_grazing_tip_and_reed_perch(self):
        slots = [OFF]*6+[(0., 0., 8., -1.)]
        bent = deflect((0., 0., 8.), 10./255., slots)
        self.assertTrue(-3.3 < bent[2] < -3.)
        self.assertEqual(deflect((0., 0., 24.), .8, slots), (0.,)*3)
        self.assertEqual(deflect((15., 0., 8.), .8, slots), (0.,)*3)
        # Even the smallest recorded flower head has sufficient flexibility
        # for the host and perched insect to follow the same displacement.
        slides = [(0., 0., 0., 1.)]+[OFF]*6
        a = deflect((14., .1, 49.), .15699, slides, z_scale=.65)
        b = deflect((14., .1, 49.), .15699, slides, z_scale=.78)
        self.assertEqual(a, b)

    def test_plant_scale_and_alpha(self):
        meshes = [(regrowth.model(kind, 0), .75) for kind in regrowth.SPECIES]
        meshes.extend((sward.model(name, lod, crowns=True), .131)
                      for name in sward.FIELD for lod in range(3))
        meshes.extend(((specimens.model("Cattail", "B", 2), 1.4),
                       (specimens.model("Oxeye", "A", 0), .65)))
        for mesh, height in meshes:
            affected = 0
            for (x, y, z), color in zip(mesh.positions, mesh.colors, strict=True):
                alpha = round(255.*color[3])/255.
                p = (x, y, z*height)
                # Maximal vertical impulse, saturated rain, no frost.
                bent = deflect(p, alpha, [OFF]*6+[(*p, -1.)], damp=1., z_scale=height)
                if z <= 0.:
                    self.assertEqual(bent, (0.,)*3)
                elif alpha:
                    affected += 1
                    self.assertGreaterEqual(p[2]+bent[2], .49*p[2])
                    self.assertLess(hypot(*bent), 7.25)
            self.assertGreater(affected, 8)
        rigid = specimens.model("Bracket", "A", 0)
        self.assertTrue(all(c[3] == 0. for c in rigid.colors))


if __name__ == "__main__":
    unittest.main()
