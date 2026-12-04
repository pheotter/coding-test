import test from "node:test";
import assert from "node:assert/strict";
import {
  ringMetrics, runLength, ringWithVoidsMetrics, pointInRing, toPixels, bbox,
} from "../src/geometry.js";

const square = (s) => [[0, 0], [s, 0], [s, s], [0, s]];

test("ringMetrics: area and perimeter of a square", () => {
  const m = ringMetrics(square(10));
  assert.equal(m.area, 100);
  assert.equal(m.perim, 40);
});

test("ringMetrics: winding direction does not change the area", () => {
  const cw = square(10);
  const ccw = [...cw].reverse();
  assert.equal(ringMetrics(cw).area, ringMetrics(ccw).area);
});

test("ringMetrics: fewer than three vertices has no area", () => {
  assert.equal(ringMetrics([[0, 0], [5, 0]]).area, 0);
  assert.equal(ringMetrics([[0, 0], [5, 0]]).perim, 5);
  assert.equal(ringMetrics([]).area, 0);
});

test("runLength: an open polyline is not closed back to the start", () => {
  assert.equal(runLength([[0, 0], [3, 0], [3, 4]]), 7);
  assert.equal(runLength([[0, 0]]), 0);
});

test("ringWithVoidsMetrics: a void removes area and adds boundary", () => {
  const m = ringWithVoidsMetrics(square(10), [
    [[2, 2], [4, 2], [4, 4], [2, 4]],
  ]);
  assert.equal(m.area, 96);
  assert.equal(m.perim, 48);
});

test("ringWithVoidsMetrics: never reports negative area", () => {
  const m = ringWithVoidsMetrics(square(2), [square(10)]);
  assert.equal(m.area, 0);
});

test("pointInRing", () => {
  assert.equal(pointInRing(square(10), 5, 5), true);
  assert.equal(pointInRing(square(10), 15, 5), false);
});

test("toPixels maps normalized coordinates into the sheet frame", () => {
  assert.deepEqual(toPixels([[0.5, 0.25]], { w: 1000, h: 800 }), [[500, 200]]);
});

test("bbox", () => {
  assert.deepEqual(bbox([[1, 5], [3, 2], [-1, 4]]), { x0: -1, y0: 2, x1: 3, y1: 5 });
});
