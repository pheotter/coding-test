# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2019 Eliud Cabrera Castillo <e.cabrera-castillo@tum.de>  *
# *   Copyright (c) 2020 FreeCAD Developers                                  *
# *   This program is free software under the LGPL; see LICENCE.             *
# ***************************************************************************
"""The Draft Array: copies of a base object at derived placements.

Three kinds of array share one class:

  ortho     copies along the global X, Y and Z axes
  polar     copies around an axis, covering an angle
  circular  copies in concentric rings around a centre

An array owns no geometry. It owns PARAMETERS, from which it derives a list of
placements, and its shape is its base object's shape stamped at each of them.
`Count` and `PlacementList` are derived: after any recompute they must
describe the shape the array is actually showing.
"""

import math

import FreeCAD as App
import DraftVecUtils

from draftutils.messages import _log, _wrn

from draftobjects.draftlink import DraftLink


class Array(DraftLink):
    """The Draft Array object."""

    def __init__(self, obj):
        super().__init__(obj, "Array")
        if obj:
            self.set_properties(obj)

    def attach(self, obj):
        self.set_properties(obj)
        super().attach(obj)

    def onDocumentRestored(self, obj):
        """Bring a file written by an older build up to date.

        `Count` arrived in v0.21 and `PlacementList` (for a non-link array) in
        v1.1. A file that already carries both needs nothing.
        """
        if hasattr(obj, "Count") and hasattr(obj, "PlacementList"):
            return

        if not hasattr(obj, "Count"):
            _log("v0.21, " + obj.Name + ", added property 'Count'")
        if not hasattr(obj, "PlacementList"):
            _log("v1.1, " + obj.Name + ", added hidden property 'PlacementList'")

        self.set_general_properties(obj)
        self.execute(obj)  # required to fill in Count and PlacementList

    # -- properties --------------------------------------------------------
    def set_properties(self, obj):
        """Set properties only if they don't exist."""
        self.set_ortho_properties(obj)
        self.set_polar_circular_properties(obj)
        self.set_polar_properties(obj)
        self.set_circular_properties(obj)
        # ArrayType must be attached after the others so onChanged works
        self.set_general_properties(obj)

    def set_general_properties(self, obj):
        properties = obj.PropertiesList

        if "Base" not in properties:
            obj.addProperty("App::PropertyLink", "Base", "Objects",
                            "The base object that will be duplicated", locked=True)
            obj.Base = None

        if "ArrayType" not in properties:
            obj.addProperty("App::PropertyEnumeration", "ArrayType", "Objects",
                            "The type of array to create.", locked=True)
            obj.ArrayType = ["ortho", "polar", "circular"]

        if "Fuse" not in properties:
            obj.addProperty("App::PropertyBool", "Fuse", "Objects",
                            "Fuse the copies where they touch (slower)", locked=True)
            obj.Fuse = False

        if "Count" not in properties:
            obj.addProperty("App::PropertyInteger", "Count", "Objects",
                            "Total number of elements in the array. Read-only: "
                            "it depends on the parameters of the array.", locked=True)
            obj.Count = 0
            obj.setEditorMode("Count", 1)

        if "PlacementList" not in properties:
            obj.addProperty("App::PropertyPlacementList", "PlacementList", "Objects",
                            "The placement of each array element in document coordinates", locked=True)
            obj.PlacementList = []

    def set_ortho_properties(self, obj):
        properties = obj.PropertiesList
        if "NumberX" not in properties:
            obj.addProperty("App::PropertyInteger", "NumberX", "Orthogonal array",
                            "Number of copies in X-direction", locked=True)
            obj.NumberX = 2
        if "NumberY" not in properties:
            obj.addProperty("App::PropertyInteger", "NumberY", "Orthogonal array",
                            "Number of copies in Y-direction", locked=True)
            obj.NumberY = 2
        if "NumberZ" not in properties:
            obj.addProperty("App::PropertyInteger", "NumberZ", "Orthogonal array",
                            "Number of copies in Z-direction", locked=True)
            obj.NumberZ = 1
        if "IntervalX" not in properties:
            obj.addProperty("App::PropertyVectorDistance", "IntervalX", "Orthogonal array",
                            "Distance and orientation of intervals in X-direction", locked=True)
            obj.IntervalX = App.Vector(50, 0, 0)
        if "IntervalY" not in properties:
            obj.addProperty("App::PropertyVectorDistance", "IntervalY", "Orthogonal array",
                            "Distance and orientation of intervals in Y-direction", locked=True)
            obj.IntervalY = App.Vector(0, 50, 0)
        if "IntervalZ" not in properties:
            obj.addProperty("App::PropertyVectorDistance", "IntervalZ", "Orthogonal array",
                            "Distance and orientation of intervals in Z-direction", locked=True)
            obj.IntervalZ = App.Vector(0, 0, 50)

    def set_polar_circular_properties(self, obj):
        properties = obj.PropertiesList
        if "Axis" not in properties:
            obj.addProperty("App::PropertyVector", "Axis", "Polar/circular array",
                            "The axis around which polar and circular elements "
                            "are created", locked=True)
            obj.Axis = App.Vector(0, 0, 1)
        if "Center" not in properties:
            obj.addProperty("App::PropertyVectorDistance", "Center", "Polar/circular array",
                            "Centre point for polar and circular arrays. "
                            "The 'Axis' passes through this point.", locked=True)
            obj.Center = App.Vector(0, 0, 0)
        if "AxisReference" not in properties:
            obj.addProperty("App::PropertyLinkGlobal", "AxisReference", "Objects",
                            "An object whose placement overrides 'Axis' and "
                            "'Center'. Leave empty to set them by hand.", locked=True)
            obj.AxisReference = None

    def set_polar_properties(self, obj):
        properties = obj.PropertiesList
        if "NumberPolar" not in properties:
            obj.addProperty("App::PropertyInteger", "NumberPolar", "Polar array",
                            "Number of copies in the polar direction", locked=True)
            obj.NumberPolar = 5
        if "IntervalAxis" not in properties:
            obj.addProperty("App::PropertyVectorDistance", "IntervalAxis", "Polar array",
                            "Distance and orientation of intervals in the "
                            "'Axis' direction", locked=True)
            obj.IntervalAxis = App.Vector(0, 0, 0)
        if "Angle" not in properties:
            obj.addProperty("App::PropertyAngle", "Angle", "Polar array",
                            "Angle to cover with copies", locked=True)
            obj.Angle = 360

    def set_circular_properties(self, obj):
        properties = obj.PropertiesList
        if "RadialDistance" not in properties:
            obj.addProperty("App::PropertyDistance", "RadialDistance", "Circular array",
                            "Distance between concentric circles", locked=True)
            obj.RadialDistance = 50
        if "TangentialDistance" not in properties:
            obj.addProperty("App::PropertyDistance", "TangentialDistance", "Circular array",
                            "Distance between copies in the same circle", locked=True)
            obj.TangentialDistance = 25
        if "NumberCircles" not in properties:
            obj.addProperty("App::PropertyInteger", "NumberCircles", "Circular array",
                            "Number of concentric circles. The 'Base' object "
                            "counts as one circle.", locked=True)
            obj.NumberCircles = 3
        if "Symmetry" not in properties:
            obj.addProperty("App::PropertyInteger", "Symmetry", "Circular array",
                            "How many symmetry planes the circular array has", locked=True)
            obj.Symmetry = 1

    # -- reacting to changes ----------------------------------------------
    def onChanged(self, obj, prop):
        self.props_changed_store(prop)
        self.show_and_hide(obj, prop)

    def show_and_hide(self, obj, prop):
        """Show and hide the properties the current array type does not use."""
        if prop == "AxisReference":
            mode = 1 if obj.AxisReference else 0
            obj.setEditorMode("Center", mode)
            obj.setEditorMode("Axis", mode)

        if prop == "ArrayType":
            ortho = ("NumberX", "NumberY", "NumberZ", "IntervalX", "IntervalY", "IntervalZ")
            polar = ("Axis", "Center", "NumberPolar", "Angle", "IntervalAxis")
            circular = ("Axis", "Center", "NumberCircles", "RadialDistance",
                        "TangentialDistance", "Symmetry")
            shown = {"ortho": ortho, "polar": polar, "circular": circular}.get(obj.ArrayType, ())
            for pr in set(ortho + polar + circular):
                obj.setPropertyStatus(pr, "-Hidden" if pr in shown else "Hidden")

    # -- recompute ---------------------------------------------------------
    def execute(self, obj):
        """Derive the placements and publish the shape."""
        if not obj.Base:
            self.props_changed_clear()
            return

        pl = obj.Placement
        axis = obj.Axis
        center = obj.Center

        if getattr(obj, "AxisReference", None):
            if hasattr(obj.AxisReference, "Placement"):
                reference = obj.AxisReference.Placement
                axis = reference.Rotation * App.Vector(0, 0, 1)
                center = reference.Base
            else:
                raise TypeError(
                    "'AxisReference' has no 'Placement' property. Please select "
                    "a different object to use as reference."
                )

        if obj.ArrayType == "ortho":
            pls = rect_placements(obj.Base.Placement,
                                  obj.IntervalX, obj.IntervalY, obj.IntervalZ,
                                  obj.NumberX, obj.NumberY, obj.NumberZ)
        elif obj.ArrayType == "polar":
            av = obj.IntervalAxis if hasattr(obj, "IntervalAxis") else None
            pls = polar_placements(obj.Base.Placement, center, obj.Angle.Value,
                                   obj.NumberPolar, axis, av)
        else:
            pls = circ_placements(obj.Base.Placement,
                                  obj.RadialDistance, obj.TangentialDistance,
                                  axis, center, obj.NumberCircles, obj.Symmetry)

        self.buildShape(obj, pl, pls)
        self.props_changed_clear()
        return not self.use_link


# Alias for compatibility with v0.18 and earlier
_Array = Array


# ---------------------------------------------------------------------------
# placement derivation
# ---------------------------------------------------------------------------
def rect_placements(base_placement, xvector, yvector, zvector, xnum, ynum, znum):
    """The placements of a rectangular array.

    The base object itself is element (0, 0, 0); the rest are offset copies of
    it along the three interval vectors. An array with a count of zero in any
    direction has no elements at all.
    """
    pl = base_placement
    placements = []
    for xcount in range(xnum):
        xshift = App.Vector(xvector).multiply(xcount)
        for ycount in range(ynum):
            yshift = App.Vector(xshift).add(App.Vector(yvector).multiply(ycount))
            for zcount in range(znum):
                zshift = App.Vector(yshift).add(App.Vector(zvector).multiply(zcount))
                npl = pl.copy()
                npl.translate(zshift)
                placements.append(npl)
    return placements


def polar_placements(base_placement, center, angle, number, axis, axisvector):
    """The placements of a polar array.

    The elements cover `angle` degrees about `axis` through `center`, starting
    at the base object. A non-positive count produces an empty array.
    """
    if number <= 0:
        return []

    placements = [base_placement.copy()]

    # A single element has no angular spacing to calculate.
    if number == 1:
        return placements

    if angle == 360:
        fraction = float(angle) / number
    else:
        fraction = float(angle) / (number - 1)

    for i in range(number - 1):
        currangle = fraction + (i * fraction)
        npl = base_placement.copy()
        # The rotation centre is stated in GLOBAL coordinates, so the rotation
        # is composed on the left of the base placement.
        offset_rotation = App.Placement(App.Vector(0, 0, 0),
                                        App.Rotation(axis, currangle),
                                        center)
        npl = offset_rotation * npl

        if axisvector:
            if not DraftVecUtils.isNull(axisvector):
                npl.translate(App.Vector(axisvector).multiply(i + 1))
        placements.append(npl)

    return placements


def circ_placements(base_placement, r_distance, tan_distance, axis, center,
                    circle_number, symmetry):
    """The placements of a circular array.

    Ring `n` sits `n * r_distance` from the centre and carries as many copies
    as fit at `tan_distance` apart, rounded down to a whole multiple of
    `symmetry`.
    """
    symmetry = max(1, symmetry)
    lead = (0, 1, 0)

    if axis.x == 0 and axis.z == 0:
        lead = (1, 0, 0)

    direction = axis.cross(App.Vector(lead)).normalize()
    placements = [base_placement.copy()]

    for xcount in range(1, circle_number):
        rc = xcount * r_distance
        trans = App.Vector(direction).multiply(rc)
        circumference = 2 * rc * math.pi
        n = math.floor(circumference / tan_distance)
        n = int(math.floor(n / symmetry) * symmetry)
        if n == 0:
            continue

        angle = 360.0 / n
        for ycount in range(0, n):
            npl = base_placement.copy()
            npl.translate(trans)
            npl.rotate(npl.Rotation.inverted().multVec(center - trans),
                       axis,
                       ycount * angle)
            placements.append(npl)

    return placements
