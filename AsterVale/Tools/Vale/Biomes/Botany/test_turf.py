"""Dry checks for planted root coverage, road protection and distant silhouettes."""
from math import hypot
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import Biomes
from Biomes.Botany import audit_turf, sward, turf
from Biomes.Botany.forms import cross, sub
from Biomes.inventory import POINT


def root_pose(x,y,kind="grass",z=1.):
    return kind,POINT.pack(round(x*1000),round(y*1000),0, 0,0,0,10000, 10000,10000,round(z*10000))


class Coverage(unittest.TestCase):
    def test_scoped_bind_and_async_readback(self):
        geology=MagicMock()
        material=MagicMock()
        folder="/Game/Vale/Studies/"
        scope="LowWaterStudy"
        survey=dict(id="Aster",asset_scope=scope)
        material.get_path_name.return_value=folder+"MI_Bend.MI_Bend"
        tex=MagicMock()
        name="T_"+scope+"Turf"
        tex.get_path_name.return_value=folder+name+"."+name
        tex.get_name.return_value=name
        metadata={}
        geology.LIB.get_metadata_tag.side_effect=lambda value,key:metadata.get(key)
        geology.LIB.set_metadata_tag.side_effect=lambda value,key,data:metadata.update({key:data})
        m=geology.M
        m.get_material_instance_texture_parameter_value.return_value=None
        m.get_material_instance_scalar_parameter_value.return_value=0.
        def finish(mi):
            self.assertEqual(mi,material)
            m.get_material_instance_texture_parameter_value.return_value=tex
            m.get_material_instance_scalar_parameter_value.return_value=1.
        m.update_material_instance.side_effect=finish
        editor=MagicMock()
        surfaces=MagicMock()
        def import_grid(report,location):
            self.assertEqual(folder,location)
            metadata["ValeSHA256"]=report["sha256"]
            return tex
        surfaces.import_grid.side_effect=import_grid
        with TemporaryDirectory() as root:
            vb=SimpleNamespace(SAVED=Path(root),_disabled=MagicMock())
            with patch.object(Biomes,"vale_biomes",vb,create=True),patch.dict(
                    sys.modules,{"unreal":editor,"common":geology,"surfaces":surfaces}),patch.object(
                    turf,"_live",return_value=[root_pose(0.,2.),root_pose(5.,2.,"verge")]):
                check=turf.bind(None,survey,material,folder=folder,side=64)
                self.assertEqual(turf.bind(None,survey,material,folder=folder,side=64),check)
                self.assertEqual(geology.save.call_count,2)
                self.assertEqual(sorted(p.name for p in Path(root).iterdir()),
                                 [scope+"Turf.json",name+".tga"])
                self.assertIn("grass",editor.log.call_args.args[0])
                self.assertEqual(check["counts"],{"grass":1,"verge":1})
                tex.blueprint_get_size_x.side_effect=[32,64,32,32]
                tex.blueprint_get_size_y.side_effect=[32,64,32,32]
                self.assertEqual(turf.inspect(survey,material),check)
                editor.SystemLibrary.execute_console_command.assert_called_once()
                with self.assertRaises(ValueError):
                    turf.inspect(survey,material)
                with self.assertRaises(ValueError):
                    turf.bind(None,survey,material)

    def test_texture_metadata_on_clean_checkout(self):
        blank = MagicMock()
        blank.__truediv__.return_value.exists.return_value=False
        vb = SimpleNamespace(SAVED=blank)
        mi = SimpleNamespace(get_path_name=lambda:"/Game/Vale/Studies/MI_Bend.MI_Bend")
        survey = dict(id="Aster",asset_scope="LowWaterStudy")
        fixture = turf.summary(survey,"/Game/Vale/Studies/",b"survey",dict(grass=16))
        tex = SimpleNamespace(get_path_name=lambda:fixture["texture"]+"."+fixture["name"],
                              get_name=lambda:fixture["name"],blueprint_get_size_x=lambda:1024,
                              blueprint_get_size_y=lambda:1024)
        store = {turf.META:json.dumps(dict(version=1,record=fixture)), "ValeSHA256":fixture["sha256"]}
        lib = SimpleNamespace(get_metadata_tag=lambda texture,key:store[key])
        m = SimpleNamespace(get_material_instance_texture_parameter_value=lambda material,key:tex,
                            get_material_instance_scalar_parameter_value=lambda material,key:1.)
        with patch.object(Biomes,"vale_biomes",vb,create=True),patch.dict(
                sys.modules,{"common":SimpleNamespace(M=m,LIB=lib)}):
            self.assertEqual(turf.inspect(survey,mi),fixture)
            with self.assertRaises(ValueError):
                turf.inspect(dict(id="Aster"),mi)
            blank.__truediv__.return_value.exists.return_value=True
            blank.__truediv__.return_value.read_text.return_value="{}"
            with self.assertRaises(ValueError):
                turf.inspect(survey,mi)
            self.assertEqual(turf.inspect(survey,mi,check_cache=False),fixture)
            store["ValeSHA256"]="wrong"
            with self.assertRaises(ValueError):
                turf.inspect(survey,mi,check_cache=False)

    def test_interstitial_and_road(self):
        source = [root_pose(2.24,2.1),root_pose(2.,4.),root_pose(-2.51,2.),root_pose(-1.3,1.5,"verge")]
        def gaps(x,y):
            return abs(x)-1.,abs(y-4.)-.1
        image, counts = turf.raster(source,gaps,side=32)
        self.assertEqual(len(image), 32*32*4+18)
        self.assertEqual(counts, {"grass":3, "verge":1})
        self.assertEqual(len(image[18::4]), 1024)
        self.assertEqual(image[21::4], b"\xff"*1024)
        self.assertEqual(image, turf.raster(reversed(source),gaps,side=32)[0])
        def test(x,y):
            return audit_turf.plot(image,32,x,y)
        for i in range(-10,11):
            self.assertEqual(test(i,4.),(0.,0.,0.))
            self.assertEqual(test(.6,i),(0.,0.,0.))
        self.assertGreater(test(2.,2.)[0],test(2.,3.)[0])
        self.assertGreater(test(2.,3.)[0],test(2.,6.)[0])
        self.assertGreater(test(-2.,2.)[1],0.)
        self.assertEqual(test(-9.,-7.),(0.,0.,0.))

    def test_clipped_areas_and_side(self):
        rows = [root_pose(-4.,2.,z=.23),root_pose(4.,2.)]
        tex = turf.raster(rows,None,side=32)[0]
        left, right = (audit_turf.plot(tex,32,x,2.) for x in (-4.,4.))
        self.assertEqual(left[0],0.)
        self.assertEqual(right[1],0.)
        self.assertGreater(min(left[1],right[0]),0.)
        self.assertEqual(left[2],right[2])
        for bad in ([root_pose(14.,2.)],[],[root_pose(4.,4.,"yard")]):
            with self.assertRaises(ValueError):
                turf.raster(bad,None,side=32)

    def test_existing_lod_budget_and_clearance(self):
        for name in sward.ALL:
            for lod in range(3):
                original = sward.model(name,lod,crowns=False)
                new = sward.model(name,lod,crowns=True)
                self.assertEqual(len(original.triangles),len(new.triangles))
                if not lod or name not in sward.FIELD:
                    self.assertEqual(original,new)
                    continue
                self.assertNotEqual(original,new)
                self.assertLessEqual(len(new.positions),len(original.positions))
                self.assertLessEqual(max(hypot(*p) for p in new.positions)+8.,sward.RADIUS*100.)
                self.assertTrue(all(c[3]==0. for p,c in zip(new.positions,new.colors) if p[2]<=0.))
                self.assertTrue(all(abs(hypot(*n)-1.)<1.e-6 for n in new.normals))
                for a,b,c in new.triangles:
                    p,q,r = new.positions[a],new.positions[b],new.positions[c]
                    self.assertGreater(hypot(*cross(sub(q,p),sub(r,p))),1.e-4)


if __name__ == "__main__":
    unittest.main()
