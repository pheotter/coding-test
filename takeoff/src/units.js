// Unit-system display layer. ALL takeoff math stays in FEET internally
// (shapes, scales, totals) -- these helpers convert at the edges only:
// readouts, the report, exports, and the calibration/dimension inputs.
// Toggling systems never rewrites stored data.

export const M_PER_FT = 0.3048;
export const M2_PER_SF = 0.09290304;
export const MM_PER_IN = 25.4;
export const M3_PER_CF = 0.028316846592;

/** @typedef {"imperial" | "metric"} UnitSystem */

/** area for display: SF in, SF or m2 out */
export const areaVal = (sf, units) => (units === "metric" ? sf * M2_PER_SF : sf);
export const areaUnit = (units) => (units === "metric" ? "m2" : "SF");

/** length for display: LF in, LF or m out */
export const lenVal = (lf, units) => (units === "metric" ? lf * M_PER_FT : lf);
export const lenUnit = (units) => (units === "metric" ? "m" : "LF");

/** calibration input -> internal feet (metric users type metres) */
export const calInputToFeet = (v, units) => (units === "metric" ? v / M_PER_FT : v);

// -- dimension params -------------------------------------------------------
// A wall HEIGHT is stored as `height_ft` and a material THICKNESS as
// `thickness_in`; both are internal-feet-contract fields. Nothing downstream
// reads these in display units, so the whole conversion lives at the input
// edge, exactly like calInputToFeet.

/** wall height for display: internal feet -> ft or m */
export const heightVal = (ft, units) => (units === "metric" ? ft * M_PER_FT : ft);
export const heightUnit = (units) => (units === "metric" ? "m" : "ft");

/** typed wall height -> internal feet (metric users type metres) */
export const heightInputToFeet = (v, units) => (units === "metric" ? v / M_PER_FT : v);

/** material thickness for display: internal inches -> in or mm */
export const thickVal = (inches, units) => (units === "metric" ? inches * MM_PER_IN : inches);
export const thickUnit = (units) => (units === "metric" ? "mm" : "in");
export const thickInputToInches = (v, units) => (units === "metric" ? v / MM_PER_IN : v);

/**
 * The string a dimension input SHOWS when it is not being edited. Rounded so
 * metric does not display 8 ft as "2.4384000000000004", but only ever at the
 * precision the field is built for. Empty/blank in -> empty out: a cleared
 * param is null, not 0.
 */
export function dimInputStr(internal, units, kind) {
  if (internal === null || internal === undefined || internal === "") return "";
  const n = Number(internal);
  if (!Number.isFinite(n)) return "";
  if (units !== "metric") return String(n);
  const shown = kind === "height" ? heightVal(n, units) : thickVal(n, units);
  return String(Number(shown.toFixed(kind === "height" ? 3 : 1)));
}

/** Feet -> drawing-style feet-and-inches: 12.51 -> `12'-6"`. */
export function ftIn(feet) {
  if (!Number.isFinite(feet)) return "";
  const sign = feet < 0 ? "-" : "";
  let ft = Math.floor(Math.abs(feet) + 1e-9);
  let inch = Math.round((Math.abs(feet) - ft) * 12);
  if (inch === 12) { ft += 1; inch = 0; }
  return `${sign}${ft}'-${inch}"`;
}

/** volume readout: cubic feet in, cubic yards (imperial) or m3 (metric) out. */
export const volVal = (cf, units) => (units === "metric" ? cf * M3_PER_CF : cf / 27);
export const volUnit = (units) => (units === "metric" ? "m3" : "CY");

/**
 * Parse a typed dimension into internal feet. Imperial accepts decimal feet
 * ("12.5"), feet-inches forms ("12'6", `12' 6"`, "12-6") and inches-only
 * (`6"`, "6in"); metric users type metres. Bare numbers must be plain
 * unsigned decimals: scientific notation and negatives parse as NaN.
 * Returns NaN when it cannot read the input.
 */
export function parseLenInput(raw, units) {
  const s = (raw || "").trim();
  if (!s) return NaN;
  const plainNum = (t) => (/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(t) ? Number(t) : NaN);
  if (units === "metric") {
    const m = plainNum(s.replace(/m$/i, "").trim());
    return Number.isFinite(m) ? m / M_PER_FT : NaN;
  }
  const inOnly = s.match(/^(\d+(?:\.\d+)?)\s*(?:"|″|”|in)$/i);
  if (inOnly) return Number(inOnly[1]) / 12;
  const fi =
    s.match(/^(\d+(?:\.\d+)?)\s*(?:'|′|’|ft)\s*(?:-|\s)?\s*(\d+(?:\.\d+)?)?\s*(?:"|″|”|in)?$/i) ||
    s.match(/^(\d+)\s*-\s*(\d+(?:\.\d+)?)$/);
  if (fi) {
    const ft = Number(fi[1]);
    const inch = fi[2] != null ? Number(fi[2]) : 0;
    if (!Number.isFinite(ft) || !Number.isFinite(inch) || inch >= 12) return NaN;
    return ft + inch / 12;
  }
  return plainNum(s);
}

/**
 * Check-tool verdict, graded from the ROUNDED error the chip displays so the
 * colour can never contradict the number beside it. |shown| <= 1.0 is
 * "match", <= 5.0 is "close", past that "wrong".
 */
export function checkVerdict(errPct) {
  if (!Number.isFinite(errPct)) return { shown: 0, grade: "wrong" };
  const shown = Number(errPct.toFixed(1)) || 0;
  const a = Math.abs(shown);
  return { shown, grade: a <= 1 ? "match" : a <= 5 ? "close" : "wrong" };
}
