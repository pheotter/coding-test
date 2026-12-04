# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2009, 2010 Yorik van Havre <yorik@uncreated.net>        *
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""Scale Draft objects about a centre."""

import FreeCAD as App

from draftmake import make_copy
from draftutils import gui_utils
from draftutils import params
from draftutils import utils


def scale_vector_from_center(vector, scale, center):
    """Scale a point away from `center` component-wise."""
    rel = vector.sub(center)
    return center.add(App.Vector(rel.x * scale.x, rel.y * scale.y, rel.z * scale.z))


def scale(objects, scale_factor=App.Vector(1, 1, 1), center=App.Vector(0, 0, 0),
          copy=False):
    """scale(objects, [scale_factor], [center], [copy])

    Scale the points of a Draft Wire, and the placement of anything else, away
    from `center`.

    A non-uniform factor cannot be expressed as a placement, so only objects
    that carry their own points can be scaled non-uniformly; everything else
    has its position scaled and its size left alone.
    """
    if not isinstance(objects, list):
        objects = [objects]
    if not objects:
        return None

    objs = utils.filter_objects(utils.get_group_contents(objects), copy)
    newobjs = []

    for obj in objs:
        newobj = make_copy.make_copy(obj) if copy else obj

        if utils.get_type(newobj) == "Wire":
            glp = newobj.getGlobalPlacement()
            points = [
                glp.inverse().multVec(
                    scale_vector_from_center(glp.multVec(p), scale_factor, center)
                )
                for p in newobj.Points
            ]
            newobj.Points = points
        elif hasattr(newobj, "Placement"):
            pla = newobj.Placement
            pla.Base = scale_vector_from_center(pla.Base, scale_factor, center)
            newobj.Placement = pla

        newobjs.append(newobj)

    if not copy or params.get_param("selectBaseObjects"):
        gui_utils.select(objs)
    else:
        gui_utils.select(newobjs)

    return newobjs[0] if len(newobjs) == 1 else newobjs
