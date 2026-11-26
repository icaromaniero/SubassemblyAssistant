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

    def test_candidate_faces_cover_first_middle_last_and_preserve_width(self):
        for height, advance, width, direction, index in (
            (0.8, 0, 0.75, 1, 1),
            (1.5, 0.12, 2, -1, 3),
            (1.2, 0.20, 4.2, 1, 15),
            (0.65, 0.12, 2, -1, 30),
        ):
            with self.subTest(height=height, width=width, index=index):
                faces = [Face(direction*i*advance, -(i+1)*height, -i*height) for i in range(30)]
                queried = []
                level = -(index-0.5)*height
                def surface(x):
                    queried.append(x)
                    return level
                hit = select_platform(faces, surface, 3, 'E99' if direction < 0 else 'D99',
                                      distance=width, direction=direction)
                self.assertEqual((hit.step, len(queried)), (index, index))
                self.assertAlmostEqual(abs(hit.p500[0]-hit.p72[0]), width)
                self.assertEqual(hit.p72[1], hit.p500[1])
                self.assertAlmostEqual(minimum_embedment(-level), max(0.40, -0.10*level))

    def test_common_boundary_prefers_upper_face_and_missing_sample_advances(self):
        faces = [Face(0, -1, 0), Face(0.12, -2, -1), Face(0.24, -3, -2)]
        self.assertEqual(select_platform(faces, lambda _: -1, 3, 'D99').step, 1)
        elevations = iter((None, -1.5, -2.5))
        self.assertEqual(select_platform(faces, lambda _: next(elevations), 3, 'D99').step, 2)
        self.assertEqual(next(elevations), -2.5)

    def test_fixed_height_changes_course_count_without_targets(self):
        from engineering.solo_reforcado_r7e import profile_courses

        faces = [Face(i * 0.15, -i-1, -i) for i in range(30)]
        for height, expected in ((2.0, (2, 1)), (5.9, (6, 1)), (10.0, (10, 2))):
            with self.subTest(height=height):
                result = select_platform(faces, lambda _: None, height, 'P99')
                self.assertIsNone(result.step)
                self.assertEqual(result.fallback_height, height)
                self.assertEqual(profile_courses(result.fallback_height, 1), expected)

    def test_eg_hit_credits_buried_part_and_adds_half_courses(self):
        from engineering.solo_reforcado_r7e import profile_courses

        faces = [Face(i * 0.15, -i-1, -i) for i in range(12)]
        for elevation, expected in ((-0.9, (1, 1)), (-5.5, (6, 1)), (-11.9, (12, 3))):
            for side in (-1, 1):
                with self.subTest(elevation=elevation, side=side):
                    hit = select_platform(faces, lambda _: elevation, 4, 'P99', direction=side)
                    height = -hit.p72[1]
                    exposed, buried = profile_courses(height, 1)
                    self.assertEqual((exposed, buried), expected)
                    self.assertEqual(hit.step, exposed)
                    self.assertGreaterEqual(exposed + buried / 2 - height,
                                            minimum_embedment(height) - 1e-9)

    def test_profile_credits_buried_part_of_crossing_course(self):
        from engineering.solo_reforcado_r7e import profile_courses
        self.assertEqual(profile_courses(5.1, 1), (6, 0))
        self.assertEqual(profile_courses(5.9, 1), (6, 1))
        self.assertEqual(profile_courses(5.0, 1), (5, 1))
        self.assertEqual(profile_courses(7.8, 1.5), (6, 0))
        self.assertEqual(profile_courses(6.0, 1.5), (4, 1))

    def test_profile_intersects_surface_horizontally_without_fixed_width(self):
        from engineering.solo_reforcado_r7e import profile_platform

        def crossing(face_x, elevation, direction):
            self.assertAlmostEqual(face_x, direction * 0.75)
            self.assertEqual(elevation, -5.9)
            return face_x + direction * 3.25

        for direction in (-1, 1):
            with self.subTest(direction=direction):
                hit = profile_platform(-5.9, 1.0, 0.15, crossing, direction=direction)
                self.assertEqual(hit.step, 6)
                self.assertEqual(hit.p72, (direction * 0.75, -5.9))
                self.assertEqual(hit.p500, (direction * 4.0, -5.9))

        for invalid in (None, -1.0, 0.75):
            self.assertIsNone(profile_platform(-5.9, 1, 0.15, lambda *_: invalid, fallback_width=None))
        self.assertIsNone(profile_platform(-31, 1, 0.15, crossing))

    def test_profile_uses_horizontal_project_width_without_surface_crossing(self):
        from engineering.solo_reforcado_r7e import profile_platform

        for direction in (-1, 1):
            for crossing in (None, lambda *_: None, lambda x, y, side: x-side):
                with self.subTest(direction=direction, crossing=crossing):
                    hit = profile_platform(-5.9, 1, 0.15, crossing, direction=direction)
                    self.assertEqual(hit.p72, (direction*0.75, -5.9))
                    self.assertEqual(hit.p500, (direction*2.75, -5.9))

        self.assertIsNone(profile_platform(-5.9, 1, 0.15, None, fallback_width=0))
        self.assertIsNone(profile_platform(-31, 1, 0.15, None))
