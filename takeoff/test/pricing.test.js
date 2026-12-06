import test from "node:test";
import assert from "node:assert/strict";
import { priceShape, linearVerticalFt, needsMetrics, describeShape } from "../src/pricing.js";

const dims = { w: 1000, h: 1000 };
const fpp = 0.1; // 10 px per foot

const floorCond = { id: "c1", finish_tag: "LVT-1" };
const wallCond = { id: "c2", finish_tag: "P-2", height_ft: 9 };
const baseCond = { id: "c3", finish_tag: "RB-1", thickness_in: 6, rise_ft: 0, drop_ft: 0 };

test("floor_area: shoelace area scaled by feet-per-pixel squared", () => {
  const s = { measure_role: "floor_area", verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]] };
  // 200 px x 100 px = 20 ft x 10 ft
  assert.deepEqual(priceShape(s, dims, fpp, floorCond), { area_sf: 200, perimeter_lf: 60 });
});

test("floor_area: a reconciled void is netted out of the area", () => {
  const s = {
    measure_role: "floor_area",
    verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]],
    verts_norm_voids: [[[0.05, 0.02], [0.09, 0.02], [0.09, 0.06], [0.05, 0.06]]],
  };
  const m = priceShape(s, dims, fpp, floorCond);
  assert.equal(m.area_sf, 200 - 16); // a 4 ft x 4 ft void
  assert.equal(m.perimeter_lf, 60 + 16);
});

test("deduct prices exactly like a floor area; the roll-up decides the sign", () => {
  const verts = [[0, 0], [0.1, 0], [0.1, 0.1], [0, 0.1]];
  assert.deepEqual(
    priceShape({ measure_role: "deduct", verts }, dims, fpp, floorCond),
    priceShape({ measure_role: "floor_area", verts }, dims, fpp, floorCond),
  );
});

test("count is one, whatever its geometry or the sheet scale", () => {
  assert.deepEqual(priceShape({ measure_role: "count", verts_norm: [[0.5, 0.5]] }, dims, fpp, baseCond), { count: 1 });
  assert.deepEqual(priceShape({ measure_role: "count", verts_norm: [[0.5, 0.5]] }, dims, 99, baseCond), { count: 1 });
});

test("surface_area: a wall follows its condition's height by default", () => {
  const s = { measure_role: "surface_area", verts_norm: [[0, 0], [0.3, 0]] };
  // 300 px = 30 ft, x 9 ft
  assert.deepEqual(priceShape(s, dims, fpp, wallCond), { area_sf: 270, perimeter_lf: 30 });
});

test("surface_area: the trace is open, so a wall is not closed back on itself", () => {
  const s = { measure_role: "surface_area", verts_norm: [[0, 0], [0.3, 0], [0.3, 0.1]] };
  assert.equal(priceShape(s, dims, fpp, wallCond).perimeter_lf, 40);
});

test("linear: length x thickness gives border SF", () => {
  const s = { measure_role: "linear", verts_norm: [[0, 0], [0.4, 0]] };
  const m = priceShape(s, dims, fpp, baseCond);
  assert.equal(m.perimeter_lf, 40);
  assert.equal(m.area_sf, 20); // 40 LF x 6 in / 12
});

test("linear: vertical legs add to the total and ride beside it", () => {
  const cond = { ...baseCond, rise_ft: 2, drop_ft: 8 };
  const s = { measure_role: "linear", verts_norm: [[0, 0], [0.4, 0]] };
  const m = priceShape(s, dims, fpp, cond);
  assert.equal(m.plan_lf, 40);
  assert.equal(m.vertical_lf, 10);
  assert.equal(m.perimeter_lf, 50);
});

test("linear: a run's own leg overrides the condition's, field by field", () => {
  const cond = { ...baseCond, rise_ft: 2, drop_ft: 8 };
  const s = { measure_role: "linear", verts_norm: [[0, 0], [0.4, 0]], drop_ft: 0 };
  const m = priceShape(s, dims, fpp, cond);
  assert.equal(m.vertical_lf, 2, "an explicit 0 drop is a stated fact, not a missing one");
  assert.equal(m.perimeter_lf, 42);
});

test("linearVerticalFt: a derived run never takes a leg", () => {
  const cond = { rise_ft: 2, drop_ft: 8 };
  const derived = { origin: { derived: { from_shape_id: "x", gross_lf: 1, openings_lf: 0 } } };
  assert.deepEqual(linearVerticalFt(derived, cond), { rise: 0, drop: 0 });
});

test("needsMetrics: only a shape that arrived without numbers, and only when priceable", () => {
  assert.equal(needsMetrics({ measure_role: "floor_area", verts_norm: [[0, 0], [1, 0], [1, 1]], computed: {} }), true);
  assert.equal(needsMetrics({ measure_role: "floor_area", verts_norm: [[0, 0], [1, 0], [1, 1]], computed: { area_sf: 12 } }), false);
  assert.equal(needsMetrics({ measure_role: "floor_area", verts_norm: [[0, 0]], computed: {} }), false, "a malformed ring stays unpriced");
  assert.equal(needsMetrics({ measure_role: "floor_area", verts_norm: [[0, 0], [1, 0], [1, 1]], computed: { area_sf: 0 } }), false,
    "a measured zero is a value someone computed, not a gap");
  assert.equal(needsMetrics({ measure_role: "surface_area", verts_norm: [[0, 0], [1, 0]], computed: { area_sf: 0 } }), false, "a wall with a computed area of zero does not need repricing");
});

test("describeShape quotes the stored numbers", () => {
  const s = { measure_role: "floor_area", verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]] };
  s.computed = priceShape(s, dims, fpp, floorCond);
  assert.match(describeShape(s, floorCond), /LVT-1/);
  assert.match(describeShape(s, floorCond), /200\.00 SF/);
});

test("describeShape does not pair a cached wall area with a different height", {
  todo: "The readout currently uses the live condition height with cached quantities.",
}, () => {
  const wall = { measure_role: "surface_area", verts_norm: [[0, 0], [0.3, 0]] };
  wall.computed = priceShape(wall, dims, fpp, wallCond);
  assert.deepEqual(wall.computed, { area_sf: 270, perimeter_lf: 30 });

  const updatedCondition = { ...wallCond, height_ft: 12 };
  const description = describeShape(wall, updatedCondition);

  assert.match(description, /270\.00 SF wall \(30\.00 LF x 9\.00 ft\)/);
});
