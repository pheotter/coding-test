"""Put the package root and `draftkit` on sys.path.

The Draft modules import each other the way they do inside FreeCAD
(`from draftutils import utils`), so `draftkit` itself is a source root.
Import this module first from every test module.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

for _p in (ROOT, os.path.join(ROOT, "draftkit")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
