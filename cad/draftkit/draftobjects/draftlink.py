# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""Base class for the Draft objects that place copies of another object.

An array does not own geometry of its own. It owns a LIST OF PLACEMENTS
derived from its parameters, and its shape is its base object's shape stamped
at each of them. `Count` and `PlacementList` are therefore derived properties:
after any recompute they must describe the shape the object is actually
showing.
"""

import FreeCAD as App
import Part

from draftobjects.base import DraftObject


class DraftLink(DraftObject):
    """A Draft object whose shape is copies of a base object's shape."""

    def __init__(self, obj, tp):
        self.use_link = False
        super().__init__(obj, tp)

    def attach(self, obj):
        self.onDocumentRestored(obj)

    def onDocumentRestored(self, obj):
        super().onDocumentRestored(obj)
        self.linkSetup(obj)

    def linkSetup(self, obj):
        pass

    def buildShape(self, obj, placement, placements):
        """Stamp the base shape at each placement and publish the result.

        `placements` are relative to the compound. Publish them in document
        coordinates by composing the array's own placement.
        """
        base = getattr(obj, "Base", None)

        if placements:
            obj.Count = len(placements)
            obj.PlacementList = [placement * element for element in placements]

            shapes = []
            if base is not None and base.Shape is not None:
                for pla in placements:
                    copy = base.Shape.copy()
                    copy.Placement = pla
                    shapes.append(copy)
            shape = Part.makeCompound(shapes)
            shape.Placement = placement
            obj.Shape = shape

        return not self.use_link
