"""Shape stand-in for the Draft placement subsystem.

The real ``Part`` module wraps OpenCASCADE. Nothing in this exercise needs a
BRep kernel: the Draft code here builds shapes out of points, moves them by a
placement and compounds copies together. So this module carries polyline
geometry only, with the parts of the ``Part`` API the Draft code calls --
``Vertex``, ``Edge``, ``Wire``, ``Compound``, ``makePolygon``,
``makeCompound``, ``Shape.copy()``, ``Shape.Placement`` and the measurements
(``Length``, ``Area``, ``BoundBox``) tests read back.

A ``Wire`` knows whether it is CLOSED. A closed wire of N vertices has N
edges; the last one joins the last vertex back to the first. That distinction
is the whole reason several functions below take a `closed` flag rather than
inferring one.
"""

from __future__ import annotations

import math

from FreeCAD import Vector, Placement


class BoundBox:
    def __init__(self, points):
        pts = list(points)
        if not pts:
            self.XMin = self.YMin = self.ZMin = 0.0
            self.XMax = self.YMax = self.ZMax = 0.0
            return
        self.XMin = min(p.x for p in pts)
        self.XMax = max(p.x for p in pts)
        self.YMin = min(p.y for p in pts)
        self.YMax = max(p.y for p in pts)
        self.ZMin = min(p.z for p in pts)
        self.ZMax = max(p.z for p in pts)

    @property
    def XLength(self):
        return self.XMax - self.XMin

    @property
    def YLength(self):
        return self.YMax - self.YMin

    @property
    def ZLength(self):
        return self.ZMax - self.ZMin

    @property
    def Center(self):
        return Vector((self.XMin + self.XMax) / 2,
                      (self.YMin + self.YMax) / 2,
                      (self.ZMin + self.ZMax) / 2)

    def __repr__(self):
        return (f"BoundBox ({self.XMin:g}, {self.YMin:g}, {self.ZMin:g}, "
                f"{self.XMax:g}, {self.YMax:g}, {self.ZMax:g})")


class Shape:
    """Base shape: a placement plus local geometry."""

    ShapeType = "Shape"

    def __init__(self):
        self.Placement = Placement()

    # -- geometry ----------------------------------------------------------
    def localPoints(self):
        return []

    @property
    def Points(self):
        """Vertices in GLOBAL coordinates (placement applied)."""
        return [self.Placement.multVec(p) for p in self.localPoints()]

    @property
    def Vertexes(self):
        return [Vertex(p) for p in self.Points]

    @property
    def BoundBox(self):
        return BoundBox(self.Points)

    @property
    def Length(self):
        return 0.0

    @property
    def Area(self):
        return 0.0

    @property
    def isNull(self):
        return not self.localPoints()

    def copy(self):
        raise NotImplementedError

    def translate(self, vec):
        self.Placement.move(vec)
        return self

    def rotate(self, center, axis, angle):
        self.Placement.rotate(center, axis, angle, comp=True)
        return self

    def isSame(self, other, tol=1e-7):
        a, b = self.Points, other.Points
        if len(a) != len(b):
            return False
        return all(p.isEqual(q, tol) for p, q in zip(a, b))


class Vertex(Shape):
    ShapeType = "Vertex"

    def __init__(self, point):
        super().__init__()
        self._p = Vector(point)

    def localPoints(self):
        return [self._p]

    @property
    def Point(self):
        return self.Placement.multVec(self._p)

    def copy(self):
        v = Vertex(self._p)
        v.Placement = Placement(self.Placement)
        return v


class Edge(Shape):
    ShapeType = "Edge"

    def __init__(self, p1, p2):
        super().__init__()
        self._a = Vector(p1)
        self._b = Vector(p2)

    def localPoints(self):
        return [self._a, self._b]

    @property
    def Length(self):
        a, b = self.Points
        return a.distanceToPoint(b)

    def copy(self):
        e = Edge(self._a, self._b)
        e.Placement = Placement(self.Placement)
        return e


class Wire(Shape):
    ShapeType = "Wire"

    def __init__(self, points, closed=False):
        super().__init__()
        self._pts = [Vector(p) for p in points]
        self.Closed = bool(closed)

    def localPoints(self):
        return list(self._pts)

    @property
    def Edges(self):
        pts = self.Points
        out = [Edge(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        if self.Closed and len(pts) > 2:
            out.append(Edge(pts[-1], pts[0]))
        return out

    @property
    def isClosed(self):
        return self.Closed

    @property
    def Length(self):
        return sum(e.Length for e in self.Edges)

    @property
    def Area(self):
        """Planar area by the shoelace formula; 0 for an open wire."""
        if not self.Closed:
            return 0.0
        pts = self.Points
        if len(pts) < 3:
            return 0.0
        total = 0.0
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            total += a.x * b.y - b.x * a.y
        return abs(total) / 2.0

    def copy(self):
        w = Wire(self._pts, self.Closed)
        w.Placement = Placement(self.Placement)
        return w


class Compound(Shape):
    ShapeType = "Compound"

    def __init__(self, children=()):
        super().__init__()
        self.Children = list(children)

    def localPoints(self):
        out = []
        for c in self.Children:
            out.extend(c.Points)
        return out

    @property
    def Points(self):
        return [self.Placement.multVec(p) for p in self.localPoints()]

    @property
    def Solids(self):
        return []

    @property
    def Wires(self):
        out = []
        for c in self.Children:
            if isinstance(c, Wire):
                out.append(c)
            elif isinstance(c, Compound):
                out.extend(c.Wires)
        return out

    @property
    def Edges(self):
        out = []
        for c in self.Children:
            out.extend(c.Edges if hasattr(c, "Edges") else [])
        return out

    @property
    def Length(self):
        return sum(c.Length for c in self.Children)

    @property
    def Area(self):
        return sum(c.Area for c in self.Children)

    @property
    def isNull(self):
        return not self.Children

    def copy(self):
        c = Compound([ch.copy() for ch in self.Children])
        c.Placement = Placement(self.Placement)
        return c


# ---------------------------------------------------------------------------
# constructors
# ---------------------------------------------------------------------------
def makePolygon(points, closed=None):
    pts = [Vector(p) for p in points]
    if closed is None:
        closed = len(pts) > 2 and pts[0].isEqual(pts[-1])
        if closed:
            pts = pts[:-1]
    return Wire(pts, closed)


def makeLine(p1, p2):
    return Edge(p1, p2)


def makeCompound(shapes):
    return Compound(list(shapes))


def makeBox(length, width, height, placement=None):
    """A box as the closed wire of its footprint -- enough for placement work."""
    w = Wire([Vector(0, 0, 0), Vector(length, 0, 0),
              Vector(length, width, 0), Vector(0, width, 0)], closed=True)
    w.Height = height
    if placement is not None:
        w.Placement = Placement(placement)
    return w


class Shape2DView:
    pass
