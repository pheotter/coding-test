import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  buildTakeoffDocument, parseTakeoffDocument, healDocument, toJson, fromJson, emptyDocument,
} from "../src/document.js";
import { rollUpConditions, grandTotals } from "../src/rollup.js";
import { changeConditionHeight, clearWallHeight, setWallHeight } from "../src/editing.js";
import { TAKEOFF_SCHEMA } from "../src/constants.js";

const here = dirname(fileURLToPath(import.meta.url));
const demo = () => JSON.parse(readFileSync(join(here, "../fixtures/demo-project.json"), "utf8"));

test("the fixture loads with no complaints", () => {
  const { doc, notes } = parseTakeoffDocument(demo());
  assert.deepEqual(notes, []);
  assert.equal(doc.schema, TAKEOFF_SCHEMA);
  assert.equal(doc.sheets.length, 2);
  assert.equal(doc.shapes.length, 9);
});

test("save then load does not move a number", () => {
  const { doc } = parseTakeoffDocument(demo());
  const before = grandTotals(rollUpConditions(doc.conditions, doc.shapes));
  const round = parseTakeoffDocument(
    buildTakeoffDocument({
      projectName: doc.project_name, sheets: doc.sheets,
      conditions: doc.conditions, shapes: doc.shapes,
    }),
  ).doc;
  const after = grandTotals(rollUpConditions(round.conditions, round.shapes));
  assert.deepEqual(after, before);
});

test("JSON text round-trips", () => {
  const { doc } = parseTakeoffDocument(demo());
  const { doc: back, notes } = fromJson(toJson(buildTakeoffDocument({
    projectName: doc.project_name, sheets: doc.sheets,
    conditions: doc.conditions, shapes: doc.shapes,
  })));
  assert.deepEqual(notes, []);
  assert.equal(back.shapes.length, doc.shapes.length);
});

test("a malformed file loads as an empty project rather than throwing", () => {
  const { doc, notes } = fromJson("{ not json");
  assert.deepEqual(doc, emptyDocument());
  assert.equal(notes.length, 1);
});

test("a measurement missing its role is dropped, and said so", () => {
  const raw = demo();
  raw.shapes.push({ id: "bad", sheet_id: "A101", condition_id: "c-floor", verts_norm: [] });
  const { doc, notes } = parseTakeoffDocument(raw);
  assert.equal(doc.shapes.length, 9);
  assert.equal(notes.length, 1);
  assert.match(notes[0], /measurement/);
});

test("a bad multiplier is repaired at load and reported", () => {
  const raw = demo();
  raw.conditions[0].multiplier = 0;
  const { doc, notes } = parseTakeoffDocument(raw);
  assert.equal(doc.conditions[0].multiplier, 1);
  assert.ok(notes.some((n) => /multiplier/.test(n)));
});

test("heal prices a measurement that arrived carrying geometry only", () => {
  const raw = demo();
  const target = raw.shapes.find((s) => s.id === "shp-floor-a");
  delete target.computed;
  const { doc } = parseTakeoffDocument(raw);
  const { shapes, healed } = healDocument(doc);
  assert.equal(healed, 1);
  assert.ok(shapes.find((s) => s.id === "shp-floor-a").computed.area_sf > 0);
});

test("heal leaves an already-priced document alone", () => {
  const { doc } = parseTakeoffDocument(demo());
  const { healed } = healDocument(doc);
  assert.equal(healed, 0);
});

test("a zero-height wall override survives save, load, and healing", () => {
  const saved = buildTakeoffDocument({
    sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
    conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
    shapes: [{
      id: "wall",
      sheet_id: "A101",
      condition_id: "c-wall",
      measure_role: "surface_area",
      verts_norm: [[0, 0], [0.3, 0]],
      height_ft: 0,
      height_source: "override",
      computed: { area_sf: 0, perimeter_lf: 30 },
    }],
  });

  const { doc, notes } = fromJson(toJson(saved));
  assert.deepEqual(notes, []);
  const { shapes: [wall], healed } = healDocument(doc);

  // after a reload, changing the condition's height must not reach an override
  const res = changeConditionHeight(doc.conditions, [wall], "c-wall", 12, doc.sheets);

  assert.equal(healed, 0);
  assert.deepEqual(wall.computed, { area_sf: 0, perimeter_lf: 30 });
  assert.equal(wall.height_ft, 0);
  assert.equal(wall.height_source, "override");
  assert.equal(res.shapes[0].computed.area_sf, 0);
});

test("a wall follows its condition after clearing the override and reopening the project", () => {
  const sheet = { sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
  const condition = { id: "c-wall", finish_tag: "P-2", height_ft: 9 };
  const wall = {
    id: "wall",
    sheet_id: sheet.sheet_id,
    condition_id: condition.id,
    measure_role: "surface_area",
    verts_norm: [[0, 0], [0.3, 0]],
  };
  const overridden = setWallHeight(wall, 0, sheet, condition);
  const cleared = clearWallHeight(overridden, sheet, condition);
  const saved = buildTakeoffDocument({ sheets: [sheet], conditions: [condition], shapes: [cleared] });

  const { doc, notes } = fromJson(toJson(saved));
  assert.deepEqual(notes, []);
  const { shapes, healed } = healDocument(doc);
  assert.equal(healed, 0);
  assert.equal(shapes[0].height_ft, null);
  assert.equal(shapes[0].height_source, "condition");
  assert.deepEqual(shapes[0].computed, { area_sf: 270, perimeter_lf: 30 });

  const { shapes: [updated] } = changeConditionHeight(doc.conditions, shapes, condition.id, 12, doc.sheets);
  assert.deepEqual(updated.computed, { area_sf: 360, perimeter_lf: 30 });
});

test("an unexpected schema loads anyway, with a note", () => {
  const raw = demo();
  raw.schema = "someone.elses.v9";
  const { doc, notes } = parseTakeoffDocument(raw);
  assert.equal(doc.shapes.length, 9);
  assert.ok(notes.some((n) => /schema/.test(n)));
});
