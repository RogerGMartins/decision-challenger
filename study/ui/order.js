(() => {
  const examples = /*EXAMPLES*/null;
  const descriptions = {
    studio: "Invitations · A is the rush job, B is the internal press and C is the nearby press. Friday is day 2.",
    labels: "Labels · One complete print job. B is cheapest but needs 12 days. C delivers on day 10.",
    fresh: "Enter one or more quotes. Use whole numbers, with all dates measured from the same starting day.",
    edited: "Custom figures · Review the dates, limits and fees against your source records."
  };
  const fields = {
    minimum: "Minimum", capacity: "Capacity", days: "Arrival day",
    unit: "Unit price", fixed: "Fixed fee", proposed: "Proposed units"
  };
  const byId = id => document.getElementById(id);
  const show = (id, text) => { byId(id).textContent = text; };
  const element = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    return el;
  };
  const fmt = value => value.toLocaleString("en-US");
  const clone = data => JSON.parse(JSON.stringify(data));
  const blank = () => ({minimum:1, capacity:"", days:"", unit:"", fixed:0});
  const ids = "ABCDEFGHIJKL";
  const history = [];
  let raw, example, recommendation, changedField;
  function remember(field = "") {
    if (!field || field !== changedField) {
      history.push({raw:clone(raw), example});
      if (history.length > 16) history.shift();
    }
    changedField = field;
    byId("undo").disabled = false;
  }
  function status(tag, verdict, reason, flag = false) {
    show("tag", tag);
    show("verdict", verdict);
    show("reason", reason);
    byId("total").classList.toggle("flag", flag);
  }
  const violation = text => text.replace(/by 1 days$/, "by 1 day").replace(/^quantity /, "Quantity ");
  function describe(id, order, data) {
    for (const [code, count] of Object.entries(order.allocation)) {
      const q = data.quotes[code];
      const row = element("div", undefined, "breakdown");
      const fee = q.fixed ? " + " + fmt(q.fixed) : "";
      const detail = fmt(count) + " × " + fmt(q.unit) + fee + " · day " + fmt(q.days);
      row.append(element("strong", code), element("span", detail), element("b", fmt(count * q.unit + q.fixed)));
      byId(id).append(row);
    }
  }
  function check() {
    show("situation", descriptions[example]);
    byId("audit").replaceChildren();
    byId("split").replaceChildren();
    byId("apply").hidden = true;
    byId("json").value = "";
    recommendation = null;
    let data, answer;
    try {
      data = dcOrderData(raw);
      answer = dcOrder(data);
    } catch (err) {
      status("Check inputs", "Figures needed", err.message, true);
      show("proposalTitle", "Awaiting figures");
      show("bestTitle", "Awaiting figures");
      return;
    }
    byId("json").value = JSON.stringify(data, null, 2);
    const {proposed:prior, one_optimum:best, excess_cost_if_feasible:gap} = answer;
    if (!prior) {
      show("proposalTitle", "No proposal entered");
      byId("audit").append(element("p", "Enter proposed units to compare an existing plan."));
    } else if (!prior.feasible) {
      show("proposalTitle", "Outside the limits");
      const list = element("ul");
      for (const issue of prior.violations) list.append(element("li", violation(issue)));
      byId("audit").append(list);
    } else {
      show("proposalTitle", fmt(prior.delivered_cost) + " total");
      describe("audit", prior, data);
    }
    if (!best) {
      const available = Object.values(data.quotes).filter(q => q.days <= data.deadline);
      const capacity = available.reduce((a, q) => a + q.capacity, 0);
      const reason = !available.length ? "Every offer arrives after the deadline." :
        capacity < data.quantity ? "Only " + fmt(capacity) + " of " + fmt(data.quantity) + " units can arrive by the deadline." :
        "The allowed quantity ranges cannot supply this exact number of units on time.";
      status("No feasible order", "No combination fits", reason, true);
      show("bestTitle", "No feasible order");
      byId("split").append(element("p", reason));
      return;
    }
    recommendation = best.allocation;
    const cost = fmt(best.delivered_cost);
    const parts = Object.entries(recommendation).map(([k, n]) => fmt(n) + " from " + k);
    const allocation = new Intl.ListFormat("en", {type:"conjunction"}).format(parts);
    show("bestTitle", cost + " total");
    describe("split", best, data);
    if (!prior) status("Feasible order", cost + " total", "An order of " + allocation + " meets the quantity and deadline.");
    else if (!prior.feasible) status("Proposal outside limits", "Revise the order",
      violation(prior.violations[0]) + ". A feasible order costs " + cost + ".", true);
    else if (gap > 0) status("Lower cost available", fmt(gap) + " less",
      "The proposal costs " + fmt(prior.delivered_cost) + ". An order of " + allocation + " costs " + cost + " and meets the deadline.");
    else status("Feasible proposal", "Already at minimum", "No eligible combination costs less than " + cost + ". Other orders may tie.");
    byId("apply").hidden = gap === 0;
  }
  function edit(input, set) {
    input.oninput = () => {
      remember(input.id);
      set(input.value);
      example = "edited";
      check();
    };
    input.onblur = () => { changedField = ""; };
  }
  function render() {
    changedField = "";
    for (const key of ["quantity", "deadline"]) {
      const input = byId(key);
      input.value = raw[key];
      edit(input, v => { raw[key] = v; });
    }
    const container = byId("offers");
    const codes = Object.keys(raw.quotes).sort();
    container.replaceChildren();
    for (const code of codes) {
      const row = element("div", undefined, "quote");
      row.append(element("span", code, "code"));
      for (const [key, title] of Object.entries(fields)) {
        const label = element("label", title);
        const planned = key === "proposed";
        const input = element("input", undefined, planned ? "planned" : "");
        input.id = key + code;
        input.inputMode = "numeric";
        input.autocomplete = "off";
        input.setAttribute("aria-label", code + " " + title.toLowerCase());
        input.value = planned ? raw.proposal[code] ?? "" : raw.quotes[code][key];
        edit(input, value => {
          if (planned) raw.proposal[code] = value;
          else raw.quotes[code][key] = value;
        });
        label.append(input);
        row.append(label);
      }
      const remove = element("button", "Remove", "quiet");
      remove.setAttribute("aria-label", "Remove " + code);
      remove.disabled = codes.length === 1;
      remove.onclick = () => {
        remember();
        delete raw.quotes[code];
        delete raw.proposal[code];
        example = "edited";
        render();
        byId("add").focus();
      };
      row.append(remove);
      container.append(row);
    }
    byId("add").disabled = codes.length === ids.length;
    byId("undo").disabled = !history.length;
    check();
  }
  function load(key) {
    if (raw) remember();
    raw = key === "fresh" ? {quantity:"", deadline:"", quotes:{A:blank(), B:blank()}, proposal:{}} : clone(examples[key]);
    example = key;
    render();
  }
  for (const key of ["studio", "labels", "fresh"]) byId(key).onclick = () => load(key);
  byId("undo").onclick = () => {
    if (!history.length) return;
    ({raw, example} = history.pop());
    render();
  };
  byId("add").onclick = () => {
    const code = Array.from(ids).find(k => !Object.hasOwn(raw.quotes, k));
    if (!code) return;
    remember();
    raw.quotes[code] = blank();
    example = "edited";
    render();
    byId("capacity" + code).focus();
  };
  byId("apply").onclick = () => {
    if (!recommendation) return;
    remember();
    raw.proposal = clone(recommendation);
    example = "edited";
    render();
    byId("undo").focus();
  };
  byId("select").onclick = () => {
    byId("json").focus();
    byId("json").select();
  };
  load("studio");
})();
