// Regenerates fixtures/demo-project.json. Run: node fixtures/build-fixture.mjs
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { buildTakeoffDocument } from "../src/document.js";
import { priceShape } from "../src/pricing.js";
import { scaleFromLabel } from "../src/scale.js";

const here = dirname(fileURLToPath(import.meta.url));

const A101 = { sheet_id: "A101", dims: { w: 2448, h: 1584 },
  feet_per_px: scaleFromLabel('1/8" = 1\'-0"').feet_per_px,
  scale_source: "label", scale_confirmed: true };
const A102 = { sheet_id: "A102", dims: { w: 2448, h: 1584 },
  feet_per_px: scaleFromLabel('1/4" = 1\'-0"').feet_per_px,
  scale_source: "label", scale_confirmed: true };

const conditions = [
  { id: "c-floor", finish_tag: "LVT-1", color: "#c96442", fill: "#c96442", hatch: "plank",
    multiplier: 1, waste_pct: 10, thickness_in: 0,
    materials: [{ id: "m1", name: "Adhesive", per: 250, basis: "area", unit: "gal", round: true }] },
  { id: "c-wall", finish_tag: "P-2", color: "#2f7d54", fill: "#2f7d54", hatch: "diag",
    multiplier: 1, waste_pct: 5, height_ft: 9,
    materials: [{ id: "m2", name: "Paint", per: 350, basis: "area", unit: "gal", round: true }] },
  { id: "c-base", finish_tag: "RB-1", color: "#2563eb", fill: "#2563eb", hatch: "horiz",
    multiplier: 1, waste_pct: 5, thickness_in: 4, rise_ft: 0, drop_ft: 0, materials: [] },
];

const rect = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];

const raw = [
  { id: "shp-floor-a", sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
    label: "101 Lobby", verts_norm: rect(0.10, 0.10, 0.40, 0.45) },
  { id: "shp-floor-b", sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
    label: "102 Corridor", verts_norm: rect(0.42, 0.10, 0.52, 0.60),
    verts_norm_voids: [rect(0.45, 0.20, 0.48, 0.26)] },
  { id: "shp-deduct-a", sheet_id: "A101", condition_id: "c-floor", measure_role: "deduct",
    label: "101 Lobby", verts_norm: rect(0.12, 0.12, 0.16, 0.18) },
  // A cut-out that was RECONCILED into shp-floor-b: the void already lives on
  // the parent's geometry, so this deduct does not subtract again. It carries
  // the parent's frozen pre-cut snapshot so deleting it can put the parent
  // back long after the undo journal is gone.
  { id: "shp-cut-b", sheet_id: "A101", condition_id: "c-floor", measure_role: "deduct",
    label: "102 Corridor", verts_norm: rect(0.45, 0.20, 0.48, 0.26),
    cuts_shape_id: "shp-floor-b" },
  { id: "shp-wall-a", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    label: "101 Lobby", verts_norm: [[0.10, 0.10], [0.40, 0.10]] },
  { id: "shp-wall-b", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    label: "101 Lobby", verts_norm: [[0.40, 0.10], [0.40, 0.45]] },
  { id: "shp-wall-c", sheet_id: "A102", condition_id: "c-wall", measure_role: "surface_area",
    label: "201 Stair", verts_norm: [[0.20, 0.20], [0.55, 0.20]] },
  { id: "shp-base-a", sheet_id: "A101", condition_id: "c-base", measure_role: "linear",
    label: "101 Lobby", verts_norm: [[0.10, 0.45], [0.40, 0.45], [0.40, 0.10]] },
  { id: "shp-count-a", sheet_id: "A101", condition_id: "c-base", measure_role: "count",
    label: "101 Lobby", verts_norm: [[0.30, 0.30]] },
];

const sheetById = new Map([[A101.sheet_id, A101], [A102.sheet_id, A102]]);
const condById = new Map(conditions.map((c) => [c.id, c]));
const shapes = raw.map((s) => {
  const sheet = sheetById.get(s.sheet_id);
  return { ...s, computed: priceShape(s, sheet.dims, sheet.feet_per_px, condById.get(s.condition_id)),
    origin: { method: "manual" } };
});

// Stamp the cut-out's durable pre-cut snapshot of its parent.
{
  const cut = shapes.find((s) => s.id === "shp-cut-b");
  const parent = shapes.find((s) => s.id === "shp-floor-b");
  const sheet = sheetById.get(parent.sheet_id);
  const uncut = { ...parent, verts_norm_voids: undefined };
  cut.origin = {
    method: "cutout_v1",
    cuts_shape_id: parent.id,
    parent_prev: {
      verts_norm: parent.verts_norm,
      verts_norm_voids: undefined,
      computed: priceShape(uncut, sheet.dims, sheet.feet_per_px, condById.get(parent.condition_id)),
    },
  };
}

const doc = buildTakeoffDocument({
  projectName: "Northgate Medical Fit-Out",
  sheets: [A101, A102], conditions, shapes,
});

writeFileSync(join(here, "demo-project.json"), JSON.stringify(doc, null, 2) + "\n");
console.log("wrote fixtures/demo-project.json:", doc.shapes.length, "measurements");
