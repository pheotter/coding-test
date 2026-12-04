# SPDX-License-Identifier: LGPL-2.1-or-later
"""Create a Draft Wire."""

import FreeCAD as App

from draftobjects.wire import Wire


def make_wire(points, placement=None, closed=False, doc=None):
    doc = doc or App.ActiveDocument
    if doc is None:
        raise RuntimeError("No active document.")
    obj = doc.addObject("Part::Part2DObjectPython", "Wire")
    Wire(obj)
    obj.Points = [App.Vector(p) for p in points]
    obj.Closed = bool(closed)
    if placement is not None:
        obj.Placement = App.Placement(placement)
    doc.recompute()
    return obj


def make_rectangle(length, width, placement=None, doc=None):
    return make_wire(
        [App.Vector(0, 0, 0), App.Vector(length, 0, 0),
         App.Vector(length, width, 0), App.Vector(0, width, 0)],
        placement=placement, closed=True, doc=doc,
    )


def make_line(p1, p2, doc=None):
    return make_wire([p1, p2], closed=False, doc=doc)
