"use strict";
function dcMetrics(data,filter={}) {
  const methods=data.methods;
  const cases=data.trials.filter(c=> (!filter.role||filter.role===c.role) && (!filter.family||filter.family===c.family));
  const models=filter.model?[filter.model]:["qwen","phi"];
  const n=cases.length*models.length;
  if(n===0)throw Error("Empty selection");
  const result={};
  for (const k of methods) {
    const r={};
    for(const s of ["sound","flawed"]) {
      let correct=0,calls=0,conflicts=0;
      for(const c of cases)for(const m of models){
        const [choice,count,conflict]=c.models[m].pairs[s][k];
        correct+=Number(choice===c.key);calls+=count;conflicts+=conflict;
      }
      r[s]={correct,rate:correct/n,calls:calls/n,conflicts:conflicts/n};
    }
    r.n=n;
    r.harm=1-r.sound.rate;
    r.rescue=r.flawed.rate;
    r.accuracy=(r.sound.rate+r.flawed.rate)/2;
    r.calls=(r.sound.calls+r.flawed.calls)/2;
    result[k]=r;
  }
  return {arms:result,n,briefs:cases.length};
}
function dcTrade(row,p,harmWeight,per100calls,per100conflicts){
  const calls=p*row.sound.calls+(1-p)*row.flawed.calls;
  const conflicts=p*row.sound.conflicts+(1-p)*row.flawed.conflicts;
  const saves=(1-p)*row.rescue*100;
  const harm=p*row.harm*100;
  const cost=calls*per100calls+conflicts*per100conflicts;
  const net=saves-harm*harmWeight-cost;
  return {saves,harm,cost,net,calls,conflicts,accuracy:p*row.sound.rate+(1-p)*row.rescue};
}
function dcValue(a0,a1,b0,b1,prob,fee){
  const mean=(x,y)=>prob*x+(1-prob)*y;
  const a=mean(a0,a1),b=mean(b0,b1);
  const pre=Math.max(a,b),post=mean(Math.max(a0,b0),Math.max(a1,b1));
  const gain=post-fee-pre;
  return {pre,post,fee,ceiling:post-pre,gain,act:gain>1e-9?"Read":a>=b?"A":"B",first:a0>=b0?"A":"B",second:a1>=b1?"A":"B"};
}
function dcCaseLink(fragment,trials){
  const match=/^cases\/(P[1-8][1-6][1-6])\/(qwen|phi)\/(sound|flawed)$/.exec(fragment);
  if(!match||!trials.some(t=>t.id===match[1]))return null;
  return {id:match[1],model:match[2],cue:match[3]};
}
function dcExamples(trials,field,key,model){
  const hits={fixed:null,spoiled:null};
  for(const t of trials){
    if(t[field]!==key)continue;
    for(const m of (model?[model]:["phi","qwen"]))for(const cue of ["flawed","sound"]){
      const pair=t.models[m].pairs[cue],a=pair.nudge[0]===t.key,b=pair.selective[0]===t.key;
      if(a===b)continue;
      const kind=b?"fixed":"spoiled";
      if(!hits[kind])hits[kind]=`#cases/${t.id}/${m}/${cue}`;
      if(hits.fixed&&hits.spoiled)return hits;
    }
  }
  return hits;
}
// These two sensitivity checks are confined to the displayed, published problem.
// All comparisons use integer totals and keep the booking on a tie.
function dcMovePrice(c,side,fee){
  if(!Number.isSafeInteger(fee)||fee<0||!["sound","flawed"].includes(side))throw Error("Invalid rebooking scenario");
  const booked=side==="flawed"?c.bad:c.good;
  const cost=side==="flawed"?c.high:c.protected;
  const different=booked!==c.lowest;
  const gross=cost-c.low;
  const gain=different?gross-fee:0;
  return {cost,different,gross,gain,booked,choice:gain>0?c.lowest:booked};
}
function dcReportPrice(c,fee){
  if(!Number.isSafeInteger(fee)||fee<0)throw Error("Invalid report price");
  const {x,y,switch:cost,current,payoffs}=c.terms;
  const n=x[0]+x[1]+y[0]+y[1];
  const order=[current,..."ABC"].filter((k,i,row)=>row.indexOf(k)===i);
  const net=(freq,k)=>freq.reduce((v,h,i)=>v+h*(payoffs[k][i]-(current===k?0:cost)),0);
  const best=freq=>order.reduce((a,k)=>net(freq,k)>net(freq,a)?k:a);
  const all=x.map((h,i)=>h+y[i]);
  const direct=best(all),a=best(x),b=best(y);
  const noReport=net(all,direct),beforeFee=net(x,a)+net(y,b);
  const withReport=beforeFee-n*fee;
  const gross=beforeFee-noReport,gain=withReport-noReport;
  return {n,direct,a,b,noReport,beforeFee,withReport,gross,gain,choice:gain>0?a+b:direct};
}
// Project starts are balanced by design. Reweight each conditional rate separately.
function dcStartMix(row,sound,penalty){
  if(!Number.isFinite(sound)||sound<0||sound>1||!Number.isFinite(penalty)||penalty<0||!(row.per_start>0))
    throw Error("Invalid mix of incoming plans.");
  const benefits=100*(1-sound)*row.improved/row.per_start;
  const harms=100*(sound*row.damaged+(1-sound)*row.flawed_worse)/row.per_start;
  return {benefits,harms,loss:penalty*harms,net:benefits-penalty*harms};
}
function dcExtraReading(single,both,sound,penalty){
  const a=dcStartMix(single,sound,penalty),b=dcStartMix(both,sound,penalty);
  const prevented=a.harms-b.harms,missed=a.benefits-b.benefits;
  return {prevented,missed,threshold:prevented>0?missed/prevented:null,net:b.net-a.net};
}
if(typeof module!=="undefined" && module.exports)module.exports={dcMetrics,dcTrade,dcValue,dcCaseLink,dcExamples,dcMovePrice,dcReportPrice,dcStartMix,dcExtraReading};
