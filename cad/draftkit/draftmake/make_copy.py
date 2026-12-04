# SPDX-License-Identifier: LGPL-2.1-or-later
"""Copy an object within its document."""

import FreeCAD as App


def make_copy(obj, force=None, reparent=False):
    """Return a new object with the same type, properties and proxy state."""
    doc = obj.Document
    return doc.copyObject(obj)
