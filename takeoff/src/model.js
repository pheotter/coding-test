// The takeoff data model, as prose and as runtime guards.
//
// Nothing in this module computes a quantity; it defines the shapes of the
// records the rest of the engine passes around and the invariants those
// records are supposed to hold. Read this first.
//
// ---------------------------------------------------------------------------
// Condition
// ---------------------------------------------------------------------------
// A *condition* is a finish or scope: "P-1 painted gypsum", "LVT-2 plank".
// It owns the defaults its measurements inherit and the commercial knobs the
// roll-up applies.
//
//   id            string
//   finish_tag    string    what an estimator calls it
//   color/fill/hatch        display only
//   multiplier    number    x N identical units. Absent means x1; a stored
//                           value must be a finite number > 0 (see
//                           multiplier.js -- 0 is NOT "off")
//   waste_pct     number    allowance added on top of SF and LF, never EA
//   height_ft     number    DEFAULT wall height for this condition's walls
//   rise_ft       number    DEFAULT vertical leg up, for linear runs
//   drop_ft       number    DEFAULT vertical leg down, for linear runs
//   thickness_in  number    material thickness; gives a linear run border SF
//   materials     MaterialRow[]
//
// ---------------------------------------------------------------------------
// Shape (a measurement)
// ---------------------------------------------------------------------------
//   id            string
//   sheet_id      string
//   condition_id  string
//   measure_role  "floor_area" | "deduct" | "surface_area" | "linear" | "count"
//   verts_norm    [x, y][]   0..1 of the sheet frame. THE source of truth for
//                            geometry; never rescaled when calibration changes
//   verts_norm_voids [x,y][][]  reconciled interior voids on a floor_area
//   computed      { area_sf?, perimeter_lf?, count?, plan_lf?, vertical_lf? }
//                            the CACHED quantities, priced against the sheet's
//                            scale at the time they were written
//   label         string     room / phase / area this measurement belongs to
//
//   height_ft     number|null   surface_area only -- see below
//   height_source "condition" | "override"  surface_area only -- see below
//   rise_ft       number|null   linear only; overrides the condition, even 0
//   drop_ft       number|null   linear only; overrides the condition, even 0
//
//   cuts_shape_id string     a deduct that was reconciled INTO a parent
//   origin        ShapeOrigin
//
// ---------------------------------------------------------------------------
// Wall height (in progress)
// ---------------------------------------------------------------------------
// Walls used to be quantified at their condition's height and nothing else.
// Estimators need a height per wall: a stair soffit is not the room, and a
// wall that is measured for its length but not painted is a real thing an
// estimator records.
//
// The record carries two fields:
//
//   height_source: "condition"  the wall follows its condition's height and
//                               re-flows when the condition's height changes.
//                               `height_ft` is not meaningful in this state.
//   height_source: "override"   the wall states its own height in `height_ft`
//                               and the condition's height does not reach it.
//
// A shape written before these fields existed carries neither; it means
// "condition". See TASK_SPECIFICATION.md for the behaviour still owed.
//
// ---------------------------------------------------------------------------
// ShapeOrigin
// ---------------------------------------------------------------------------
//   method        "manual" | "agent_v1" | "cutout_v1" | "rule_v1"
//   actor         omitted for a human; "agent" for automation
//   reviewed      true ONLY after a human affirmed it at a review gate
//   derived       a run computed from other shapes rather than traced
//   cuts_shape_id the parent a cutout cut
//   parent_prev   the parent's frozen PRE-CUT snapshot, so deleting the
//                 deduct can restore the parent exactly
//
// ---------------------------------------------------------------------------
// Sheet
// ---------------------------------------------------------------------------
//   sheet_id      string
//   dims          { w, h }  logical image size the vertices normalize against
//   feet_per_px   number|null  null until the sheet has a scale
//   scale_source  "label" | "calibrated" | "detected" | "imported"
//   scale_confirmed boolean

import { MEASURE_ROLES, HEIGHT_SOURCES } from "./constants.js";

export const isRole = (r) => MEASURE_ROLES.includes(r);
export const isHeightSource = (s) => HEIGHT_SOURCES.includes(s);

/** Roles whose quantities depend on the sheet's scale. */
export const DIMENSIONAL_ROLES = Object.freeze([
  "floor_area", "deduct", "surface_area", "linear",
]);

export const isDimensional = (shape) => DIMENSIONAL_ROLES.includes(shape?.measure_role);

/** A shallow structural check used at import and load boundaries. */
export function validateShape(shape) {
  const errs = [];
  if (!shape || typeof shape !== "object") return ["shape is not an object"];
  if (!shape.id) errs.push("shape.id is required");
  if (!shape.sheet_id) errs.push("shape.sheet_id is required");
  if (!shape.condition_id) errs.push("shape.condition_id is required");
  if (!isRole(shape.measure_role)) errs.push(`unknown measure_role ${shape.measure_role}`);
  if (!Array.isArray(shape.verts_norm)) errs.push("shape.verts_norm must be an array");
  if (shape.height_source !== undefined && !isHeightSource(shape.height_source)) {
    errs.push(`unknown height_source ${shape.height_source}`);
  }
  return errs;
}

/** A shallow structural check for a condition record. */
export function validateCondition(cond) {
  const errs = [];
  if (!cond || typeof cond !== "object") return ["condition is not an object"];
  if (!cond.id) errs.push("condition.id is required");
  if (typeof cond.finish_tag !== "string") errs.push("condition.finish_tag must be a string");
  return errs;
}

/** Mint an id with the engine's prefix convention. */
export function mintId(prefix) {
  const rand = Math.random().toString(36).slice(2, 10);
  return `${prefix}-${Date.now().toString(36)}-${rand}`;
}
