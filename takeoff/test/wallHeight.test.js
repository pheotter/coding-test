// The one rule for a wall's height, and every surface that reports it.
//
// A wall (surface_area) is priced at ONE height, and everything that reports
// the wall -- the readout, the breakdown, the CSV wall schedule, the agent
// API -- must quote that same height and say where it came from. These tests
// pin the rule (resolveWallHeight) and then check that each surface agrees
// with the pricer, so the two can never drift apart again.

import test from "node:test";
import assert from "node:assert/strict";
import { resolveWallHeight, wallHeightFt, priceShape, describeShape } from "../src/pricing.js";
import { measurementBreakdown } from "../src/rollup.js";
import { wallScheduleToCsv } from "../src/exportCsv.js";
import { Session } from "../src/api.js";

const dims = { w: 1000, h: 1000 };
const fpp = 0.1; // 10 px per foot
const cond = { id: "c-wall", finish_tag: "P-2", height_ft: 9 };
// 300 px = 30 LF
const wall = (extra = {}) => ({
  id: "w", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
  verts_norm: [[0, 0], [0.3, 0]], ...extra,
});

// --- the rule ----------------------------------------------------------------

test("a wall with no height of its own follows its condition", () => {
  assert.deepEqual(resolveWallHeight(wall({ height_source: "condition" }), cond),
    { height_ft: 9, source: "condition" });
});

test("a wall's own height overrides the condition's", () => {
  assert.deepEqual(resolveWallHeight(wall({ height_source: "override", height_ft: 12 }), cond),
    { height_ft: 12, source: "override" });
});

test("a stated height of zero is a stated height, not a fall-back to the condition", () => {
  const w = wall({ height_source: "override", height_ft: 0 });
  assert.deepEqual(resolveWallHeight(w, cond), { height_ft: 0, source: "override" });
  assert.equal(wallHeightFt(w, cond), 0);
  assert.deepEqual(priceShape(w, dims, fpp, cond), { area_sf: 0, perimeter_lf: 30 },
    "zero wall area, but the length still counts");
});

test("a wall on its condition ignores a leftover height_ft", () => {
  // e.g. a wall whose own height was cleared: the old number is not meaningful
  const w = wall({ height_source: "condition", height_ft: 14 });
  assert.deepEqual(resolveWallHeight(w, cond), { height_ft: 9, source: "condition" });
  assert.equal(priceShape(w, dims, fpp, cond).area_sf, 270);
});

test("an override with no number falls back to the condition rather than to zero", () => {
  assert.deepEqual(resolveWallHeight(wall({ height_source: "override" }), cond),
    { height_ft: 9, source: "condition" });
});

// --- records written before height_source existed -----------------------------
// The old pricer read `Number(height_ft) || condition`. A legacy record must
// keep meaning exactly what it was priced as, or its quantities move the next
// time anything reprices it.

test("legacy wall with no height follows its condition", () => {
  assert.deepEqual(resolveWallHeight(wall(), cond), { height_ft: 9, source: "condition" });
});

test("legacy wall with a positive height_ft was priced at its own height", () => {
  assert.deepEqual(resolveWallHeight(wall({ height_ft: 8 }), cond), { height_ft: 8, source: "override" });
});

test("legacy wall with height_ft 0 was priced at the CONDITION's height, so it still is", () => {
  const w = wall({ height_ft: 0 });
  assert.deepEqual(resolveWallHeight(w, cond), { height_ft: 9, source: "condition" });
  assert.equal(priceShape(w, dims, fpp, cond).area_sf, 270);
});

test("legacy null / empty-string height_ft follows the condition", () => {
  assert.equal(resolveWallHeight(wall({ height_ft: null }), cond).source, "condition");
  assert.equal(resolveWallHeight(wall({ height_ft: "" }), cond).source, "condition");
});

test("a condition with no height gives zero, not NaN", () => {
  assert.deepEqual(resolveWallHeight(wall(), { id: "c" }), { height_ft: 0, source: "condition" });
});

// --- every surface quotes the height the area was priced at -------------------

const priced = (w) => ({ ...w, computed: priceShape(w, dims, fpp, cond) });

for (const [name, w, exp] of [
  ["follows condition",  wall({ height_source: "condition", height_ft: 14 }), { h: 9,  source: "condition", sf: 270 }],
  ["own height",         wall({ height_source: "override",  height_ft: 12 }), { h: 12, source: "override",  sf: 360 }],
  ["own height of zero", wall({ height_source: "override",  height_ft: 0 }),  { h: 0,  source: "override",  sf: 0   }],
  ["legacy height_ft 0", wall({ height_ft: 0 }),                              { h: 9,  source: "condition", sf: 270 }],
]) {
  test(`every surface reports the right height: ${name}`, () => {
    const s = priced({ ...w, label: 'Room 101, "North wall"' });

    assert.equal(s.computed.area_sf, exp.sf);

    // readout text
    assert.match(describeShape(s, cond), new RegExp(`x ${exp.h.toFixed(2)} ft`));
    assert.equal(/own height/.test(describeShape(s, cond)), exp.source === "override");

    // line-by-line breakdown
    const [row] = measurementBreakdown([s], "c-wall", cond);
    assert.equal(row.h, exp.h);
    assert.equal(row.h_source, exp.source);

    // CSV wall schedule
    assert.equal(wallScheduleToCsv([s], [cond]), [
      "Sheet,Finish,Label,Length LF,Height ft,Wall SF,Height source",
      `A101,P-2,"Room 101, ""North wall""",30,${exp.h},${exp.sf},${exp.source}`,
    ].join("\n"));

    // agent tool surface
    const session = new Session({
      sheets: [{ sheet_id: "A101", dims, feet_per_px: fpp }],
      conditions: [cond],
      shapes: [s],
    });
    const [listed] = session.list_measurements({ sheet_id: "A101" });
    assert.equal(listed.height_ft, exp.h);
    assert.equal(listed.height_source, exp.source);
  });
}
