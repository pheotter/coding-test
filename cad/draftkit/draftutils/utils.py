"""Type checks and object helpers shared by the Draft functions."""

import FreeCAD as App

from draftutils.messages import _wrn


ARRAY_TYPES = ("Array", "PathArray", "PointArray")


def type_check(args_and_types, name="?"):
    """Check that each argument is an instance of the paired type."""
    for v, t in args_and_types:
        if not isinstance(v, t):
            _wrn(f"type_check[{name}]: {v} is not {t}")
            raise TypeError(name)


def get_type(obj):
    """The Draft type of an object, or its TypeId when it has no proxy.

    All objects have a `TypeId`, which names the C++ class. A scripted object
    also carries `Proxy.Type`, which is what distinguishes a Draft Wire from a
    Draft Circle when both are `Part::Part2DObjectPython`.
    """
    if not obj:
        return None
    proxy = getattr(obj, "Proxy", None)
    if proxy is not None and hasattr(proxy, "Type"):
        return proxy.Type
    if obj.isDerivedFrom("App::DocumentObjectGroup"):
        return "Group"
    return "Unknown"


def get_real_name(name):
    """Strip FreeCAD's numeric suffix from an internal name."""
    for i, char in enumerate(name):
        if char in "0123456789":
            return name[:i]
    return name


def is_closed_edge(edge_index, obj):
    """True when `edge_index` names the edge that closes a wire.

    A closed wire of N points has N edges; the last of them joins point N-1
    back to point 0. An open wire of N points has only N-1 edges, so this is
    never true for one.
    """
    return edge_index + 1 >= len(obj.Points)


def get_group_contents(objects):
    """Flatten groups into the objects they contain."""
    if not isinstance(objects, list):
        objects = [objects]
    out = []
    for obj in objects:
        if obj.isDerivedFrom("App::DocumentObjectGroup"):
            out.append(obj)
            out.extend(get_group_contents(obj.Group))
        else:
            out.append(obj)
    return out


def filter_objects(objects, copy=False):
    """Drop what a modifier must not act on directly.

    An array's elements are derived from its Base, so moving an element is
    meaningless; the array as a whole is what moves.
    """
    out = []
    for obj in objects:
        if obj in out:
            continue
        if not copy and _is_base_of_selected_array(obj, objects):
            # The array that owns this base is moving as a whole. Moving the
            # base as well would apply the transformation to the elements
            # twice, and a rotation would not stay rigid: the array's interval
            # vectors are not rotated with its base.
            continue
        out.append(obj)
    return out


def _is_base_of_selected_array(obj, selection):
    """True if `obj` is the Base of an array that is also in `selection`."""
    return any(
        get_type(parent) in ARRAY_TYPES
        and getattr(parent, "Base", None) is obj
        and parent in selection
        for parent in obj.InList
    )


def is_modification_allowed(obj):
    """False for an object whose placement is owned by something else."""
    for parent in obj.InList:
        if get_type(parent) in ARRAY_TYPES and getattr(parent, "Base", None) is obj:
            return False
    return True


def dependents_of(objects):
    """Every object whose shape is derived, directly or transitively, from one
    of `objects`."""
    if not isinstance(objects, list):
        objects = [objects]
    seen = []
    frontier = list(objects)
    while frontier:
        current = frontier.pop()
        for parent in current.InList:
            if parent in seen or parent in objects:
                continue
            seen.append(parent)
            frontier.append(parent)
    return seen
