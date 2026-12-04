# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2009, 2010 Yorik van Havre <yorik@uncreated.net>        *
# *   Copyright (c) 2009, 2010 Ken Cline <cline@frii.com>                   *
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""Rotate objects around an axis through a centre."""

import math

import FreeCAD as App
import DraftVecUtils

from draftmake import make_copy
from draftmake import make_wire
from draftutils import gui_utils
from draftutils import params
from draftutils import utils


def rotate(selection, angle, center=App.Vector(0, 0, 0), axis=App.Vector(0, 0, 1),
           copy=False):
    """rotate(selection, angle, [center], [axis], [copy])

    Rotate or copy the selected objects.

    `angle` is in DEGREES. `center` and `axis` are in global coordinates.
    """
    utils.type_check([(angle, (float, int)), (center, App.Vector),
                      (axis, App.Vector), (copy, bool)], "rotate")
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
            # `center` is global, so the rotation composes on the left.
            newobj.Placement.rotate(center, axis, angle, comp=True)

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


def rotate_vector_from_center(vector, angle, axis, center):
    """Rotate a point about `center` by `angle` degrees around `axis`."""
    rv = vector.sub(center)
    rv = DraftVecUtils.rotate(rv, math.radians(angle), axis)
    return center.add(rv)


def rotate_vertex(obj, vert_idx, angle, center, axis):
    """Rotate one vertex of a Draft Wire about a global centre."""
    glp = obj.getGlobalPlacement()
    points = list(obj.Points)
    points[vert_idx] = glp.inverse().multVec(
        rotate_vector_from_center(glp.multVec(points[vert_idx]), angle, axis, center)
    )
    obj.Points = points


def rotate_edge(obj, edge_idx, angle, center, axis):
    """Rotate one edge of a Draft Wire, i.e. both of its vertices."""
    rotate_vertex(obj, edge_idx, angle, center, axis)
    if utils.is_closed_edge(edge_idx, obj):
        rotate_vertex(obj, 0, angle, center, axis)
    else:
        rotate_vertex(obj, edge_idx + 1, angle, center, axis)


def copy_rotated_edge(obj, edge_idx, angle, center, axis):
    """Make a new line from one rotated edge of a Draft Wire."""
    glp = obj.getGlobalPlacement()
    vertex1 = rotate_vector_from_center(glp.multVec(obj.Points[edge_idx]), angle, axis, center)
    if utils.is_closed_edge(edge_idx, obj):
        vertex2 = rotate_vector_from_center(glp.multVec(obj.Points[0]), angle, axis, center)
    else:
        vertex2 = rotate_vector_from_center(
            glp.multVec(obj.Points[edge_idx + 1]), angle, axis, center)
    newobj = make_wire.make_line(vertex1, vertex2, doc=obj.Document)
    gui_utils.format_object(newobj, obj)
    return newobj
