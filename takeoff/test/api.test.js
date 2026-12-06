import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { Session, UserError } from "../src/api.js";
import { scaleFromLabel } from "../src/scale.js";

const here = dirname(fileURLToPath(import.meta.url));
const demo = () => JSON.parse(readFileSync(join(here, "../fixtures/demo-project.json"), "utf8"));

test("a saved project loads into a session", () => {
  const { session, notes } = Session.load(demo());
  assert.deepEqual(notes, []);
  assert.equal(session.projectName, "Northgate Medical Fit-Out");
  assert.equal(session.shapes.length, 9);
  assert.equal(session.units, "imperial");
});

test("the report rolls the loaded project up", () => {
  const { session } = Session.load(demo());
  const r = session.report();
  const lvt = r.conditions.find((c) => c.finish_tag === "LVT-1");
  assert.ok(lvt.floor_sf > 0);
  assert.equal(r.totals.ea, 1);
  assert.ok(r.by_sheet.length >= 2);
});

test("save then load gives the same report", () => {
  const { session } = Session.load(demo());
  const before = session.report();
  const { session: again } = Session.load(session.save());
  assert.deepEqual(again.report(), before);
});

test("unknown ids fail with a message naming what to change", () => {
  const { session } = Session.load(demo());
  assert.throws(() => session.sheet("NOPE"), UserError);
  assert.throws(() => session.condition("nope"), UserError);
  assert.throws(() => session.shape("nope"), UserError);
});

test("committing a measurement prices it against its sheet", () => {
  const { session } = Session.load(demo());
  const res = session.commit_measurement({
    sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
    verts_norm: [[0.6, 0.6], [0.7, 0.6], [0.7, 0.7], [0.6, 0.7]],
    label: "103 Office",
  });
  assert.ok(res.computed.area_sf > 0);
  assert.equal(session.shapes.length, 10);
  const made = session.shape(res.id);
  assert.equal(made.origin.actor, "agent");
  assert.equal(made.origin.reviewed, false);
});

test("committing refuses geometry it cannot price", () => {
  const { session } = Session.load(demo());
  assert.throws(() => session.commit_measurement({
    sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area", verts_norm: [],
  }), UserError);
});

test("setting the scale on a fresh sheet prices the work already on it", () => {
  const session = new Session({
    sheets: [{ sheet_id: "A201", dims: { w: 1000, h: 1000 }, feet_per_px: null }],
    conditions: [{ id: "c1", finish_tag: "LVT-1" }],
    shapes: [],
  });
  session.commit_measurement({
    sheet_id: "A201", condition_id: "c1", measure_role: "floor_area",
    verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]],
  });
  const res = session.set_sheet_scale({ sheet_id: "A201", label: '1/4" = 1\'-0"' });
  assert.equal(res.changed, true);
  assert.equal(res.standard_label, '1/4" = 1\'-0"');
  assert.equal(session.sheet("A201").feet_per_px, scaleFromLabel('1/4" = 1\'-0"').feet_per_px);
  assert.ok(session.shapes[0].computed.area_sf > 0);
});

test("setting the same scale again is a no-op", () => {
  const { session } = Session.load(demo());
  const res = session.set_sheet_scale({ sheet_id: "A101", label: '1/8" = 1\'-0"' });
  assert.equal(res.changed, false);
});

test("the scale tool takes exactly one way of saying it", () => {
  const { session } = Session.load(demo());
  assert.throws(() => session.set_sheet_scale({ sheet_id: "A101" }), /exactly one/);
  assert.throws(() => session.set_sheet_scale({
    sheet_id: "A101", label: '1/4" = 1\'-0"', ratio: 50,
  }), /exactly one/);
});

test("the scale tool refuses a note it cannot read", () => {
  const { session } = Session.load(demo());
  assert.throws(() => session.set_sheet_scale({ sheet_id: "A101", label: "NOT A SCALE" }), /drawing scale/);
});

test("recalibrating a sheet that carries reviewed work is refused", () => {
  const { session } = Session.load(demo());
  const s = session.shape("shp-floor-a");
  s.origin = { ...s.origin, reviewed: true };
  assert.throws(() => session.set_sheet_scale({ sheet_id: "A101", label: '1/4" = 1\'-0"' }), /reviewed/);
});

test("list_measurements describes what the canvas would show", () => {
  const { session } = Session.load(demo());
  const rows = session.list_measurements({ sheet_id: "A102" });
  assert.equal(rows.length, 1);
  assert.equal(rows[0].finish_tag, "P-2");
  assert.match(rows[0].describe, /wall/);
});

test("duplicating a measurement adds one to the sheet", () => {
  const { session } = Session.load(demo());
  const before = session.shapes.length;
  const { ids } = session.duplicate_measurement({ shape_id: "shp-floor-a" });
  assert.equal(ids.length, 1);
  assert.equal(session.shapes.length, before + 1);
});

// --- wall height through the agent API ------------------------------------
// Every bad height is a UserError naming what to change: never a quiet 0, a
// fall-back to the condition, or a plain Error from deeper in the engine.

const heightSession = (units) => new Session({
  units,
  sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
  conditions: [
    { id: "c-wall", finish_tag: "P-2", height_ft: 9 },
    { id: "c-floor", finish_tag: "LVT-1" },
  ],
});
// 300 px at 0.1 ft/px = 30 LF
const commitWall = (s, extra = {}) => s.commit_measurement({
  sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
  verts_norm: [[0, 0], [0.3, 0]], ...extra,
});
const commitFloor = (s, extra = {}) => s.commit_measurement({
  sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
  verts_norm: [[0, 0], [0.1, 0], [0.1, 0.1]], ...extra,
});
const BAD_HEIGHTS = [null, undefined, "", " ", "abc", -2, NaN, Infinity, true, []];

test("set_measurement_height accepts zero, as a number or a numeric string", () => {
  for (const h of [0, "0"]) {
    const s = heightSession();
    const { id } = commitWall(s);
    assert.deepEqual(s.set_measurement_height({ shape_id: id, height: h }).computed,
      { area_sf: 0, perimeter_lf: 30 }, `height ${JSON.stringify(h)}`);
    assert.equal(s.shape(id).height_ft, 0);
    assert.equal(s.shape(id).height_source, "override");
  }
});

test("set_measurement_height rejects anything that is not a non-negative number", () => {
  for (const h of BAD_HEIGHTS) {
    const s = heightSession();
    const { id } = commitWall(s);
    assert.throws(() => s.set_measurement_height({ shape_id: id, height: h }), UserError,
      `height ${JSON.stringify(h)}`);
    assert.deepEqual(s.shape(id).computed, { area_sf: 270, perimeter_lf: 30 }, "wall unchanged");
  }
});

test("set_measurement_height takes the project's display units", () => {
  const s = heightSession("metric");
  const { id } = commitWall(s);
  s.set_measurement_height({ shape_id: id, height: 3.048 }); // 3.048 m = 10 ft
  assert.ok(Math.abs(s.shape(id).height_ft - 10) < 1e-9);
  assert.equal(s.shape(id).computed.area_sf, 300);
});

test("wall-height operations on a measurement that is not a wall are a UserError", () => {
  const s = heightSession();
  const { id } = commitFloor(s);
  assert.throws(() => s.set_measurement_height({ shape_id: id, height: 5 }), UserError);
  assert.throws(() => s.clear_measurement_height({ shape_id: id }), UserError);
});

test("commit_measurement: a wall's own height is in feet, and zero is kept", () => {
  const s = heightSession("metric"); // height_ft is feet whatever the display units
  const { id, computed } = commitWall(s, { height_ft: 0 });
  assert.deepEqual(computed, { area_sf: 0, perimeter_lf: 30 });
  assert.equal(s.shape(id).height_source, "override");

  const { id: id2, computed: c2 } = commitWall(s, { height_ft: 10 });
  assert.equal(s.shape(id2).height_ft, 10);
  assert.equal(c2.area_sf, 300);
});

test("commit_measurement: a null height follows the condition and is not an override", () => {
  const s = heightSession();
  const { id, computed } = commitWall(s, { height_ft: null });
  assert.deepEqual(computed, { area_sf: 270, perimeter_lf: 30 });
  assert.equal(s.shape(id).height_ft, undefined);
  assert.equal(s.shape(id).height_source, undefined);
});

test("commit_measurement rejects a bad height, a height on a non-wall, and an unknown role", () => {
  for (const h of ["", " ", "abc", -2, NaN, true, []]) {
    const s = heightSession();
    assert.throws(() => commitWall(s, { height_ft: h }), UserError, `height ${JSON.stringify(h)}`);
    assert.equal(s.shapes.length, 0, "nothing committed");
  }
  const s = heightSession();
  assert.throws(() => commitFloor(s, { height_ft: 5 }), UserError);
  assert.throws(() => commitFloor(s, { measure_role: "banana" }), UserError);
  assert.equal(s.shapes.length, 0);
});

test("set_condition_height rejects anything that is not a non-negative number", () => {
  for (const h of BAD_HEIGHTS) {
    const s = heightSession();
    commitWall(s);
    assert.throws(() => s.set_condition_height({ condition_id: "c-wall", height: h }), UserError,
      `height ${JSON.stringify(h)}`);
    assert.equal(s.condition("c-wall").height_ft, 9, "condition unchanged");
    assert.equal(s.shapes[0].computed.area_sf, 270, "wall unchanged");
  }
});

test("set_condition_height accepts zero and re-flows its walls", () => {
  const s = heightSession();
  commitWall(s);
  s.set_condition_height({ condition_id: "c-wall", height: 0 });
  assert.equal(s.shapes[0].computed.area_sf, 0);
});
