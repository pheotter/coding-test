"""Kernel stand-in for the Draft placement subsystem.

The real FreeCAD ships ``Vector``, ``Rotation``, ``Placement`` and the document
/ property framework as a C++ extension module. Building that is not part of
this exercise, so this module provides the same API surface in pure Python,
implemented to match the documented and observable behaviour of the real
classes. The Draft-level code above it is unchanged in kind: it calls the same
methods with the same meanings.

What is faithful and matters here:

``Placement(pos, rot)`` and ``Placement(pos, rot, cnt)``
    The three-argument form rotates about ``cnt``:
    ``_pos = pos + cnt - rot * cnt``.

``A * B``
    Right-multiplication: apply ``B`` first, then ``A``. Position composes as
    ``A.pos + A.rot * B.pos`` and rotation as ``A.rot * B.rot``.

``Placement.multVec(v)``
    ``rot * v + pos``.

``Placement.move(v)``
    Adds ``v`` to the position in GLOBAL coordinates.

``Placement.rotate(center, axis, angle, comp=False)``
    With ``comp=False`` the rotation is right-multiplied, so ``center`` is read
    in the placement's OWN frame. With ``comp=True`` it is left-multiplied and
    ``center`` is read in global coordinates, which is what a shape rotation
    does. The two agree only when the placement is the identity.

Angles are in DEGREES everywhere a Draft function passes one, matching
FreeCAD.
"""

from __future__ import annotations

import math

TOL = 1e-9


# ---------------------------------------------------------------------------
# Vector
# ---------------------------------------------------------------------------
class Vector:
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, Vector):
            x, y, z = x.x, x.y, x.z
        elif isinstance(x, (tuple, list)):
            seq = list(x) + [0.0, 0.0, 0.0]
            x, y, z = seq[0], seq[1], seq[2]
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    # -- arithmetic --------------------------------------------------------
    def add(self, other):
        return Vector(self.x + other.x, self.y + other.y, self.z + other.z)

    def sub(self, other):
        return Vector(self.x - other.x, self.y - other.y, self.z - other.z)

    def multiply(self, f):
        """Scale IN PLACE and return self -- FreeCAD's own convention."""
        self.x *= f
        self.y *= f
        self.z *= f
        return self

    def scale(self, sx, sy=None, sz=None):
        if sy is None:
            sy = sz = sx
        self.x *= sx
        self.y *= sy
        self.z *= sz
        return self

    def negative(self):
        return Vector(-self.x, -self.y, -self.z)

    def dot(self, other):
        return self.x * other.x + self.y * other.y + self.z * other.z

    def cross(self, other):
        return Vector(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    @property
    def Length(self):
        return math.sqrt(self.dot(self))

    def normalize(self):
        n = self.Length
        if n < TOL:
            raise ValueError("Cannot normalize a null vector")
        self.x /= n
        self.y /= n
        self.z /= n
        return self

    def distanceToPoint(self, other):
        return self.sub(other).Length

    def isEqual(self, other, tol=TOL):
        return self.sub(other).Length <= tol

    # -- operators ---------------------------------------------------------
    def __add__(self, other):
        return self.add(other)

    def __sub__(self, other):
        return self.sub(other)

    def __mul__(self, f):
        if isinstance(f, Vector):
            return self.dot(f)
        return Vector(self.x * f, self.y * f, self.z * f)

    __rmul__ = __mul__

    def __neg__(self):
        return self.negative()

    def __eq__(self, other):
        return isinstance(other, Vector) and self.isEqual(other, TOL)

    def __hash__(self):
        return hash((round(self.x, 9), round(self.y, 9), round(self.z, 9)))

    def __iter__(self):
        return iter((self.x, self.y, self.z))

    def __getitem__(self, i):
        return (self.x, self.y, self.z)[i]

    def __repr__(self):
        return f"Vector ({self.x:g}, {self.y:g}, {self.z:g})"

    def copy(self):
        return Vector(self.x, self.y, self.z)


# ---------------------------------------------------------------------------
# Rotation (unit quaternion, as in FreeCAD)
# ---------------------------------------------------------------------------
class Rotation:
    __slots__ = ("Q",)

    def __init__(self, *args):
        if not args:
            self.Q = (0.0, 0.0, 0.0, 1.0)
        elif len(args) == 1 and isinstance(args[0], Rotation):
            self.Q = tuple(args[0].Q)
        elif len(args) == 2 and isinstance(args[0], (Vector, tuple, list)):
            axis = Vector(args[0])
            angle = math.radians(float(args[1]))
            n = axis.Length
            if n < TOL:
                self.Q = (0.0, 0.0, 0.0, 1.0)
            else:
                s = math.sin(angle / 2.0) / n
                self.Q = (axis.x * s, axis.y * s, axis.z * s, math.cos(angle / 2.0))
        elif len(args) == 4:
            self.Q = tuple(float(v) for v in args)
        else:
            raise TypeError("Rotation() takes (), (Rotation), (axis, angle) or (q0..q3)")

    # -- accessors ---------------------------------------------------------
    @property
    def Axis(self):
        x, y, z, w = self.Q
        n = math.sqrt(x * x + y * y + z * z)
        if n < TOL:
            return Vector(0, 0, 1)
        return Vector(x / n, y / n, z / n)

    @property
    def Angle(self):
        """Rotation angle in RADIANS, matching FreeCAD's ``Rotation.Angle``."""
        w = max(-1.0, min(1.0, self.Q[3]))
        return 2.0 * math.acos(w)

    def isIdentity(self, tol=TOL):
        return abs(abs(self.Q[3]) - 1.0) <= tol

    # -- composition -------------------------------------------------------
    def multiply(self, other):
        x1, y1, z1, w1 = self.Q
        x2, y2, z2, w2 = other.Q
        return Rotation(
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        )

    def multRight(self, other):
        self.Q = self.multiply(other).Q
        return self

    def multLeft(self, other):
        self.Q = other.multiply(self).Q
        return self

    def inverted(self):
        x, y, z, w = self.Q
        return Rotation(-x, -y, -z, w)

    inverse = inverted

    def multVec(self, v):
        x, y, z, w = self.Q
        q = Vector(x, y, z)
        t = q.cross(v) * 2.0
        return v.add(t * w).add(q.cross(t))

    def __mul__(self, other):
        if isinstance(other, Rotation):
            return self.multiply(other)
        if isinstance(other, Vector):
            return self.multVec(other)
        return NotImplemented

    def isSame(self, other, tol=1e-9):
        a, b = self.Q, other.Q
        same = all(abs(a[i] - b[i]) <= tol for i in range(4))
        flipped = all(abs(a[i] + b[i]) <= tol for i in range(4))
        return same or flipped

    def copy(self):
        return Rotation(*self.Q)

    def __repr__(self):
        return f"Rotation (axis={self.Axis}, angle={math.degrees(self.Angle):g} deg)"


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------
class Placement:
    __slots__ = ("Base", "Rotation")

    def __init__(self, *args):
        if not args:
            self.Base = Vector()
            self.Rotation = Rotation()
        elif len(args) == 1 and isinstance(args[0], Placement):
            self.Base = args[0].Base.copy()
            self.Rotation = args[0].Rotation.copy()
        elif len(args) == 2:
            pos, rot = args
            self.Base = Vector(pos)
            self.Rotation = Rotation(rot) if isinstance(rot, Rotation) else Rotation(rot)
        elif len(args) == 3:
            pos, rot, cnt = args
            cnt = Vector(cnt)
            rot = Rotation(rot) if isinstance(rot, Rotation) else Rotation(rot)
            self.Rotation = rot
            self.Base = Vector(pos).add(cnt).sub(rot.multVec(cnt))
        else:
            raise TypeError("Placement() takes (), (Placement), (pos, rot) or (pos, rot, cnt)")

    # FreeCAD spells the translation `Base` and also exposes it as `Position`.
    @property
    def Position(self):
        return self.Base

    @Position.setter
    def Position(self, v):
        self.Base = Vector(v)

    def copy(self):
        return Placement(self)

    def isIdentity(self, tol=TOL):
        return self.Base.Length <= tol and self.Rotation.isIdentity(tol)

    def isSame(self, other, tol=1e-9):
        return self.Base.isEqual(other.Base, tol) and self.Rotation.isSame(other.Rotation, tol)

    def multVec(self, v):
        return self.Rotation.multVec(Vector(v)).add(self.Base)

    def multRight(self, p):
        self.Base = self.Base.add(self.Rotation.multVec(p.Base))
        self.Rotation = self.Rotation.multiply(p.Rotation)
        return self

    def multLeft(self, p):
        self.Base = p.multVec(self.Base)
        self.Rotation = p.Rotation.multiply(self.Rotation)
        return self

    def multiply(self, p):
        out = self.copy()
        out.multRight(p)
        return out

    def __mul__(self, other):
        if isinstance(other, Placement):
            return self.multiply(other)
        if isinstance(other, Vector):
            return self.multVec(other)
        return NotImplemented

    def inverse(self):
        out = Placement()
        out.Rotation = self.Rotation.inverted()
        out.Base = out.Rotation.multVec(self.Base).negative()
        return out

    def move(self, vec):
        """Translate in GLOBAL coordinates."""
        self.Base = self.Base.add(Vector(vec))
        return self

    def translate(self, vec):
        return self.move(vec)

    def rotate(self, center, axis, angle, comp=False):
        """Rotate about ``center`` by ``angle`` degrees around ``axis``.

        ``comp=False`` right-multiplies, so ``center`` is read in this
        placement's own frame. ``comp=True`` left-multiplies, so ``center`` is
        read in global coordinates -- the same thing a shape rotation does.
        """
        r = Placement(Vector(), Rotation(Vector(axis), angle), Vector(center))
        if comp:
            self.multLeft(r)
        else:
            self.multRight(r)
        return self

    def __repr__(self):
        return f"Placement [Pos={self.Base}, {self.Rotation}]"


# ---------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------
class Quantity:
    """The thin part of ``FreeCAD.Units.Quantity`` the Draft code touches."""

    __slots__ = ("Value", "Unit")

    def __init__(self, value=0.0, unit=""):
        if isinstance(value, Quantity):
            unit = value.Unit
            value = value.Value
        self.Value = float(value)
        self.Unit = unit

    def __float__(self):
        return self.Value

    def __repr__(self):
        return f"{self.Value:g} {self.Unit}".strip()

    def __eq__(self, other):
        if isinstance(other, Quantity):
            return self.Value == other.Value
        return self.Value == other

    def __hash__(self):
        return hash(self.Value)

    # A Quantity behaves as its value in arithmetic, the way FreeCAD's does.
    @staticmethod
    def _val(other):
        return other.Value if isinstance(other, Quantity) else other

    def __add__(self, other):
        return self.Value + self._val(other)

    __radd__ = __add__

    def __sub__(self, other):
        return self.Value - self._val(other)

    def __rsub__(self, other):
        return self._val(other) - self.Value

    def __mul__(self, other):
        if isinstance(other, Vector):
            return Vector(other).multiply(self.Value)
        return self.Value * self._val(other)

    __rmul__ = __mul__

    def __truediv__(self, other):
        return self.Value / self._val(other)

    def __rtruediv__(self, other):
        return self._val(other) / self.Value

    def __neg__(self):
        return -self.Value

    def __abs__(self):
        return abs(self.Value)

    def __lt__(self, other):
        return self.Value < self._val(other)

    def __le__(self, other):
        return self.Value <= self._val(other)

    def __gt__(self, other):
        return self.Value > self._val(other)

    def __ge__(self, other):
        return self.Value >= self._val(other)

    def __bool__(self):
        return self.Value != 0.0


class _Units:
    Quantity = Quantity


Units = _Units()


# ---------------------------------------------------------------------------
# Property framework
# ---------------------------------------------------------------------------
# FreeCAD's property getters hand back a live object: ``obj.Placement.move(v)``
# writes through to the property, marks the object touched and fires
# ``onChanged``. The Draft code relies on that, so the placement property here
# returns a bound placement that does the same.

class _BoundPlacement(Placement):
    __slots__ = ("_owner", "_name", "_armed")

    def __init__(self, src, owner, name):
        Placement.__init__(self, src)
        object.__setattr__(self, "_owner", owner)
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_armed", True)

    def _writeback(self):
        if getattr(self, "_armed", False):
            self._owner._write_prop(self._name, Placement(self))

    def __setattr__(self, key, value):
        Placement.__setattr__(self, key, value)
        if key in ("Base", "Rotation"):
            self._writeback()

    def move(self, vec):
        Placement.move(self, vec)
        self._writeback()
        return self

    def translate(self, vec):
        return self.move(vec)

    def rotate(self, center, axis, angle, comp=False):
        Placement.rotate(self, center, axis, angle, comp)
        self._writeback()
        return self


_DEFAULTS = {
    "App::PropertyBool": False,
    "App::PropertyInteger": 0,
    "App::PropertyFloat": 0.0,
    "App::PropertyString": "",
    "App::PropertyLink": None,
    "App::PropertyLinkGlobal": None,
    "App::PropertyLinkList": list,
    "App::PropertyVector": Vector,
    "App::PropertyVectorDistance": Vector,
    "App::PropertyDistance": 0.0,
    "App::PropertyLength": 0.0,
    "App::PropertyPlacement": Placement,
    "App::PropertyPlacementList": list,
    "App::PropertyVectorList": list,
    "App::PropertyEnumeration": None,
    "App::PropertyAngle": 0.0,
    "Part::PropertyPartShape": None,
}

_LINK_TYPES = ("App::PropertyLink", "App::PropertyLinkGlobal", "App::PropertyLinkList")
_QUANTITY_TYPES = ("App::PropertyAngle", "App::PropertyDistance", "App::PropertyLength")


class _Prop:
    __slots__ = ("name", "type", "group", "doc", "value", "enum", "editor_mode", "status")

    def __init__(self, name, type_, group, doc):
        self.name = name
        self.type = type_
        self.group = group
        self.doc = doc
        default = _DEFAULTS.get(type_, None)
        self.value = default() if callable(default) else default
        self.enum = None
        self.editor_mode = 0
        self.status = set()


class DocumentObject:
    """The subset of ``App::DocumentObject`` the Draft subsystem uses."""

    _RESERVED = ("Name", "TypeId", "Document", "Proxy", "_props", "_touched",
                 "_derived", "_recomputing")

    def __init__(self, document, type_id, name):
        object.__setattr__(self, "_props", {})
        object.__setattr__(self, "_touched", True)
        object.__setattr__(self, "_recomputing", False)
        object.__setattr__(self, "Name", name)
        object.__setattr__(self, "TypeId", type_id)
        object.__setattr__(self, "Document", document)
        object.__setattr__(self, "Proxy", None)
        object.__setattr__(self, "_derived", self._derived_chain(type_id))
        self.addProperty("App::PropertyPlacement", "Placement", "Base", "Placement")
        if type_id != "App::DocumentObjectGroup":
            self.addProperty("Part::PropertyPartShape", "Shape", "Base", "Shape")

    # -- type identity -----------------------------------------------------
    @staticmethod
    def _derived_chain(type_id):
        chain = ["App::DocumentObject", type_id]
        if type_id in ("Part::FeaturePython", "Part::Part2DObjectPython",
                       "App::FeaturePython", "App::Part", "App::Link",
                       "App::FeaturePythonLink"):
            chain.insert(1, "App::GeoFeature")
        if type_id in ("Part::FeaturePython", "Part::Part2DObjectPython"):
            chain.insert(2, "Part::Feature")
        if type_id == "Part::Part2DObjectPython":
            chain.insert(3, "Part::Part2DObject")
        if type_id == "App::DocumentObjectGroup":
            chain.append("App::DocumentObjectGroup")
        return tuple(chain)

    def isDerivedFrom(self, type_id):
        return type_id in self._derived

    # -- properties --------------------------------------------------------
    @property
    def PropertiesList(self):
        return list(self._props.keys())

    def addProperty(self, type_, name, group="", doc="", locked=False, **kwargs):
        self._props[name] = _Prop(name, type_, group, doc)
        return self

    def removeProperty(self, name):
        self._props.pop(name, None)
        return True

    def getTypeIdOfProperty(self, name):
        return self._props[name].type

    def getGroupOfProperty(self, name):
        return self._props[name].group

    def setEditorMode(self, name, mode):
        if name in self._props:
            self._props[name].editor_mode = mode

    def getEditorMode(self, name):
        return self._props[name].editor_mode if name in self._props else 0

    def setPropertyStatus(self, name, status):
        if name not in self._props:
            return
        st = self._props[name].status
        if status.startswith("-"):
            st.discard(status[1:])
        else:
            st.add(status)

    def getPropertyStatus(self, name):
        return sorted(self._props[name].status) if name in self._props else []

    # -- attribute access --------------------------------------------------
    def __getattr__(self, name):
        props = object.__getattribute__(self, "_props")
        if name in props:
            p = props[name]
            if p.type == "App::PropertyPlacement":
                return _BoundPlacement(p.value, self, name)
            if p.type in _QUANTITY_TYPES:
                return Quantity(p.value, "deg" if p.type == "App::PropertyAngle" else "mm")
            if p.type == "Part::PropertyPartShape" and p.value is not None:
                # A feature's shape and its placement are one thing: the shape
                # is held in the object's own coordinates and always reads back
                # positioned by the object's Placement.
                p.value.Placement = Placement(props["Placement"].value)
            return p.value
        raise AttributeError(name)

    def __setattr__(self, name, value):
        props = object.__getattribute__(self, "_props")
        if name in props:
            self._write_prop(name, value)
        else:
            object.__setattr__(self, name, value)

    def _write_prop(self, name, value):
        p = self._props[name]
        if p.type == "App::PropertyEnumeration":
            if isinstance(value, (list, tuple)):
                p.enum = list(value)
                p.value = p.enum[0] if p.enum else None
            else:
                if p.enum is not None and value not in p.enum:
                    raise ValueError(f"{value!r} is not a valid value for {name}")
                p.value = value
        elif p.type in _QUANTITY_TYPES:
            p.value = float(value.Value if isinstance(value, Quantity) else value)
        elif p.type == "App::PropertyPlacement":
            p.value = Placement(value)
        elif p.type in ("App::PropertyVector", "App::PropertyVectorDistance"):
            p.value = Vector(value)
        elif p.type == "App::PropertyInteger":
            p.value = int(value)
        elif p.type in ("App::PropertyFloat", "App::PropertyDistance"):
            p.value = float(value)
        elif p.type == "App::PropertyPlacementList":
            p.value = [Placement(v) for v in (value or [])]
        else:
            p.value = value
        self.touch()
        proxy = object.__getattribute__(self, "Proxy")
        if proxy is not None and hasattr(proxy, "onChanged"):
            proxy.onChanged(self, name)

    # -- dependency graph --------------------------------------------------
    @property
    def OutList(self):
        out = []
        for p in self._props.values():
            if p.type not in _LINK_TYPES:
                continue
            vals = p.value if isinstance(p.value, list) else [p.value]
            for v in vals:
                if isinstance(v, DocumentObject) and v not in out:
                    out.append(v)
        return out

    @property
    def InList(self):
        doc = object.__getattribute__(self, "Document")
        return [o for o in doc.Objects if self in o.OutList]

    # -- recompute ---------------------------------------------------------
    def touch(self):
        object.__setattr__(self, "_touched", True)

    def purgeTouched(self):
        object.__setattr__(self, "_touched", False)

    @property
    def isTouched(self):
        return object.__getattribute__(self, "_touched")

    @property
    def State(self):
        return ["Touched"] if self.isTouched else ["Valid"]

    def recompute(self):
        proxy = object.__getattribute__(self, "Proxy")
        if proxy is not None and hasattr(proxy, "execute"):
            proxy.execute(self)
        self.purgeTouched()
        return True

    def getGlobalPlacement(self):
        """No assemblies here, so an object's global placement is its own."""
        return Placement(self._props["Placement"].value)

    def positionBySupport(self):
        return False

    def __repr__(self):
        return f"<{self.TypeId} object {self.Name}>"


class DocumentObjectGroup(DocumentObject):
    def __init__(self, document, name):
        super().__init__(document, "App::DocumentObjectGroup", name)
        self.addProperty("App::PropertyLinkList", "Group", "Base", "Group contents")

    def addObject(self, obj):
        if obj not in self.Group:
            self.Group = self.Group + [obj]
        return obj


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------
import copy as _copy


class Document:
    """The subset of ``App::Document`` the Draft subsystem uses.

    Recompute walks the objects in dependency order and executes the ones that
    are touched, plus everything downstream of them. Transactions snapshot the
    whole document, which is coarse but has exactly the semantics the Draft
    code expects from ``openTransaction`` / ``abortTransaction`` / ``undo``.
    """

    def __init__(self, name="Unnamed"):
        self.Name = name
        self.Label = name
        self.Objects = []
        self._counters = {}
        self._undo_stack = []
        self._redo_stack = []
        self._open = None
        self.RecomputesFrozen = False
        self.recompute_count = 0

    # -- objects -----------------------------------------------------------
    def _unique(self, base):
        n = self._counters.get(base, 0) + 1
        self._counters[base] = n
        return base if n == 1 else f"{base}{n:03d}"

    def addObject(self, type_id, name=None, proxy=None, viewproxy=None, attach=False):
        name = self._unique(name or type_id.split("::")[-1])
        obj = (DocumentObjectGroup(self, name)
               if type_id == "App::DocumentObjectGroup"
               else DocumentObject(self, type_id, name))
        self.Objects.append(obj)
        if proxy is not None:
            object.__setattr__(obj, "Proxy", proxy)
            if hasattr(proxy, "attach"):
                proxy.attach(obj)
        return obj

    def removeObject(self, name):
        obj = self.getObject(name)
        if obj is not None:
            self.Objects.remove(obj)
        return obj

    def getObject(self, name):
        for o in self.Objects:
            if o.Name == name:
                return o
        return None

    def copyObject(self, obj, with_dependencies=False):
        new = self.addObject(obj.TypeId, obj.Name.rstrip("0123456789") or obj.TypeId)
        proxy = object.__getattribute__(obj, "Proxy")
        if proxy is not None:
            new_proxy = _copy.copy(proxy)
            object.__setattr__(new, "Proxy", new_proxy)
            if hasattr(new_proxy, "attach"):
                new_proxy.attach(new)
        for name, p in obj._props.items():
            if name not in new._props:
                new.addProperty(p.type, name, p.group, p.doc)
            np = new._props[name]
            np.enum = list(p.enum) if p.enum else None
            np.value = _clone_value(p.type, p.value)
        return new

    # -- recompute ---------------------------------------------------------
    def _ordered(self):
        seen, order = set(), []

        def visit(o, stack):
            if o.Name in seen or o.Name in stack:
                return
            stack.add(o.Name)
            for dep in o.OutList:
                visit(dep, stack)
            stack.discard(o.Name)
            seen.add(o.Name)
            order.append(o)

        for o in list(self.Objects):
            visit(o, set())
        return order

    def recompute(self, objs=None):
        if self.RecomputesFrozen:
            return 0
        self.recompute_count += 1
        order = self._ordered()
        dirty = {o.Name for o in order if o.isTouched}
        # anything downstream of a dirty object is dirty too
        for o in order:
            if any(dep.Name in dirty for dep in o.OutList):
                dirty.add(o.Name)
        n = 0
        for o in order:
            if o.Name in dirty:
                o.recompute()
                n += 1
        return n

    # -- transactions ------------------------------------------------------
    def _snapshot(self):
        return [
            (o.Name, o.TypeId, object.__getattribute__(o, "Proxy"), o.isTouched,
             {k: (p.type, p.group, p.doc, _clone_value(p.type, p.value),
                  list(p.enum) if p.enum else None, p.editor_mode, set(p.status))
              for k, p in o._props.items()})
            for o in self.Objects
        ]

    def _restore(self, snap):
        by_name = {o.Name: o for o in self.Objects}
        keep = []
        for name, type_id, proxy, touched, props in snap:
            obj = by_name.get(name)
            if obj is None:
                obj = (DocumentObjectGroup(self, name)
                       if type_id == "App::DocumentObjectGroup"
                       else DocumentObject(self, type_id, name))
                object.__setattr__(obj, "Proxy", proxy)
            obj._props.clear()
            for k, (ptype, group, doc, value, enum, mode, status) in props.items():
                p = _Prop(k, ptype, group, doc)
                p.value = _resolve_value(self, ptype, value)
                p.enum = enum
                p.editor_mode = mode
                p.status = status
                obj._props[k] = p
            object.__setattr__(obj, "_touched", touched)
            keep.append(obj)
        self.Objects = keep

    def openTransaction(self, label=""):
        self._open = (label, self._snapshot())

    def commitTransaction(self):
        if self._open is not None:
            self._undo_stack.append(self._open)
            self._redo_stack.clear()
            self._open = None

    def abortTransaction(self):
        if self._open is not None:
            _, snap = self._open
            self._restore(snap)
            self._open = None

    def undo(self):
        if not self._undo_stack:
            return False
        label, snap = self._undo_stack.pop()
        self._redo_stack.append((label, self._snapshot()))
        self._restore(snap)
        return True

    def redo(self):
        if not self._redo_stack:
            return False
        label, snap = self._redo_stack.pop()
        self._undo_stack.append((label, self._snapshot()))
        self._restore(snap)
        return True

    @property
    def UndoNames(self):
        return [label for label, _ in self._undo_stack]

    # -- save / restore ----------------------------------------------------
    def saveToBuffer(self):
        """Everything a reopened document would carry: properties and proxies."""
        return self._snapshot()

    def restoreFromBuffer(self, buf):
        """Reopen: restore the properties, then give every proxy the chance to
        migrate itself, exactly as ``onDocumentRestored`` does on a real
        document load."""
        self._restore(buf)
        for o in self.Objects:
            proxy = object.__getattribute__(o, "Proxy")
            if proxy is not None and hasattr(proxy, "onDocumentRestored"):
                proxy.onDocumentRestored(o)
        return self

    def __repr__(self):
        return f"<Document {self.Name} ({len(self.Objects)} objects)>"


def _clone_value(ptype, value):
    if isinstance(value, Placement):
        return Placement(value)
    if isinstance(value, Vector):
        return Vector(value)
    if isinstance(value, list):
        return [_clone_value(ptype, v) for v in value]
    return value


def _resolve_value(doc, ptype, value):
    return _clone_value(ptype, value)


# ---------------------------------------------------------------------------
# Application-level helpers
# ---------------------------------------------------------------------------
ActiveDocument = None
_documents = {}


def newDocument(name="Unnamed"):
    global ActiveDocument
    doc = Document(name)
    _documents[doc.Name] = doc
    ActiveDocument = doc
    return doc


def getDocument(name):
    return _documents.get(name)


def closeDocument(name):
    global ActiveDocument
    doc = _documents.pop(name, None)
    if ActiveDocument is doc:
        ActiveDocument = None
    return doc


def setActiveDocument(name):
    global ActiveDocument
    ActiveDocument = _documents.get(name)
    return ActiveDocument


class Console:
    @staticmethod
    def PrintMessage(msg):
        pass

    @staticmethod
    def PrintWarning(msg):
        pass

    @staticmethod
    def PrintError(msg):
        pass

    @staticmethod
    def PrintLog(msg):
        pass


Console = Console()
