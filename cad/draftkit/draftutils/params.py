"""Draft preferences.

FreeCAD reads these out of the parameter database. Here they are a plain dict
so behaviour that depends on a preference can be exercised in a test.
"""

_PARAMS = {
    "precision": 6,
    "selectBaseObjects": False,
    "Draft_array_fuse": False,
}


def get_param(name, default=None):
    return _PARAMS.get(name, default)


def set_param(name, value):
    _PARAMS[name] = value
