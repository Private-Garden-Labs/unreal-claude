"""Source selection and attachment contract. Run with ordinary Python."""
from pathlib import Path
import math
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes.Dreams import catalog, palette


class CatalogTests(unittest.TestCase):
    def test_mix_is_normalized_and_repeatable(self):
        rows = {"sapling": [dict(mesh="a", weight=2.5), "b"], "canopy": ["c"],
                "rock": "d", "fallen": "e", "grass": ["f"]}
        kit = palette.blend(rows)
        self.assertEqual(kit, palette.blend(kit))
        self.assertEqual(kit["conifer"], [{"mesh": "c"}])
        self.assertEqual(kit["grass"], [{"mesh": "f"}])
        self.assertEqual(len(rows["sapling"]), 2)
        for key, (share, _, _) in catalog.MIX.items():
            items = kit[catalog.RECIPES[key].layer]
            total = sum(v.get("weight", 1.) for v in items)
            weight = next(v["weight"] for v in items if v.get("assembly") == catalog.asset(key))
            self.assertAlmostEqual(weight/total, share)
        self.assertFalse(any(row.get("assembly") for rows in palette.blend(kit, 0.).values() for row in rows))
        for factor in (-1., math.inf, 4.):
            with self.assertRaises(ValueError):
                palette.blend(rows, factor)

    def test_origins(self):
        sources = set()
        for key, spec in catalog.RECIPES.items():
            self.assertTrue(spec.legacy.startswith("/Game/PCG/Assets/PCGAssemblies/"))
            self.assertTrue(catalog.asset(key).startswith(catalog.ROOT+"/"))
            self.assertNotIn(spec.legacy, sources)
            sources.add(spec.legacy)
            if not spec.layer:
                self.assertTrue(spec.note)
            for family in ("AlexandraPalm", "MoneyPlant", "JungleGinger", "DragonTree", "Amaryllis"):
                self.assertFalse(spec.accepts(f"/Game/Some/SM_{family}_03.SM_{family}_03"))
        trigger = palette.windthrow()
        self.assertTrue(catalog.RECIPES["NurseLog"].accepts(trigger["mesh"]))
        self.assertGreater(math.dist(trigger["tail"], trigger["head"]), 5.)

    def test_anchors(self):
        valid = dict(name="Chute_03", kind="Rapids", x=1., y=2., z=3.)
        self.assertEqual(palette._validate([valid])["Chute_03"]["scale"], 1.)
        with self.assertRaises(ValueError):
            palette._validate([valid, valid])
        for bad in (dict(name="../area"), dict(z=math.inf), dict(scale=0.), dict(kind="Coppice")):
            with self.assertRaises(ValueError):
                palette._validate([{**valid, **bad}])


if __name__ == "__main__":
    unittest.main()

