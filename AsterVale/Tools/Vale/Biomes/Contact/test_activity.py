"""Check matching controls and both directions of the vegetation cost sweep."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Biomes.Contact import activity


class ContactAudit(unittest.TestCase):
    def test_metrics_and_output_settings(self):
        data = activity.numbers("VALE_PRESSURE frames=296 active=260 jaw=145 mean_us=2.14")
        self.assertEqual(data,dict(frames=296,active=260,jaw=145,mean_us=2.14))
        log = ('Creating   NGX DLSS Feature  SrcRect=[0x0->2228x1253], DestRect=[0x0->3840x2160], '
               'ScaleX=0.580208, ScaleY=0.580093, NGXPerfQuality=Balanced(1), other\nt.MaxFPS = "60"')
        self.assertEqual(activity.rendering(log),
                         dict(dlss=("2228x1253","3840x2160","0.580208","Balanced(1)"),cap=60.))

    def test_camera_drift_and_graph_cost(self):
        first = ["All","Horizon","GrassVerge","Spruce","Broadleaf","Understorey","Chutes","All",
                 "Stones","Forbs","LowShadows","SpruceShadows","SpruceRange","GrassRange","All"]
        rows = [(str(i),key,"2","70") for i,key in enumerate(first+first[-2::-1],1)]
        def capture(offset,growth,shift=0.):
            output = {}
            for step,key,_,_ in rows:
                # The entire machine drifts linearly. Only GrassVerge removes
                # the added material pressure from the visible scene.
                gpu = 15.+offset*int(step)+(growth if key!="GrassVerge" else 0.)
                output[int(step)] = dict(gpuMs=gpu,renderMs=6.,gameMs=5.,draws=500,primitives=10000,
                                         x=shift,y=1.,z=9.)
            return output,rows
        a = dict(run=dict(tests=["-ValeShelter=5","-ValePressure"]))
        b = dict(run=dict(tests=["-ValeShelter=5","-ValePressureStudy"]),study=True)
        with patch.object(activity,"phases",side_effect=[capture(.002,0.),capture(.005,.36)]):
            proof = activity.compare((a,""),(b,""))
            self.assertEqual(proof["layers"]["GrassVerge"]["paired_delta_ms"],[.36,.36])
            self.assertEqual(proof["layers"]["Spruce"]["paired_delta_ms"],[0.,0.])
            self.assertAlmostEqual(proof["gpuMs"]["median_delta"],.405)
        with patch.object(activity,"phases",side_effect=[capture(.002,0.),capture(.005,.36,5.)]):
            with self.assertRaises(ValueError):
                activity.compare((a,""),(b,""))
        with self.assertRaises(ValueError):
            activity.compare((a,""),(dict(b,render=dict(cap=120.)),""))

    def test_matched_profile_stops(self):
        source="stop,seconds,frameMs,gameMs,renderMs,gpuMs,draws,primitives,x,y,z\n"
        count=len(activity.STOPS)
        poses="".join(f"VALE_SHOT Vale_{i:02} character 0 first 0 at V(X=0) yaw -6.00\n"
                      for i in range(1,count+1))
        with TemporaryDirectory() as root:
            for name in ("before","after"):
                directory=Path(root)/name
                directory.mkdir()
                lines=[source]
                for i in range(1,count+1):
                    cost=15.+.1*i+(.12 if name=="after" else 0.)
                    lines.extend(f"{i},{s+.98},17.,4.,5.,{cost},759,10241,0,{i},0\n" for s in range(7))
                (directory/"ValeFrames.csv").write_text("".join(lines),encoding="utf-8")
            a=dict(label="before",run=dict(tests=["-ValeProfile","-ValePressure"]))
            b=dict(label="after",run=dict(tests=["-ValeProfile","-ValePressureStudy"]),study=True)
            with patch.object(activity,"session",side_effect=lambda name:Path(root)/name):
                result=activity.compare((a,poses),(b,poses))
                self.assertEqual(result["gpuMs"]["paired_delta"],[.12]*count)
                self.assertEqual(result["stops"]["Greywood"]["gpu_seconds"]["paired_delta"],[.12]*7)
                with self.assertRaises(ValueError):
                    activity.compare((a,poses),(b,poses.replace("yaw -6.","yaw -3.")))


if __name__=="__main__":
    unittest.main()
