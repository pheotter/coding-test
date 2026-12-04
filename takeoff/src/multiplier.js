// A condition's multiplier is "x N identical units" (measure one, bill N).
// The one rule, wherever a value can enter: absent means x1, and anything
// present is a finite number > 0.
//
// Why 0 is not "off": every quantity reader spells the fallback
// `multiplier || 1`, so a stored 0 quietly bills at x1 instead of at nothing.
// The guard below is what keeps a 0 from ever reaching those readers.

/** True when `v` may sit on a condition as its multiplier. */
export function isValidMultiplier(v) {
  return v === undefined || v === null ||
    (typeof v === "number" && Number.isFinite(v) && v > 0);
}

/**
 * Load-time repair for a project written before the import guard existed.
 *
 * A bad value becomes the number it was ALREADY billing at, so the report
 * does not move under the operator: a numeric string ("3") keeps its value
 * (the readers coerce it to x3 today), and 0 / negative / non-numeric fall to
 * x1 -- the readers' own fallback. Untouched conditions keep their identity.
 *
 * @returns {{conditions: any[], repaired: {finish_tag: string, was: unknown, now: number}[]}}
 */
export function repairConditionMultipliers(conditions) {
  if (!Array.isArray(conditions)) return { conditions: [], repaired: [] };
  const repaired = [];
  const out = conditions.map((c) => {
    if (!c || typeof c !== "object" || isValidMultiplier(c.multiplier)) return c;
    const n = typeof c.multiplier === "string" && c.multiplier.trim()
      ? Number(c.multiplier)
      : NaN;
    const now = Number.isFinite(n) && n > 0 ? n : 1;
    repaired.push({ finish_tag: String(c.finish_tag ?? c.id ?? "?"), was: c.multiplier, now });
    return { ...c, multiplier: now };
  });
  return { conditions: out, repaired };
}

/** One line for the message bar naming what a load repaired. */
export function describeMultiplierRepair(repaired) {
  if (!repaired.length) return "";
  const list = repaired
    .map((r) => `${r.finish_tag} ${JSON.stringify(r.was)} -> x${r.now}`)
    .join(", ");
  const what = repaired.length === 1 ? "a condition multiplier" : `${repaired.length} condition multipliers`;
  return `Couldn't load ${what} as saved (must be a positive number) - reset: ${list}. Check these quantities.`;
}
