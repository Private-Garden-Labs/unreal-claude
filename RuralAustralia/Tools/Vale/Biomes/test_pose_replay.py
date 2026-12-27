"""Verify quantization, sorting and custom data for the level readback checks."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Biomes import pose_replay as poses


class PoseTest(unittest.TestCase):
    def test_submerged_rotation(self):
        # A real unit quaternion whose W falls just across the fourth
        # decimal rounding boundary after the engine matrix roundtrip.
        q = [-.049310871921294935, -.1863061828415393, -.6657579955700392, .7208500090032185]
        row = dict(kind="Pondweed", variant="A", p=[-210.488, -47.952, 2.666], q=q,
                   scale=.8925699613515847, depth_m=2.1195939864045554,
                   speed_xy=[.024380052652596112, -.06504385031348224])
        group, data = poses.aquatic(row)
        self.assertEqual(group, "Pondweed_A")
        self.assertEqual(round(q[3]*1.e4), 7209)
        self.assertEqual(struct.unpack("<11i", data),
                         (-210488, -47952, 2666, -493, -1863, -6658, 7208, 8926, 21196, 244, -650))
        self.assertEqual(poses.aquatic(dict(row, q=[-v for v in q])), (group, data))

    def test_pasture_size(self):
        row = dict(plot="Gate", kind="SheepFescue", p=(2.5, -1., -.01),
                   q=(0., 0., 0., -1.), scale=(1.05, 1.05, .8))
        group, data = poses.pasture(row)
        self.assertEqual(group, "Gate.SheepFescue")
        self.assertEqual(struct.unpack("<10i", data), (2500, -1000, -10, 0, 0, 0, 10000, 10500, 10500, 8000))

    def test_sorting_and_custom_values(self):
        insect = dict(yaw=-140., cm=[-95.25, 32., 120.], scale=.875, phase=.125, flex=.475, species="Copper")
        other = dict(insect, cm=[7., 8., 95.25])
        first = struct.pack("<8i", -9525, 3200, 12000, 9397, -3420, 8750, 1250, 4750)
        second = struct.pack("<8i", 700, 800, 9525, 9397, -3420, 8750, 1250, 4750)
        actual = sha256(b"Copper"+b"".join(sorted([first, second]))).hexdigest()
        report = dict(placements=[insect, other], groups=dict(sha256=actual))
        self.assertEqual(poses.verify(report, poses.flight), actual)
        report["placements"].reverse()
        self.assertEqual(poses.verify(report, poses.flight), actual)
        insect["phase"] += .001
        with self.assertRaisesRegex(ValueError, "instance data"):
            poses.verify(report, poses.flight)


if __name__ == "__main__":
    unittest.main()
