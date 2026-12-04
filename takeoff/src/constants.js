// Values every layer of the engine must agree on, in ONE place. This module
// imports nothing and touches no DOM, so it runs unchanged in the browser
// bundle, the headless agent server and `node --test`.
//
// PALETTE and HATCH_IDS are user data: they are written into saved takeoffs,
// so never re-theme, reorder or remove entries. Append only.

/** Schema id every saved takeoff carries as its first key. */
export const TAKEOFF_SCHEMA = "takeoff.canvas.v1";

/** Schema id of the computed Report document. */
export const REPORT_SCHEMA = "takeoff.report.v1";

/**
 * Render scale for the image frame every tool coordinate lives in:
 *   image px = PDF pt x RENDER_SCALE
 * Sheet scales (`feet_per_px`) are quoted at this same baseline, so anything
 * that turns a paper measurement into a pixel measurement has to account for
 * it exactly once.
 */
export const RENDER_SCALE = 2.0;

/** Condition line/fill colors, rotated in mint order. */
export const PALETTE = Object.freeze([
  "#c96442", "#2f7d54", "#2563eb", "#9333ea", "#b8860b",
  "#0d9488", "#be185d", "#1f2937", "#dc2626", "#0891b2",
]);

/** Hatch ids in the canvas's HATCHES order. */
export const HATCH_IDS = Object.freeze([
  "solid", "diag", "diag2", "cross", "diagdense", "horiz", "vert", "grid",
  "brick", "plank", "herring", "basket", "checker", "wave", "dots", "speckle",
]);

/** The roles a measurement can play in the roll-up. */
export const MEASURE_ROLES = Object.freeze([
  "floor_area", "deduct", "surface_area", "linear", "count",
]);

/** Where a wall measurement's height came from. */
export const HEIGHT_SOURCES = Object.freeze(["condition", "override"]);

/** Where a sheet's scale came from. */
export const SCALE_SOURCES = Object.freeze(["label", "calibrated", "detected", "imported"]);

/** The hatch a newly minted condition gets when `conditionCount` already exist. */
export function nextHatchId(conditionCount) {
  return HATCH_IDS[1 + (conditionCount % (HATCH_IDS.length - 1))];
}

/** The palette entry a newly minted condition gets. */
export function nextPaletteColor(conditionCount) {
  return PALETTE[conditionCount % PALETTE.length];
}
