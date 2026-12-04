"""The document, property and recompute framework."""

import unittest

from tests import _path  # noqa: F401

import FreeCAD as App
from draftmake.make_wire import make_rectangle, make_wire
from draftmake.make_array import make_ortho_array


class TestDocument(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc

    def test_a_wire_builds_its_shape_on_recompute(self):
        w = make_rectangle(10, 5, doc=self.doc)
        self.assertEqual(len(w.Shape.Edges), 4)
        self.assertAlmostEqual(w.Shape.Length, 30)
        self.assertAlmostEqual(w.Area, 50)

    def test_points_are_local_and_placement_puts_them_in_the_world(self):
        w = make_rectangle(10, 5, doc=self.doc)
        w.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()
        self.assertEqual(w.Points[0], App.Vector(0, 0, 0))
        self.assertAlmostEqual(w.Shape.BoundBox.XMin, 100)

    def test_changing_a_property_touches_the_object(self):
        w = make_rectangle(10, 5, doc=self.doc)
        self.assertFalse(w.isTouched)
        w.Closed = False
        self.assertTrue(w.isTouched)
        self.doc.recompute()
        self.assertFalse(w.isTouched)

    def test_an_array_depends_on_its_base(self):
        w = make_rectangle(10, 5, doc=self.doc)
        a = make_ortho_array(w, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.assertIn(w, a.OutList)
        self.assertIn(a, w.InList)

    def test_recompute_runs_dependents_of_a_changed_object(self):
        w = make_rectangle(10, 5, doc=self.doc)
        a = make_ortho_array(w, n_x=3, n_y=1, n_z=1, doc=self.doc)
        w.Placement = App.Placement(App.Vector(0, 0, 25), App.Rotation())
        self.doc.recompute()
        self.assertTrue(a.PlacementList[0].Base.isEqual(App.Vector(0, 0, 25), 1e-9))

    def test_abort_transaction_restores_the_document(self):
        w = make_rectangle(10, 5, doc=self.doc)
        self.doc.openTransaction("edit")
        w.Placement = App.Placement(App.Vector(50, 0, 0), App.Rotation())
        self.doc.abortTransaction()
        self.assertTrue(self.doc.getObject(w.Name).Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_undo_walks_back_one_committed_transaction(self):
        w = make_rectangle(10, 5, doc=self.doc)
        self.doc.openTransaction("edit")
        w.Placement = App.Placement(App.Vector(50, 0, 0), App.Rotation())
        self.doc.commitTransaction()
        self.assertTrue(self.doc.undo())
        self.assertTrue(self.doc.getObject(w.Name).Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_save_and_reopen_keeps_the_parameters(self):
        w = make_wire([App.Vector(0, 0, 0), App.Vector(3, 4, 0)], doc=self.doc)
        buf = self.doc.saveToBuffer()
        w.Points = [App.Vector(0, 0, 0), App.Vector(1, 1, 0)]
        self.doc.restoreFromBuffer(buf)
        again = self.doc.getObject(w.Name)
        self.assertEqual(again.Points[1], App.Vector(3, 4, 0))

    def test_copyObject_produces_an_independent_object(self):
        w = make_rectangle(10, 5, doc=self.doc)
        c = self.doc.copyObject(w)
        self.assertIsNot(c, w)
        c.Placement = App.Placement(App.Vector(1, 2, 3), App.Rotation())
        self.assertTrue(w.Placement.Base.isEqual(App.Vector(), 1e-9))


if __name__ == "__main__":
    unittest.main()
