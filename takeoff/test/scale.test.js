import test from "node:test";
import assert from "node:assert/strict";
import {
  STANDARD_SCALES, scaleFromLabel, scaleFromCalibration, describeScale,
  sameScale, canonScaleText,
} from "../src/scale.js";
import { RENDER_SCALE } from "../src/constants.js";

test("an architectural scale is feet per image pixel at the render baseline", () => {
  // 1/4" = 1'-0" means one paper inch is four real feet.
  const s = scaleFromLabel('1/4" = 1\'-0"');
  assert.ok(Math.abs(s.feet_per_px - 4 / (72 * RENDER_SCALE)) < 1e-12);
});

test("an engineering scale reads off the same table", () => {
  const s = scaleFromLabel("1\" = 20'");
  assert.ok(Math.abs(s.feet_per_px - 20 / (72 * RENDER_SCALE)) < 1e-12);
});

test("the short spelling of a note reads as the same scale", () => {
  const long = scaleFromLabel('1/8" = 1\'-0"');
  const short = scaleFromLabel('1/8"=1\'');
  assert.ok(sameScale(long.feet_per_px, short.feet_per_px));
});

test("smart quotes from a pasted spec do not defeat the reader", () => {
  const s = scaleFromLabel("1/8″ = 1′-0″");
  assert.ok(sameScale(s.feet_per_px, scaleFromLabel('1/8" = 1\'-0"').feet_per_px));
});

test("the boundary guard keeps a scale from reading as its own prefix", () => {
  assert.equal(scaleFromLabel('1-1/2" = 1\'-0"').label, '1-1/2" = 1\'-0"');
  assert.equal(scaleFromLabel("1:500").label, "1:500");
});

test("an ambiguous or absent note reads as no scale at all", () => {
  assert.equal(scaleFromLabel('SCALE: 1/8" = 1\'-0" AND 1/4" = 1\'-0"'), null);
  assert.equal(scaleFromLabel("UNKNOWN"), null);
  assert.equal(scaleFromLabel(""), null);
});

test("calibration turns a known length into a scale", () => {
  const s = scaleFromCalibration({ feet: 20, pixels: 400 });
  assert.equal(s.feet_per_px, 0.05);
  assert.equal(s.source, "calibrated");
  assert.equal(scaleFromCalibration({ feet: 0, pixels: 400 }), null);
  assert.equal(scaleFromCalibration({ feet: 20, pixels: 0 }), null);
});

test("describeScale names a standard scale and declines a scan", () => {
  const s = scaleFromLabel('1/4" = 1\'-0"');
  assert.equal(describeScale(s.feet_per_px), '1/4" = 1\'-0"');
  assert.equal(describeScale(0.0731), null);
});

test("canonScaleText", () => {
  assert.equal(canonScaleText(" 1/8″ = 1′-0″ "), "1/8\"=1'-0\"");
});

test("every standard scale is a positive number", () => {
  for (const s of STANDARD_SCALES) {
    assert.ok(s.feet_per_px > 0, `${s.label} is not positive`);
  }
});
