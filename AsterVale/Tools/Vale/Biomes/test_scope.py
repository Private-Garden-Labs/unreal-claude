"""Verify that study outputs can share ownership without touching Aster."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import inventory, scope


class ScopeTest(unittest.TestCase):
    def test_isolation(self):
        source = dict(id="Aster", bounds=(-8., -8., 8., 8.), seed=713)
        study = dict(source, asset_scope="AsterReach")
        self.assertEqual(scope.asset_scope(source), "Aster")
        self.assertEqual(scope.asset_scope(study), "AsterReach")
        self.assertEqual(scope.profile_region(study), scope.profile_region(source))
        with TemporaryDirectory() as folder:
            path = inventory.Inventory().save(Path(folder), study, dict(instances=0, tiles={}))
            self.assertEqual(path.name, "AsterReachSupport.json")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["region"], "Aster")
            self.assertEqual(sorted(p.name for p in path.parent.iterdir()),
                             ["AsterReachSupport.bin", "AsterReachSupport.json"])

    def test_reject_unsafe_paths(self):
        for value in (None, {}, "", "aster", "../Aster", "/Game/X", r"Study\Seed", "NUL", "a"*42):
            with self.subTest(value=value), self.assertRaises(ValueError):
                scope.asset_scope(dict(id="Aster", asset_scope=value))
        with self.assertRaises(ValueError):
            scope.asset_scope(dict(id="../Aster", asset_scope="Working"))


if __name__ == "__main__":
    unittest.main()
