// Pure planar-geometry helpers. No DOM, no PDF library; node-testable.
// Everything here works in IMAGE PIXELS and knows nothing about scale --
// callers multiply by the sheet's feet-per-pixel (and by its square, for
// areas) at the boundary.

/**
 * Shoelace area and closed perimeter of a ring.
 * A ring is an array of [x, y] pairs, implicitly closed (first !== last).
 * Fewer than three vertices has no area; the open length is still reported
 * so a two-point "ring" degrades to a line rather than to nothing.
 */
export function ringMetrics(pts) {
  const n = pts.length;
  if (n < 3) {
    let perim = 0;
    for (let i = 1; i < n; i++) {
      perim += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    }
    return { area: 0, perim };
  }
  let area = 0;
  let perim = 0;
  for (let i = 0; i < n; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[(i + 1) % n];
    area += x1 * y2 - x2 * y1;
    perim += Math.hypot(x2 - x1, y2 - y1);
  }
  return { area: Math.abs(area) / 2, perim };
}

/** Length of an OPEN polyline (a wall trace, a linear run). */
export function runLength(pts) {
  let L = 0;
  for (let i = 1; i < pts.length; i++) {
    L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  }
  return L;
}

/**
 * A ring that carries real interior voids (a Cut Out reconciled into the
 * parent's own geometry): outer area LESS every hole's, perimeter PLUS every
 * hole's boundary -- a void is a real edge, it gets walked like the outer
 * ring rather than zeroed out. Floors at 0 so a degenerate hole set can never
 * hand back negative area.
 */
export function ringWithVoidsMetrics(outerPts, voidRings = []) {
  const outer = ringMetrics(outerPts);
  let area = outer.area;
  let perim = outer.perim;
  for (const h of voidRings) {
    const hm = ringMetrics(h);
    area -= hm.area;
    perim += hm.perim;
  }
  return { area: Math.max(0, area), perim };
}

/** Even-odd point-in-ring test. */
export function pointInRing(pts, x, y) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const yi = pts[i][1];
    const yj = pts[j][1];
    if (yi > y !== yj > y &&
        x < ((pts[j][0] - pts[i][0]) * (y - yi)) / (yj - yi) + pts[i][0]) {
      inside = !inside;
    }
  }
  return inside;
}

/** Normalized 0..1 sheet coordinates -> image pixels. */
export const toPixels = (vertsNorm, dims) =>
  (vertsNorm || []).map(([nx, ny]) => [nx * dims.w, ny * dims.h]);

/** Image pixels -> normalized 0..1 sheet coordinates. */
export const toNorm = (pts, dims) =>
  (pts || []).map(([x, y]) => [x / dims.w, y / dims.h]);

/** Axis-aligned bounding box of a ring, in the ring's own units. */
export function bbox(pts) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) {
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  }
  return { x0, y0, x1, y1 };
}
