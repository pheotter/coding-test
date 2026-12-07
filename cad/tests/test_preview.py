"""The preview session.

These cover what the session already does. The feature is not finished --
see TASK_SPECIFICATION.md.
"""

import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftfunctions.preview import PreviewSession, begin_preview
from draftmake.make_array import make_ortho_array
from draftmake.make_wire import make_rectangle
from draftutils import gui_utils


class TestPreviewSession(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.b = make_rectangle(4, 4, doc=self.doc)
        self.b.Placement = App.Placement(App.Vector(0, 50, 0), App.Rotation())
        self.doc.recompute()

    def test_a_session_needs_at_least_one_object(self):
        with self.assertRaises(ValueError):
            PreviewSession([])

    def test_a_new_session_is_active_and_shows_nothing_yet(self):
        s = begin_preview([self.a])
        self.assertTrue(s.is_active)
        self.assertTrue(s.transform.isIdentity())
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_the_originals_are_remembered(self):
        s = begin_preview([self.a, self.b])
        self.assertTrue(s.original_placement(self.b).Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_a_previewed_move_shows_on_every_object_in_the_set(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(10, 50, 0), 1e-9))

    def test_a_new_move_replaces_the_previous_preview(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        s.move(App.Vector(12, 0, 0))

        self.assertEqual(self.a.Placement.Base, App.Vector(12, 0, 0))
        self.assertEqual(self.b.Placement.Base, App.Vector(12, 50, 0))

        s.move(App.Vector())
        self.assertEqual(self.a.Placement.Base, App.Vector())
        self.assertEqual(self.b.Placement.Base, App.Vector(0, 50, 0))

    def test_a_previewed_rotation_turns_the_set_about_one_centre(self):
        s = begin_preview([self.a, self.b])
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(-50, 0, 0), 1e-6))

    def test_a_rotation_replaces_a_move_preview(self):
        s = begin_preview([self.b])
        s.move(App.Vector(10, 0, 0))
        self.assertEqual(self.b.Placement.Base, App.Vector(10, 50, 0))

        s.rotate(90, App.Vector(), App.Vector(0, 0, 1))

        self.assertEqual(self.b.Placement.Base, App.Vector(-50, 0, 0))
        self.assertTrue(self.b.Placement.Rotation.isSame(App.Rotation(App.Vector(0, 0, 1), 90)))

    def test_cancel_puts_the_previewed_objects_back(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_cancel_ends_the_session(self):
        s = begin_preview([self.a])
        s.cancel()
        self.assertFalse(s.is_active)

    def test_cancel_is_safe_to_call_twice(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_commit_ends_the_session(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.commit()
        self.assertFalse(s.is_active)

    def test_commit_keeps_the_placement_shown_in_the_preview(self):
        s = begin_preview([self.b])
        s.move(App.Vector(10, 0, 0))
        shown = s.placements()[self.b.Name]

        s.commit()

        self.assertEqual(self.b.Placement.Base, App.Vector(10, 50, 0))
        self.assertTrue(self.b.Placement.isSame(shown))

    def test_one_undo_restores_the_placement_before_the_session(self):
        s = begin_preview([self.b], label="Move preview")
        s.move(App.Vector(10, 0, 0))
        s.move(App.Vector(12, 0, 0))
        s.commit()

        self.assertEqual(self.doc.UndoNames, ["Move preview"])
        self.assertTrue(self.doc.undo())
        self.assertEqual(self.b.Placement.Base, App.Vector(0, 50, 0))
        self.assertFalse(self.doc.undo())

    def test_cancel_keeps_the_existing_undo_history(self):
        self.doc.openTransaction("Earlier move")
        self.a.Placement = App.Placement(App.Vector(5, 0, 0), App.Rotation())
        self.doc.recompute()
        self.doc.commitTransaction()

        s = begin_preview([self.a])
        s.move(App.Vector(12, 0, 0))
        s.cancel()

        self.assertEqual(self.a.Placement.Base, App.Vector(5, 0, 0))
        self.assertEqual(self.doc.UndoNames, ["Earlier move"])
        self.assertTrue(self.doc.undo())
        self.assertEqual(self.a.Placement.Base, App.Vector())

    def _assert_array_positions(self, array, x):
        self.assertEqual(
            [placement.Base for placement in array.PlacementList],
            [App.Vector(x, 50, 0), App.Vector(x + 20, 50, 0)],
        )

    def _preview_array_base_move(self):
        array = make_ortho_array(
            self.b, v_x=App.Vector(20, 0, 0), n_x=2, n_y=1, n_z=1, doc=self.doc,
        )
        self._assert_array_positions(array, 0)
        s = begin_preview([self.b])
        s.move(App.Vector(10, 0, 0))
        self._assert_array_positions(array, 10)
        return s, array

    def test_commit_keeps_the_dependent_array_placements_shown_in_the_preview(self):
        s, array = self._preview_array_base_move()
        s.commit()
        self._assert_array_positions(array, 10)

    def test_cancel_restores_dependent_array_placements(self):
        s, array = self._preview_array_base_move()
        s.cancel()
        self._assert_array_positions(array, 0)
        self.doc.recompute()
        self._assert_array_positions(array, 0)

    def test_undo_restores_dependent_array_placements_after_commit(self):
        s, array = self._preview_array_base_move()
        s.commit()
        self.assertTrue(self.doc.undo())
        self._assert_array_positions(array, 0)

    def test_preview_moves_an_array_and_its_selected_base_together(self):
        array = make_ortho_array(
            self.b, v_x=App.Vector(20, 0, 0), n_x=2, n_y=1, n_z=1, doc=self.doc,
        )
        s = begin_preview([array, self.b])
        # The array moves as a whole; its base is left out of the session so
        # the elements are not moved twice.
        self.assertEqual(s.objects, [array])
        s.move(App.Vector(10, 0, 0))

        self.assertEqual(self.b.Placement.Base, App.Vector(0, 50, 0))
        self._assert_array_positions(array, 10)
        self.assertAlmostEqual(array.Shape.BoundBox.XMin, 10)
        self.assertAlmostEqual(array.Shape.BoundBox.XMax, 34)

        s.commit()
        array.touch()
        self.doc.recompute()
        self._assert_array_positions(array, 10)
        self.assertAlmostEqual(array.Shape.BoundBox.XMin, 10)
        self.assertAlmostEqual(array.Shape.BoundBox.XMax, 34)

        self.assertTrue(self.doc.undo())
        self._assert_array_positions(array, 0)
        self.assertAlmostEqual(array.Shape.BoundBox.XMin, 0)

    def test_rotating_an_array_and_its_selected_base_turns_the_array_rigidly(self):
        array = make_ortho_array(
            self.b, v_x=App.Vector(20, 0, 0), n_x=2, n_y=1, n_z=1, doc=self.doc,
        )
        # Before: two 4 x 4 squares at x = 0 and x = 20, y = 50.
        s = begin_preview([array, self.b])
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))

        # A 90 degree turn about the origin maps (x, y) to (-y, x): the
        # elements now stand along y, at y = 0 and y = 20, x = -50.
        box = array.Shape.BoundBox
        self.assertAlmostEqual(box.XMin, -54)
        self.assertAlmostEqual(box.XMax, -50)
        self.assertAlmostEqual(box.YMin, 0)
        self.assertAlmostEqual(box.YMax, 24)
        got = [(round(p.Base.x, 6), round(p.Base.y, 6)) for p in array.PlacementList]
        self.assertEqual(got, [(-50, 0), (-50, 20)])

        s.cancel()
        self._assert_array_positions(array, 0)

    def test_previewing_only_an_array_updates_its_placement_list(self):
        array = make_ortho_array(
            self.b, v_x=App.Vector(20, 0, 0), n_x=2, n_y=1, n_z=1, doc=self.doc,
        )
        s = begin_preview(array)
        s.move(App.Vector(10, 0, 0))

        self.assertEqual(self.b.Placement.Base, App.Vector(0, 50, 0))
        self._assert_array_positions(array, 10)
        self.assertAlmostEqual(array.Shape.BoundBox.XMin, 10)

        s.cancel()
        self._assert_array_positions(array, 0)
        self.assertAlmostEqual(array.Shape.BoundBox.XMin, 0)

    def test_an_ended_session_refuses_further_transforms(self):
        s = begin_preview([self.a])
        s.commit()
        with self.assertRaises(RuntimeError):
            s.move(App.Vector(1, 0, 0))

    def test_commit_selects_what_it_committed(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(1, 0, 0))
        s.commit()
        self.assertEqual(gui_utils.get_selection(), [self.a, self.b])

    def test_a_session_over_one_object_is_accepted_without_a_list(self):
        s = begin_preview(self.a)
        self.assertEqual(s.objects, [self.a])

    def test_a_single_group_and_a_group_in_a_list_preview_nested_members(self):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        subgroup = self.doc.addObject("App::DocumentObjectGroup", "Subgroup")
        group.addObject(self.a)
        group.addObject(subgroup)
        subgroup.addObject(self.b)
        self.doc.recompute()

        for selection in (group, [group]):
            with self.subTest(passed_as_list=isinstance(selection, list)):
                s = begin_preview(selection)
                s.move(App.Vector(10, 0, 0))
                shown = s.placements()
                s.cancel()

                self.assertEqual(s.objects, [group, self.a, subgroup, self.b])
                self.assertEqual(shown[self.a.Name].Base, App.Vector(10, 0, 0))
                self.assertEqual(shown[self.b.Name].Base, App.Vector(10, 50, 0))


if __name__ == "__main__":
    unittest.main()
