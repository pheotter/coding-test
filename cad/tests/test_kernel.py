"""The placement algebra everything else is built on."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App


class TestVector(unittest.TestCase):
    def test_arithmetic(self):
        a = App.Vector(1, 2, 3)
        b = App.Vector(4, 5, 6)
        self.assertEqual(a.add(b), App.Vector(5, 7, 9))
        self.assertEqual(a.sub(b), App.Vector(-3, -3, -3))
        self.assertEqual(a.dot(b), 32)
        self.assertEqual(App.Vector(1, 0, 0).cross(App.Vector(0, 1, 0)), App.Vector(0, 0, 1))

    def test_multiply_is_in_place(self):
        v = App.Vector(1, 0, 0)
        out = v.multiply(3)
        self.assertEqual(v, App.Vector(3, 0, 0))
        self.assertIs(out, v)

    def test_length_and_normalize(self):
        self.assertAlmostEqual(App.Vector(3, 4, 0).Length, 5)
        self.assertEqual(App.Vector(0, 7, 0).normalize(), App.Vector(0, 1, 0))


class TestRotation(unittest.TestCase):
    def test_axis_angle_round_trip(self):
        r = App.Rotation(App.Vector(0, 0, 1), 90)
        self.assertAlmostEqual(math.degrees(r.Angle), 90)
        self.assertEqual(r.Axis, App.Vector(0, 0, 1))

    def test_rotating_a_vector(self):
        r = App.Rotation(App.Vector(0, 0, 1), 90)
        out = r.multVec(App.Vector(1, 0, 0))
        self.assertTrue(out.isEqual(App.Vector(0, 1, 0), 1e-9))

    def test_composition_is_not_commutative(self):
        a = App.Rotation(App.Vector(0, 0, 1), 90)
        b = App.Rotation(App.Vector(1, 0, 0), 90)
        self.assertFalse(a.multiply(b).isSame(b.multiply(a), 1e-9))

    def test_inverse(self):
        r = App.Rotation(App.Vector(0, 1, 0), 33)
        self.assertTrue(r.multiply(r.inverted()).isIdentity())


class TestPlacement(unittest.TestCase):
    def test_multVec_is_rotate_then_translate(self):
        p = App.Placement(App.Vector(10, 0, 0), App.Rotation(App.Vector(0, 0, 1), 90))
        self.assertTrue(p.multVec(App.Vector(1, 0, 0)).isEqual(App.Vector(10, 1, 0), 1e-9))

    def test_three_argument_form_rotates_about_a_centre(self):
        # a quarter turn about (10, 0, 0) takes the origin to (10, -10, 0)
        p = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90),
                          App.Vector(10, 0, 0))
        self.assertTrue(p.multVec(App.Vector(0, 0, 0)).isEqual(App.Vector(10, -10, 0), 1e-9))

    def test_product_applies_the_right_operand_first(self):
        t = App.Placement(App.Vector(10, 0, 0), App.Rotation())
        r = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90))
        self.assertTrue((t * r).multVec(App.Vector(1, 0, 0)).isEqual(App.Vector(10, 1, 0), 1e-9))
        self.assertTrue((r * t).multVec(App.Vector(1, 0, 0)).isEqual(App.Vector(-0, 11, 0), 1e-9))

    def test_inverse(self):
        p = App.Placement(App.Vector(3, -4, 5), App.Rotation(App.Vector(1, 1, 0), 37))
        self.assertTrue((p * p.inverse()).isIdentity(1e-9))

    def test_move_is_global(self):
        p = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 90))
        p.move(App.Vector(1, 0, 0))
        self.assertTrue(p.Base.isEqual(App.Vector(1, 0, 0), 1e-9))

    def test_rotate_comp_true_matches_a_shape_rotation(self):
        # comp=True reads `center` in global coordinates
        p = App.Placement(App.Vector(10, 0, 0), App.Rotation())
        p.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90, comp=True)
        self.assertTrue(p.Base.isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_rotate_comp_false_reads_the_centre_in_the_local_frame(self):
        p = App.Placement(App.Vector(10, 0, 0), App.Rotation())
        p.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 90, comp=False)
        self.assertTrue(p.Base.isEqual(App.Vector(10, 0, 0), 1e-9))

    def test_the_two_agree_on_an_identity_placement(self):
        a = App.Placement()
        b = App.Placement()
        a.rotate(App.Vector(5, 0, 0), App.Vector(0, 0, 1), 45, comp=True)
        b.rotate(App.Vector(5, 0, 0), App.Vector(0, 0, 1), 45, comp=False)
        self.assertTrue(a.isSame(b, 1e-9))


if __name__ == "__main__":
    unittest.main()
