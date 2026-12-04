#!/usr/bin/env python3
"""Build a small scene to poke at by hand.

    python3 fixtures/demo_scene.py

Prints what it built. Handy for trying something quickly without writing a
test for it first -- and for seeing what the subsystem actually produces.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (ROOT, os.path.join(ROOT, "draftkit")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import FreeCAD as App
from draftmake.make_wire import make_rectangle
from draftmake.make_array import (
    make_ortho_array, make_polar_array, make_circular_array,
)


def build():
    doc = App.newDocument("demo")
    App.ActiveDocument = doc

    panel = make_rectangle(600, 300, doc=doc)
    panel.Placement = App.Placement(App.Vector(1200, 0, 0), App.Rotation())
    doc.recompute()

    grid = make_ortho_array(panel, v_x=App.Vector(700, 0, 0),
                            v_y=App.Vector(0, 400, 0), n_x=4, n_y=3, n_z=1, doc=doc)
    fan = make_polar_array(panel, number=6, angle=360,
                           center=App.Vector(0, 0, 0), doc=doc)
    rings = make_circular_array(panel, r_distance=900, tan_distance=800,
                                number=3, doc=doc)
    doc.recompute()
    return doc, panel, grid, fan, rings


def main():
    doc, panel, grid, fan, rings = build()
    print("document:", doc)
    print()
    print("panel   :", panel.Name, panel.Placement, "area", panel.Area)
    for name, arr in (("grid", grid), ("fan", fan), ("rings", rings)):
        print()
        print("%-8s: %s  Count=%d  shape children=%d"
              % (name, arr.ArrayType, arr.Count, len(arr.Shape.Children)))
        for i, pla in enumerate(arr.PlacementList[:4]):
            print("           [%d] %s" % (i, pla))
        if arr.Count > 4:
            print("           ... %d more" % (arr.Count - 4))


if __name__ == "__main__":
    main()
