"""Pure geometry, host selection and spacing contracts for the airborne kit."""
from math import copysign, cos, hypot, isfinite, radians, sin
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Botany import specimens
from Biomes.Botany.forms import cross, length, rgb, sub
from Biomes.Flight import anatomy, insects


class FlightTest(unittest.TestCase):
    def test_silhouette_and_hinges(self):
        for species in anatomy.SPECIES:
            parts = anatomy.PARTS[species]
            sizes = []
            for lod in range(3):
                mesh = anatomy.model(species, lod)
                self.assertEqual(mesh, anatomy.model(species, lod))
                sizes.append(len(mesh.triangles))
                lower, upper = mesh.bounds()
                self.assertAlmostEqual(upper[1]-lower[1], 3.70 if species == "Copper" else 4.74)
                if lod != 2:
                    self.assertLessEqual(abs(lower[2]), .01)
                self.assertEqual({v[3] for v in mesh.colors}, set(parts))
                self.assertTrue(all(isfinite(v) for p in mesh.positions for v in p))
                self.assertTrue(all(abs(1.-length(n)) < 1.e-6 for n in mesh.normals))
                for face in mesh.triangles:
                    a, b, c = [mesh.positions[k] for k in face]
                    self.assertGreater(length(cross(sub(b, a), sub(c, a))), .000001)
                    self.assertEqual(len({mesh.colors[k][3] for k in face}), 1)
                    if mesh.colors[face[0]][3] != parts[0]:
                        self.assertGreater(min(abs(a[1]), abs(b[1]), abs(c[1])), .059)
                        self.assertTrue(a[1]*b[1] > 0. and b[1]*c[1] > 0.)
                        self.assertLess(cross(sub(b, a), sub(c, a))[2], 0.)
            self.assertLess(sizes[0], 1500)
            self.assertLess(sizes[1], .4*sizes[0])
            self.assertLess(sizes[2], 64)

    def test_hosts(self):
        for host in insects.HOSTS:
            for v in "AB":
                sites = insects.heads(host, v)
                self.assertGreaterEqual(len(sites), 2)
                self.assertTrue(all((p[2] > 30. if host == "Oxeye" else p[2] > 90.)
                                    and 0. < flex < 1. for p, flex in sites))
                entry = insects.choose(host, v, (9., 7., 43.), 53)
                self.assertEqual(entry, insects.choose(host, v, (9., 7., 43.), 53))
                self.assertIn((entry["local"], entry["flex"]), sites)
                self.assertEqual(entry["species"], insects.HOSTS[host])

    def test_distribution(self):
        points = []
        for plant in insects.HOSTS:
            for x in range(-20, 20, 2):
                for y in range(-20, 20, 2):
                    cm = (x*100., y*100., 18.)
                    choice = insects.choose(plant, "B", cm, 1441)
                    points.append(dict(choice, cm=cm, suitability=1.))
        chosen = insects.select(points)
        self.assertEqual(chosen, insects.select(reversed(points)))
        self.assertFalse(insects.select(points, 0.))
        for species in anatomy.SPECIES:
            sites = [row["cm"] for row in chosen if row["species"] == species]
            self.assertGreater(len(sites), 10)
            for i, (x, y, _) in enumerate(sites):
                for a, b, _ in sites[i+1:]:
                    self.assertGreaterEqual(hypot(a-x, b-y), 100.*insects.SPACING[species])

    def test_tangent_heading(self):
        for heading in (-135., -90., 0., 48., 113.):
            angle = radians(heading/2.)
            self.assertAlmostEqual(insects.azimuth((0., 0., sin(angle), cos(angle))), heading)
            for v in "AB":
                point = (16., -2., 87.)
                self.assertEqual(insects.choose("Oxeye", v, point, 617),
                                 insects.choose("Oxeye", v, point, 617, 2, heading, .92))
                for seed in range(24):
                    perch = insects.choose("Cattail", v, point, seed, 2, heading, .85)
                    bearing, = [a for p, _, a in insects.sites("Cattail", v, 2) if p == perch["local"]]
                    relative = abs((perch["yaw"]-heading-bearing+180.)%360.-180.)
                    self.assertGreaterEqual(relative, 98.)
                    self.assertLessEqual(relative, 106.)
                    self.assertLessEqual(perch["scale"], .85*1.035)
                    self.assertEqual(perch["phase"], insects.choose("Cattail", v, point, seed)["phase"])

    def test_cane_clearance(self):
        # Reconstruct the damselfly material's folded pose in centimetres.
        # A sloping 1.3 mm radius central stem rises above each seed head.
        insect = anatomy.model("Damselfly", 0)
        vertices = []
        for (x, y, z), color in zip(insect.positions, insect.colors):
            if color[3] > .45:
                rear = color[3] > .60
                hinge = .398 if rear else .425
                shoulder = -.12 if rear else .085
                span, camber, chord = abs(y)-.06, z-hinge, x-shoulder
                arm = span*cos(.397)-camber*sin(.397)
                z = hinge+span*sin(.397)+camber*cos(.397)
                y = copysign(1., y)*(.06+arm*cos(1.392)+chord*sin(1.392))
                x = shoulder+chord*cos(1.392)-arm*sin(1.392)
            vertices.append((x, y, z))
        for v in "AB":
            host = specimens.model("Cattail", v, 0)
            caps = [(p, n) for p, n, col, uv in zip(host.positions, host.normals, host.colors, host.uv)
                    if col[:3] == rgb("ab8852") and uv == (.5, .5)]
            for (p, n), (site, _, bearing) in zip(caps, insects.sites("Cattail", v, 2), strict=True):
                for ratio in (.67, .91, 1.035):
                    for j in range(6):
                        theta = radians(insects.resting_yaw(0., bearing, j/6.))
                        c, s = cos(theta)*ratio, sin(theta)*ratio
                        nearest = float("inf")
                        foot = float("inf")
                        for x, y, z in vertices:
                            a = site[0]-p[0]+c*x-s*y
                            b = site[1]-p[1]+s*x+c*y
                            d = site[2]-p[2]+z*ratio
                            axis = a*n[0]+b*n[1]+d*n[2]
                            radius = hypot(a-axis*n[0], b-axis*n[1], d-axis*n[2])
                            nearest = min(radius, nearest)
                            if radius < .4:
                                foot = min(foot, abs(axis))
                        self.assertGreater(nearest, .13)
                        self.assertLess(foot, .05)


if __name__ == "__main__":
    unittest.main()
