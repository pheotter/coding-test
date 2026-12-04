# takeoff-engine

The headless core of a construction takeoff application: measurement, scale,
roll-up, persistence, and the tool surface an assistant drives it through.
No DOM, no PDF library, no third-party dependency.

## Running it

```
npm test                       # or: node --test test/*.test.js
node --test test/scale.test.js # one file
node fixtures/build-fixture.mjs  # regenerate the demo project
```

Node 20 or newer. Nothing to install.

## The layers

```
        constants.js  num.js  units.js  geometry.js
                          |
                       scale.js        a drawing scale, from any of three doors
                          |
         model.js  --  pricing.js      what one measurement is worth
                          |
                   recalibrate.js      what a sheet is worth after a rescale
                          |
       rollup.js   multiplier.js       what a condition is worth
                          |
        document.js   editing.js       saving, loading, and editing
                          |
       exportCsv.js      api.js        what leaves the engine
```

| module | what it owns |
| --- | --- |
| `constants.js` | ids, the render baseline, palettes, the role vocabulary |
| `num.js` | rounding and "is this a number or an absence" |
| `geometry.js` | ring area and perimeter, run length, interior voids |
| `units.js` | imperial/metric at the edges; the engine is feet inside |
| `scale.js` | the standard scales, and reading a scale off a note, a calibration or imported metadata |
| `model.js` | the record shapes and their invariants, in prose and in guards |
| `pricing.js` | the one role-aware pricer every surface goes through |
| `recalibrate.js` | repricing a sheet when its scale changes |
| `rollup.js` | conditions, sheets, materials, the breakdown |
| `multiplier.js` | the one rule for a condition's multiplier |
| `document.js` | the saved document: build, parse, migrate, heal |
| `editing.js` | copy, paste, duplicate, set/clear a height, reassign, un-cut |
| `exportCsv.js` | the files an estimator hands to purchasing |
| `api.js` | a session and the named operations an assistant calls |

## Vocabulary

* **condition** — a finish or scope. Owns defaults and commercial knobs.
* **measurement** (a *shape* in the code) — one traced thing, in one role.
* **role** — `floor_area`, `deduct`, `surface_area` (a wall), `linear`, `count`.
* **sheet** — one drawing page. Has a scale, in `feet_per_px`.
* **feet_per_px** — real feet per image pixel, at `RENDER_SCALE`.
* **verts_norm** — a measurement's vertices, 0..1 of the sheet frame.
* **computed** — the cached quantities. Priced from `verts_norm` and the scale.
* **cut-out** — a deduct reconciled into a floor area's own geometry as a void.
  It carries the parent's frozen pre-cut snapshot so it can be undone later.
