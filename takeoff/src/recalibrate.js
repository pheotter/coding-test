// Recalibration: what happens to a sheet's stored quantities when its scale
// changes.
//
// Geometry does NOT move. `verts_norm` is normalized to the sheet frame and
// is the source of truth; changing the scale changes only what those
// vertices are worth. Counts are untouched -- a count is not a dimension.

import { priceShape } from "./pricing.js";

/**
 * Reprice one sheet's shapes for a new scale, as a unit.
 *
 * @param shapes        every shape on the sheet
 * @param dims          the sheet's logical image size
 * @param feetPerPx     the NEW scale
 * @param conditions    all conditions (for the defaults a shape inherits)
 * @param prevFeetPerPx the scale being replaced, when it is known
 */
export function repriceSheet(shapes, dims, feetPerPx, conditions, prevFeetPerPx = null) {
  const byId = new Map(shapes.map((s) => [s.id, s]));
  const conds = new Map((conditions || []).map((c) => [c.id, c]));

  // Fast path. A calibration change does not touch a single vertex, so when
  // we know the scale we are coming FROM we can rescale the cached numbers
  // instead of walking every ring again. On a dense sheet this is the
  // difference between an instant recalibrate and a visible stall.
  const prev = Number(prevFeetPerPx);
  const ratio = Number.isFinite(prev) && prev > 0 ? Number(feetPerPx) / prev : null;

  return shapes.map((shape) => {
    if (shape.measure_role === "count") return shape;

    let computed;
    if (ratio != null && shape.computed) {
      const c = shape.computed;
      computed = {
        ...c,
        ...(c.area_sf != null ? { area_sf: +(c.area_sf * ratio).toFixed(2) } : {}),
        ...(c.perimeter_lf != null ? { perimeter_lf: +(c.perimeter_lf * ratio).toFixed(2) } : {}),
      };
    } else {
      computed = priceShape(shape, dims, feetPerPx, conds.get(shape.condition_id));
    }

    const next = { ...shape, computed };

    // A deduct that was reconciled into a parent carries the parent's frozen
    // pre-cut snapshot, so deleting the deduct can put the parent back. That
    // snapshot holds quantities too.
    const prevSnap = shape.origin?.parent_prev;
    const parent = prevSnap && byId.get(shape.cuts_shape_id);
    if (prevSnap && parent) {
      next.origin = { ...shape.origin, parent_prev: { ...prevSnap } };
    }
    return next;
  });
}

/**
 * The shapes on a sheet that a recalibration would change. Used to warn
 * before a destructive recalibrate and to decide whether the change is worth
 * a journal entry at all.
 */
export function shapesAffectedByRecalibration(shapes, sheetId) {
  return (shapes || []).filter(
    (s) => s.sheet_id === sheetId && s.measure_role !== "count",
  );
}
