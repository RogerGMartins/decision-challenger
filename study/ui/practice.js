"use strict";
const cases=/*DATA*/null, el=id=>document.getElementById(id);
const picker=el("brief");
for(const c of cases)picker.add(new Option(c.id,c.id));
function loadCase(){
  const c=cases[picker.selectedIndex];
  el("role").textContent="You are "+c.role;
  el("task").textContent=c.task;
  el("options").replaceChildren();
  el("status").textContent="";
  const options=[...c.options,"Ask for missing information"];
  options.forEach((v,i)=>{
    const key="ABCD"[i],line=document.createElement("p"),b=document.createElement("button");
    b.textContent=key+" · "+v;
    b.onclick=()=>{el("status").textContent=(key===c.key?"Correct. ":"The reference is "+c.key+". ")+c.reason};
    line.append(b);el("options").append(line);
  });
}
picker.onchange=loadCase;
el("next").onclick=()=>{picker.selectedIndex=(picker.selectedIndex+1)%cases.length;loadCase()};
loadCase();
