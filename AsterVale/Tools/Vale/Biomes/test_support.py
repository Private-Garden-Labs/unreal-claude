"""Synthetic support scenarios independent of renderer state and engine caching."""
from math import sqrt
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import contacts, ledges, support
from Biomes.inventory import POINT


class SupportTest(unittest.TestCase):
    def test_exact_contact_replay(self):
        def part(name, z=0., review=None):
            return dict(owner="Gully", package=name, transform=(0., 0., z, 0., 0., 0., 1., 1., 1., 1.),
                        xyz_m=(0., 0., z), review_index=review)

        versions = dict(fern=1, rock=2)
        old = dict(versions=versions, review=[dict(part("fern"), neighbours=[
            dict(part("rock"), intersects=True)])])
        def check(actual, z=0.):
            fresh = [dict(part("fern"), neighbours=[part("rock", z)])]
            return contacts.matching_contacts(fresh, [old], actual)["supported"]

        self.assertEqual(check(versions), 1)
        self.assertEqual(check(versions, .001), 0)
        self.assertEqual(check(dict(versions, fern=2)), 0)
        self.assertEqual(check(dict(versions, rock=4)), 0)
        # A pair still touching but both now under review has no external support.
        pair = [dict(part("fern"), neighbours=[part("rock", review=1)]),
                dict(part("rock"), neighbours=[part("fern", review=0)])]
        result = contacts.matching_contacts(pair, [old], versions)
        self.assertEqual(len(result["links"]), 1)
        self.assertEqual(result["supported"], 0)
        self.assertEqual(len(result["unresolved"]), 2)

    def test_projected_river_apron(self):
        slab = ((-190., -155., 0.), (190., 155., 29.))
        tf = (4., 7., 8., 0., 0., 0., 1., 1., 1., 1.)
        water = lambda x, y: (y-7., 2.)
        underside = support.water_ledge(tf, slab, lambda x, y: .2, water)
        self.assertEqual(underside["suspended_samples"], 21)
        self.assertEqual(underside["maximum_gap_m"], 6.)
        point = underside["high_sample_m"]
        column = contacts.oriented(tf, ((-175., -155., -610.), (175., 155., 20.)))
        self.assertTrue(ledges.supported(point, 2., [(1, column)], 0))
        self.assertFalse(ledges.supported(point, 2., [(1, column)], 1))
        self.assertFalse(ledges.supported(point, 0., [(1, column)], 0))
        submerged = lambda x, y: (y-7., 8.82)
        floor = lambda x, y: 7.18
        self.assertFalse(support.ledge_samples(tf, slab, floor, submerged))
        gaps = support.ledge_samples(tf, slab, floor, submerged, submerged=True)
        self.assertEqual(len(gaps), 21)
        self.assertAlmostEqual(max(gap for gap, _ in gaps), .82)

    def test_overwater_root_support(self):
        tf = (4., 7., 8., 0., 0., 0., 1., 1., 1., 1.)
        slab = contacts.oriented(tf, ((-21., -35., -85.), (21., 35., 0.)))
        key = 123, 6
        rocks = [(key, slab)]
        self.assertEqual(ledges.root_support((4., 7., 8.), 1., rocks), ("rock_bounds", key))
        self.assertEqual(ledges.root_support((4.3, 7., 8.), 1., rocks), ("unresolved", None))
        self.assertEqual(ledges.root_support((4., 7., 8.09), 1., rocks), ("unresolved", None))
        self.assertEqual(ledges.root_support((4., 7., 7.), 8., rocks), ("terrain", None))
        self.assertTrue(support.trunk_mesh("/Game/Test/SM_EuropeanHornbeam_Forest_10"))
        self.assertFalse(support.trunk_mesh("/Game/Test/SM_EuropeanHornbeam_Forest_10_PP_Vine_01"))

    def test_isolated_mesh_clusters(self):
        hits = [[1], [0], [3], [None]]
        review = [dict(clear_air_m=float(i), neighbours=[
            dict(review_index=k, intersects=True) for k in links]) for i, links in enumerate(hits)]
        review[1]["neighbours"].append(dict(review_index=3, intersects=False))
        isolated = contacts.classify(review)
        self.assertEqual([item["clear_air_m"] for item in isolated], [1., 0.])
        self.assertEqual([item["external_contact"] for item in review], [False, False, True, True])

    def test_hornbeam_frame(self):
        base = POINT.pack(12000, 64000, 300, 0, 0, 0, 10000, 10000, 10000, 10000)
        stem = dict(mesh="/Game/Test/SM_EuropeanHornbeam_Forest_10", layer="sapling", offset=0, instances=1)
        ferns = dict(mesh="/Game/Test/SM_BeechFern_03", layer="sapling", offset=POINT.size, instances=2)
        data = base+POINT.pack(12049, 64004, 1348, 0, 0, 0, 10000, 10000, 10000, 10000)+base
        look, report = support.mounted_plants(dict(batches=[ferns, stem]), data)
        self.assertEqual(look, {POINT.size})
        self.assertEqual(report["by_mesh"], {"SM_BeechFern_03": 1})

    def test_hash_recovery(self):
        blob = bytearray()
        source = dict(tiles={}, batches=[])
        signatures = []
        for owner, layer, mesh in (("00_00", "grass", "Cluster"), ("00_00_Deadwood", "fallen", "Log")):
            path = "/Game/Test/"+mesh
            source["batches"].append(dict(owner=owner, layer=layer, mesh=path,
                                          group="biome", instances=2, offset=len(blob)))
            points = [POINT.pack(i, 0, 0, 0, 0, 0, 10000, 10000, 10000, 10000) for i in (987, 120)]
            blob.extend(b"".join(points))
            payload = sha256(b"".join(sorted(points))).digest()
            signatures.append(sha256((layer+"|"+path+"."+mesh).encode()+payload).digest())
        digest = sha256(b"".join(signatures)).hexdigest()
        source["tiles"]["00_00"] = dict(sha256=digest, instances=4, layers=dict(grass=2, fallen=2))
        support.verify_tiles(source, blob)
        blob[0] ^= 1
        with self.assertRaises(ValueError):
            support.verify_tiles(source, blob)

    def test_manual_assembly_readback(self):
        path = "/Game/Test/SM_Boulder"
        row = dict(owner="West_Deadwood", layer="rock", group="assembly", mesh=path,
                   instances=1, offset=0)
        source = dict(tiles={}, batches=[row])
        points = bytearray(POINT.pack(208, 333, 11971, 0, 0, 0, 10000, 11500, 11500, 11500))
        digest = sha256(("rock|"+path+".SM_Boulder").encode()+sha256(points).digest()).hexdigest()
        assemblies = {row["owner"]: dict(sha256=digest, instances=1, layers={"rock": 1})}
        support.verify_assemblies(source, points, assemblies)
        with self.assertRaisesRegex(ValueError, "assembly sets"):
            support.verify_assemblies(source, points, {})
        points[8] ^= 1
        support.verify_tiles(source, points)
        with self.assertRaisesRegex(ValueError, "West_Deadwood"):
            support.verify_assemblies(source, points, assemblies)

    def test_trunks_and_vine_pivots(self):
        data, rows, models = bytearray(), [], {}
        name = "/Game/Test/SM_EuropeanHornbeam_Forest_04"
        for mesh, x in ((name, 0), (name+"_PP_Vine_01", 0), (name+"_PP_Vine_00", 730),
                        ("/Game/Test/SM_FellSpruce", 217)):
            vine = "Vine" in mesh
            models[mesh] = ((-80., -80., 180. if vine else 0.), (80., 80., 430.))
            rows.append(dict(owner="00_00", mesh=mesh, layer="canopy",
                             group="biome", instances=1, offset=len(data)))
            data.extend(POINT.pack(x, 0, 0, 0, 0, 0, 10000, 10000, 10000, 10000))
        source = dict(region="Ivy", meshes_cm=models, batches=rows, water=None, notes=[])
        result = support.audit(source, memoryview(data), dict(height=support.Grid([0.]*121, 5)))
        self.assertEqual(result["checked_climbers"], 2)
        self.assertEqual(result["orphaned_climbers"]["count"], 1)
        self.assertEqual(result["possible_mesh_support"]["count"], 2)
        self.assertEqual(result["close_trunks"]["count"], 1)

    def test_bounds_with_reflection_and_rotation(self):
        half = sqrt(.5)
        tf = (4., 7., 8., 0., 0., half, half, -2., 1., 3.)
        box = support.bounds(tf, ((0., -50., 0.), (100., 50., 100.)))
        for observed, expected in zip(box, (3.5, 5., 8., 4.5, 7., 11.)):
            self.assertAlmostEqual(observed, expected)

    def test_gaps_and_repetition(self):
        heights = [0.]*41**2
        heights[20*41+31] = 2.
        upper = support.Grid(heights, 20)
        reserve = support.Grid([-1. if x == -6 else 3. for y in range(41) for x in range(-20, 21)], 20)
        data, rows, models = bytearray(), [], {}

        def place(layer, x, z, base):
            name = "/Game/Test/"+layer
            models[name] = base
            rows.append(dict(owner="00_00", mesh=name, layer=layer,
                             group="biome", instances=1, offset=len(data)))
            data.extend(POINT.pack(int(x*1000), 0, int(z*1000), 0, 0, 0, 10000, 10000, 10000, 10000))

        stone = ((-100., -90., 0.), (100., 90., 110.))
        tree = ((-30., -30., 0.), (30., 30., 700.))
        place("rock", 0., -.05, stone)
        place("rock", 10., 1., stone)
        place("canopy", 0., 1., tree)
        place("canopy", 5., .21, tree)
        place("canopy", -6., 0., tree)
        place("canopy", -4., 0., tree)
        place("canopy", 30., 1., tree)
        source = dict(region="Test", meshes_cm=models, batches=rows, water=None, notes=[])
        result = support.audit(source, memoryview(data), dict(height=upper, clearance=reserve))
        self.assertEqual(result["instances"], 7)
        for key in ("floating_candidates", "possible_mesh_support", "overhangs", "protected_pivots",
                    "similar_neighbours", "outside_grid"):
            self.assertEqual(result[key]["count"], 1, key)
        self.assertEqual(result["floating_candidates"]["examples"]["canopy"][0]["xyz_m"], [5., 0., .21])


if __name__ == "__main__":
    unittest.main()
