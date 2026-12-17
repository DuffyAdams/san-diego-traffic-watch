import test from "node:test";
import assert from "node:assert/strict";
import { commuteHeaders, loadCommute, returnRoute, saveCommute } from "../traffic-app/src/utils/commute.js";

const place = (name, lat, lon) => ({ name, area: "", lat, lon });
const commute = {
  from: place("Home", 32.8, -117.2), to: place("Work", 32.7, -117.1), on: true,
  roads: ["I-805 S", "SR-94 W"], miles: 9, line: [[-117.2, 32.8], [-117.1, 32.7]],
};

function withStorage(run) {
  const values = new Map();
  globalThis.localStorage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  };
  try { run(values); } finally { delete globalThis.localStorage; }
}

test("a commute is sent as coordinates and the chosen roads", () => {
  assert.deepEqual(commuteHeaders(commute), { "X-Commute": "32.8,-117.2;32.7,-117.1;I-805 S|SR-94 W" });
  assert.deepEqual(commuteHeaders(null), {});
});

test("the way back keeps the same freeways when it can", () => {
  const same = { roads: ["SR-94 E", "I-805 N"] };
  const fastest = { roads: ["I-5 N"] };
  assert.equal(returnRoute([fastest, same], commute.roads), same);
  assert.equal(returnRoute([fastest], commute.roads), fastest);
});

test("damaged or missing saved data means no commute", () => withStorage((values) => {
  assert.equal(loadCommute(), null);
  for (const bad of ["{", "[]", "null", "5", JSON.stringify({ ...commute, to: { name: "x" } }), JSON.stringify({ ...commute, line: undefined })]) {
    values.set("commute", bad);
    assert.equal(loadCommute(), null, bad);
  }
  saveCommute(commute);
  assert.deepEqual(loadCommute(), commute);
  saveCommute(null);
  assert.equal(values.size, 0);
}));

test("blocked storage does not break the app", () => {
  globalThis.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
  try {
    assert.equal(loadCommute(), null);
    saveCommute(commute);
    saveCommute(null);
  } finally { delete globalThis.localStorage; }
});
