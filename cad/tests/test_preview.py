"""The preview session.

These cover what the session already does. The feature is not finished --
see TASK_SPECIFICATION.md.
"""

import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftfunctions.preview import PreviewSession, begin_preview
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


if __name__ == "__main__":
    unittest.main()
