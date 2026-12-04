// Sheet scale: the one place a drawing's paper scale becomes a number the
// measurement engine can multiply by.
//
// The engine's scale unit is `feet_per_px` -- REAL FEET per IMAGE PIXEL, at
// the RENDER_SCALE baseline (image px = PDF pt x RENDER_SCALE). Every sheet
// carries exactly one of these no matter which of the three doors the scale
// came in through:
//
//   1. a drawn scale note on the sheet          -> scaleFromLabel()
//   2. the estimator calibrating a known length -> scaleFromCalibration()
//   3. ratio metadata riding an imported sheet  -> scaleFromRatio()
//
// Those three doors must agree. A sheet plotted at 1:50 is the same sheet
// whether the estimator picked "1:50" off the list, typed a known 10 m wall
// into Calibrate, or the importer read "1:50" out of the file's metadata.

import { RENDER_SCALE } from "./constants.js";

/** Paper points per paper inch -- the PDF unit, fixed by the format. */
const PT_PER_IN = 72;

/** Image pixels per paper inch, at the RENDER_SCALE baseline. */
const PX_PER_IN = PT_PER_IN * RENDER_SCALE;

/** Architectural scale: `inPerFt` paper inches represent one real foot. */
const arch = (inPerFt) => 1 / inPerFt / PX_PER_IN;

/** Engineering scale: one paper inch represents `ftPerIn` real feet. */
const eng = (ftPerIn) => ftPerIn / PX_PER_IN;

/**
 * Metric ratio scale. "1:R" means one paper unit represents R real units, so
 * one paper inch is R real inches, i.e. R/12 real feet.
 */
const ratio = (r) => r / 12 / PX_PER_IN;

/**
 * The scales that appear on real drawings, with their feet-per-pixel.
 * Order is the order the picker shows them in; do not sort.
 */
export const STANDARD_SCALES = Object.freeze([
  { label: '1/16" = 1\'-0"', feet_per_px: arch(1 / 16) },
  { label: '3/32" = 1\'-0"', feet_per_px: arch(3 / 32) },
  { label: '1/8" = 1\'-0"', feet_per_px: arch(1 / 8) },
  { label: '3/16" = 1\'-0"', feet_per_px: arch(3 / 16) },
  { label: '1/4" = 1\'-0"', feet_per_px: arch(1 / 4) },
  { label: '3/8" = 1\'-0"', feet_per_px: arch(3 / 8) },
  { label: '1/2" = 1\'-0"', feet_per_px: arch(1 / 2) },
  { label: '3/4" = 1\'-0"', feet_per_px: arch(3 / 4) },
  { label: '1" = 1\'-0"', feet_per_px: arch(1) },
  { label: '1-1/2" = 1\'-0"', feet_per_px: arch(1.5) },
  { label: '3" = 1\'-0"', feet_per_px: arch(3) },
  { label: "1\" = 10'", feet_per_px: eng(10) },
  { label: "1\" = 20'", feet_per_px: eng(20) },
  { label: "1\" = 30'", feet_per_px: eng(30) },
  { label: "1\" = 40'", feet_per_px: eng(40) },
  { label: "1\" = 50'", feet_per_px: eng(50) },
  { label: "1\" = 60'", feet_per_px: eng(60) },
  { label: "1:20", feet_per_px: ratio(20) },
  { label: "1:25", feet_per_px: ratio(25) },
  { label: "1:50", feet_per_px: ratio(50) },
  { label: "1:75", feet_per_px: ratio(75) },
  { label: "1:100", feet_per_px: ratio(100) },
  { label: "1:125", feet_per_px: ratio(125) },
  { label: "1:200", feet_per_px: ratio(200) },
  { label: "1:250", feet_per_px: ratio(250) },
  { label: "1:500", feet_per_px: ratio(500) },
]);

/** Normalize the many ways a scale note is typeset to one comparable form. */
export function canonScaleText(s) {
  return String(s || "")
    .replace(/[“”″]/g, '"')
    .replace(/[‘’′]/g, "'")
    .replace(/\s+/g, "")
    .toUpperCase();
}

/**
 * Every spelling of each standard scale that a drawing might actually carry.
 * `1/8" = 1'-0"` is also written `1/8"=1'`; `1" = 20'` is also written
 * `1"=20'-0"`.
 */
const SCALE_KEYS = STANDARD_SCALES.map((s) => {
  const full = canonScaleText(s.label);
  const keys = new Set([full]);
  if (full.endsWith("=1'-0\"")) keys.add(full.slice(0, -3));
  else if (full.endsWith("'")) keys.add(`${full}-0"`);
  return { ...s, keys: [...keys] };
});

/**
 * All standard scales whose notation appears in `canon`, with a boundary
 * guard: `1-1/2"=1'` must not read as `1/2"=1'`, and `1:500` must not read as
 * its own `1:50` prefix.
 */
function findScales(canon) {
  const out = [];
  for (const sc of SCALE_KEYS) {
    let hit = false;
    for (const k of sc.keys) {
      let i = canon.indexOf(k);
      while (i !== -1 && !hit) {
        const prev = canon[i - 1];
        const next = canon[i + k.length];
        if (!(prev >= "0" && prev <= "9") && prev !== "/" && prev !== "-" &&
            !(next >= "0" && next <= "9")) hit = true;
        else i = canon.indexOf(k, i + 1);
      }
      if (hit) break;
    }
    if (hit) out.push(sc);
  }
  return out;
}

/**
 * Read a scale off a drawn note. Returns `{ feet_per_px, label, source }` for
 * an unambiguous note, or `null` when the text names no standard scale or
 * names more than one (details are often drawn larger than the plan, and
 * guessing between them is worse than declining).
 */
export function scaleFromLabel(text) {
  if (!text || /^\s*UNKNOWN\s*$/i.test(text)) return null;
  const hits = findScales(canonScaleText(text));
  if (hits.length !== 1) return null;
  return { feet_per_px: hits[0].feet_per_px, label: hits[0].label, source: "label" };
}

/**
 * The estimator drags a line across something whose real length they know.
 * `pixels` is the on-screen distance in IMAGE PIXELS at the RENDER_SCALE
 * baseline -- the same frame shape vertices live in.
 */
export function scaleFromCalibration({ feet, pixels }) {
  const f = Number(feet);
  const p = Number(pixels);
  if (!Number.isFinite(f) || !Number.isFinite(p) || f <= 0 || p <= 0) return null;
  return { feet_per_px: f / p, label: null, source: "calibrated" };
}

/**
 * Ratio metadata riding an imported sheet: `scaleFromRatio(50)` is the "1:50"
 * a European plan set states in its own file header.
 */
export function scaleFromRatio(r) {
  const n = Number(r);
  if (!Number.isFinite(n) || n <= 0) return null;
  // one paper inch is n real inches, i.e. n/12 real feet, over the number of
  // pixels a paper inch occupies
  const feet_per_px = n / 12 / PT_PER_IN;
  return { feet_per_px, label: `1:${n}`, source: "imported" };
}

/**
 * Nearest standard label for an arbitrary feet-per-px, within `tolPct`.
 * Returns null when the scale does not sit on a standard (a calibrated scan
 * usually does not) -- the readout then quotes the number itself.
 */
export function describeScale(feetPerPx, tolPct = 0.5) {
  const v = Number(feetPerPx);
  if (!Number.isFinite(v) || v <= 0) return null;
  let best = null;
  let bestErr = Infinity;
  for (const s of STANDARD_SCALES) {
    const err = Math.abs(s.feet_per_px - v) / s.feet_per_px * 100;
    if (err < bestErr) { bestErr = err; best = s; }
  }
  return bestErr <= tolPct ? best.label : null;
}

/** True when two scales are the same drawing scale (within FP noise). */
export function sameScale(a, b, tolPct = 0.01) {
  const x = Number(a);
  const y = Number(b);
  if (!Number.isFinite(x) || !Number.isFinite(y) || x <= 0 || y <= 0) return false;
  return Math.abs(x - y) / x * 100 <= tolPct;
}
