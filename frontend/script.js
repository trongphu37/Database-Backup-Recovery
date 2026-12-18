const el = id => document.getElementById(id);
const buttons = document.querySelectorAll("button");
let state;
function row(parent, values) {
  const tr = el(parent).insertRow();
  for (const value of values) {
    const td = tr.insertCell();
    td.textContent = value;
    if (value === "Match") td.className = "good";
    if (["Different", "Missing", "failed"].includes(value)) td.className = "bad";
  }
}
function render(s) {
  el("version").textContent = "MySQL " + s.version;
  el("target").textContent = s.target;
  const tables = Object.entries(s.base.tables);
  el("total").textContent = tables.reduce((n,[,v]) => n + v.rows,0).toLocaleString("en-US") + " rows";
  el("health").textContent = s.match ? "Verified • 5 of 5 tables" : "Unverified copy";
  el("health").className = s.match ? "good" : "bad";
  el("tables").replaceChildren();
  for (const [name,base] of tables) {
    const copy = s.copy.tables[name];
    const compare = key => !copy ? "Missing" : base[key] === copy[key] ? "Match" : "Different";
    row("tables",[name,base.rows,copy?.rows ?? "Missing",compare("sha"),compare("ddl")]);
  }
  el("checks").textContent = s.copy.checks ?
    "Incorrect order totals: " + s.copy.checks[0] + "  •  Orphan details: " + s.copy.checks[1] :
    "Integrity checks require all five tables.";
  el("runs").replaceChildren();
  el("export").hidden = !s.history.length;
  for (const r of [...s.history].reverse()) {
    row("runs",[r.utc.slice(0,19).replace("T"," "),r.action,r.ms,r.bytes,r.status]);
  }
  el("chart").replaceChildren();
  const means = ["backup","restore"].map(action => {
    const runs = s.history.filter(r => r.status === "completed" && r.action === action);
    return {action,n:runs.length,mean:runs.reduce((v,r)=>v+Number(r.ms),0)/(runs.length||1)};
  });
  for (const m of means) {
    const bar = document.createElement("i");
    bar.className = m.action;
    bar.style.width = 100*m.mean/Math.max(1,...means.map(r=>r.mean))+"%";
    el("chart").append(m.action+" ("+m.n+")   "+(m.n ? m.mean.toFixed(2)+" ms" : "No runs"),bar);
  }
}
async function run(action) {
  const target = state?.target;
  if (!["status","backup"].includes(action) &&
      !confirm((action==="restore" ? "Replace this entire test copy from the latest session backup" :
        "Apply "+action+" to this test copy")+"?\n"+target)) return;
  buttons.forEach(b=>b.disabled=true);
  el("message").textContent = "Working…";
  try {
    const response = await fetch("/api/"+action,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({confirm:target})});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || "Operation failed");
    state = result;
    render(state);
    el("message").textContent = !state.ready ? "Take a full backup to begin." :
      state.match ? "Copy verified against the source." : "Restore the test copy to verify all records.";
  } catch(e) {
    state = null;
    el("message").textContent = e.message+" Refresh before continuing. Previous readings may be stale.";
    el("health").textContent = "Unavailable";
  }
  buttons.forEach(b=>{
    const a = b.dataset.action;
    b.disabled = a==="status" ? false : a==="backup" ? !state : a==="restore" ? !state?.ready : !state?.match;
  });
}
buttons.forEach(b=>b.onclick=()=>run(b.dataset.action));
run("status");
