import test from "node:test";
import assert from "node:assert/strict";
import {
  rollUpConditions, rollUpBySheet, grandTotals, accumulateRole, measurementBreakdown,
} from "../src/rollup.js";

const cond = (over = {}) => ({
  id: "c1", finish_tag: "LVT-1", multiplier: 1, waste_pct: 0, materials: [], ...over,
});
const shp = (over = {}) => ({
  id: "s", sheet_id: "A101", condition_id: "c1", measure_role: "floor_area",
  computed: { area_sf: 100 }, ...over,
});

test("floor areas add and deducts subtract", () => {
  const [r] = rollUpConditions([cond()], [
    shp({ id: "a" }),
    shp({ id: "b", measure_role: "deduct", computed: { area_sf: 30 } }),
  ]);
  assert.equal(r.floor_sf, 70);
  assert.equal(r.shape_count, 2);
});

test("a deduct already reconciled into its parent does not subtract twice", () => {
  const [r] = rollUpConditions([cond()], [
    shp({ id: "a", computed: { area_sf: 84 } }),
    shp({ id: "b", measure_role: "deduct", computed: { area_sf: 16 }, cuts_shape_id: "a" }),
  ]);
  assert.equal(r.floor_sf, 84);
});

test("walls, linear runs and counts land in their own buckets", () => {
  const [r] = rollUpConditions([cond()], [
    shp({ id: "w", measure_role: "surface_area", computed: { area_sf: 270, perimeter_lf: 30 } }),
    shp({ id: "l", measure_role: "linear", computed: { perimeter_lf: 40, area_sf: 20 } }),
    shp({ id: "n", measure_role: "count", computed: { count: 3 } }),
  ]);
  assert.equal(r.wall_sf, 270);
  assert.equal(r.lf, 40);
  assert.equal(r.border_sf, 20);
  assert.equal(r.ea, 3);
  assert.equal(r.floor_sf, 0);
});

test("the multiplier scales every quantity", () => {
  const [r] = rollUpConditions([cond({ multiplier: 4 })], [
    shp({ id: "a" }),
    shp({ id: "n", measure_role: "count", computed: { count: 2 } }),
  ]);
  assert.equal(r.floor_sf, 400);
  assert.equal(r.ea, 8);
});

test("an absent multiplier means one", () => {
  const [r] = rollUpConditions([cond({ multiplier: undefined })], [shp()]);
  assert.equal(r.multiplier, 1);
  assert.equal(r.floor_sf, 100);
});

test("waste rides on top of area and length, never on a count", () => {
  const [r] = rollUpConditions([cond({ waste_pct: 10 })], [
    shp({ id: "a" }),
    shp({ id: "n", measure_role: "count", computed: { count: 2 } }),
  ]);
  assert.equal(r.total_sf, 100);
  assert.equal(r.total_sf_net, 110);
  assert.equal(r.ea, 2, "waste is not a count");
});

test("supporting materials round up to whole purchase units", () => {
  const [r] = rollUpConditions([
    cond({ materials: [
      { id: "m1", name: "Adhesive", per: 250, basis: "area", unit: "gal", round: true },
      { id: "m2", name: "Primer", per: 250, basis: "area", unit: "gal", round: false },
    ] }),
  ], [shp({ computed: { area_sf: 260 } })]);
  assert.equal(r.materials[0].qty, 2);
  assert.equal(r.materials[1].qty, 1.04);
});

test("sy_net is the waste-adjusted total in square yards", () => {
  const [r] = rollUpConditions([cond({ waste_pct: 0 })], [shp({ computed: { area_sf: 900 } })]);
  assert.equal(r.sy_net, 100);
});

test("rollUpBySheet splits one condition across its sheets", () => {
  const rows = rollUpBySheet([cond()], [
    shp({ id: "a", sheet_id: "A101" }),
    shp({ id: "b", sheet_id: "A102", computed: { area_sf: 50 } }),
  ]);
  assert.equal(rows.length, 2);
  assert.equal(rows.find((r) => r.sheet_id === "A101").floor_sf, 100);
  assert.equal(rows.find((r) => r.sheet_id === "A102").floor_sf, 50);
});

test("grandTotals adds the condition rows up", () => {
  const rows = rollUpConditions(
    [cond(), cond({ id: "c2", finish_tag: "P-2" })],
    [shp(), shp({ id: "z", condition_id: "c2", computed: { area_sf: 25 } })],
  );
  assert.equal(grandTotals(rows).floor_sf, 125);
});

test("accumulateRole ignores an unknown role rather than guessing", () => {
  const acc = { floor: 0, wall: 0, border: 0, lf: 0, ea: 0 };
  accumulateRole(acc, { measure_role: "something_new", computed: { area_sf: 99 } });
  assert.deepEqual(acc, { floor: 0, wall: 0, border: 0, lf: 0, ea: 0 });
});

test("measurementBreakdown lists walls and runs in draw order", () => {
  const rows = measurementBreakdown([
    shp({ id: "w1", measure_role: "surface_area", computed: { area_sf: 270, perimeter_lf: 30 } }),
    shp({ id: "l1", measure_role: "linear", computed: { perimeter_lf: 40 } }),
    shp({ id: "f1" }),
  ], "c1", { height_ft: 9 });
  assert.equal(rows.length, 2);
  assert.equal(rows[0].role, "wall");
  assert.equal(rows[0].h, 9);
  assert.equal(rows[1].role, "linear");
});

test("measurementBreakdown preserves missing wall quantities and measured zero", () => {
  const condition = cond({ height_ft: 9 });
  const walls = [
    shp({ id: "partial", measure_role: "surface_area", computed: { perimeter_lf: 30 } }),
    shp({ id: "unmeasured", measure_role: "surface_area", computed: undefined }),
    shp({ id: "zero", measure_role: "surface_area", computed: { perimeter_lf: 30, area_sf: 0 } }),
  ];

  const [total] = rollUpConditions([condition], walls);
  const rows = measurementBreakdown(walls, condition.id, condition);

  assert.equal(total.wall_sf, 0);
  assert.deepEqual(rows.map(({ lf, sf }) => ({ lf, sf })), [
    { lf: 30, sf: null },
    { lf: null, sf: null },
    { lf: 30, sf: 0 },
  ]);
  const sumOfRows = rows.reduce((t, r) => t + (r.sf ?? 0), 0);
  assert.equal(sumOfRows, total.wall_sf);
});

test("measurementBreakdown distinguishes missing run length from measured zero", () => {
  const runs = [
    shp({ id: "unmeasured", measure_role: "linear", computed: undefined }),
    shp({ id: "zero", measure_role: "linear", computed: { perimeter_lf: 0 } }),
  ];
  const rows = measurementBreakdown(runs, "c1", cond());

  assert.deepEqual(rows.map(({ lf }) => lf), [null, 0]);
});
