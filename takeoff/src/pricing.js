// The ONE role-aware measurement pricer. Anything that needs the numbers a
// shape contributes -- the canvas readout, the report roll-up, the load-time
// heal, the agent API -- comes through here, so no two surfaces can disagree
// about what a shape measures.
//
// `dims` is the sheet's logical image size (the frame `verts_norm` normalizes
// against). `feetPerPx` is that sheet's scale at the SAME baseline. `cond` is
// the shape's condition record, which carries the defaults a shape may not
// state for itself.

import { ringMetrics, runLength, ringWithVoidsMetrics, toPixels } from "./geometry.js";
import { numOrNull } from "./num.js";

/**
 * The vertical legs a linear run carries: rise and drop, in feet.
 *
 * The condition's `rise_ft` / `drop_ft` are the DEFAULTS for its runs and
 * re-flow them live. A run that carries its own value overrides that field
 * outright, even to 0 -- a run with no drop is a stated fact, not a missing
 * one. Each field resolves on its own, so a run can keep the condition's rise
 * and override only its drop. Negative or non-numeric values read as 0.
 */
export function linearVerticalFt(shape, cond) {
  // a DERIVED run (a base minted from a room's perimeter, a transition where
  // two finishes meet) is a floor-level line by construction -- it never
  // takes a leg, whatever its condition's defaults say
  if (shape?.origin?.derived) return { rise: 0, drop: 0 };
  const pick = (own, dflt) => {
    const v = own != null && own !== "" ? Number(own) : Number(dflt);
    return Number.isFinite(v) && v > 0 ? v : 0;
  };
  return {
    rise: pick(shape?.rise_ft, cond?.rise_ft),
    drop: pick(shape?.drop_ft, cond?.drop_ft),
  };
}

/**
 * The ONE rule for the height a wall (surface_area) is quantified at, and
 * where that height came from. The pricer and every surface that reports a
 * wall -- the readout, the breakdown, the CSV wall schedule, the agent API --
 * go through here, so a report can never quote one height beside an area
 * priced at another.
 *
 *   height_source "override"   the wall's own `height_ft`. 0 is a stated
 *                              height (no wall area), never a fall-back.
 *   height_source "condition"  the condition's height, live; any leftover
 *                              `height_ft` on the shape is not meaningful.
 *   no height_source           a record written before the field existed.
 *                              The old pricer read `Number(height_ft) ||
 *                              condition`, so a POSITIVE height_ft was the
 *                              wall's own and anything else (absent, null,
 *                              0) followed the condition. Read it the same
 *                              way, or a legacy wall's quantities move the
 *                              next time anything reprices it.
 *
 * An "override" with no usable number has nothing to override with, so it
 * follows the condition. Negative values read as 0, as for a run's legs.
 *
 * @returns {{ height_ft: number, source: "condition" | "override" }}
 */
export function resolveWallHeight(shape, cond) {
  // const own = Number(shape?.height_ft);
  //
  // if (own) {
  //   return { height_ft: own, source: "override" };
  // }
  //
  // return {
  //   height_ft: Number(cond?.height_ft) || 0,
  //   source: "condition",
  // };

  const own = numOrNull(shape?.height_ft);
  const src = shape?.height_source;
  let isOverride;

  if (src === "override") {
    isOverride = own != null;
  } else if (src === "condition") {
    isOverride = false;
  } else {
    isOverride = own != null && own > 0;
  }

  if (isOverride) return { height_ft: Math.max(0, own), source: "override" };
  const c = Number(cond?.height_ft);
  return { height_ft: Number.isFinite(c) && c > 0 ? c : 0, source: "condition" };
}

/** The height, in feet, that a wall is quantified at. See `resolveWallHeight`. */
export function wallHeightFt(shape, cond) {
  return resolveWallHeight(shape, cond).height_ft;
}

/**
 * Price one shape against one sheet's scale.
 *
 * @returns {{ area_sf?: number, perimeter_lf?: number, count?: number,
 *             plan_lf?: number, vertical_lf?: number }}
 */
export function priceShape(shape, dims, feetPerPx, cond) {
  const pts = toPixels(shape.verts_norm, dims);
  const u = Number(feetPerPx) || 0;

  if (shape.measure_role === "count") return { count: 1 };

  if (shape.measure_role === "surface_area") {
    const h = wallHeightFt(shape, cond);
    const LF = runLength(pts) * u;
    return { area_sf: +(LF * h).toFixed(2), perimeter_lf: +LF.toFixed(2) };
  }

  if (shape.measure_role === "linear") {
    // A run's length is what the material actually travels: the plan (2D)
    // trace PLUS its vertical legs (a home run drops 8 ft to the panel, rises
    // 2 ft to a box). `perimeter_lf` stays the TOTAL so every summer, report
    // and export keeps reading one number; `plan_lf` and `vertical_lf` ride
    // beside it only when a vertical exists, so a flat run's record is
    // byte-for-byte what it always was.
    const plan = runLength(pts) * u;
    const { rise, drop } = linearVerticalFt(shape, cond);
    const vert = rise + drop;
    const LF = plan + vert;
    const tIn = Number(cond?.thickness_in) || 0;
    return {
      perimeter_lf: +LF.toFixed(2),
      area_sf: tIn > 0 ? +((LF * tIn) / 12).toFixed(2) : 0,
      ...(vert > 0 ? { plan_lf: +plan.toFixed(2), vertical_lf: +vert.toFixed(2) } : {}),
    };
  }

  // floor_area / deduct. A shape carrying `verts_norm_voids` (a reconciled
  // Cut Out) nets its void(s) out of area and adds their boundary into
  // perimeter, so a later rescale or drag still prices the ACTUAL clipped
  // geometry rather than silently reverting to the un-voided outer ring.
  const voidsPx = (shape.verts_norm_voids || []).map((ring) => toPixels(ring, dims));
  const met = voidsPx.length ? ringWithVoidsMetrics(pts, voidsPx) : ringMetrics(pts);
  return {
    area_sf: +(met.area * u * u).toFixed(2),
    perimeter_lf: +(met.perim * u).toFixed(2),
  };
}

/**
 * True when the shape is missing the number its role feeds the summers, and
 * carries enough vertices to price honestly (a malformed ring stays unpriced
 * rather than guessed).
 */
export function needsMetrics(shape) {
  const c = shape.computed || {};
  const n = shape.verts_norm?.length || 0;
  switch (shape.measure_role) {
    case "count":
      return c.count == null;
    case "floor_area":
    case "deduct":
      return c.area_sf == null && n >= 3;
    case "surface_area":
      return c.area_sf == null && n >= 2;
    case "linear":
      return c.perimeter_lf == null && n >= 2;
    default:
      return false;
  }
}

/**
 * A one-line human description of what a shape measures -- the canvas readout
 * and the agent API's `describe` both render from this, so the two can never
 * quote different numbers.
 */
export function describeShape(shape, cond, fmt = {}) {
  const tag = cond?.finish_tag || "(untagged)";
  const c = shape.computed || {};
  const n2 = fmt.n2 || ((v) => (Number(v) || 0).toFixed(2));
  const area = n2(c.area_sf || 0);
  const lf = n2(c.perimeter_lf || 0);
  switch (shape.measure_role) {
    case "count":
      return `${tag} - ${c.count || 1} EA`;
    case "deduct":
      return `${tag} - -${area} SF deduct`;
    case "surface_area": {
      const { height_ft: h, source } = resolveWallHeight(shape, cond);
      const own = source === "override" ? ", own height" : "";
      return `${tag} - ${area} SF wall (${lf} LF x ${n2(h)} ft${own})`;
    }
    case "linear":
      return `${tag} - ${lf} LF${Number(c.area_sf) > 0 ? ` - ${area} SF border` : ""}`;
    default:
      return `${tag} - ${area} SF`;
  }
}
