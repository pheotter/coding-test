# draftkit

The placement subsystem of a parametric CAD workbench: the modification
functions (move, rotate, scale), the parametric Array object, and a preview
session. Pure Python, no third-party dependency.



## Running it

```
python3 run_tests.py                 # everything
python3 run_tests.py test_array      # one module
```

Python 3.9 or newer. Nothing to install.

## What is real and what is a stand-in

Upstream, the kernel types and the document framework are a C++ extension
module. Building that is not part of this exercise, so:

| file | what it is |
| --- | --- |
| `FreeCAD.py` | **a stand-in.** Pure Python `Vector`, `Rotation`, `Placement`, the document, the property framework, transactions. Written to match the documented and observable behaviour of the real classes; the docstring says exactly which behaviours. |
| `Part.py` | **a stand-in.** Polyline geometry only — `Vertex`, `Edge`, `Wire`, `Compound` — enough to stamp a shape at a placement and measure the result. |
| `DraftVecUtils.py` | upstream code, with preference lookups replaced by a module constant. |
| `draftkit/` | upstream code, restructured, with GUI and translation plumbing removed, plus one module that does not exist upstream. |

The stand-ins are not the exercise, but they are worth reading: they are the
statement of what a placement means here, and several behaviours above them
depend on knowing precisely which of two compositions a method performs.

## The layers

```
        FreeCAD.py            Part.py          the kernel stand-ins
             |                   |
        DraftVecUtils.py    draftutils/        vector maths, type and group helpers
             |                   |
                draftobjects/                  parametric objects
             base  ->  draftlink  ->  array
                       wire
                        |
                draftfunctions/                operations on existing objects
             move    rotate    scale    preview
                        |
                  draftmake/                   factories
```

| module | what it owns |
| --- | --- |
| `draftutils/utils.py` | type identification, group expansion, closed-edge test |
| `draftobjects/base.py` | the scripted-object base class and its change tracking |
| `draftobjects/draftlink.py` | an object whose shape is copies of another's |
| `draftobjects/wire.py` | a polyline with local points and a placement |
| `draftobjects/array.py` | the Array: parameters in, placements out |
| `draftfunctions/move.py` | move and copy, whole objects and sub-elements |
| `draftfunctions/rotate.py` | rotate and copy |
| `draftfunctions/scale.py` | scale about a centre |
| `draftfunctions/preview.py` | a transformation shown before it is committed |
| `draftmake/` | factories that create objects in a document |

## Vocabulary

* **placement** — position plus rotation. `A * B` applies `B` first.
* **`comp`** — which side a rotation composes on. `comp=True` reads the centre
  in global coordinates (what a shape rotation does); `comp=False` reads it in
  the placement's own frame. They agree only on an identity placement.
* **scripted object** — a document object whose behaviour lives on its
  `Proxy`: the document calls `execute`, `onChanged`, `onDocumentRestored`.
* **derived property** — one the object computes rather than the user setting.
  `Count` and `PlacementList` on an Array.
* **`props_changed`** — what changed since the last `execute`. Used to skip a
  rebuild that a placement-only change does not need.
* **recompute** — the document walks its objects in dependency order and
  executes the touched ones and everything downstream of them.
