# SPDX-License-Identifier: LGPL-2.1-or-later
"""Factories for the three kinds of Draft Array."""

import FreeCAD as App

from draftobjects.array import Array


def _new_array(base_object, doc=None):
    doc = doc or base_object.Document
    obj = doc.addObject("Part::FeaturePython", "Array")
    Array(obj)
    obj.Base = base_object
    return obj


def make_ortho_array(base_object, v_x=App.Vector(50, 0, 0), v_y=App.Vector(0, 50, 0),
                     v_z=App.Vector(0, 0, 50), n_x=2, n_y=2, n_z=1, doc=None):
    obj = _new_array(base_object, doc)
    obj.ArrayType = "ortho"
    obj.IntervalX = App.Vector(v_x)
    obj.IntervalY = App.Vector(v_y)
    obj.IntervalZ = App.Vector(v_z)
    obj.NumberX = n_x
    obj.NumberY = n_y
    obj.NumberZ = n_z
    obj.Document.recompute()
    return obj


def make_polar_array(base_object, number=5, angle=360.0,
                     center=App.Vector(0, 0, 0), axis=App.Vector(0, 0, 1),
                     interval_axis=App.Vector(0, 0, 0), doc=None):
    obj = _new_array(base_object, doc)
    obj.ArrayType = "polar"
    obj.NumberPolar = number
    obj.Angle = angle
    obj.Center = App.Vector(center)
    obj.Axis = App.Vector(axis)
    obj.IntervalAxis = App.Vector(interval_axis)
    obj.Document.recompute()
    return obj


def make_circular_array(base_object, r_distance=50, tan_distance=25,
                        number=3, symmetry=1, axis=App.Vector(0, 0, 1),
                        center=App.Vector(0, 0, 0), doc=None):
    obj = _new_array(base_object, doc)
    obj.ArrayType = "circular"
    obj.RadialDistance = r_distance
    obj.TangentialDistance = tan_distance
    obj.NumberCircles = number
    obj.Symmetry = symmetry
    obj.Axis = App.Vector(axis)
    obj.Center = App.Vector(center)
    obj.Document.recompute()
    return obj
