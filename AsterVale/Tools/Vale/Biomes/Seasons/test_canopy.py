"""Verify the canopy package and placement contract without Unreal."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from Biomes import runtime_meshes
from Biomes.Seasons import foliage, pigment, sources as S


class CoverageTest(unittest.TestCase):
    def test_scoped_overrides(self):
        def asset(path):
            return SimpleNamespace(get_path_name=lambda: path+"."+path.rsplit("/", 1)[-1])

        class Group:
            def __init__(self, path, original):
                self.static_mesh = asset(path)
                self.static_mesh.get_material = lambda idx: asset((S.LEAF, S.WOOD)[idx])
                self.slots = [asset(original), asset(S.WOOD)]

            def get_num_materials(self):
                return len(self.slots)

            def get_material(self, idx):
                return self.slots[idx]

            def set_material(self, idx, material):
                self.slots[idx] = material

            def modify(self):
                pass

            def get_editor_property(self, key):
                return key == "cast_shadow"

            def get_instance_count(self):
                return 3

        actors = []
        engine = SimpleNamespace(Actor=object, StaticMeshComponent=Group, InstancedStaticMeshComponent=Group,
                                 GameplayStatics=SimpleNamespace(get_all_actors_of_class=lambda *args: actors),
                                 load_asset=asset)
        for (prefix, path, slot), material in foliage.PRESERVE.items():
            override, default = Group(path, material), Group(path, S.LEAF)
            actor = SimpleNamespace(tags=[prefix+".Aster.Plot"],
                                    get_components_by_class=lambda _: [override, default])
            actors[:] = [actor]
            with patch.dict(sys.modules, {"unreal": engine}):
                result = foliage.install(None)
                self.assertEqual(result["retained_variants"], {material: 3})
                self.assertEqual(foliage.inspect(None), result)
                self.assertEqual(foliage._package(override.get_material(slot)), material)
                self.assertEqual(foliage._package(default.get_material(slot)), foliage.OVERRIDES[S.LEAF])
                override.slots[0] = asset(foliage.OVERRIDES[S.LEAF])
                self.assertNotEqual(foliage.inspect(None)["sha256"], result["sha256"])
                override.slots[0] = asset(material)
                actor.tags = ["Vale.Standard.Plot"]
                with self.assertRaisesRegex(RuntimeError, "Check leaf material"):
                    foliage.install(None)

    def test_expected(self):
        canopy = S.TIMBER+"Forest_10"
        shrub = S.ELDER+"SM_Elderberry_08"
        standard = S.TIMBER+"Field_04"
        rows = [dict(mesh=mesh, instances=count, group=group) for mesh, count, group in (
            (canopy, 450, "biome"), (shrub, 83, "biome"), (shrub, 5, "assembly"),
            (standard, 1, "landmark"), ("/Game/Vale/Uplands/SM_FellSpruce", 48, "biome"),
            ("/Game/Megascans/3D_Plants/BeechFern/SM_BeechFern_04", 5, "assembly"))]
        result = foliage.expected(dict(batches=rows))
        self.assertEqual(result["families"], dict(Hornbeam=451, Elderberry=88))
        self.assertEqual(result["components"], dict(biome=2, assembly=1, standard=1))
        self.assertEqual(result["counts"], dict(biome=533, assembly=5, standard=1))
        self.assertEqual(result["unique_meshes"], 3)
        region = dict(biomes=dict(meshes={"canopy": {canopy: {}}}), canopy=result)
        self.assertEqual(runtime_meshes(region), {standard, canopy, shrub})

    def test_pigment_slots(self):
        self.assertNotEqual(pigment.shader(True), pigment.shader(False))
        for tree in (True, False):
            code = pigment.shader(tree)
            for pin in pigment.PINS:
                self.assertIn(pin, code)
            self.assertNotIn("Texture", code)
            self.assertNotIn("VALE_", code)
            self.assertNotIn("discard", code)
            self.assertNotIn("clip(", code)
            self.assertIn("VeinLight =", code)
            self.assertIn("LeafRoughness =", code)


if __name__ == "__main__":
    unittest.main()
