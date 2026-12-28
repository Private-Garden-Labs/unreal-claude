"""Verify stage-package selection using only saved regional inventories."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import runtime_meshes


class RuntimeMeshTest(unittest.TestCase):
    def setUp(self):
        self.bake = {"biomes": {"meshes": {"canopy": {"/Game/Tree.Tree": {}},
                                          "sapling": {"/Game/Tree": {}}}}}

    def test_used_landmark_only(self):
        # A simple study map need not supply a separate assembly catalog.
        self.assertEqual(runtime_meshes(self.bake), {"/Game/Tree"})
        catalog = {"Tor": {"meshes": {"/Game/Rock.Rock": 9, "/Game/Tree.Tree": 2}},
                   "Bank": {"meshes": {"/Game/Ivy.Ivy": 4}}}
        self.bake["assemblies"] = {"Point": {"kind": "Tor", "instances": 11},
                                   "Sill": {"kind": "Tor", "instances": 11}}
        self.assertEqual(runtime_meshes(self.bake, catalog=catalog), {"/Game/Tree", "/Game/Rock"})
        with self.assertRaises(KeyError):
            runtime_meshes(self.bake, catalog={})

    def test_used_groups_only(self):
        self.bake["flight"] = {"counts": {"Damselfly": 2, "Copper": 0}}
        self.bake["shallows"] = {"counts": {"LakeMoss_A": 3, "LakeMoss_B": 0}}
        self.assertEqual(runtime_meshes(self.bake), {
            "/Game/Tree", "/Game/Vale/Biomes/Flight/SM_Vale_Damselfly",
            "/Game/Vale/Biomes/Botany/Aquatic/SM_Vale_LakeMoss_A"})
        self.bake["shallows"]["counts"]["LakeMoss_C"] = 1
        with self.assertRaises(KeyError):
            runtime_meshes(self.bake)


if __name__ == "__main__":
    unittest.main()
