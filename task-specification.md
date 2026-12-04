# The brief

You have joined a team that maintains two products. On each of them a feature
is part-way through being built: the data model has moved, some of the code
has followed, and the person who started it is no longer available. You have
been asked to get each one into a state the team can ship and to say plainly
what you did and did not finish.

Along the way you will probably find things that are wrong independently of
the new feature. Those are yours too.

Nobody is going to tell you how many problems there are, where they are, or
whether a given behaviour is one. Working that out is the job.

## What you are being asked to do, on both assessments

1. **Understand what the subsystem is for.** Read the code and the comments in
   it; they were written by people who were trying to explain themselves.
2. **Finish the feature** described below, to the behaviour stated below.
3. **Make the system coherent.** A partly-applied change leaves inconsistencies
   behind. Some of what you find will be the feature's fault and some of it
   will predate the feature. Both matter.
4. **Decide what needs testing and test it.** The supplied suites are real but
   plainly incomplete. What you add is evidence about what you thought was
   worth pinning down.
5. **Write the handoff.** `HANDOFF_TEMPLATE.md` is the shape of it.

Both systems produce numbers that people act on: material gets ordered, parts
get cut. **A number that is wrong, impossible, or quietly substituted for
another is a defect** - even when nothing crashes, no test complains, and the
code that produced it reads perfectly well.

Prioritise. If you cannot do all of it, do the part that matters most,
correctly, and say what you left.

# Assessment A - the takeoff engine

## What the product does

An estimator opens a set of building drawings, tells the application what
scale each sheet is drawn at, and traces the things that will be built: floor
areas, wall runs, linear runs of base or trim, counts of fixtures. Each trace
is a **measurement**, and every measurement belongs to a **condition** - a
finish or scope such as "LVT-1 plank flooring" or "P-2 painted gypsum".

The condition owns the defaults its measurements inherit and the commercial
knobs - waste allowance, a multiplier for repeated identical units, the
supporting materials that come off the measured quantity.

What comes out is a roll-up: how much of each finish, in the units the trade
buys it in. Someone orders material from that number. If the number is wrong,
the wrong amount of material arrives on a site.

Three things follow from that and run through the whole engine:

* **Geometry is the source of truth, not the quantities.** A measurement
  stores its vertices normalised to the sheet. The quantities are a cache,
  priced against the sheet's scale at the moment they were written.
* **Changing a sheet's scale changes what its measurements are worth**, and
  nothing else. No vertex moves.
* **A measured zero is a number, not a gap.** Something that measures zero was
  measured. Something with no measurement yet is a different thing.

## The feature: a height of its own, per wall

A wall measurement (`measure_role: "surface_area"`) is a traced LENGTH. Its
area is that length times a height, and the height has always come from the
condition: one height for every wall of that finish.

Estimators need better than that. A stair soffit is not the room it is in. A
wall that gets measured for its length but is not being finished vertically is
a real thing an estimator records, and its wall area is zero - but its length
still counts, because the base still runs along it.

So: **a wall measurement may state a height of its own, which overrides its
condition's.**

The behaviour that is owed:

* A wall with no height of its own follows its condition, live. Change the
  condition's height and every such wall re-prices.
* A wall that states its own height keeps it. Changing the condition's height
  must not touch it.
* **A stated height of zero is a stated height.** It means zero wall area, and
  it must not quietly fall back to the condition's height anywhere.
* An estimator can clear a wall's own height, putting it back on the
  condition's. "No height of its own" and "a height of zero" are different
  states and must stay different - including after the project is saved and
  reopened.
* A height of its own travels with the measurement when it is copied,
  duplicated, pasted onto another sheet, or moved to another condition. What
  does NOT travel is anything measured off the drawing: a paste onto a sheet
  at a different scale re-measures the length. The height is not measured off
  the drawing.
* Recalibrating a sheet re-measures lengths. It does not change a stated
  height.
* A project saved with any of this and loaded again has the same numbers.
* A project saved by an older build - one that predates the feature - loads
  without its numbers moving. Deciding what an older record meant is part of
  the work; whatever you decide, the quantities it already carried must not
  change underneath the operator.
* Anything that reports a wall - the readout text, the CSV wall schedule, the
  agent tool surface, the line-by-line breakdown - reports the height the wall
  was actually measured at, and can say whether that height came from the
  condition or from the wall. A report that quotes one height and an area
  computed from another is a bug regardless of which number is "right".

## How to run it

```
cd assessment_opentakeoff
npm test
```

`assessment_opentakeoff/README.md` describes the layers and where things live.

# Assessment B - the Draft placement subsystem

## What the product does

A parametric CAD workbench. Objects carry a **placement** - a position and a
rotation - and the modification commands (Move, Rotate, Scale) apply a
transformation to it.

Some objects are **parametric**: they own parameters rather than geometry, and
their shape is derived. A **Draft Array** is one. It owns a base object and a
set of numbers, derives a list of placements from them, and its shape is its
base object's shape stamped at each of those placements. `Count` and
`PlacementList` are derived properties: after any recompute they must describe
the shape the array is actually showing.

Three things follow:

* **Derived state is only as good as the last recompute.** Anything that
  changes an input has to leave the recompute able to do its job.
* **Frames matter.** A rotation about a centre means one thing when the centre
  is stated in global coordinates and another when it is stated in the
  object's own. The kernel offers both; they agree only on an identity
  placement, which is exactly the case that gets tested by hand.
* **A computed zero is an answer.** An array that derives no elements has
  derived an answer, and the derived properties have to say so.

## The feature: previewing a transformation before committing it

Move, Rotate and Scale apply their transformation the moment they are called.
The interactive tools want to SHOW a transformation over a whole selection
first and only write it into the document when the user accepts it.

`draftkit/draftfunctions/preview.py` is a part-built `PreviewSession`. The
behaviour that is owed:

* While a session is open, the document shows the transformation.
* **A session holds one transformation, not a history of them.** Setting a new
  one replaces the last. Dragging a handle back and forth must not accumulate.
* **What is committed is exactly what was shown.** Not nearly; exactly.
* **Cancel restores the document exactly** - placements and derived state
  both, including objects downstream of the ones being previewed. After a
  cancel there must be nothing left behind for a later recompute to trip over.
* A committed session is **one undoable step**, and undoing it returns the
  document to the state it was in before the session opened. A cancelled
  session leaves nothing on the undo stack.
* **A zero transformation is a transformation.** A move of nothing and a
  rotation of zero degrees are legitimate and must behave.
* Objects downstream of what was previewed - an array whose base object moved,
  an array that was itself moved - are correct once the session ends, whether
  it ended in a commit or a cancel.
* **One object behaves exactly like a set of one.** Passing a single object
  and passing a list containing it must do the same thing, including for a
  group.

## How to run it

```
cd assessment_freecad
python3 run_tests.py
```

`assessment_freecad/README.md` describes the subsystem, and in particular
which files are real upstream code and which are the pure-Python stand-ins
that let it run without building the CAD kernel.

# Tests

Each package ships a real test suite. It should be green before you start and
green when you finish.

It is also obviously incomplete. **Adding tests is part of the task**, and
what you choose to add is read as evidence: it says what you decided the
contracts were, which boundaries you thought were dangerous, and what you
wanted pinned down so the next person cannot quietly break it.

Tests that only restate what the code currently does are worth little. Tests
that state what the code is FOR are worth a lot.

There is a private suite as well, which you will not see until the review. It
tests behaviour, not implementation: there is no particular shape your fix has
to take.

# Tools and AI

You may use AI assistants or agents, documentation, web search, IDE tooling,
debuggers, scripts, test generators, and anything else you would normally use
in engineering work.

AI use is neither rewarded nor penalised. You remain responsible for
understanding and verifying the submitted work.

In the live review you will be asked to walk through specific changes: what
problem it solves, what else you considered, why it is correct, what could
break it, and how you know. That applies the same way whether you wrote a line
or accepted it.



# The live review

45–60 minutes with an engineer, after you submit. It covers:

* the architecture your changes touched, and why the change had to reach each
  part of it;
* one non-trivial change in detail;
* one place you used AI: what it proposed, what you took, what you rejected,
  and how you knew;
* possibly a failing case you did not find - bring your reasoning, not a
  defence;
* **a changed requirement.** One of the requirements above will be altered on
  the spot and you will be asked what it affects, before changing anything.

# Handing back

Copy `HANDOFF_TEMPLATE.md` to `HANDOFF.md` and fill it in. It is not a
formality: for most of what you did, it is the only evidence that reaches the
reviewer before the conversation starts.
