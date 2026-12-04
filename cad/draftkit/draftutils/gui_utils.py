"""GUI helpers.

There is no GUI here. `select` records what would have been selected so a test
can assert on it; `format_object` is the no-op the headless path already takes.
"""

SELECTION = []


def select(objs=None):
    SELECTION.clear()
    if objs is None:
        return
    if not isinstance(objs, list):
        objs = [objs]
    SELECTION.extend(objs)


def get_selection():
    return list(SELECTION)


def format_object(target, origin=None):
    return target


def autogroup(obj):
    return obj
