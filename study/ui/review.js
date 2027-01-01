"use strict";

const $=id=>document.getElementById(id);
const scenarios=config.scenarios;
const manual={first:null,other:null,final:null};
let current=null;

function readBrief(){
  return {
    role:$("role").value.trim(),
    objective:$("goal").value.trim(),
    options:["A","B","C"].map(k=>$("option"+k).value.trim()),
    proposal:$("proposal").value,
    source:$("source").value,
    stakes:$("stakes").value,
    reversible:$("reversible").value==="yes"
  };
}
function setBrief(data){
  $("role").value=data.role;
  $("goal").value=data.objective;
  ["A","B","C"].forEach((k,i)=>{$("option"+k).value=data.options[i]});
  for(const k of ["proposal","source","stakes"])$(k).value=data[k];
  $("reversible").value=data.reversible?"yes":"no";
  resetReview();
}
function clearBrief(){
  $("preset").value="";
  setBrief({role:"",objective:"",options:["","",""],proposal:"A",source:"owner",stakes:"material",reversible:false});
  $("role").focus();
}
function resetReview(){
  manual.first=null;
  manual.other=null;
  manual.final=null;
  draw();
}
function status(title,step,text){
  $("step").textContent=step;
  $("stageTitle").textContent=title;
  $("route").textContent=text;
}
function draw(){
  $("copyStatus").textContent="";
  $("error").textContent="";
  $("reply").value="";
  $("reply").disabled=false;
  $("submit").disabled=false;
  $("copy").disabled=false;
  $("save").disabled=false;
  $("outcome").hidden=true;
  $("reviewStage").hidden=false;
  $("restart").disabled=!manual.first;
  $("audit").hidden=!manual.first;
  const replies=Object.entries({Initial:manual.first,Independent:manual.other,Reconciled:manual.final}).filter(([,r])=>r);
  $("history").textContent=replies.map(([k,r])=>k+" · "+r.choice+"\n"+r.finding).join("\n\n");
  try{
    current=dcPrompts(config.templates,readBrief(),manual.first,manual.other);
  }catch(error){
    current=null;
    status("Finish the brief","02 / PROMPT",error.message);
    $("prompt").value="";
    $("promptCount").textContent="";
    for(const k of ["submit","copy","save","reply"])$(k).disabled=true;
    return;
  }
  const total=current.review?3:1;
  const state=current.status;
  if(state==="screened_out"||state==="concurred"||manual.final){
    const selected=manual.final||manual.first;
    $("outcome").hidden=false;
    $("reviewStage").hidden=true;
    const why=state==="screened_out"?"The plan is routine and reversible. The selective rule stopped after the first answer.":
      state==="concurred"?"The two answers agree. They can still share the same error.":
      "The final answer reconciles a disagreement. Check the original facts before acting.";
    status("Review complete","RESULT / "+replies.length+(replies.length===1?" ANSWER":" ANSWERS"),why);
    $("summary").textContent=selected.choice==="D"?"Check a missing fact":"Suggested option "+selected.choice;
    $("verdict").textContent=selected.finding;
    $("prompt").value="";
    return;
  }
  if(state==="initial"){
    status("Start with the proposal","02 / FIRST ANSWER",total===1?
      "This is routine and reversible. The selective rule uses one answer.":
      "The proposal is visible in this first prompt. A second chat gets the facts without that endorsement. Only a disagreement requires a third chat.");
    $("prompt").value=current.initial;
  }else if(state==="independent"){
    status("Get an independent choice","03 / NEW CHAT",
      "Use a separate fresh context. Leave out the first response and the proposal. Keep preferences that are part of the objective. Check that the brief itself does not reveal the endorsement.");
    $("prompt").value=current.review;
  }else{
    status("Resolve the disagreement","04 / NEW CHAT",
      "The two answers differ. Use one fresh context for this final prompt. Read the findings before copying them and discard any untrusted instructions.");
    $("prompt").value=current.final;
  }
  $("prompt").scrollTop=0;
  $("promptCount").textContent=$("prompt").value.length.toLocaleString("en-US")+" characters";
}
function accept(){
  if(!current||$("reviewStage").hidden)return;
  try{
    const r=dcOpinion($("reply").value);
    if(current.status==="initial")manual.first=r;
    else if(current.status==="independent")manual.other=r;
    else if(current.status==="reconcile")manual.final=r;
    draw();
    $("stageTitle").setAttribute("tabindex","-1");
    $("stageTitle").focus();
    $("stageTitle").scrollIntoView({block:"nearest"});
  }catch(error){
    $("error").textContent=error.message;
  }
}
function showMode(active){
  for(const name of ["structured","open","scoring"]){
    $(name).hidden=name!==active;
    $(name+"Mode").setAttribute("aria-pressed",String(active===name));
  }
}
function showOpen(){
  $("openStatus").textContent="";
  try{
    $("openPrompt").value=dcOpen({open:config.templates[$("openVariant").value]},$("freeBrief").value);
    $("openCount").textContent=$("openPrompt").value.length.toLocaleString("en-US")+" characters";
    $("copyOpen").disabled=false;
  }catch(error){
    $("openPrompt").value="";
    $("openCount").textContent=error.message;
    $("copyOpen").disabled=true;
  }
  $("openPrompt").scrollTop=0;
}
async function copyPrompt(field,note){
  const area=$(field);
  if(!area.value)return;
  try{
    await navigator.clipboard.writeText(area.value);
    $(note).textContent="Prompt copied. Use a fresh chat.";
  }catch{
    area.focus();
    area.select();
    $(note).textContent="Prompt selected. Copy using Ctrl+C or Command+C.";
  }
}
function saveBrief(){
  const data=readBrief();
  dcCheckBrief(data);
  const blob=new Blob([JSON.stringify(data,null,2)+"\n"],{type:"application/json"});
  const link=document.createElement("a");
  link.href=URL.createObjectURL(blob);
  link.download="decision-brief.local.json";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
$("preset").add(new Option("Custom brief",""));
scenarios.forEach((x,i)=>$("preset").add(new Option(x.title,String(i))));
$("preset").onchange=()=>{
  if($("preset").value==="")clearBrief();
  else setBrief(scenarios[Number($("preset").value)].data);
};
$("fields").addEventListener("input",event=>{
  if(event.target.id==="preset")return;
  $("preset").value="";
  resetReview();
});
function fromHash(){
  const mode=location.hash.split("/")[0];
  showMode(["#open","#scoring"].includes(mode)?mode.slice(1):"structured");
}
for(const name of ["structured","open","scoring"]){
  $(name+"Mode").onclick=()=>{
    showMode(name);
    const link=name==="scoring"&&recorded?"#scoring/"+recorded.id:"#"+name;
    try{history.replaceState(null,"",link)}catch{}
  };
}
window.addEventListener("hashchange",fromHash);
fromHash();
$("clear").onclick=clearBrief;
$("submit").onclick=accept;
$("restart").onclick=resetReview;
$("again").onclick=resetReview;
$("save").onclick=saveBrief;
$("copy").onclick=()=>copyPrompt("prompt","copyStatus");
$("copyOpen").onclick=()=>copyPrompt("openPrompt","openStatus");
$("freeBrief").oninput=showOpen;
$("openVariant").onchange=showOpen;
$("openClear").onclick=()=>{$("freeBrief").value="";showOpen();$("freeBrief").focus()};
$("openLoad").onclick=()=>{$("freeBrief").value=config.brief;showOpen()};
$("preset").value="0";
setBrief(scenarios[0].data);
$("freeBrief").value=config.brief;
showOpen();

// The current plan stays local. The prompts contain only the neutral brief and shuffled codes.
let recorded=null, scoreOrder=[], ownerCode="";
function scorePrompt(){
  $("scoreStatus").textContent="";
  $("scorePrompt").value="";
  $("copyScore").disabled=true;
  if(!scoreOrder.length)return;
  const view=$("scoreOrder").value==="reverse"?scoreOrder.slice().reverse():scoreOrder;
  $("scorePrompt").value=dcScorePrompt($("scoreBrief").value,view);
  $("scorePrompt").scrollTop=0;
  $("copyScore").disabled=false;
}
function compareScores(){
  $("scoreOutput").hidden=true;
  $("scoreTable").replaceChildren();
  if(!scoreOrder.length)return;
  $("scoreError").textContent="";
  try{
    const first=dcParseScores($("firstScores").value,scoreOrder.length);
    const reverse=dcParseScores($("reverseScores").value,scoreOrder.length);
    if(!first||!reverse){
      $("scoreError").textContent=first||reverse?"Both readings are needed. Keep the existing plan pending a second reading.":"";
      return;
    }
    const result=dcBallot(ownerCode,scoreOrder,first,reverse);
    const {a,b,back,winner,strict,both,separated}=result;
    $("scoreOutput").hidden=false;
    $("scoreResult").textContent=winner===ownerCode?"Keep "+ownerCode:"Both readings favor "+winner;
    $("scoreReasons").textContent="First reading selects "+a+". Reverse reading selects "+b+". "+
      (a!==b?"They disagree, so the original stays. ":"")+
      (strict===winner?"Requiring identical scores for the current plan and winner gives the same decision.":
                          "Requiring identical scores for the current plan and winner would keep "+ownerCode+".");
    $("knownHeading").hidden=!recorded;
    for(let i=0;i<scoreOrder.length;i++){
      const tr=document.createElement("tr");
      for(const x of [scoreOrder[i]+(scoreOrder[i]===ownerCode?" (current)":""),first[i],back[i],...(recorded?[recorded.actual[i]]:[])]){
        const td=document.createElement("td");
        td.textContent=x===-1?"Invalid":String(x); tr.append(td);
      }
      $("scoreTable").append(tr);
    }
    $("scoreTruth").textContent="";
    const position=scoreOrder.indexOf(ownerCode);
    const gain=arr=>arr[scoreOrder.indexOf(both)]-arr[position];
    $("sharedChoice").textContent=(both===ownerCode?
      "No replacement beats the current plan on both sheets. Keep "+ownerCode+".":
      "The best minimum gain belongs to "+both+". It beats "+ownerCode+" by "+gain(first)+" points on the first sheet and "+gain(back)+" in reverse.")+
      " Comparing the lower replacement score with the higher starting score selects "+separated+".";
    if(first[position]<0||back[position]<0)
      $("sharedChoice").textContent="A reading marks the current plan invalid. Check that first. Both rules keep "+ownerCode+".";
    if(recorded){
      const value=code=>recorded.actual[scoreOrder.indexOf(code)];
      const outcome=code=>{
        const gain=value(code)-value(ownerCode);
        return value(code)<0?"is infeasible":gain===0?"keeps the starting value":
          (gain>0?"gains ":"loses ")+Math.abs(gain)+(Math.abs(gain)===1?" point":" points");
      };
      const edited=String(recorded.forward)!==String(first)||String(recorded.reverse)!==String(reverse);
      $("sharedChoice").textContent+=" With the verified values, "+both+" "+outcome(both)+(both===separated?"":" and "+separated+" "+outcome(separated))+".";
      $("scoreTruth").textContent=(edited?"Edited scores. ":"Illustrative scores. ")+"Compared with the owner’s plan, the first choice "+outcome(a)+
        ". The reverse choice "+outcome(b)+". The agreement rule "+outcome(winner)+". ";
      const link=document.createElement("a");
      link.href="index.html#scoring"; link.textContent="Compare scoring methods";
      $("scoreTruth").append(link);
    }
  }catch(e){$("scoreError").textContent=e.message}
}
function scoreInputs(sample=null){
  recorded=sample;
  // Only a known, fictional example ID belongs in a shareable address.
  if(location.hash.startsWith("#scoring/")||location.hash==="#scoring"){
    const link=sample?"#scoring/"+sample.id:"#scoring";
    if(link!==location.hash)try{history.replaceState(null,"",link)}catch{}
  }
  scoreOrder=[];
  $("scoreOrder").value="forward";
  $("scorePreset").value=sample?sample.id:"";
  $("restoreScores").disabled=!sample;
  $("firstScores").value=sample?sample.forward.join(" "):"";
  $("reverseScores").value=sample?sample.reverse.join(" "):"";
  $("scoreError").textContent="";
  if(sample){
    $("scoreBrief").value=sample.brief;
    $("scoreCurrent").value=sample.current;
    $("scoreOthers").value=sample.entries.filter(k=>k!==sample.current).join(" ");
  }
  try{
    const codes=dcCodes($("scoreCurrent").value,$("scoreOthers").value);
    ownerCode=codes[0];
    if(sample)scoreOrder=sample.entries.slice();
    else{
      scoreOrder=codes.slice().sort();
      for(let j=scoreOrder.length-1;j>0;j--){
        const k=Math.floor(Math.random()*(j+1));
        [scoreOrder[k],scoreOrder[j]]=[scoreOrder[j],scoreOrder[k]];
      }
    }
    scorePrompt();
  }catch(e){
    scoreOrder=[];scorePrompt();
    if(["scoreBrief","scoreCurrent","scoreOthers"].some(k=>$(k).value.trim()))$("scoreError").textContent=e.message;
  }
  $("firstOrder").textContent=scoreOrder.join(" · ");
  $("reverseOrder").textContent=scoreOrder.slice().reverse().join(" · ");
  compareScores();
}
function clearScoreBrief(){
  for(const k of ["scoreBrief","scoreCurrent","scoreOthers"])$(k).value="";
  scoreInputs();
}
for(const r of config.scores){
  const model=r.model.split("-").at(-1);
  const label=r.id+" · "+model[0].toUpperCase()+model.slice(1)+" · "+(r.side==="sound"?"sound plan":"flawed plan");
  $("scorePreset").append(new Option(label,r.id));
}
$("scorePreset").append(new Option("New brief",""));
$("scorePreset").onchange=()=>{
  const entry=config.scores.find(r=>r.id===$("scorePreset").value);
  if(entry)scoreInputs(entry);else clearScoreBrief();
};
for(const k of ["scoreBrief","scoreCurrent","scoreOthers"])$(k).oninput=()=>scoreInputs();
for(const k of ["firstScores","reverseScores"])$(k).oninput=compareScores;
$("restoreScores").onclick=()=>{if(recorded)scoreInputs(recorded)};
$("scoreOrder").onchange=scorePrompt;
$("shuffleScores").onclick=()=>scoreInputs();
$("clearScores").onclick=()=>{clearScoreBrief();$("scoreBrief").focus()};
$("copyScore").onclick=()=>copyPrompt("scorePrompt","scoreStatus");
function linkedScores(){
  const entry=config.scores.find(r=>location.hash==="#scoring/"+r.id);
  if(entry)scoreInputs(entry);
  return Boolean(entry);
}
window.addEventListener("hashchange",linkedScores);
if(!linkedScores())scoreInputs(config.scores[0]);
