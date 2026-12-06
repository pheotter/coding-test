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
 */
export function repriceSheet(shapes, dims, feetPerPx, conditions) {
  const byId = new Map(shapes.map((s) => [s.id, s]));
  const conds = new Map((conditions || []).map((c) => [c.id, c]));
  const measure = (shape) => priceShape(shape, dims, feetPerPx, conds.get(shape.condition_id));

  return shapes.map((shape) => {
    if (shape.measure_role === "count") return shape;

    // Always re-measure from geometry. A cached quantity does not simply scale
    // with the ratio: an area scales by ratio², a wall's height and a run's
    // rise and drop are not measured off the drawing and do not scale at all,
    // and rounding compounds across repeated recalibrations. priceShape() is
    // the one calculator, so a shortcut here would be a second copy of its
    // rules. Re-measuring is cheap: about 0.1 s for 5,000 shapes of 200
    // vertices each.
    const next = { ...shape, computed: measure(shape) };

    // Update the pre-cut geometry's quantities for a later deleteCutout().
    const prevSnap = shape.origin?.parent_prev;
    const parent = prevSnap && byId.get(shape.cuts_shape_id);
    if (parent && Array.isArray(prevSnap.verts_norm)) {
      const parentBeforeCut = {
        ...parent,
        verts_norm: prevSnap.verts_norm,
        verts_norm_voids: prevSnap.verts_norm_voids,
      };
      next.origin = {
        ...shape.origin,
        parent_prev: { ...prevSnap, computed: measure(parentBeforeCut) },
      };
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
