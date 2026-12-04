# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2009, 2010 Yorik van Havre <yorik@uncreated.net>        *
# *   Copyright (c) 2009, 2010 Ken Cline <cline@frii.com>                   *
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *                                                                         *
# *   This program is free software; you can redistribute it and/or modify  *
# *   it under the terms of the GNU Lesser General Public License (LGPL)    *
# *   as published by the Free Software Foundation; either version 2 of     *
# *   the License, or (at your option) any later version.                   *
# *   for detail see the LICENCE text file.                                 *
# ***************************************************************************
"""Vector math for the Draft workbench.

Preference lookups have been replaced by the module-level `PRECISION`, and the
rotation matrix is applied directly rather than through `FreeCAD.Matrix`; the
mathematics is unchanged.
"""

import math

from FreeCAD import Vector

PRECISION = 6


def precision():
    """Number of fractional decimal digits used when comparing vectors."""
    return PRECISION


def typecheck(args_and_types, name="?"):
    """Check that the arguments are instances of certain types."""
    for v, t in args_and_types:
        if not isinstance(v, t):
            raise TypeError("fcvec." + str(name))


def tup(u, array=False):
    """Return a tuple or a list with the coordinates of a vector."""
    typecheck([(u, Vector)], "tup")
    if array:
        return [u.x, u.y, u.z]
    return (u.x, u.y, u.z)


def neg(u):
    """Return the negative of a given vector."""
    typecheck([(u, Vector)], "neg")
    return Vector(-u.x, -u.y, -u.z)


def scale(u, scalar):
    """Scale (multiply) a vector by a scalar factor."""
    typecheck([(u, Vector), (scalar, (int, float))], "scale")
    return Vector(u.x * scalar, u.y * scalar, u.z * scalar)


def scaleTo(u, length):
    """Scale a vector so that its magnitude equals `length`."""
    typecheck([(u, Vector), (length, (int, float))], "scaleTo")
    if u.Length == 0:
        return Vector(u)
    a = length / u.Length
    return Vector(u.x * a, u.y * a, u.z * a)


def dist(u, v):
    """Return the distance between two points."""
    typecheck([(u, Vector), (v, Vector)], "dist")
    return u.sub(v).Length


def isNull(vector, precision=None):
    """True when every component of the vector rounds to zero."""
    if precision is None:
        precision = PRECISION
    return (round(vector.x, precision) == 0
            and round(vector.y, precision) == 0
            and round(vector.z, precision) == 0)


def equals(u, v, precision=None):
    """Check for equality between two vectors, to `precision` decimals."""
    typecheck([(u, Vector), (v, Vector)], "equals")
    return isNull(u.sub(v), precision)


def rounded(v, precision=None):
    """Return a vector with each component rounded to `precision` decimals."""
    if precision is None:
        precision = PRECISION
    return Vector(round(v.x, precision), round(v.y, precision), round(v.z, precision))


def angle(u, v=Vector(1, 0, 0), normal=Vector(0, 0, 1)):
    """Return the angle in radians between two vectors.

    The sign follows the cross product measured against `normal`.
    """
    typecheck([(u, Vector), (v, Vector)], "angle")
    ll = u.Length * v.Length
    if ll == 0:
        return 0
    dp = u.dot(v) / ll
    dp = max(-1.0, min(1.0, dp))
    ang = math.acos(dp)
    coeff = normal.dot(u.cross(v))
    return ang if coeff >= 0 else -ang


def project(u, v):
    """Project the first vector onto the second one."""
    typecheck([(u, Vector), (v, Vector)], "project")
    dp = v.dot(v)
    if dp == 0:
        return Vector(0, 0, 0)
    return scale(v, u.dot(v) / dp)


def rotate2D(u, angle_rad):
    """Rotate a vector around the Z axis, in the 2D graphics convention."""
    x_rot = math.cos(-angle_rad) * u.x - math.sin(-angle_rad) * u.y
    y_rot = math.sin(-angle_rad) * u.x + math.cos(-angle_rad) * u.y
    return Vector(x_rot, y_rot, u.z)


def rotate(u, angle_rad, axis=Vector(0, 0, 1)):
    """Rotate the vector by `angle_rad` radians around `axis`.

    Uses the Rodrigues 3x3 rotation matrix; an angle of zero returns the
    original vector.
    """
    typecheck([(u, Vector), (angle_rad, (int, float)), (axis, Vector)], "rotate")
    if angle_rad == 0:
        return u

    L = axis.Length
    x, y, z = axis.x / L, axis.y / L, axis.z / L
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    t = 1 - c

    xyt, xzt, yzt = x * y * t, x * z * t, y * z * t
    xs, ys, zs = x * s, y * s, z * s

    return Vector(
        (c + x * x * t) * u.x + (xyt - zs) * u.y + (xzt + ys) * u.z,
        (xyt + zs) * u.x + (c + y * y * t) * u.y + (yzt - xs) * u.z,
        (xzt - ys) * u.x + (yzt + xs) * u.y + (c + z * z * t) * u.z,
    )


def find(vector, vlist, precision=None):
    """Return the index of `vector` in `vlist`, or None."""
    typecheck([(vector, Vector), (vlist, list)], "find")
    for i, v in enumerate(vlist):
        if equals(vector, v, precision):
            return i
    return None


def closest(vector, vlist, return_length=False):
    """Index of the closest point in `vlist` (and optionally the distance)."""
    typecheck([(vector, Vector), (vlist, list)], "closest")
    best = None
    best_d = float("inf")
    for i, v in enumerate(vlist):
        d = vector.sub(v).Length
        if d < best_d:
            best_d = d
            best = i
    return (best, best_d) if return_length else best


def removeDoubles(vlist, precision=None):
    """Remove consecutive duplicates from a list of vectors."""
    if len(vlist) < 2:
        return vlist
    out = [vlist[0]]
    for v in vlist[1:]:
        if not equals(out[-1], v, precision):
            out.append(v)
    return out


def isColinear(vlist, precision=None):
    """True when every vector in the list lies on one line."""
    if len(vlist) < 3:
        return True
    base = vlist[1].sub(vlist[0])
    for v in vlist[2:]:
        if not isNull(base.cross(v.sub(vlist[0])), precision):
            return False
    return True
