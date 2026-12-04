"""Move, rotate and scale."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App
import DraftVecUtils

from draftfunctions.move import move, move_vertex, move_edge, copy_moved_edge
from draftfunctions.rotate import rotate, rotate_edge, rotate_vector_from_center
from draftfunctions.scale import scale
from draftmake.make_wire import make_rectangle, make_wire
from draftutils import utils


class TestVecUtils(unittest.TestCase):
    def test_rotate(self):
        out = DraftVecUtils.rotate(App.Vector(1, 0, 0), math.pi / 2)
        self.assertTrue(out.isEqual(App.Vector(0, 1, 0), 1e-9))

    def test_rotate_by_zero_returns_the_input(self):
        v = App.Vector(1, 2, 3)
        self.assertIs(DraftVecUtils.rotate(v, 0), v)

    def test_isNull_rounds_before_comparing(self):
        self.assertTrue(DraftVecUtils.isNull(App.Vector(0, 0, 1e-9)))
        self.assertFalse(DraftVecUtils.isNull(App.Vector(0, 0, 0.1)))

    def test_angle_is_signed_by_the_normal(self):
        self.assertAlmostEqual(DraftVecUtils.angle(App.Vector(0, 1, 0)), -math.pi / 2)
        self.assertAlmostEqual(
            DraftVecUtils.angle(App.Vector(0, 1, 0), App.Vector(1, 0, 0),
                                App.Vector(0, 0, -1)),
            math.pi / 2)

    def test_scaleTo_leaves_a_null_vector_alone(self):
        self.assertEqual(DraftVecUtils.scaleTo(App.Vector(), 10), App.Vector())


class TestModifiers(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_move(self):
        move(self.rect, App.Vector(3, 4, 0))
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_copy_leaves_the_original_alone(self):
        copy = move(self.rect, App.Vector(3, 4, 0), copy=True)
        self.assertIsNot(copy, self.rect)
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(copy.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_refuses_a_vector_that_is_not_one(self):
        with self.assertRaises(TypeError):
            move(self.rect, (3, 4, 0))

    def test_move_of_an_empty_selection_is_a_no_op(self):
        self.assertIsNone(move([], App.Vector(1, 0, 0)))

    def test_rotate_about_the_origin(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_rotate_about_the_objects_own_position_only_spins_it(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(10, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertAlmostEqual(math.degrees(self.rect.Placement.Rotation.Angle), 90)

    def test_rotate_vector_from_center(self):
        out = rotate_vector_from_center(App.Vector(1, 0, 0), 180,
                                        App.Vector(0, 0, 1), App.Vector(0, 0, 0))
        self.assertTrue(out.isEqual(App.Vector(-1, 0, 0), 1e-9))

    def test_a_closed_wire_has_an_edge_that_wraps_to_the_first_point(self):
        self.assertTrue(utils.is_closed_edge(3, self.rect))
        self.assertFalse(utils.is_closed_edge(2, self.rect))

    def test_moving_the_closing_edge_moves_the_last_and_the_first_point(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        after = self.rect.Points
        self.assertEqual(after[3], before[3].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[1], before[1])
        self.assertEqual(after[2], before[2])

    def test_moving_an_interior_edge_moves_consecutive_points(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 1, App.Vector(0, 0, 7))
        after = self.rect.Points
        self.assertEqual(after[1], before[1].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[2], before[2].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0])

    def test_moving_a_vertex_works_in_the_objects_own_frame(self):
        self.rect.Placement = App.Placement(App.Vector(),
                                            App.Rotation(App.Vector(0, 0, 1), 90))
        move_vertex(self.rect, 0, App.Vector(0, 1, 0))
        # the object is turned 90 degrees, so a global +Y move is a local +X move
        self.assertTrue(self.rect.Points[0].isEqual(App.Vector(1, 0, 0), 1e-9))

    def test_copy_moved_edge_makes_a_line_between_the_moved_ends(self):
        line = copy_moved_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        self.assertAlmostEqual(line.Shape.Length, 5)

    def test_rotate_edge_turns_both_of_its_points(self):
        rotate_edge(self.rect, 0, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Points[1].isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_uniform_scale_of_a_wire_scales_its_points(self):
        scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0))
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 200, places=6)

    def test_scale_copy_leaves_the_original_alone(self):
        copy = scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0), copy=True)
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 50, places=6)
        self.assertAlmostEqual(copy.Area, 200, places=6)

    def test_a_group_moves_its_contents(self):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        other = make_rectangle(4, 4, doc=self.doc)
        group.addObject(other)
        move(group, App.Vector(0, 0, 5))
        self.assertTrue(other.Placement.Base.isEqual(App.Vector(0, 0, 5), 1e-9))


if __name__ == "__main__":
    unittest.main()
