// Role-aware roll-up: shapes in, order quantities out.
//
//   floor_area    -> adds to floor SF
//   deduct        -> subtracts from floor SF
//   surface_area  -> adds to wall SF
//   linear        -> adds to LF, and (when the condition has a thickness)
//                    border SF
//   count         -> adds to EA
//   multiplier    -> x N identical units, applied to every quantity
//   waste_pct     -> an allowance added on top of SF and LF, never EA
//
// `shape.computed` already holds the per-shape numbers, priced at draw time
// against that sheet's scale, so rolling up is pure arithmetic -- there is no
// scale in this module.
//
// Naming debt, kept deliberately: the `_net` suffix means the WASTE-ADJUSTED
// order quantity. Estimating parlance would call the un-adjusted measured
// figure "net". The names stay because the CSV headers and the versioned JSON
// export keys must remain stable.

import { round2 } from "./num.js";
import { resolveWallHeight } from "./pricing.js";

/** Add one shape's contribution into an accumulator, by role. */
export function accumulateRole(acc, shape) {
  const c = shape.computed || {};
  switch (shape.measure_role) {
    case "floor_area":
      acc.floor += Number(c.area_sf) || 0;
      break;
    case "deduct":
      // A deduct that was reconciled INTO its parent's geometry is already
      // netted out of the parent's area; subtracting it again double-counts.
      if (!shape.cuts_shape_id) acc.floor -= Number(c.area_sf) || 0;
      break;
    case "surface_area":
      acc.wall += Number(c.area_sf) || 0;
      break;
    case "linear":
      acc.lf += Number(c.perimeter_lf) || 0;
      acc.border += Number(c.area_sf) || 0;
      break;
    case "count":
      acc.ea += Number(c.count) || 0;
      break;
    default:
      break;
  }
  return acc;
}

/** One roll-up row per condition. */
export function rollUpConditions(conditions, shapes) {
  return (conditions || []).map((c) => {
    const mult = c.multiplier || 1;
    const waste = Math.max(0, Number(c.waste_pct) || 0);
    const w = 1 + waste / 100;
    const cs = (shapes || []).filter((s) => s.condition_id === c.id);

    const acc = { floor: 0, wall: 0, border: 0, lf: 0, ea: 0 };
    for (const s of cs) accumulateRole(acc, s);

    let { floor, wall, border, lf, ea } = acc;
    floor *= mult;
    wall *= mult;
    border *= mult;
    lf *= mult;
    ea *= mult;
    const total = floor + wall + border;

    // Supporting materials: quantity = basis / coverage, rounded up to whole
    // purchase units (you buy whole buckets and bags).
    const materials = (c.materials || [])
      .filter((m) => m && m.name)
      .map((m) => {
        const per = Math.max(0, Number(m.per) || 0);
        const basisVal =
          m.basis === "linear" ? lf : m.basis === "count" ? ea : total;
        let qty = per > 0 ? basisVal / per : 0;
        qty = m.round === false ? round2(qty) : Math.ceil(qty - 1e-9);
        return {
          name: m.name,
          unit: m.unit || "",
          per,
          basis: m.basis || "area",
          round: m.round !== false,
          note: m.note || "",
          basis_qty: round2(basisVal),
          qty,
        };
      });

    return {
      id: c.id,
      finish_tag: c.finish_tag,
      color: c.color,
      fill: c.fill,
      hatch: c.hatch,
      multiplier: mult,
      waste_pct: waste,
      shape_count: cs.length,
      floor_sf: round2(floor),
      wall_sf: round2(wall),
      border_sf: round2(border),
      lf: round2(lf),
      ea,
      total_sf: round2(total),
      // waste-adjusted (order quantities)
      floor_sf_net: round2(floor * w),
      wall_sf_net: round2(wall * w),
      border_sf_net: round2(border * w),
      lf_net: round2(lf * w),
      total_sf_net: round2(total * w),
      sy_net: round2((total * w) / 9),
      materials,
    };
  });
}

/** One roll-up row per (condition, sheet) pair, for the by-sheet breakdown. */
export function rollUpBySheet(conditions, shapes) {
  const rows = [];
  for (const c of conditions || []) {
    const bySheet = new Map();
    for (const s of shapes || []) {
      if (s.condition_id !== c.id) continue;
      if (!bySheet.has(s.sheet_id)) bySheet.set(s.sheet_id, []);
      bySheet.get(s.sheet_id).push(s);
    }
    for (const [sheetId, group] of bySheet) {
      const [row] = rollUpConditions([c], group);
      rows.push({ ...row, sheet_id: sheetId });
    }
  }
  return rows.sort(
    (a, b) => String(a.sheet_id).localeCompare(String(b.sheet_id)) ||
      String(a.finish_tag).localeCompare(String(b.finish_tag)),
  );
}

/** Project-wide totals across every condition row. */
export function grandTotals(rows) {
  const t = {
    floor_sf: 0, wall_sf: 0, border_sf: 0, lf: 0, ea: 0,
    total_sf: 0, total_sf_net: 0, sy_net: 0,
  };
  for (const r of rows || []) {
    for (const k of Object.keys(t)) t[k] += Number(r[k]) || 0;
  }
  for (const k of Object.keys(t)) t[k] = round2(t[k]);
  return t;
}

/**
 * Every wall and linear run of ONE condition, in draw order, so an estimator
 * can check a total the way they built it -- line by line. Pure: reads the
 * stored `computed` metrics, never re-measures. A missing length or area is
 * null, not 0, so "not measured" is not shown as a measured zero.
 */
export function measurementBreakdown(shapes, conditionId, cond) {
  const rows = [];
  for (const s of shapes || []) {
    if (!s || s.condition_id !== conditionId) continue;
    const c = s.computed || {};
    const lf = c.perimeter_lf ?? null;
    if (s.measure_role === "linear") {
      const vert = Number(c.vertical_lf) || 0;
      rows.push({
        n: rows.length + 1, id: s.id, role: "linear",
        lf, h: 0, sf: 0,
        ...(vert > 0 ? { plan: Number(c.plan_lf) || 0, vert } : {}),
      });
    } else if (s.measure_role === "surface_area") {
      const { height_ft: h, source } = resolveWallHeight(s, cond);
      rows.push({
        n: rows.length + 1, id: s.id, role: "wall",
        lf, h, h_source: source, sf: c.area_sf ?? null,
      });
    }
  }
  return rows;
}
