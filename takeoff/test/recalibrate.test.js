import test from "node:test";
import assert from "node:assert/strict";
import { repriceSheet, shapesAffectedByRecalibration } from "../src/recalibrate.js";
import { priceShape } from "../src/pricing.js";
import { Session } from "../src/api.js";
import { deleteCutout } from "../src/editing.js";

const dims = { w: 1000, h: 1000 };
const conditions = [
  { id: "c-floor", finish_tag: "LVT-1" },
  { id: "c-wall", finish_tag: "P-2", height_ft: 9 },
  { id: "c-base", finish_tag: "RB-1", thickness_in: 6 },
];

const price = (s, fpp) =>
  ({ ...s, computed: priceShape(s, dims, fpp, conditions.find((c) => c.id === s.condition_id)) });

const floor = () => price({
  id: "f", sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
  verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]],
}, 0.1);

const wall = () => price({
  id: "w", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
  verts_norm: [[0, 0], [0.3, 0]],
}, 0.1);

const counted = () => price({
  id: "n", sheet_id: "A101", condition_id: "c-base", measure_role: "count",
  verts_norm: [[0.5, 0.5]],
}, 0.1);

function recalibrateToDoubleScale(shapes) {
  const session = new Session({
    sheets: [{ sheet_id: "A101", dims, feet_per_px: 0.1 }],
    conditions,
    shapes,
  });
  session.set_sheet_scale({ sheet_id: "A101", calibrate: { feet: 20, pixels: 100 } }); //20 ÷ 100 = 0.2 ft/px, original: 0.1 ft/px
  return session.shapes;
}

test("geometry does not move when the scale changes", () => {
  const before = floor();
  const [after] = repriceSheet([before], dims, 0.2, conditions);
  assert.deepEqual(after.verts_norm, before.verts_norm);
});

test("doubling an existing scale quadruples floor and deduct areas", () => {
  const before = floor();
  const deduct = price({
    id: "d", sheet_id: "A101", condition_id: "c-floor", measure_role: "deduct",
    verts_norm: [[0, 0], [0.05, 0], [0.05, 0.05], [0, 0.05]],
  }, 0.1);
  const [after, resizedDeduct] = recalibrateToDoubleScale([before, deduct]);
  assert.deepEqual(after.computed, { area_sf: 800, perimeter_lf: 120 });
  assert.deepEqual(resizedDeduct.computed, { area_sf: 100, perimeter_lf: 40 });
});

test("a wall's area follows its length, which is linear in the scale", () => {
  const [after] = repriceSheet([wall()], dims, 0.2, conditions);
  assert.equal(after.computed.perimeter_lf, 60);
  assert.equal(after.computed.area_sf, 540);
});

test("recalibration keeps each wall's own height, including zero", () => {
  const walls = [12, 0].map((height_ft) => price({
    ...wall(), id: `w-${height_ft}`, height_ft, height_source: "override",
  }, 0.1));
  const [own, zero] = recalibrateToDoubleScale(walls);

  assert.equal(own.height_ft, 12);
  assert.equal(own.height_source, "override");
  assert.deepEqual(own.computed, { area_sf: 720, perimeter_lf: 60 });
  assert.equal(zero.height_ft, 0);
  assert.equal(zero.height_source, "override");
  assert.deepEqual(zero.computed, { area_sf: 0, perimeter_lf: 60 });
});

test("recalibration scales a run's plan length and keeps its vertical legs", () => {
  const run = price({
    id: "run", sheet_id: "A101", condition_id: "c-base", measure_role: "linear",
    verts_norm: [[0, 0], [0.1, 0]], rise_ft: 2, drop_ft: 3,
  }, 0.1);
  const [after] = recalibrateToDoubleScale([run]);

  assert.deepEqual(after.computed, {
    perimeter_lf: 25, area_sf: 12.5, plan_lf: 20, vertical_lf: 5,
  });
  // plan_lf: 0.1*1000*0.2=20 vertical_lf:2+3=5 perimeter_lf:20+5=25 area_sf:25*0.5
});

test("removing a cutout after recalibration restores its parent at the new scale", () => {
  const earlierHole = [[0.025, 0.025], [0.075, 0.025], [0.075, 0.075], [0.025, 0.075]];
  const newHole = [[0.125, 0.025], [0.15, 0.025], [0.15, 0.05], [0.125, 0.05]];
  const beforeCut = price({ ...floor(), verts_norm_voids: [earlierHole] }, 0.1);
  const parent = price({ ...beforeCut, verts_norm_voids: [earlierHole, newHole] }, 0.1);
  const cutout = price({
    id: "cut", sheet_id: "A101", condition_id: "c-floor", measure_role: "deduct",
    verts_norm: newHole, cuts_shape_id: parent.id,
    origin: {
      method: "cutout_v1",
      parent_prev: {
        verts_norm: beforeCut.verts_norm,
        verts_norm_voids: beforeCut.verts_norm_voids,
        computed: beforeCut.computed,
      },
    },
  }, 0.1);

  const repriced = recalibrateToDoubleScale([parent, cutout]);
  const { shapes: [restored] } = deleteCutout(repriced, cutout.id);

  assert.deepEqual(restored.computed, { area_sf: 700, perimeter_lf: 160 });
  assert.deepEqual(restored.verts_norm_voids, [earlierHole]);
  assert.deepEqual(repriced[0].computed, { area_sf: 675, perimeter_lf: 180 });
  assert.deepEqual(cutout.origin.parent_prev.computed, { area_sf: 175, perimeter_lf: 80 });
});

test("a count is not a dimension and survives recalibration untouched", () => {
  const before = counted();
  const [after] = repriceSheet([before], dims, 0.2, conditions);
  assert.equal(after, before);
  assert.deepEqual(after.computed, { count: 1 });
});

test("recalibrating back gives the original numbers", () => {
  const before = floor();
  const [mid] = repriceSheet([before], dims, 0.2, conditions);
  const [back] = repriceSheet([mid], dims, 0.1, conditions);
  assert.deepEqual(back.computed, before.computed);
});

test("shapesAffectedByRecalibration names the dimensional work on one sheet", () => {
  const shapes = [floor(), wall(), counted(),
    { ...floor(), id: "other", sheet_id: "A102" }];
  const hit = shapesAffectedByRecalibration(shapes, "A101");
  assert.deepEqual(hit.map((s) => s.id).sort(), ["f", "w"]);
});
