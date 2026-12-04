#!/usr/bin/env python3
"""Run the visible test suite.

    python3 run_tests.py            # everything under tests/
    python3 run_tests.py test_array # one module
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
for _p in (ROOT, os.path.join(ROOT, "draftkit")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def main(argv):
    loader = unittest.TestLoader()
    if len(argv) > 1:
        names = [a if a.startswith("tests.") else f"tests.{a}" for a in argv[1:]]
        suite = loader.loadTestsFromNames(names)
    else:
        suite = loader.discover(os.path.join(ROOT, "tests"), top_level_dir=ROOT)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
