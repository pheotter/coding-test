# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2026 FreeCAD Developers                                  *
# *   This program is free software under the LGPL; see LICENCE.             *
# ***************************************************************************
"""Previewable placement.

Move, Rotate and Scale each apply their transformation the moment they are
called. The interactive tools want to SHOW a transformation first and only
write it into the document when the user accepts it, and they want to do that
for a whole selection at once rather than one object at a time.

A `PreviewSession` holds a transformation over a set of objects. While the
session is open the document shows the transformed state; `commit` makes it
permanent as a single undoable step and `cancel` puts everything back.

STATUS: partially implemented. The session shows and commits a single
transformation over a plain list of objects. See TASK_SPECIFICATION.md for
the behaviour that is still owed.
"""

import FreeCAD as App

from draftutils import gui_utils
from draftutils import utils


class PreviewSession:
    """A transformation shown over a set of objects before it is committed."""

    def __init__(self, objects, label="Preview"):
        if isinstance(objects, list):
            self.objects = utils.filter_objects(utils.get_group_contents(objects))
        else:
            self.objects = [objects]

        if not self.objects:
            raise ValueError("A preview needs at least one object.")

        self.label = label
        self.document = self.objects[0].Document
        self.transform = App.Placement()
        self._originals = {obj.Name: App.Placement(obj.Placement) for obj in self.objects}
        self._active = True

    # -- state -------------------------------------------------------------
    @property
    def is_active(self):
        return self._active

    def original_placement(self, obj):
        """The placement `obj` had when the session opened."""
        return App.Placement(self._originals[obj.Name])

    def placements(self):
        """What the preview is currently showing, per object."""
        return {obj.Name: App.Placement(obj.Placement) for obj in self.objects}

    # -- driving the preview ----------------------------------------------
    def set_transform(self, placement):
        """Show a global transform relative to the session's original placements."""
        self._check_active()
        self.transform = App.Placement(placement)
        for obj in self.objects:
            obj.Placement = self.transform * self.original_placement(obj)
        self.document.recompute()
        return self

    def move(self, vector):
        """Show a translation by `vector`."""
        return self.set_transform(App.Placement(App.Vector(vector), App.Rotation()))

    def rotate(self, angle, center=App.Vector(0, 0, 0), axis=App.Vector(0, 0, 1)):
        """Show a rotation of `angle` degrees about `axis` through `center`."""
        return self.set_transform(
            App.Placement(App.Vector(0, 0, 0), App.Rotation(axis, angle), App.Vector(center))
        )

    # -- ending the session ------------------------------------------------
    def commit(self):
        """Write the previewed transformation into the document."""
        self._check_active()
        self.document.openTransaction(self.label)
        for obj in self.objects:
            # the preview is already showing the transformation; writing it
            # through the same composition makes it permanent
            obj.Placement = self.transform * obj.Placement
        self.document.recompute()
        self.document.commitTransaction()
        self._active = False
        gui_utils.select(self.objects)
        return self.objects

    def cancel(self):
        """Put every object back the way it was when the session opened."""
        if not self._active:
            return self.objects
        for obj in self.objects:
            obj.Placement = self.original_placement(obj)
        self._active = False
        return self.objects

    def _check_active(self):
        if not self._active:
            raise RuntimeError("This preview session has already ended.")


def begin_preview(objects, label="Preview"):
    """Open a preview session over `objects`."""
    return PreviewSession(objects, label=label)
