"use strict";
const fs=require("node:fs"),assert=require("node:assert/strict");
const {dcCodes,dcScorePrompt,dcParseScores,dcBallot}=require("../study/ui/review-model.js");
const vectors=JSON.parse(fs.readFileSync(0,"utf8"));
for(const r of vectors){
  const forward=dcParseScores(r.forward,r.codes.length);
  const reverse=dcParseScores(r.reverse,r.codes.length);
  const res=dcBallot(r.current,r.codes,forward,reverse);
  assert.equal(res.a,r.audit);
  assert.equal(res.b,r.reversed);
  assert.equal(res.winner,r.concur);
  assert.equal(res.strict,r.strict);
  assert.equal(res.both,r.both);
  assert.equal(res.separated,r.separated);
  const prompt=dcScorePrompt("The objective",r.codes);
  assert.ok(!/current plan|incumbent|suggestion|owner/i.test(prompt));
  assert.equal(prompt.split("\n").at(-1),r.codes.length+". "+r.codes.at(-1));
}
assert.deepEqual(dcParseScores("[1, 2, −1]",3),[1,2,-1]);
assert.deepEqual(dcParseScores("0,1\n999",3),[0,1,999]);
assert.deepEqual(dcCodes("a","B c, D"),["A","B","C","D"]);
assert.equal(dcParseScores("  ",2),null);
for(const text of ["1","1 -2","1E4 5","#2 3","1,,2","-1,2,","88.5 0","1 hello","9007199254740992 2"]){
  assert.throws(()=>dcParseScores(text,2));
}
for(const args of [["x","x a"],["a","? b"],["a","b c d e"],["","b"],["a",""]]){
  assert.throws(()=>dcCodes(...args));
}
assert.equal(dcBallot("B",["B","A"],[7,7],[7,7]).winner,"B");
assert.equal(dcBallot("B",["B","A"],[-1,9],[9,-1]).winner,"B");
assert.equal(dcBallot("B",["B","A","C"],[0,9,9],[9,9,0]).winner,"A");
assert.equal(dcBallot("B",["B","A"],[0,9],[10,0]).strict,"B");
assert.throws(()=>dcBallot("C",["A","B"],[2,3],[3,2]));
console.log(vectors.length,"anonymous score sheets checked in both directions");
