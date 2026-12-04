# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""The base class every scripted Draft object derives from."""


class DraftObject:
    """Base class for Draft scripted objects.

    The instance lives on the document object's `Proxy` attribute; the
    document calls `execute`, `onChanged` and `onDocumentRestored` on it.

    `Type` distinguishes Draft objects that share a C++ class: a Draft Wire
    and a Draft Circle are both `Part::Part2DObjectPython`, but their `Type`
    is "Wire" and "Circle".
    """

    def __init__(self, obj, tp="Unknown"):
        if obj:
            obj.Proxy = self
        self.Type = tp

    def onDocumentRestored(self, obj):
        """Called once for every scripted object when a document is reopened.

        The recorded property changes belong to the session that saved the
        file and mean nothing now, so they are dropped: whatever is still in
        that list would otherwise be read as "changed since the last execute"
        by the first recompute after the reopen. Every subclass that overrides
        this method has to chain up, on every path through it.
        """
        self.props_changed_clear()

    def execute(self, obj):
        pass

    def onChanged(self, obj, prop):
        pass

    # -- change tracking ---------------------------------------------------
    # A change to nothing but `Placement` does not alter an object's shape in
    # its own coordinate system, so the shape does not have to be rebuilt.
    # Skipping the rebuild is not only faster, it keeps the undo stack clean.

    def props_changed_store(self, prop):
        """Record a property that is about to change. Called from onChanged."""
        if not hasattr(self, "props_changed"):
            self.props_changed = [prop]
        else:
            self.props_changed.append(prop)

    def props_changed_clear(self):
        """Forget the recorded changes. Called just before execute returns."""
        if hasattr(self, "props_changed"):
            delattr(self, "props_changed")

    def props_changed_placement_only(self):
        """True when nothing but `Placement` changed since the last execute.

        `Shape` and `_LinkTouched` are removed first: they are consequences of
        a change, not changes in their own right.
        """
        if not hasattr(self, "props_changed"):
            return False
        props = set(self.props_changed)
        for prop in ("_LinkTouched", "Shape"):
            props.discard(prop)
        return props == {"Placement"}


_DraftObject = DraftObject
