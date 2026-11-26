import unittest

from engineering.solo_reforcado_r7e import minimum_embedment, select_platform
from pkt_engine.errors import EngineError
from pkt_engine.parametric_geometry import Face


class SoloR7eReferenceTests(unittest.TestCase):
    def test_embutimento_floor_threshold_and_height(self):
        for height, expected in ((0, 0.40), (2.25, 0.40), (4, 0.40), (11, 1.10)):
            with self.subTest(height=height):
                self.assertAlmostEqual(minimum_embedment(height), expected)
        with self.assertRaises(EngineError):
            minimum_embedment(-1)

    def test_first_valid_with_slopes_and_both_sides(self):
        for direction in (-1, 1):
            for gradient in (-0.25, 0.25):
                offsets = []
                faces = [Face(direction*x, 12-3*x, 15-3*x) for x in (0, 1, 2)]

                def surface(x):
                    offsets.append(x)
                    return 10 + gradient*abs(x)

                hit = select_platform(faces, surface, 4, 'CE', direction=direction)
                self.assertEqual(hit.step, 2)
                self.assertEqual(hit.p72, (direction, 10+gradient*3))
                self.assertEqual(hit.p500, (direction*3, hit.p72[1]))
                self.assertEqual(hit.codigo_p99, 'CE')
                self.assertEqual(offsets, [direction*2, direction*3])

    def test_limits_last_of_thirty_and_fallback(self):
        faces = [Face(i, 29-i, 30-i) for i in range(30)]
        for target in (None, lambda _: None, lambda _: float('nan'), lambda _: -1):
            hit = select_platform(faces, target, 6, 'P', distance=0)
            self.assertEqual(hit.fallback_height, 6)
            self.assertIsNone(hit.p72)
        offsets = []
        def target(x):
            offsets.append(x)
            return 0
        hit = select_platform(faces, target, 6, 'P', distance=0)
        self.assertEqual(hit.step, 30)
        self.assertEqual(hit.p72, (29, 0))
        self.assertEqual(len(offsets), 30)
        with self.assertRaises(EngineError):
            select_platform(faces+[Face(30, -1, 0)], target, 6, 'P')
