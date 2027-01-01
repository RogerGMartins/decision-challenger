"use strict";
const sourceExamples = /*EXAMPLES*/null;
const get = id => document.getElementById(id);
let mode = "cost";
const edited = {cost:false, gain:false};
const state = {};
function example() {
  return JSON.parse(JSON.stringify(sourceExamples[mode]));
}
function makeInput(group,key,caption,value,element) {
  const label = document.createElement("label");
  label.textContent = caption;
  const input = document.createElement("input");
  input.value = value;
  input.id = key+group;
  input.autocomplete = "off";
  input.maxLength = key==="name" ? 65 : 17;
  if (!["name","reported"].includes(key)) input.inputMode = "numeric";
  input.addEventListener("input", () => {
    state[mode].rows[group][key] = input.value;
    edited[mode] = true;
    refresh();
  });
  label.append(input);
  element.append(label);
}
function build() {
  const data=state[mode];
  get("cost").setAttribute("aria-pressed",String(mode==="cost"));
  get("gain").setAttribute("aria-pressed",String(mode==="gain"));
  get("term").hidden = mode!=="cost";
  get("periods").value = data.periods;
  const captions = mode==="cost" ? ["Setup", "Per period", "Exit"] : ["Immediate", "Follow-on", "Burden"];
  get("rows").replaceChildren();
  data.rows.forEach((row,i) => {
    const block = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = "Option "+"ABC"[i];
    const fields = document.createElement("div");
    fields.className="fields";
    makeInput(i,"name","Name",row.name,fields);
    ["a","b","c"].forEach((k,j) => makeInput(i,k,captions[j],row[k],fields));
    makeInput(i,"reported","Reported total",row.reported,fields);
    block.append(legend,fields);
    for(const name of ["line","calc","check"]) {
      const el=document.createElement("div");
      el.id=name+i;
      el.className=name;
      block.append(el);
    }
    get("rows").append(block);
  });
  refresh();
}
function refresh() {
  const cost=mode==="cost";
  get("context").textContent = edited[mode]
    ? (cost ? "Minimize total cost over the same number of periods." : "Maximize net benefit after burden.")
    : (cost ? "Packing line · Two years. The reported totals are on the wrong rows." :
              "Trial growth · Compare immediate and follow-on points after staff effort.");
  for(let i=0;i<3;i++){
    for(const name of ["line","calc","check"])get(name+i).textContent="";
    get("check"+i).className="check";
    get("reported"+i).classList.remove("mismatch");
  }
  get("result").classList.remove("issue");
  try {
    const sheet=dcSheet(state[mode]);
    const ids=sheet.winners;
    for (const [i,row] of sheet.rows.entries()){
      get("line"+i).textContent=row.expression+" =";
      get("calc"+i).textContent=row.total.toLocaleString("en-US");
      get("check"+i).textContent=row.mismatch ? "Mismatch · reported "+row.reported.toLocaleString("en-US")
        : row.reported===null ? "No total to compare" : "Reported total matches";
      get("reported"+i).classList.toggle("mismatch",row.mismatch);
      get("check"+i).className=row.mismatch ? "check warn" : "check";
    }
    get("result").classList.toggle("issue",sheet.issues>0);
    get("status").textContent=sheet.issues ? "Check "+sheet.issues+" reported "+(sheet.issues===1?"total":"totals")
      : sheet.checked ? "Matched "+sheet.checked+" of "+sheet.checked+" supplied totals" : "Calculated from inputs";
    const best=sheet.rows.find(r=>r.id===ids[0]);
    get("winner").textContent=ids.length>1 ? "Tie between "+ids.join(" and ") :
      best.id+" · "+best.name;
    const action=ids.length>1 ? "The arithmetic gives no unique winner." :
      "From the inputs, "+best.id+" is "+sheet.gap.toLocaleString("en-US")+
      (cost ? " cheaper than the next option." : " points ahead of the next option.");
    const warning=sheet.moved ? "The reported numbers match the set of totals but appear on different rows. Check the original labels." :
      sheet.issues ? "Resolve the discrepancies against the original records before deciding." :
      "Confirm source values and feasibility before acting.";
    get("detail").textContent=action+" "+warning;
    get("evidence").value=sheet.explanation;
    get("select").disabled=false;
  } catch (error) {
    get("result").classList.add("issue");
    get("status").textContent="Inputs needed";
    get("winner").textContent="No comparison yet";
    get("detail").textContent=error.message;
    get("evidence").value="";
    get("select").disabled=true;
  }
}
for (const name of ["cost","gain"]) {
  get(name).addEventListener("click",()=>{
    mode=name;
    state[mode] ??= example();
    build();
  });
}
get("periods").addEventListener("input",()=>{
  state[mode].periods=get("periods").value;
  edited[mode]=true;
  refresh();
});
get("sample").addEventListener("click",()=>{
  state[mode]=example();
  edited[mode]=false;
  build();
});
get("clear").addEventListener("click",()=>{
  state[mode]={mode, periods:mode==="cost"?"1":"",rows:Array.from({length:3},
    () => ({name:"",a:"",b:"",c:"",reported:""}))};
  edited[mode]=true;
  build();
  get("name0").focus();
});
get("select").addEventListener("click",()=>{
  get("evidence").focus();
  get("evidence").select();
});
state[mode]=example();
build();
