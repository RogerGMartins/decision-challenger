"use strict";
const data=/*DATA*/null;
const el=id=>document.getElementById(id);
function choose(id,values){
  el(id).replaceChildren(...Object.entries(values).map(([value,text])=>new Option(text,value)));
}
function node(tag,text){
  const x=document.createElement(tag);
  if(text!==undefined)x.textContent=text;
  return x;
}
function bar(kind,value,total){
  const row=node("div"), track=node("div"), mark=node("i");
  row.className=kind;track.className="track";
  mark.style.width=100*value/total+"%";
  track.append(mark);row.append(track,node("span",value));
  return row;
}
function update(){
  const cohort=data.groups[el("cohort").value],rows=cohort.data;
  const n=rows.nudge.per_start;
  el("scope").textContent=cohort.name+" · "+n+" flawed proposals and "+n+" sound proposals";
  const grid=el("bars");grid.replaceChildren(node("b","Review method"),node("b","Flawed improved"),node("b","Sound spoiled"));
  for(const key of data.focus){
    const r=rows[key];
    grid.append(node("div",data.labels[key]),bar("gain",r.improved,n),bar("loss",r.damaged,n));
  }
  const p=Number(el("share").value)/100,w=Number(el("weight").value);
  el("pct").textContent=el("share").value+"%";
  el("weightText").textContent=w+"×";
  const body=el("methods");body.replaceChildren();
  for(const [key,label] of Object.entries(data.labels)){
    const r=rows[key],tr=node("tr");
    const value=100*((1-p)*(r.improved-w*r.flawed_worse)-p*w*r.damaged)/n;
    for(const x of [label,r.improved,r.damaged,r.flawed_worse,r.net,value.toFixed(2)])tr.append(node("td",x));
    body.append(tr);
  }
}
choose("cohort",Object.fromEntries(Object.entries(data.groups).map(([k,v])=>[k,v.name])));
for(const key of ["cohort","share","weight"])el(key).addEventListener("input",update);
update();
const matching=()=>data.cases.filter(c=>el("role").value==="all"||c.role===el("role").value);
function showCase(){
  const c=matching().find(c=>c.id===el("case").value);
  el("caseText").textContent=c.text;
  el("solution").open=false;
  el("key").textContent="Starting set "+c.bad+" scores "+c.low+". The unique optimum "+c.good+" scores "+c.high+". The gain is "+(c.high-c.low)+" points.";
}
function filterCases(){
  choose("case",Object.fromEntries(matching().map(c=>[c.id,c.id+" · "+c.role])));
  showCase();
}
choose("role",{all:"All eight roles",...Object.fromEntries([...new Set(data.cases.map(c=>c.role))].sort().map(s=>[s,s]))});
el("role").onchange=filterCases;el("case").onchange=showCase;
el("next").onclick=()=>{const s=el("case");s.selectedIndex=(s.selectedIndex+1)%s.length;showCase()};
filterCases();
