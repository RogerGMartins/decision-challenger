"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {dcOrder, dcOrderData} = require("../study/ui/order-model.js");
const samples = JSON.parse(fs.readFileSync(0, "utf8"));
const verdicts = new Set();
for (const [p, expected] of samples) {
  assert.deepStrictEqual(dcOrder(p), expected);
  verdicts.add(expected.verdict);
  // Simulate the text fields, including whitespace and blank proposal quantities.
  const raw = JSON.parse(JSON.stringify(p, (_, v) => typeof v === "number" ? " " + v + " " : v));
  for (const k of Object.keys(raw.quotes)) raw.proposal[k] ??= "  ";
  assert.deepStrictEqual(dcOrderData(raw), p);
  assert.deepStrictEqual(dcOrder(raw), expected);
}
assert.equal(verdicts.size, 5);
const input = samples[0][0];
const malformed = [1.01, -1, null, true, false, [], {}, "", "12.0", "+1", "1e2", "0x1",
                   "2,000", "2 0", "10000000", 10000000, Infinity, NaN, "  ", "2kg"];
for (const bad of malformed) {
  assert.throws(() => dcOrder({...input, deadline:bad}));
  const altered = {...input.quotes.A, unit:bad};
  assert.throws(() => dcOrder({...input, quotes:{...input.quotes, A:altered}}));
}
for (const bad of [{quantity:0}, {quotes:{}}, {proposal:{Z:1}}, {proposal:{A:-1}},
                   {quotes:{"two":input.quotes.A}},
                   {quotes:Object.fromEntries(Array.from("ABCDEFGHIJKLM").map(k => [k,input.quotes.A]))}])
  assert.throws(() => dcOrder({...input, ...bad}));
for (const bad of [{minimum:0}, {minimum:2, capacity:1}, {capacity:0}, {fixed:""}, {days:"late"}])
  assert.throws(() => dcOrder({...input, quotes:{...input.quotes, A:{...input.quotes.A, ...bad}}}));
const zero = dcOrder({...input, proposal:{A:"0", B:"", C:""}});
assert.equal(zero.verdict, "infeasible_proposal");
assert.equal(zero.excess_cost_if_feasible, null);
console.log(samples.length + " supplier comparisons, all five verdicts, numeric and form inputs");
