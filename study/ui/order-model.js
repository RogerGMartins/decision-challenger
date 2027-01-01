"use strict";
// Whole inputs at most seven digits keep even 12 fully used offers below 2^53.
function dcOrderData(raw) {
  function number(v, name, min = 0) {
    const s = typeof v === "number" || typeof v === "string" ? String(v).trim() : "";
    if (!/^[0-9]{1,7}$/.test(s) || Number(s) < min)
      throw new Error(name + " needs a whole number from " + min + " to 9,999,999.");
    return Number(s);
  }
  const quantity = number(raw.quantity, "Quantity", 1);
  const deadline = number(raw.deadline, "Deadline");
  const codes = Object.keys(raw.quotes);
  if (codes.length < 1 || codes.length > 12 || codes.some(k => !/^[A-Z]$/.test(k)))
    throw new Error("Use one to twelve offers identified by single letters.");
  const quotes = {}, proposal = {};
  for (const k of codes.sort()) {
    const offer = raw.quotes[k];
    const q = quotes[k] = {};
    for (const name of ["minimum", "capacity", "days", "unit", "fixed"]) {
      q[name] = number(offer[name], k + " " + name, ["minimum", "capacity"].includes(name) ? 1 : 0);
    }
    if (q.minimum > q.capacity) throw new Error(k + " has a minimum larger than its capacity.");
  }
  for (const [k, value] of Object.entries(raw.proposal)) {
    if (!Object.hasOwn(quotes, k)) throw new Error("Proposal contains an unknown offer.");
    if (typeof value === "string" && !value.trim()) continue;
    proposal[k] = number(value, k + " proposed quantity");
  }
  return {quantity, deadline, quotes, proposal};
}

function dcOrder(raw) {
  const {quantity, deadline, quotes, proposal} = dcOrderData(raw);
  const audit = order => {
    const allocation = {}, violations = [];
    let n = 0, cost = 0;
    for (const code of Object.keys(order).sort()) {
      const q = quotes[code], units = order[code];
      if (!units) continue;
      n += units;
      allocation[code] = units;
      if (units < q.minimum || units > q.capacity) violations.push(code + " violates its order limits");
      if (q.days > deadline) violations.push(code + " is late by " + (q.days - deadline) + " days");
      cost += q.fixed + q.unit * units;
    }
    if (n !== quantity) violations.unshift("quantity " + n + " differs from the required " + quantity);
    return {allocation, feasible:!violations.length, violations, delivered_cost:violations.length ? null : cost};
  };
  const prior = Object.keys(proposal).length ? audit(proposal) : null;
  const ids = Object.keys(quotes).sort().filter(k => quotes[k].days <= deadline);
  ids.sort((a,b) => quotes[a].unit - quotes[b].unit);
  let best = null, bestTie = "";
  // Visit all active sets. Within a set take every minimum before filling by unit cost.
  for (let mask = 1; mask < 2 ** ids.length; mask++) {
    const used = ids.filter((k, i) => (mask & (1 << i)) !== 0);
    const allocation = {};
    let left = quantity, total = 0, tie = String.fromCharCode(65 + used.length);
    for (const k of used) {
      const q = quotes[k];
      left -= q.minimum;
      allocation[k] = q.minimum;
      total += q.fixed + q.unit * q.minimum;
      tie += String.fromCharCode(65 + ids.indexOf(k));
    }
    if (left < 0) continue;
    for (const k of used) {
      const q = quotes[k], extra = Math.min(q.capacity - q.minimum, left);
      allocation[k] += extra;
      left -= extra;
      total += q.unit * extra;
      if (!left) break;
    }
    if (left) continue;
    if (!best || total < best.delivered_cost || (total === best.delivered_cost && tie < bestTie)) {
      best = audit(allocation);
      bestTie = tie;
    }
  }
  const gap = best && prior && prior.feasible ? prior.delivered_cost - best.delivered_cost : null;
  const verdict = !best ? "no_feasible_order" : !prior ? "solution_found" : !prior.feasible ?
    "infeasible_proposal" : gap ? "cheaper_order" : "optimal_proposal";
  return {verdict, proposed:prior, one_optimum:best, excess_cost_if_feasible:gap, advisory_only:true};
}
if (typeof module !== "undefined" && module.exports) module.exports = {dcOrderData, dcOrder};
