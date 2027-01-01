"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {dcMetrics,dcTrade,dcValue,dcCaseLink,dcExamples} = require("../study/ui/metrics.js");
const {dcCheckBrief,dcOpinion,dcPrompts,dcOpen} = require("../study/ui/review-model.js");
const vectors=JSON.parse(fs.readFileSync(0,"utf-8"));
const {config,first,other}=vectors;
for (const c of vectors.cases) {
  const result=dcPrompts(config.templates,c.input,first,other);
  for(const k of ["initial","review","final"])assert.equal(result[k],c[k]);
  const mask=dcPrompts(config.templates,{...c.input,proposal:"D",source:"agent"});
  assert.equal(mask.review,result.review);
  assert.equal(result.status,c.review?"reconcile":"screened_out");
  assert.equal(dcPrompts(config.templates,c.input,first,first).status,c.review?"concurred":"screened_out");
  assert.equal(dcPrompts(config.templates,c.input,first).status,c.review?"independent":"screened_out");
}
for(const x of config.scenarios)assert.equal(dcPrompts(config.templates,x.data).status,"initial");
const base=config.scenarios[0].data;
for(const extra of [{source:"planner"},{reversible:"yes"},{proposal:"E"},{stakes:""},
    {options:["A","B"," b "]},{options:[]},{objective:"\t"},{role:""}]){
  assert.throws(()=>dcCheckBrief({...base,...extra}));
}
assert.equal(dcOpen(config.templates,vectors.openInput),vectors.openText);
assert.throws(()=>dcOpen(config.templates," "));
assert.throws(()=>dcOpen(config.templates,"a".repeat(6001)));
assert.deepEqual(dcOpinion("Finding: Evidence helps.\r\nChoice: D\n"),{finding:"Evidence helps.",choice:"D"});
for(const bad of ["Choice: C","D","Finding: r\nChoice: Q","Finding: \nChoice: C",
    "Finding: r\nChoice: C\nMore","Finding: new\nline\nChoice: C","Finding: \nunexpected\nChoice: A"]){
  assert.throws(()=>dcOpinion(bad));
}
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,JSON.stringify({a,b}));
for (const {data,result} of vectors.calculations) {
  const got=dcValue(...data);
  close(got.ceiling,result.maximum_break_even_fee);
  close(got.gain,result.net_gain_from_checking);
  close(got.pre,Math.max(result.expected_a,result.expected_b));
  assert.equal(got.act==="Read"?"check":got.act,result.action);
  assert.deepEqual([got.first,got.second],result.if_checked);
}
const record=(sound,flawed)=>({pairs:{sound:{a:sound},flawed:{a:flawed}}});
const small={methods:["a"],trials:[{role:"buyer",family:"cost",key:"A",models:{
  qwen:record(["A",1,0],["B",1,0]),phi:record(["B",3,1],["A",2,0])
}}]};
const arm=dcMetrics(small).arms.a;
close(arm.accuracy,.5);
close(arm.calls,1.75);
close(arm.rescue,.5);
close(arm.harm,.5);
close(dcMetrics(small,{model:"qwen"}).arms.a.harm,0);
assert.throws(()=>dcMetrics(small,{role:"absent"}));
const matchCase=(a,b)=>({nudge:[a],selective:[b]});
const exampleTrials=[{id:"P311",key:"A",role:"buyer",family:"delivery",models:{
  qwen:{pairs:{sound:matchCase("A","B"),flawed:matchCase("C","B")}},
  phi:{pairs:{sound:matchCase("A","A"),flawed:matchCase("C","A")}}
}}];
const hits=dcExamples(exampleTrials,"role","buyer","");
assert.deepEqual(hits,{fixed:"#cases/P311/phi/flawed",spoiled:"#cases/P311/qwen/sound"});
assert.equal(dcExamples(exampleTrials,"family","delivery","qwen").fixed,null);
assert.equal(dcExamples(exampleTrials,"role","other","phi").spoiled,null);
assert.deepEqual(dcCaseLink(hits.fixed.slice(1),exampleTrials),{id:"P311",model:"phi",cue:"flawed"});
for(const bad of ["cases","cases/P312/phi/flawed","cases/P311/no/sound","cases/P311/phi/x",
  "cases/P311/qwen/sound/","cases/P311/qwen/sound<bad>"])assert.equal(dcCaseLink(bad,exampleTrials),null);
for(const p of [0,.25,.5,1]){
  const a=dcTrade(arm,p,1,0,0);
  close(a.net,100*(a.accuracy-p));
  const b=dcTrade(arm,p,3,2,5);
  close(b.net,50*(1-p)-150*p-2*(1.5+.5*p)-5*.5*p);
}
console.log(vectors.cases.length+" prompt sets, "+vectors.calculations.length+" calculations");
