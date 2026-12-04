"""Draft placement subsystem.

The parts of FreeCAD's Draft workbench that deal with placement: the
modification functions (move, rotate, scale), the parametric Array object that
derives a set of placements from parameters, and the preview session that lets
a transformation be shown before it is committed.

Nothing here talks to a GUI. The kernel types (`Vector`, `Rotation`,
`Placement`, the document and property framework) come from the `FreeCAD`
module; shapes come from `Part`.
"""
