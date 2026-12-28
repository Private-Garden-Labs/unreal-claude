"""Failure cases for the offline scene and river-reach verification commands."""
from copy import deepcopy
from unittest import TestCase

from . import audit_bend, verify_region
from .Botany import plants, plumes
from .inventory import POINT
from .Seasons import foliage


class Coverage(TestCase):
    def test_before_and_after_moor(self):
        first = POINT.pack(1012, 0, 0, 0, 0, 0, 10000, 10000, 10000, 10000)
        next_mm = POINT.pack(1013, 0, 0, 0, 0, 0, 10000, 10000, 10000, 10000)
        reeds = dict(group="biome", owner="00_01", layer="reed", mesh=plants.path("Reed", "A"),
                     offset=0, instances=2)
        earlier = verify_region.placement_groups(dict(batches=[reeds]), first+next_mm, feather=True)
        rows = [dict(reeds, mesh=plumes.path("A"))]
        for layer in ("heath", "bracken"):
            rows.append(dict(reeds, layer=layer, mesh=layer, offset=(1+len(rows))*POINT.size, instances=1))

        def replay(data):
            current = verify_region.placement_groups(dict(batches=rows), data+first+first)
            return verify_region.compare_placements(earlier, current)

        self.assertEqual(replay(next_mm+first), 2)
        with self.assertRaisesRegex(ValueError, "established placement"):
            replay(first+first)
        rows[0]["mesh"] = plumes.path("B")
        with self.assertRaisesRegex(ValueError, "new groups"):
            replay(first+next_mm)
        rows[0].update(mesh=plumes.path("A"), owner="01_01")
        with self.assertRaisesRegex(ValueError, "new groups"):
            replay(first+next_mm)

    def test_optional_studies(self):
        region = dict(assemblies={})
        scripts = {s for s, *_ in verify_region.studies(region, {}, None)}
        self.assertNotIn("Botany/audit_yard.py", scripts)
        self.assertNotIn("contacts.py", scripts)
        region.update(yard={}, regrowth={}, shallows={}, flight={})
        scripts = {s for s, *_ in verify_region.studies(region, dict(hills=True), "0"*12)}
        self.assertTrue({"contacts.py", "Botany/audit_yard.py", "Botany/audit_pasture.py",
                         "Botany/audit_aquatic.py", "Flight/audit_hosts.py", "survey_hills.py"} <= scripts)

    def test_reopened_groups_need_independent_pose_digest(self):
        region = dict(biomes=dict(tiles={"00": 3}), assemblies={}, yard={"sha256": "abc"})
        support = dict(sha256="123", ledges={"count": 1}, footings={"count": 1})
        report = dict(support=support, static_tiles=1, live_pcg_components=0, yard=region["yard"],
                      yard_edges={"pose_sha256": "abc"})
        source = dict(tiles=region["biomes"]["tiles"], sha256="123")
        verify_region.check(region, {}, source, report, None)
        report["yard_edges"]["pose_sha256"] = "stale"
        with self.assertRaisesRegex(ValueError, "yard pose digest"):
            verify_region.check(region, {}, source, report, None)

    def test_original_materials(self):
        catalog, raw = {}, {}
        for (prefix, mesh, _), material in foliage.PRESERVE.items():
            manual = prefix == "ValeDreams"
            kind = "Escarpment" if manual else "Coppice"
            catalog[kind] = dict(source=kind, meshes={mesh: 1}, layer="" if manual else "sapling")
            raw[kind] = dict(Points=[dict(Mesh=mesh, Material=material),
                                     dict(Mesh=mesh, Material="None")])
        vine = "Hornbeam_Forest_09_PP_Vine_"
        markers = {vine+str(i): 1 for i in range(6)}
        catalog["Coppice"]["meshes"].update(markers)
        observed = {k: {"instances": 3} for k in markers}
        region = dict(assemblies={"Bank": {"kind": "Escarpment"}},
                      biomes=dict(meshes={"sapling": observed}))
        retained = verify_region.original_leaves(region, catalog, raw)
        self.assertEqual(sorted(retained.values()), [1, 3])
        observed[vine+"2"]["instances"] = 2
        with self.assertRaisesRegex(ValueError, "vine markers"):
            verify_region.original_leaves(region, catalog, raw)

    def test_owner_replacement_is_an_error(self):
        self.assertEqual(audit_bend.changes({"A": 1, "B": 4}, {"B": 2, "A": 1}), ["B"])
        with self.assertRaisesRegex(ValueError, "owner"):
            audit_bend.changes({"A": 1}, {"B": 1})

    def test_repeated_planting_must_match_each_pose(self):
        record = {"placements": [dict(kind="Clover", plot="Bank", p=(0., 0., 0.),
                                     q=(0., 0., 0., 1.), scale=(1., 1., 1.))]}
        changed = deepcopy(record["placements"])
        changed[0]["p"] = (.01, 0., 0.)
        with self.assertRaisesRegex(ValueError, "Different planting"):
            audit_bend.repeat(record, changed, None)
