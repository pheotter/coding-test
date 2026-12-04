import test from "node:test";
import assert from "node:assert/strict";
import {
  M_PER_FT, areaVal, lenVal, heightInputToFeet, dimInputStr, ftIn,
  parseLenInput, checkVerdict, volVal,
} from "../src/units.js";

test("display conversions", () => {
  assert.equal(lenVal(10, "imperial"), 10);
  assert.ok(Math.abs(lenVal(10, "metric") - 3.048) < 1e-9);
  assert.ok(Math.abs(areaVal(100, "metric") - 9.290304) < 1e-9);
});

test("a metric user types metres and the engine stores feet", () => {
  const ft = heightInputToFeet(2.4, "metric");
  assert.ok(Math.abs(ft - 2.4 / M_PER_FT) < 1e-12);
  assert.equal(heightInputToFeet(9, "imperial"), 9);
});

test("dimInputStr: a cleared parameter shows as empty, not as zero", () => {
  assert.equal(dimInputStr(null, "imperial", "height"), "");
  assert.equal(dimInputStr(undefined, "imperial", "height"), "");
  assert.equal(dimInputStr("", "metric", "height"), "");
  assert.equal(dimInputStr(0, "imperial", "height"), "0");
});

test("dimInputStr: metric rounds to the precision the field is built for", () => {
  assert.equal(dimInputStr(8, "metric", "height"), "2.438");
});

test("ftIn rolls twelve inches up to the next foot", () => {
  assert.equal(ftIn(12.51), "12'-6\"");
  assert.equal(ftIn(11.999), "12'-0\"");
  assert.equal(ftIn(0), "0'-0\"");
});

test("parseLenInput reads the forms an estimator actually types", () => {
  assert.equal(parseLenInput("12.5", "imperial"), 12.5);
  assert.equal(parseLenInput("12'6", "imperial"), 12.5);
  assert.equal(parseLenInput('12\' 6"', "imperial"), 12.5);
  assert.equal(parseLenInput("12-6", "imperial"), 12.5);
  assert.equal(parseLenInput('6"', "imperial"), 0.5);
  assert.ok(Number.isNaN(parseLenInput("1e3", "imperial")));
  assert.ok(Number.isNaN(parseLenInput("12'13\"", "imperial")));
});

test("checkVerdict grades the number it displays", () => {
  assert.deepEqual(checkVerdict(1.04), { shown: 1, grade: "match" });
  assert.equal(checkVerdict(4.9).grade, "close");
  assert.equal(checkVerdict(9).grade, "wrong");
  assert.equal(checkVerdict(NaN).grade, "wrong");
});

test("volVal", () => {
  assert.equal(volVal(27, "imperial"), 1);
});
