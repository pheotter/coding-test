import test from "node:test";
import assert from "node:assert/strict";
import {
  isValidMultiplier, repairConditionMultipliers, describeMultiplierRepair,
} from "../src/multiplier.js";

test("absent is valid and means one", () => {
  assert.equal(isValidMultiplier(undefined), true);
  assert.equal(isValidMultiplier(null), true);
});

test("a multiplier must be a finite number greater than zero", () => {
  assert.equal(isValidMultiplier(3), true);
  assert.equal(isValidMultiplier(0.5), true);
  assert.equal(isValidMultiplier(0), false);
  assert.equal(isValidMultiplier(-2), false);
  assert.equal(isValidMultiplier(NaN), false);
  assert.equal(isValidMultiplier(Infinity), false);
  assert.equal(isValidMultiplier("3"), false);
});

test("a numeric string repairs to the number it was already billing at", () => {
  const { conditions, repaired } = repairConditionMultipliers([
    { id: "c1", finish_tag: "LVT-1", multiplier: "3" },
  ]);
  assert.equal(conditions[0].multiplier, 3);
  assert.equal(repaired.length, 1);
});

test("zero and negative fall to one, which is what the readers already do", () => {
  const { conditions } = repairConditionMultipliers([
    { id: "c1", finish_tag: "A", multiplier: 0 },
    { id: "c2", finish_tag: "B", multiplier: -4 },
  ]);
  assert.equal(conditions[0].multiplier, 1);
  assert.equal(conditions[1].multiplier, 1);
});

test("a valid condition keeps its object identity", () => {
  const c = { id: "c1", finish_tag: "A", multiplier: 2 };
  const { conditions, repaired } = repairConditionMultipliers([c]);
  assert.equal(conditions[0], c);
  assert.equal(repaired.length, 0);
});

test("the repair message names what changed", () => {
  const { repaired } = repairConditionMultipliers([{ id: "c1", finish_tag: "LVT-1", multiplier: 0 }]);
  const msg = describeMultiplierRepair(repaired);
  assert.match(msg, /LVT-1/);
  assert.match(msg, /x1/);
  assert.equal(describeMultiplierRepair([]), "");
});
