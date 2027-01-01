"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const {dcSheet} = require("../study/ui/worksheet-model.js");
const cases = JSON.parse(fs.readFileSync(0,"utf-8"));
assert.equal(cases.length,96);
for(const test of cases) {
  for(const type of ["clean","shifted"]){
    const score = dcSheet(test[type]);
    assert.deepEqual(score.rows.map(r => r.total), test.totals);
    assert.deepEqual(score.winners,[test.key]);
    assert.equal(score.checked,3);
    const shiftedErrors = test.totals.filter((x,i)=>x!==test.totals[(i+1)%3]).length;
    assert.equal(score.issues,type === "clean" ? 0 : shiftedErrors);
    assert.equal(score.moved,type === "shifted");
  }
}
const gain = cases.find(c=>c.clean.mode==="gain").clean;
const trial = JSON.parse(JSON.stringify(gain));
trial.rows.forEach(row => Object.assign(row,{a:1,b:2,c:6,reported:""}));
assert.deepEqual(dcSheet(trial).winners,["A","B","C"]);
assert.equal(dcSheet(trial).checked,0);
trial.rows[0].reported="-3";
trial.rows[1].reported="0";
assert.equal(dcSheet(trial).checked,2);
assert.equal(dcSheet(trial).issues,1);
assert.equal(dcSheet(trial).moved,false);
trial.rows[1].reported="";
trial.rows[1].b=15;
assert.deepEqual(dcSheet(trial).winners,["B"]);
assert.equal(dcSheet(trial).gap,13);
for (const input of ["", " ", 0.5, "01.2", "-1", "1e4", "2+2", true, Infinity, 1000000000]) {
  trial.rows[0].a=input;
  assert.throws(()=>dcSheet(trial));
}
trial.rows[0].a=0;
trial.rows[1].name = "  "+trial.rows[0].name.toUpperCase();
assert.throws(()=>dcSheet(trial));
const cost = cases.find(c=>c.clean.mode==="cost").clean;
for(const periods of [0,1.3,10001,"",null]) assert.throws(()=>dcSheet({...cost, periods}));
const max = JSON.parse(JSON.stringify(cost));
max.periods=10000;
max.rows.forEach(r => Object.assign(r,{a:999999999,b:999999999,c:999999999}));
assert.equal(dcSheet(max).rows[0].total,Number(999999999n*10002n));
console.log("96 correct worksheets, 96 shifted worksheets, ties and invalid input checked.");
