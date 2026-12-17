import test from "node:test";
import assert from "node:assert/strict";
import { commuteHeaders, loadCommutes, MAX_COMMUTES, putCommute, returnRoute, saveCommutes } from "../traffic-app/src/utils/commute.js";

const place = (name, lat, lon) => ({ name, area: "", lat, lon });
const commute = {
  id: 1,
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

test("commutes that are on are sent as coordinates and the chosen roads", () => {
  const one = "32.8,-117.2;32.7,-117.1;I-805 S|SR-94 W";
  const back = { ...commute, id: 2, from: commute.to, to: commute.from, roads: ["I-5 N"] };
  assert.deepEqual(commuteHeaders([commute]), { "X-Commute": one });
  assert.deepEqual(commuteHeaders([commute, back]), { "X-Commute": `${one}~32.7,-117.1;32.8,-117.2;I-5 N` });
  assert.deepEqual(commuteHeaders([commute, { ...back, on: false }]), { "X-Commute": one });
  assert.deepEqual(commuteHeaders([{ ...commute, on: false }]), {});
  assert.deepEqual(commuteHeaders([]), {});
});

test("a commute is replaced in place, or added with an unused id", () => {
  const third = { ...commute, id: 3 };
  const off = { ...commute, on: false };
  assert.deepEqual(putCommute([commute, third], off, 1), [off, third]);
  assert.deepEqual(putCommute([commute, third], commute).map(({ id }) => id), [1, 3, 4]);
  assert.deepEqual(putCommute([], commute).map(({ id }) => id), [1]);
});

test("the way back keeps the same freeways when it can", () => {
  const same = { roads: ["SR-94 E", "I-805 N"] };
  const fastest = { roads: ["I-5 N"] };
  assert.equal(returnRoute([fastest, same], commute.roads), same);
  assert.equal(returnRoute([fastest], commute.roads), fastest);
});

test("only intact saved commutes load", () => withStorage((values) => {
  assert.deepEqual(loadCommutes(), []);
  for (const bad of ["{", "[]", "null", "5", JSON.stringify({ ...commute, to: { name: "x" } }), JSON.stringify({ ...commute, line: undefined })]) {
    values.set("commute", bad);
    assert.deepEqual(loadCommutes(), [], bad);
  }
  // Saved before there could be several.
  values.set("commute", JSON.stringify({ ...commute, id: undefined }));
  assert.deepEqual(loadCommutes(), [commute]);
  values.set("commute", JSON.stringify([null, commute, { from: 1 }]));
  assert.deepEqual(loadCommutes(), [commute]);
  const two = [commute, { ...commute, id: 2, on: false }];
  saveCommutes(two);
  assert.deepEqual(loadCommutes(), two);
  saveCommutes(Array(MAX_COMMUTES + 1).fill(commute));
  assert.equal(loadCommutes().length, MAX_COMMUTES);
  saveCommutes([]);
  assert.equal(values.size, 0);
}));

test("blocked storage does not break the app", () => {
  globalThis.localStorage = { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
  try {
    assert.deepEqual(loadCommutes(), []);
    saveCommutes([commute]);
    saveCommutes([]);
  } finally { delete globalThis.localStorage; }
});
