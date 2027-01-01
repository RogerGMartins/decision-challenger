"use strict";

// Restrict to small integers so every intermediate is exact in a JavaScript Number.
function dcSheetInteger(value, field, min, max) {
  const s = String(value).trim();
  const number = Number(s);
  if (!/^-?[0-9]+$/.test(s) || !Number.isSafeInteger(number) || number < min || number > max) {
    throw new Error(field + " must be a whole number from " + min + " to " + max + ".");
  }
  return number;
}
function dcSheet(data) {
  if (!["cost", "gain"].includes(data.mode) || !Array.isArray(data.rows) || data.rows.length !== 3) {
    throw new Error("Use three comparable offers with a single objective.");
  }
  const cost = data.mode === "cost";
  const periods = cost ? dcSheetInteger(data.periods, "Periods", 1, 10000) : 1;
  const fields = cost ? ["Setup", "Per period", "Exit"] : ["Immediate", "Follow-on", "Burden"];
  const names = new Set();
  const rows = data.rows.map((row, i) => {
    const id = "ABC"[i];
    if (typeof row.name !== "string" || !row.name.trim() || row.name.length > 65 ||
        /[\x00-\x1f\x7f]/.test(row.name)) throw new Error("Enter a short name for " + id + ".");
    const name = row.name.trim();
    const key = name.normalize("NFKC").toLowerCase();
    if (names.has(key)) throw new Error("Give the options different names.");
    names.add(key);
    const [a,b,c] = ["a","b","c"].map((k,j) =>
      dcSheetInteger(row[k], id + " · " + fields[j], 0, 999999999));
    const total = cost ? a + periods*b + c : a + b - c;
    const expression = cost ? a+" + "+periods+" × "+b+" + "+c : a+" + "+b+" − "+c;
    const claimed = String(row.reported ?? "").trim();
    const reported = claimed ? dcSheetInteger(claimed, id+" · Reported", -100000000000000, 100000000000000) : null;
    return {id, name, expression, total, reported, mismatch: reported !== null && reported !== total};
  });
  const ranked = [...rows].sort((x,y) => cost ? x.total-y.total : y.total-x.total);
  const best = ranked.filter(row => row.total === ranked[0].total);
  const mismatches = rows.filter(row => row.mismatch);
  const checked = rows.filter(row => row.reported !== null).length;
  // A swap can leave one figure unchanged, especially when two amounts coincide.
  const moved = checked === rows.length && mismatches.length > 0 &&
    rows.map(row => row.reported).sort().join(",") === rows.map(row => row.total).sort().join(",");
  const gap = Math.abs(ranked[0].total-ranked[1].total);
  const objective = cost ? "Minimize total cost over " + periods + " periods." :
    "Maximize immediate plus follow-on points less burden.";
  const explanation = [objective, "Recalculated from supplied inputs. Verify the source figures.",
    ...rows.map(r => r.id + ". " + r.name + " — " + r.expression + " = " + r.total)];
  if (mismatches.length) explanation.push("Reported figures differed on " +
    mismatches.map(r => r.id).join(", ") + ". Resolve those discrepancies before acting.");
  return {rows, winners:best.map(row => row.id), gap, checked, moved, issues:mismatches.length,
    explanation: explanation.join("\n")};
}
if (typeof module !== "undefined" && module.exports) module.exports = {dcSheet};
