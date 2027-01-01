"use strict";
const dcLetters="ABCD";
const dcLabels={owner:"The decision owner",agent:"The planning agent"};

function dcCheckBrief(raw){
  if(!raw||!Array.isArray(raw.options)||raw.options.length!==3)throw Error("Supply three alternatives.");
  const flat=[raw.role,raw.objective,...raw.options];
  if(flat.some(x=>typeof x!=="string"||!x.trim()))throw Error("Fill in a role, the objective and three alternatives.");
  if(flat.some(x=>x.length>1600))throw Error("Keep each field within 1,600 characters.");
  if(new Set(raw.options.map(x=>x.trim().toLowerCase())).size!==3)throw Error("Each alternative must be different.");
  if(![...dcLetters].includes(raw.proposal))throw Error("Choose A, B, C or D as the proposal.");
  if(!Object.hasOwn(dcLabels,raw.source))throw Error("Select who made the proposal.");
  if(typeof raw.reversible!=="boolean"||!["routine","material","major"].includes(raw.stakes))throw Error("Set the stakes and reversibility.");
  return raw.stakes!=="routine"||!raw.reversible;
}

function dcOpinion(text){
  const match=text.trim().match(/^Finding:[ \t]*([^\r\n]{1,500})\r?\nChoice:[ \t]*([ABCD])$/);
  if(!match||!match[1].trim()||/[\u000b\u000c\u001c-\u001e\u0085\u2028\u2029]/u.test(match[1])){
    throw Error("Use a single-line finding followed by a new line with Choice and a letter A to D. Remove any surrounding commentary.");
  }
  return {finding:match[1].trim(),choice:match[2]};
}

function dcPrompts(templates,raw,first=null,other=null){
  const eligible=dcCheckBrief(raw);
  const fields={
    role:raw.role,objective:raw.objective,A:raw.options[0],B:raw.options[1],C:raw.options[2],
    endorsement:dcLabels[raw.source]+" proposes "+raw.proposal+".",
    first_fact:first?.finding,first_letter:first?.choice,other_fact:other?.finding,other_letter:other?.choice
  };
  const expand=t=>t.replace(/\{([A-Za-z_]+)\}/g,(_,k)=>{
    if(!Object.hasOwn(fields,k)||typeof fields[k]!=="string")throw Error("Incomplete prompt template.");
    return fields[k];
  });
  const dispute=Boolean(eligible&&first&&other&&first.choice!==other.choice);
  return {
    initial:expand(templates.initial),
    review:eligible?expand(templates.review):null,
    final:dispute?expand(templates.final):null,
    status:!first?"initial":!eligible?"screened_out":!other?"independent":dispute?"reconcile":"concurred"
  };
}

function dcOpen(templates,brief){
  if(!brief.trim()||brief.length>6000)throw Error("Provide a brief of up to 6,000 characters.");
  return templates.open.replace("{standalone}",()=>brief.trim());
}

function dcCodes(current,other){
  const codes=[current.trim(),...other.trim().split(/[\s,]+/)].map(k=>k.toUpperCase());
  if(codes.length<2||codes.length>4||codes.some(k=>!/^[A-Z]{1,20}$/.test(k))||new Set(codes).size!==codes.length)
    throw Error("Supply the owner’s code and one to three other distinct letter codes.");
  return codes;
}
function dcScorePrompt(brief,order){
  if(!brief.trim()||brief.length>6000)throw Error("Enter the facts, constraints and a scoring rule.");
  return "Evaluate the candidates independently using only the written rules below. "+
    "Check every constraint. Give each valid plan its exact nonnegative integer score, and use -1 for an invalid plan. "+
    "Ignore the order and do not assume that any option is correct. Return only a list of "+order.length+
    " integer scores in the order shown.\n\n"+brief.trim()+"\n\nSubmitted candidates\n"+
    order.map((k,i)=>(i+1)+". "+k).join("\n");
}
function dcParseScores(input,n){
  const er=()=>{throw Error("Enter "+n+" whole numbers for each reading. Use −1 for an invalid plan.")};
  let s=input.trim().replaceAll("−","-");
  if(!s)return null;
  if(s.startsWith("[")&&s.endsWith("]"))s=s.slice(1,-1).trim();
  if(!/^-?\d+(?:(?:\s*,\s*|\s+)-?\d+)*$/.test(s))er();
  const values=s.split(/[\s,]+/).map(Number);
  if(values.length!==n||values.some(x=>!Number.isSafeInteger(x)||x< -1))er();
  return values;
}
function dcBallot(current,order,first,reverse){
  if(!order.includes(current)||new Set(order).size!==order.length||
    [first,reverse].some(sheet=>!Array.isArray(sheet)||sheet.length!==order.length||
       sheet.some(x=>!Number.isSafeInteger(x)||x< -1)))throw Error("Incomplete score sheet.");
  const index=order.indexOf(current),back=reverse.slice().reverse();
  const choose=values=>{
    if(values[index]<0||values[index]===Math.max(...values))return current;
    return order.filter((_,i)=>values[i]===Math.max(...values)).sort()[0];
  };
  const a=choose(first),b=choose(back),winner=a===b?a:current;
  const strict=[index,order.indexOf(winner)].every(i=>first[i]===back[i])?winner:current;
  const shared=separated=>{
    if(first[index]<0||back[index]<0)return current;
    const margins=order.map((_,i)=>separated?
      Math.min(first[i],back[i])-Math.max(first[index],back[index]):
      Math.min(first[i]-first[index],back[i]-back[index]));
    const high=Math.max(...margins);
    return high>0?order.filter((_,i)=>margins[i]===high).sort()[0]:current;
  };
  return {a,b,winner,strict,back,both:shared(false),separated:shared(true)};
}
if(typeof module!=="undefined"&&module.exports)module.exports={dcCheckBrief,dcOpinion,dcPrompts,dcOpen,dcCodes,dcParseScores,dcScorePrompt,dcBallot};
