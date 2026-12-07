# Handoff

## Summary

Assessment A already had fields for per-wall height and editing operations to set or clear it. I centralized height selection and updated the wall reports to use the same rule as the calculator. I then fixed two persistence gaps, so a wall's own height of zero now survives save and reload, made copy, paste, and duplicate carry a wall's own height, made clearing a height store no value instead of 0, stopped the wall breakdown from recomputing a missing area, and made the agent API accept a height of 0 and reject bad heights with a `UserError`. I also fixed a pre-existing recalibration bug that scaled every cached quantity by the same ratio. The Takeoff suite has 133 tests: 132 pass and 1 is a todo that pins a known open issue. A readout that can pair a cached area with a live height remains open.

For Assessment B, `PreviewSession` now shows one transformation at a time, commits exactly what was shown as one undo step that returns to the state before the session, and cancels without touching the undo history. A downstream array follows the preview, the commit, the cancel and the undo, a single object, including a group, is handled the same as a list containing it, and an array that is itself moved, alone or together with its base, publishes the placements it is showing. The CAD suite has 87 tests and all pass. An array that derives zero elements is still open.

## Findings

1. **A zero-height override could produce a nonzero wall area.**
   - *How I found it:* I compared the explicit-zero requirement with the original `wallHeightFt()`, which returned `own || cond`.
   - *How I confirmed it:* I evaluated the old expression by hand. `Number(0) || 9` gives 9, so a 30 ft wall with a 0 ft override priced at 270 SF instead of 0 SF. The regression test expects 0 SF and retains the 30 LF wall length.

2. **A leftover wall height could override the condition.**
   - *How I found it:* The model says that under `height_source: "condition"`, `height_ft` is not meaningful. The old calculator never read `height_source`.
   - *How I confirmed it:* With `height_source: "condition"` and a leftover `height_ft: 14`, the old expression gives `14 || 9` = 14. The regression test expects the 9 ft default and 270 SF for a 30 ft wall.

3. **Wall outputs could disagree about the height.**
   - *How I found it:* The calculator, readout, breakdown, CSV, and agent API each selected the height with their own expression. The CSV and the API always quoted the condition's height.
   - *How I confirmed it:* With an explicit zero override, the original readout used `numOrNull(height_ft) ?? cond`, which gives 0 ft, while the area was priced with `own || cond` at 9 ft. The new tests check the readout, breakdown, CSV, and agent API against hand-computed height, source, and area for each case.

4. **A wall with zero area was treated as never measured.**
   - *How I found it:* In `needsMetrics()`, every other role checks `== null`, but `surface_area` checked `!c.area_sf`, which is also true for a computed 0.
   - *How I confirmed it:* A wall with `computed: { area_sf: 0 }` and two vertices returned `true`. On load, `healDocument()` would reprice it, so a wall saved at 0 SF (an explicit zero override) came back as length × the condition height. This breaks both "a measured zero is a number" and the rule that save then load must not change a number. I added a wall case to the `needsMetrics` test in `pricing.test.js`. It fails with the old `!c.area_sf` check and passes with `== null`.

5. **A wall's height source was lost on save.**
   - *How I found it:* `document.js` keeps only the keys listed in `SHAPE_KEYS`, on save and on load. `height_ft` was in the list, but `height_source` was not.
   - *How I confirmed it:* I wrote a test that saves a wall with an explicit zero override to JSON text and loads it back. `height_source` came back `undefined`. The wall then read as a legacy record with `height_ft: 0`, which follows the condition. Its cached 0 SF survived the load, but the next reprice would give length × the condition height.

6. **The readout can quote a height that was not used for its area (not fixed).**
   - *How I found it:* Reading `describeShape()` after the resolver change. It quotes the area and length from the cached `computed`, but resolves the height from the current wall and condition. The cache does not record which height it was priced at.
   - *How I confirmed it:* From the code. A 30 LF wall priced at 9 ft caches 270 SF. If its condition later reads 12 ft without the wall being repriced, the readout says `270.00 SF wall (30.00 LF x 12.00 ft)`, and 30 × 12 is 360. The same mix of cached area and live height is in the breakdown, CSV, and agent API. In-app edits reprice the wall (`setWallHeight`, `clearWallHeight`, `changeConditionHeight`, `reassignCondition`), so the cache goes stale in two ways: `changeConditionHeight()` skips walls on a sheet with no scale, and a loaded file is not repriced when its cached numbers are present. I added a todo test in `pricing.test.js` ("describeShape does not pair a cached wall area with a different height"). It prices a 30 LF wall at 9 ft, then describes it against a 12 ft condition. It expects the readout to quote 9 ft and currently gets 12 ft.

7. **Copy, paste, and duplicate lost a wall's own height.**
   - *How I found it:* `copyShape()` and `pasteShapes()` copied the height with `shape.height_ft ? ... : {}`, which drops 0, and never copied `height_source`.
   - *How I confirmed it:* I wrote two tests in `editing.test.js`. In the first, a wall set to an explicit 0 ft is copied, pasted onto a sheet with a different scale, and duplicated. The copy lost the 0, so the pasted wall followed the condition. In the second, a wall that follows its condition but carries a leftover `height_ft: 14` is copied and pasted. Without `height_source`, the copy read as a legacy record with a positive height, so it was priced at 14 ft instead of 9 ft. Both tests fail against the original `editing.js` and pass after the fix.

8. **Clearing a wall's height stored 0 as "no height".**
   - *How I found it:* `clearWallHeight()` set `height_ft: 0` with `height_source: "condition"`. 0 is also the value an explicit zero override stores, so the same number meant two different states.
   - *How I confirmed it:* The quantities were already right, because the resolver ignores `height_ft` when the source is `"condition"`, and a legacy record with `height_ft: 0` also follows the condition. The problem was the meaning of the data: the two states the specification says must stay different were told apart only by `height_source`. I wrote a test that sets a wall to 0 ft, clears it, and expects `height_ft` to be `null`. It fails with the original `clearWallHeight()`.

9. **The wall breakdown recomputed a missing area, and showed a missing length as 0.**
   - *How I found it:* I searched the code for `height_ft` with `grep -rn`, which led me to `measurementBreakdown()` in `rollup.js`. A wall row reported `lf: c.perimeter_lf || 0` and `sf: c.area_sf ?? lf * h`. Its own doc comment says it "reads the stored `computed` metrics, never re-measures", but `lf * h` is a re-measure.
   - *How I confirmed it:* A wall with `computed: { perimeter_lf: 30 }` and no area got a row of 270 SF at a 9 ft condition, while `accumulateRole()` adds `Number(c.area_sf) || 0`, which is 0, to the condition total. The breakdown exists so an estimator can check a total line by line, and these rows would not add up to it. A wall with no `computed` at all got `lf: 0` and `sf: 0`, so "not measured yet" reads as "measured zero". This can happen: `healDocument()` skips a shape on a sheet with no scale, so a geometry-only wall imported onto an unscaled sheet stays without `computed`. Showing a missing value as 0 is common to every output (`describeShape()`, the CSV, and the totals all use `|| 0`). Only the breakdown adds the `lf * h` fallback, so only the breakdown can disagree with the totals. Linear rows used the same `perimeter_lf || 0`. I wrote two tests in `rollup.test.js` for these cases. Both fail against the original `rollup.js` and pass after the fix.

10. **The agent API mishandled wall heights.**
   - *How I found it:* Reading the height operations in `api.js` and calling each one with edge-case values.
   - *How I confirmed it:* Each case was run against the original `api.js`:
     - `set_measurement_height` rejected the number 0 (`if (!height)`), so an agent could not set a wall to 0 ft. Values that should be rejected got through instead: `"0"` and `" "` both became 0 ft, `true` became 1 ft, and `[]` became 0 ft.
     - `commit_measurement` with `height_ft: null` stored `height_source: "override"` but priced at the condition height. It also accepted `-2` (priced at 0 SF) and `"abc"` (priced at the condition height, with the string `"abc"` stored in the record), and it stored a height on a floor measurement. It accepted an unknown `measure_role`, such as `"banana"`, too.
     - `set_condition_height` with `null` or `" "` set the condition height to 0 and repriced every wall on it to 0 SF.
     - The file's contract says every operation "either does the whole thing or throws a UserError naming what the caller has to change". But `"abc"`, a negative height, `undefined` for a condition height, and setting a height on a floor all threw a plain `Error` from `editing.js`. Clearing a height on a floor silently did nothing, although setting one threw.
   - *Units:* `commit_measurement()` takes `height_ft`, which by its name is feet. `set_measurement_height()` and `set_condition_height()` take `height` in the project's display units. I kept that split and documented it, rather than treating the lack of a metric conversion in `commit_measurement()` as a bug.

11. **Recalibrating a sheet with an existing scale produced incorrect quantities.**
   - *How I found it:* The recalibration path multiplied cached lengths and areas by the same ratio and copied the pre-cut snapshot as-is.
   - *How I confirmed it:* I ran regression tests through `set_sheet_scale()`. Doubling the scale gave 400 SF for a 200 SF floor whose new area should be 800 SF. A run with 10 ft in plan and 5 ft vertically became 30 LF instead of 25 LF. Deleting a cutout after recalibration restored the old cached area. Each step also rounded to two decimals, so repeated recalibrations could drift. All three tests fail against the original `recalibrate.js`.

### Assessment B

B1. **A new preview transformation stacked on the previous one.**
   - *How I found it:* `set_transform()` set each object's placement to `self.transform * obj.Placement`. `obj.Placement` is what the preview is already showing, so each call composed onto the last one. The specification says a session holds one transformation, not a history, and that dragging a handle back and forth must not accumulate.
   - *How I confirmed it:* I wrote `test_a_new_move_replaces_the_previous_preview`. It moves by (10, 0, 0), then by (12, 0, 0), and expects the objects 12 from their starting positions, not 22. It then moves by the zero vector and expects the objects back at their starting positions. It fails against the original `preview.py`. I also wrote `test_a_rotation_replaces_a_move_preview`. It moves an object that starts at (0, 50, 0) by (10, 0, 0), then previews a 90° rotation about the origin, and expects (-50, 0, 0): the rotation of the starting position. Stacked on the move, it would give (-50, 10, 0). This shows a different kind of transformation also replaces the last one. Both tests fail against the original `preview.py`.

B2. **Commit applied the transformation a second time.**
   - *How I found it:* `commit()` set each placement to `self.transform * obj.Placement`. The preview was already showing the transformed placement, so commit composed the transformation onto it again.
   - *How I confirmed it:* `test_commit_keeps_the_placement_shown_in_the_preview` previews a move of (10, 0, 0) on an object at (0, 50, 0), records what the preview shows, commits, and expects (10, 50, 0) and the same placement as shown. The original code gave (20, 50, 0). It fails against the original `preview.py`.

B3. **Undo after a commit did not return to the state before the session.**
   - *How I found it:* `openTransaction()` snapshots the whole document at the moment it is called (`Document._snapshot()` in `FreeCAD.py`). `commit()` opened the transaction only after the preview had already moved the objects, so the snapshot, and therefore undo, held the previewed state.
   - *How I confirmed it:* `test_one_undo_restores_the_placement_before_the_session` previews two moves, commits, and expects exactly one undo step with the session's label. One undo must put the object back at its starting position, and a second undo must find nothing left. It fails against the original `preview.py`.

B4. **A single group was not expanded the way a list is.**
   - *How I found it:* `PreviewSession.__init__()` sent a list through `get_group_contents()` and `filter_objects()`, but wrapped a single object as `[objects]` without either. The specification says one object and a list containing only it must behave the same, including for a group.
   - *How I confirmed it:* `test_a_single_group_and_a_group_in_a_list_preview_nested_members` puts one object in a group and another in a nested subgroup, then previews a move with the group passed on its own and inside a list. Both must give the same `objects` (the group, its members, the subgroup and its member) and move both members. With the original `__init__()`, the single-group case kept only the group and failed.

B5. **Cancel left a dependent array at its previewed shape.**
   - *How I found it:* The original `cancel()` wrote each original placement back but did not recompute. An array whose base was previewed had already been rebuilt at the previewed position, and nothing rebuilt it again.
   - *How I confirmed it:* `test_cancel_restores_dependent_array_placements` previews a (10, 0, 0) move of an array's base, cancels, and expects the array's `PlacementList` back at the original positions, both right after the cancel and after a later recompute. With the original `preview.py`, the array stayed at the previewed positions. Cancel now aborts the session's transaction, which restores the array's derived properties together with the placements (see Changes made).

B6. **A moved array's `PlacementList` did not describe the shape it was showing.**
   - *How I found it:* The specification says `Count` and `PlacementList` must describe the shape the array is actually showing after any recompute. `buildShape()` published the element placements relative to the array, while the shape on screen was those placements composed with the array's own `Placement`. The two agree only while the array sits at the identity placement. On top of that, `execute()` skipped the rebuild entirely when only the array's `Placement` had changed (the placement-only shortcut), so nothing would have updated `PlacementList` after a move of the array anyway.
   - *How I confirmed it:* `test_previewing_only_an_array_updates_its_placement_list` previews a (10, 0, 0) move of the array alone and expects its `PlacementList` and bounding box to move by 10 while the base stays where it is, then cancel to bring both back. It fails against the original code.

B7. **Selecting an array together with its base moved its elements wrongly.**
   - *How I found it:* AI read `array.py` and `base.py` and pointed out that the placement-only shortcut sees only the array's own changed properties. When the array and its base both move, the array records only `Placement`, so the shortcut skipped the rebuild even though the base had moved. AI confirmed this with a short script, with and without a preview. Once the shortcut was gone, moving both applied the transformation to the elements twice. My first fix composed the array's placement with the inverse transformation, which is right for a move but not for a rotation: rotating both by 90° left the elements lined up along x instead of turning them to y, because the array's interval vectors do not turn with its base.
   - *How I confirmed it:* `test_preview_moves_an_array_and_its_selected_base_together` previews a move of `[array, base]` and expects the session to hold only the array, the base to stay put, and the `PlacementList` and bounding box to move by 10, through commit, recompute and undo. `test_rotating_an_array_and_its_selected_base_turns_the_array_rigidly` rotates the same selection 90° about the origin and expects the bounding box at x from -54 to -50 and y from 0 to 24, with elements at (-50, 0) and (-50, 20). Both fail against the original code, and the rotation test also fails against my first fix.

## Root causes

The original calculator selected the first truthy number with `||`. That treated a valid zero like a missing value. It also used the stored height without checking its source. Separate height-selection logic in the reporting paths let those outputs interpret the same record differently.

Findings 1 and 2 share the first cause: absence was tested by truthiness rather than by checking for an explicit value. Finding 3 has a separate cause, duplicated logic, which made the first cause show up differently in each output. Finding 4 is the first cause again, in the load-time heal. Finding 5 has a different cause: the saved document is an allowlist of keys, so every new field on a shape also has to be added to `SHAPE_KEYS`. The feature added `height_source` to the model but not to that list. Finding 6 comes from mixing a cached quantity with a value resolved live: the cache keeps the area but not the inputs it was priced from. Finding 7 combines the first cause (a truthiness test that drops 0) with the same gap as Finding 5: a path that copies a shape field by field did not learn about `height_source`. Finding 8 is the first cause in the data itself: 0 was used to mean "no value". Finding 9 combines the first cause (`|| 0` turns a missing length into 0) with a second copy of pricing logic outside the pricer, the same pattern as Finding 3. Finding 10 is the first cause at the API boundary (`!height`, `!== undefined`, `Number(null)`), plus input validation left to the engine, which throws a plain `Error` instead of the API's `UserError`.

Finding 11 came from assuming every cached quantity scaled like a length. The cache mixed drawing dimensions, fixed physical dimensions, and rounded results. The pre-cut snapshot had a separate quantity cache that recalibration did not refresh. Like Findings 3 and 9, the fast path was a second copy of pricing rules outside `priceShape()`, and it did not know the rules for each role.

For Assessment B, B1 and B2 share a cause: the code composed the transformation onto `obj.Placement`, which during a session is the previewed placement, not the original. B3 came from opening the transaction after the change it should capture, when the snapshot is taken on open. B5 came from restoring the inputs (placements) without restoring or recomputing what is derived from them. B6 came from publishing a derived property in a different frame from the shape it describes, and from a shortcut that assumed a placement change cannot affect derived properties. B7 came from `filter_objects()` not doing what its docstring says: "the array as a whole is what moves". It only removed duplicates, and the `is_modification_allowed()` helper next to it was never called. B4 came from two code paths for one input: the list path used the shared selection helpers and the single-object path did not.
## Feature implementation

**Assessment A — per-wall height**

- **Already in place:** `height_ft` and `height_source` on the shape record, `setWallHeight()`, `clearWallHeight()`, and the API operations to set and clear a wall height.
- **Implemented:** a shared resolver, `resolveWallHeight()`, that returns the effective height and its source. It handles explicit overrides, inherited defaults, and records with no source marker. `height_source` is now saved and loaded, and a computed zero wall area is no longer repriced on load.
- **Parts reached, and why:**
  - The calculator, because it computes the area.
  - The readout, line-by-line breakdown, CSV wall schedule, and agent API, because each one quoted a height independently and could disagree with the area.
  - The document's key list, because a field that is not saved cannot keep the two states apart after reload.
  - The load-time heal check, because it treated a zero area as a missing one.
  - Copy, paste, and duplicate, because a wall's own height has to follow the wall to its new place.
  - The agent API, because an agent sets and reads wall heights through it, and its contract requires a `UserError` for bad input.
  - Clearing a height, because "no height of its own" should not be stored as the same number as a height of zero.
  - Recalibration. This was a pre-existing bug next to the feature (Finding 11), not part of it. For walls the old path was already right, and a guard test checks that a wall's own height, including 0, survives a recalibration.
- **Not yet implemented:** quoting the height a cached area was priced at (Finding 6). See Unresolved.

**Assessment B — previewable placement**

- **Already in place:** a part-built `PreviewSession` with `move()`, `rotate()`, `set_transform()`, `commit()` and `cancel()`, and a record of each object's placement when the session opened.
- **Implemented so far:** the preview shows one transformation, computed from the original placements, so a new transformation replaces the last (B1). The session opens a transaction when it starts. `commit()` commits that transaction, so the committed state is exactly what was shown (B2), and one undo returns to the state before the session (B3). `cancel()` aborts the transaction, which restores the whole document to its state at the start of the session and adds nothing to the undo history.
- **Not yet implemented:** an array whose parameters derive zero elements. See Unresolved.


## Changes made

- Added `resolveWallHeight(shape, cond)`, which returns `{ height_ft, source }`. The existing `wallHeightFt()` now delegates to it.
- Updated the wall-height section in `model.js` to explain why a wall needs its own height, the resolver, how each state responds to a change of the condition's height or a move to another condition, how an explicit zero is stored, how records without `height_source` are interpreted, and that a cached area can lag the resolved height until the wall is repriced.
- Updated the readout, line-by-line breakdown, CSV wall schedule, and agent API to use the resolved height. The readout labels a wall-specific height (`, own height`), and the structured outputs expose the source.
- Added `takeoff/test/wallHeight.test.js` to cover both height selection and agreement across outputs.
- Changed `needsMetrics()` for walls from `!c.area_sf` to `c.area_sf == null`, matching the other roles, so a computed zero is not repriced on load.
- Added `height_source` to `SHAPE_KEYS` in `document.js`, so it is written on save and kept on load.
- Added a save-and-reload test to `document.test.js` for a wall with an explicit zero override.
- Changed `copyShape()` and `pasteShapes()` to copy `height_ft` and `height_source` whenever they are set (`!= null`), so 0 is carried and "no value" is not. I used `!= null` to match how the rest of the code tests for a missing value (`numOrNull`, `needsMetrics`).
- Added two clipboard tests to `editing.test.js`.
- Changed `clearWallHeight()` to store `height_ft: null` instead of 0. I chose `null` over deleting the field because `model.js` documents `height_ft` as `number|null`, so `null` is the documented "no value". It saves and loads as `null`, and copy (`!= null`) does not carry it.
- Added a clear test to `editing.test.js` and a clear-then-reload test to `document.test.js`.
- In `measurementBreakdown()`, removed the `lf * h` fallback and report a missing length or area as `null` (`c.perimeter_lf ?? null`, `c.area_sf ?? null`) for wall and linear rows. A measured 0 stays 0. The doc comment keeps "never re-measures", which is now true, and says that a missing value is `null`.
- Added two breakdown tests to `rollup.test.js`.
- In `api.js`, added `readHeight()`. It accepts a finite, non-negative number or a non-blank numeric string, and throws a `UserError` for anything else. `set_measurement_height()` and `set_condition_height()` use it, then convert display units to feet. `commit_measurement()` uses it for `height_ft` (feet, no conversion), treats `null` as no height of its own, and rejects a height on a non-wall and an unknown `measure_role`. A new `Session.wall()` check makes setting or clearing a height on a non-wall a `UserError`.
- Added nine API tests to `api.test.js`.
- Added a reassignment test to `editing.test.js` for positive and zero overrides. It guards existing behaviour rather than fixing a bug.
- Recalibration now uses `priceShape()` with the new scale and the original geometry. Cutout snapshots are also repriced from their saved geometry, so removing a cutout restores the parent at the current scale. I removed the fast path and its `prevFeetPerPx` parameter. Its only caller, `set_sheet_scale()` in `api.js`, is updated. A comment in `repriceSheet()` explains why it re-measures, so the shortcut is not added back.

- **Assessment B.** In `PreviewSession.set_transform()`, each object's placement is now `self.transform * self.original_placement(obj)`, so the transformation is always applied to where the object started, not to where the last preview left it. Added `test_a_new_move_replaces_the_previous_preview` and `test_a_rotation_replaces_a_move_preview` to `tests/test_preview.py`.
- **Assessment B, transactions.** `PreviewSession.__init__()` now calls `openTransaction(label)` after recording the original placements. `commit()` only calls `commitTransaction()`, because the document already shows the transformed state. `cancel()` calls `abortTransaction()` instead of writing the original placements back. That restores every property of every object, including derived ones such as an array's `Shape`, `Count` and `PlacementList`, to the snapshot taken when the session opened. Added three tests: commit keeps the shown placement, one undo restores the state before the session, and cancel leaves earlier undo history alone. Added three more for an ortho array whose base is previewed: `test_commit_keeps_the_dependent_array_placements_shown_in_the_preview`, `test_cancel_restores_dependent_array_placements` and `test_undo_restores_dependent_array_placements_after_commit`. A shared helper builds a two-element array on the base, checks its `PlacementList` before and during a preview of a (10, 0, 0) move, and returns the session. Each test then checks that the `PlacementList` keeps the shown positions after commit, or returns to the original positions after cancel (and after a later recompute) or after undo.
- **Assessment B, selection.** `PreviewSession.__init__()` now always calls `utils.filter_objects(utils.get_group_contents(objects))`. `get_group_contents()` already accepts a single object, so a single object, a single group and a list all go through one path, as `move()`, `rotate()` and `scale()` already do. Added `test_a_single_group_and_a_group_in_a_list_preview_nested_members`.
- **Assessment B, arrays.**
  - `draftlink.py`: `buildShape()` publishes `PlacementList` in document coordinates (`placement * element`), the frame of the shape the array shows. The compound itself is still built from the relative placements and then placed by the array's `Placement`.
  - `array.py`: removed the placement-only shortcut from `execute()`. A placement change now changes `PlacementList`, so the array always rebuilds on recompute.
  - `draftutils/utils.py`: `filter_objects()` now leaves out an object that is the `Base` of an array also in the selection (unless copying), through a new `_is_base_of_selected_array()`. The array then moves as a whole. `PreviewSession`, `move()`, `rotate()` and `scale()` all go through this filter.
  - Added `test_preview_moves_an_array_and_its_selected_base_together`, `test_rotating_an_array_and_its_selected_base_turns_the_array_rigidly` and `test_previewing_only_an_array_updates_its_placement_list`.

## Verification

- **Full suite.** `npm test`: 133 tests, 132 pass, 0 fail, 1 todo (98 supplied, 14 in `wallHeight.test.js`, 2 in `document.test.js`, 4 in `editing.test.js`, 2 in `rollup.test.js`, 9 in `api.test.js`, 3 in `recalibrate.test.js`, and 1 todo in `pricing.test.js`). The existing `needsMetrics()` test also has a new zero-wall-area assertion, and the existing floor-area recalibration test now goes through a sheet with a prior scale. The supplied suite covers wall pricing at the condition height and `setWallHeight()` with a positive height. It did not cover a zero override, a leftover height, legacy records, whether the reports agree with the area, or recalibration from an existing scale.
- **CAD suite.** `python3 run_tests.py`: 87 tests, OK (75 supplied, 12 added). Eleven of the new tests fail against the original code: the two replacement tests, the commit and undo tests, the three dependent-array tests, the single-group case of the group test, and the three array-selection tests. The twelfth, `test_cancel_keeps_the_existing_undo_history`, passes on the original too. It guards the new `abortTransaction()` path: cancel must not remove or add undo steps, and an undo after cancel must still reach the change made before the session. The array cancel test also recomputes after the cancel, to check that nothing left behind moves the array again. The 75 supplied tests, including all of `test_array.py`, still pass after the `PlacementList` and filter changes.
- **Added tests.** All 14 wall-height tests passed in this run. The rule tests use fixed expectations, such as 0 SF and 30 LF for an explicit zero override, and 270 SF for a 30 ft wall that inherits a 9 ft height despite a leftover wall value.
- **Zero-area wall on load.** The `needsMetrics` test now asserts that a wall with `computed: { area_sf: 0 }` does not need repricing, next to the existing floor-area case. I checked that this assertion fails when the old `!c.area_sf` check is restored.
- **Cross-surface tests.** For four kinds of wall, the readout, breakdown, CSV, and agent API are each checked against hand-computed height, source, and area. The CSV check compares the full output, including a label that contains a comma and double quotes.
- **Save and reload.** The new `document.test.js` test saves a wall with an explicit zero override through `toJson()`/`fromJson()`, then heals the loaded document. It asserts `healed: 0`, 0 SF and 30 LF, `height_ft: 0`, and `height_source: "override"`. It then changes the condition height to 12 ft and asserts that the wall stays at 0 SF. I checked this test fails when `height_source` is removed from `SHAPE_KEYS`.
- **Arithmetic checks.** A 30 ft wall at 9 ft is 270 SF. At an explicit 0 ft, it is 0 SF and still contributes 30 LF.
- **Before/after comparison.** I loaded `fixtures/demo-project.json` with the original code and with the changed code, then compared the report totals and each wall's area. The report totals and each wall’s area stayed the same for this fixture.
- **Clipboard.** The zero-height test asserts that copy, paste onto a sheet at a different scale, and duplicate all keep `height_ft: 0` and `height_source: "override"`, with 0 SF and the length measured at each target scale (60 LF pasted, 30 LF duplicated). The second test asserts that a pasted wall that follows its condition keeps `height_source: "condition"` and is priced at 9 ft (270 SF). I checked that both fail with the original `editing.js`.
- **Clearing a height.** The `editing.test.js` test sets a 30 LF wall to 0 ft (0 SF), clears it, and asserts `height_ft: null`, `height_source: "condition"`, and 270 SF at the 9 ft condition height. I checked that it fails when `clearWallHeight()` stores 0. The `document.test.js` test clears an override, saves and reloads, asserts `healed: 0`, `height_source: "condition"` and 270 SF, then changes the condition to 12 ft and asserts 360 SF. This shows a cleared wall still follows its condition after reload.
- **Reassigning a wall.** A test moves a 30 LF wall from a 9 ft condition to a 14 ft condition. It checks that a 12 ft override retains 360 SF and a zero override retains 0 SF. Both cases keep the override source and wall length. Reassignment already kept a wall's own height, so this test passes on the original code too. It is a guard: I checked that it fails if `reassignCondition()` drops `height_ft` or `height_source`.
- **Breakdown.** The wall test covers three walls: length but no area, no `computed` at all, and a measured zero. It asserts `{ lf: 30, sf: null }`, `{ lf: null, sf: null }`, and `{ lf: 30, sf: 0 }`, a condition total of 0 SF, and that the rows with a number add up to that total. The linear test asserts `null` for a run with no `computed` and 0 for a measured zero-length run. I checked that both tests fail with the original `rollup.js`.
- **API.** The tests check that `0` and `"0"` set a wall to 0 SF, and that `null`, `undefined`, `""`, `" "`, `"abc"`, `-2`, `NaN`, `Infinity`, `true` and `[]` each throw a `UserError` and leave the wall and condition unchanged. They also check that a metric project converts 3.048 m to 10 ft, that `commit_measurement()` keeps `height_ft: 0` and reads `height_ft` as feet in a metric project, and that a `null` height is not marked as an override. Finally, they check that a height on a non-wall or an unknown role is rejected with nothing committed. Six of the nine tests fail against the original `api.js`. The other three guard behaviour that was already right.
- **Recalibration.** Tests through `set_sheet_scale()` check that floor and deduct area quadruple when the scale doubles, wall overrides stay at 12 ft and 0 ft, a run's 5 ft of vertical length stays fixed, and deleting a cutout restores the parent with the correct quantities and earlier holes. The plan-area, linear-run, and cutout tests failed before the fix. The wall-override test passes on the original code too, because a wall's area is linear in the scale. It is a guard.

## Regressions considered

- **Callers of `wallHeightFt()`.** Existing callers still get a number. Tests cover inherited and positive custom heights, along with the legacy cases that previously used a positive stored height or fell back to the condition.
- **`changeConditionHeight()` and `reassignCondition()`.** The save-and-reload test checks that changing a condition's default preserves a zero override. The reassignment test checks that positive and zero overrides survive a move to a different condition.
- **Older saved files.** Adding a key to `SHAPE_KEYS` is additive. The key is written only when present, so a file with no `height_source` saves and loads exactly as before, and the demo-project tests still pass.
- **Opening a new file in an older build.** An older build would drop `height_source` on load, so a wall's own height of zero would read as following the condition there. I did not change this. It is noted under Anything else.
- **Recalibration.** Tests still check that vertices stay in place, counts are preserved, and returning to the old scale restores the old numbers for the floor fixture. Recalibration now walks the geometry of each dimensional measurement instead of rescaling the cache. The comment it replaced warned of a stall on a dense sheet. A quick benchmark run during the AI session re-measured 5,000 shapes of 200 vertices each in about 0.1 s, so the cost is small at realistic sizes. That was not run on the production app.
- **Roll-up totals.** These read only the cached `computed` values, so they are unaffected by this change.
- **CSV contract.** The full-header assertion checks that the existing column names and order are preserved and that `Height source` is appended at the end.
- **Stricter API input.** Calls that used to succeed now throw a `UserError`: a non-numeric or blank height, a negative height, a height on a non-wall, clearing a height on a non-wall, and an unknown `measure_role`. Those calls used to store bad data or fail with a plain `Error`. Anything that sent such values on purpose would now get an error. The supplied API tests still pass.
- **`PlacementList` is now in document coordinates.** For an array at the identity placement, which is every array in the supplied tests, nothing changes. For a moved array, `PlacementList` now includes the array's own placement. Anything that read it as relative to the array would now be off by that placement. I chose this because the specification says the property must describe the shape the array is showing.
- **No placement-only shortcut.** Every recompute of an array rebuilds it. This is slower for a pure move of a large array, but it can no longer skip a rebuild that a base change needed. I did not measure the cost. The README still describes `props_changed` as used to skip that rebuild; it is now recorded but not used for skipping.
- **Move, rotate and scale with an array and its base both selected.** These commands use `filter_objects()` too, so they now leave the base out and move the array as a whole. Before, they moved the base as well, so the elements moved twice. Selecting the base alone still moves the base, and its array follows. The supplied move, rotate and scale tests still pass.
- **Breakdown can now return `null`.** `lf` and `sf` on a breakdown row can be `null` where they used to be a number. Nothing in `src/` calls `measurementBreakdown()`; it is exported for outside callers such as the UI. Those callers need to show `null` as "not measured" rather than do arithmetic on it. I would confirm this with whoever owns the UI.
- **Readout text.** Override walls now end with `, own height`. Anything downstream that parses this text could be affected. I would ask the team whether anything does.

## Unresolved

- **Height quoted beside a cached area.** Make `priceShape()` store the height it used and its source in `computed`, and have the readout, breakdown, CSV, and agent API quote those cached values, falling back to `resolveWallHeight()` for an older cache that has none. This makes the quoted height the one the area was actually priced at. Tests that compare `computed` with `deepEqual` need updating. Until then, the outputs agree only while every path that changes a height also reprices the wall. Estimate: 45–60 minutes.

- **Assessment B, still open.**

## Assumptions

A preview session owns the document's open transaction from start to end. `Document` holds only one open transaction, so if something else opens, commits or aborts a transaction during a session, the session's snapshot is replaced or lost. A cancel also restores the whole document, so any unrelated change made during the session would be undone with it. I assume nothing else edits the document while a preview is open, which fits an interactive drag.

For a record without `height_source`, I treat a positive finite `height_ft` as a wall-specific height. Zero and missing heights follow the condition. This preserves how the previous calculator handled those cases when repricing.

The alternative is to read a legacy `height_ft: 0` as an explicit zero override. I rejected it because those walls were priced at the condition height, so their quantities would change the next time anything repriced them.

I would confirm whether historical files ever stored a positive copy of the condition default on a wall without a source marker. If they did, that record is ambiguous: I treat it as an override, so it would stop following later changes to the condition height.

Records written before the feature carry neither field. A record with `height_ft` but no `height_source` can come from a build that saved the value but dropped the source (Finding 5). Treating a positive value as an override preserves heights set through `setWallHeight()` in those builds.

## Confidence

| Claim | Confidence | Evidence |
| --- | --- | --- |
| An explicit zero override produces zero wall area and retains its measured length. | High | The regression test asserts 0 SF and 30 LF directly. |
| A positive legacy height without a source represents a deliberate wall override. | Moderate | The previous calculator used the stored value. Historical files could also contain a copy of the condition default. |
| A wall's own height of zero survives save and reload. | High | The round-trip test goes through JSON text and the load-time heal, then reprices with a new condition height. |
| A cleared wall follows its condition, including after save and reload. | High | The clear test and the clear-then-reload test, which reprices with a new condition height. |
| The agent API accepts a height of 0 and rejects bad heights with a `UserError`. | High | Table-driven tests over ten bad values for each setter, plus zero, metric, and non-wall cases. |
| Copy, paste, and duplicate keep a wall's own height, including zero. | High | Two tests cover zero override and a condition-following wall with a leftover height, across sheets at different scales. |
| The breakdown rows add up to the condition totals. | High | The breakdown test sums the rows that have a number and compares them with the condition total, including a wall with a missing area. |
| The readout, breakdown, CSV, and agent API quote the height the area was priced at. | Moderate | True for freshly priced walls, which the cross-surface tests check. Not guaranteed for a stale cache. See Finding 6. |
| Commit keeps exactly what was shown, as one undo step back to the state before the session. | High | The commit test compares the committed placement with the shown one. The undo test checks a single named step, the starting position after one undo, and nothing left after it. |
| Cancel restores the document and leaves the undo history as it was. | High | The cancel tests check placements and the earlier undo step. The array tests check a dependent array's `PlacementList` after cancel, after a recompute following the cancel, and after undo. |
| An array moved on its own, or together with its base, ends with a `PlacementList` that matches what it shows, after preview, commit, cancel and undo. | High | Three tests cover a move of the array alone, a move of the array and its base, and a rotation of both, with bounding boxes and element positions fixed by hand. |
| A single object, a single group, and a list containing it are previewed the same way. | High | The group test runs both forms over a group with a nested subgroup and compares the objects and the shown placements. |
| A preview shows one transformation, not an accumulation of them. | High | Two tests: move then move then zero, and move then rotate, each with fixed expected positions. |
| Recalibrating from an existing scale gives the same quantities as measuring fresh at the new scale. | High | Tests for floor and deduct area, a run with vertical legs, wall overrides, a cutout snapshot, and a round trip back to the old scale. All paths now go through `priceShape()`. |
| Override walls keep their height when the condition height changes or the wall is reassigned. | High for the tested cases | Tests cover a zero override after reloading and changing the default, and positive and zero overrides after reassignment. |

## AI and tools

- **What I used it for.** I asked AI how to handle wall measurements that lack `height_source`. It proposed two approaches. One was to set the missing field when loading a saved document. The other was to resolve the height and its source when calculating a measurement. AI wrote the resolver, updated the readout, line-by-line breakdown, CSV wall schedule, and agent API, and wrote the new tests.
- **Decision I made.** I chose to resolve the height during calculation because wall measurements can come from several places. Tests can construct them directly, demo fixtures can supply them, and the API can create them. Measurements from any of these paths can reach the calculator without passing through the document loader and may lack `height_source`.
- **How I verified it.** I reviewed the diff line by line, worked the legacy cases by hand against the old `own || cond` expression, and ran the full suite. I also temporarily restored the original `own || cond` logic and confirmed that the zero-override and leftover-height tests fail against it, then put the fix back.
- **What I changed after review.** The AI-written cross-surface tests compared each output with the resolver's own result, so they could not catch a wrong resolver, and they split the CSV on commas. I rewrote them to assert hand-computed values per case, and I compared the whole CSV text, including a label that needs escaping.
- **What the AI change missed.** While reading `describeShape()` myself, I noticed that the AI-written change quotes a live height beside a cached area, so the two can disagree when the cache is stale (Finding 6).
- **How I worked after the first change.** For Findings 4–9, 11 and B1–B6, I wrote the tests and fixes myself, and used AI to review them.
- **B7.** AI found the placement-only shortcut problem and confirmed it with a script. I changed `PlacementList` to document coordinates and removed the shortcut, and my first fix for a selected base composed the array's placement with the inverse transformation. AI tested a rotation, showed that my fix did not turn the array rigidly, and wrote the `filter_objects()` change and the rotation test at my request.
- **Finding 10.** I analysed the API's height handling and listed the problems, including the point that `commit_measurement()`'s `height_ft` is feet by name, which corrected an earlier AI claim that it was missing a metric conversion. AI ran each case to confirm it, found more (plain `Error` instead of `UserError`, `true` and `[]` accepted, clear on a non-wall doing nothing), and wrote the fix and the API tests at my request. I reviewed `readHeight()` and checked the API tests against the input rules. I traced why `0` and `"0"` are accepted, why `true` and `[]` are rejected before coercion, and why a rejected height leaves the original measurement unchanged. I also checked that the metric-session tests distinguish a `height_ft` input in feet from a `height` input in display units.

## Anything else

- **Forward compatibility of saved files.** A project saved by this build and opened in an older build loses `height_source`, so a wall's own height of zero there reads as following the condition. Its cached area would survive the load, but the next reprice in that build would change it. I would ask the team whether older builds still open current files.
