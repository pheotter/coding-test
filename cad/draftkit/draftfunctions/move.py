# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2009, 2010 Yorik van Havre <yorik@uncreated.net>        *
# *   Copyright (c) 2009, 2010 Ken Cline <cline@frii.com>                   *
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""Move objects from one position to another."""

import FreeCAD as App

from draftmake import make_copy
from draftmake import make_wire
from draftutils import gui_utils
from draftutils import params
from draftutils import utils


def move(selection, vector, copy=False):
    """move(selection, vector, [copy])

    Move or copy the selected objects by `vector`.

    Parameters
    ----------
    selection: a single object or a list of objects
    vector: App.Vector
        Delta vector, in global coordinates.
    copy: bool, optional
        If `True` the originals are left alone and moved copies are made.

    Returns
    -------
    The moved object, or the list of moved objects.
    """
    utils.type_check([(vector, App.Vector), (copy, bool)], "move")
    if not isinstance(selection, list):
        selection = [selection]
    if not selection:
        return None

    objs = utils.filter_objects(utils.get_group_contents(selection), copy)
    if not objs:
        return None

    newobjs = []
    newgroups = {}

    if copy:
        for obj in objs:
            if obj.isDerivedFrom("App::DocumentObjectGroup") and obj.Name not in newgroups:
                newgroups[obj.Name] = obj.Document.addObject(
                    obj.TypeId, utils.get_real_name(obj.Name)
                )

    for obj in objs:
        newobj = None

        if obj.isDerivedFrom("App::DocumentObjectGroup"):
            newobj = newgroups[obj.Name] if copy else obj

        elif hasattr(obj, "Placement"):
            newobj = make_copy.make_copy(obj) if copy else obj
            newobj.Placement.move(vector)

        if newobj is not None:
            newobjs.append(newobj)
            if copy:
                for parent in obj.InList:
                    if parent.isDerivedFrom("App::DocumentObjectGroup") and parent in objs:
                        newgroups[parent.Name].addObject(newobj)

    if not copy or params.get_param("selectBaseObjects"):
        gui_utils.select(objs)
    else:
        gui_utils.select(newobjs)

    return newobjs[0] if len(newobjs) == 1 else newobjs


def move_vertex(obj, vert_idx, vector):
    """Move one vertex of a Draft Wire. Works in the object's own frame."""
    glp = obj.getGlobalPlacement()
    local = glp.Rotation.inverted().multVec(vector)
    points = list(obj.Points)
    points[vert_idx] = points[vert_idx].add(local)
    obj.Points = points


def move_edge(obj, edge_idx, vector):
    """Move one edge of a Draft Wire, i.e. both of its vertices.

    The last edge of a CLOSED wire runs from the last point back to the first,
    so its far end is point 0, not point `edge_idx + 1`.
    """
    move_vertex(obj, edge_idx, vector)
    if utils.is_closed_edge(edge_idx, obj):
        move_vertex(obj, 0, vector)
    else:
        move_vertex(obj, edge_idx + 1, vector)


def copy_moved_edge(obj, edge_idx, vector):
    """Make a new line from one moved edge of a Draft Wire."""
    glp = obj.getGlobalPlacement()
    vertex1 = glp.multVec(obj.Points[edge_idx]).add(vector)
    if utils.is_closed_edge(edge_idx, obj):
        vertex2 = glp.multVec(obj.Points[0]).add(vector)
    else:
        vertex2 = glp.multVec(obj.Points[edge_idx + 1]).add(vector)
    newobj = make_wire.make_line(vertex1, vertex2, doc=obj.Document)
    gui_utils.format_object(newobj, obj)
    return newobj
