"use strict";
const el = id => document.getElementById(id);
const controls = [...document.querySelectorAll("[data-action]")];
const icons = {
  refresh: "M20 11a8 8 0 1 0-2 6M20 4v7h-7",
  backup: "M4 4h16v5H4zM5 9v11h14V9M10 13h4",
  restore: "M4 4v6h6M4 10a8.5 8.5 0 1 1 1 7M12 7v5l3 2",
  database: "M3 6a9 3.5 0 1 0 18 0a9 3.5 0 1 0-18 0v12c0 4.7 18 4.7 18 0V6M3 12c0 4.7 18 4.7 18 0",
  copy: "M9 8h11v13H9zM5 16H3V3h11v2",
  delete: "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7",
  edit: "m4 16-1 5 5-1L21 7l-4-4L4 16ZM14 6l4 4",
  table: "M3 4h18v8M3 4v16h9M3 9h18M9 9v11m6-5 6 6m0-6-6 6",
  drop: "M3 6a9 3.5 0 1 0 18 0a9 3.5 0 1 0-18 0v12q0 3 9 3M3 12q0 3 9 3M21 6v5m-6 4 6 6m0-6-6 6",
  shield: "m12 2 8 3v6q0 7-8 11-8-4-8-11V5zM8 12l3 3 5-6",
  check: "m5 12 4.5 4.5L19 7", alert: "M12 3 2 21h20L12 3ZM12 10v4m0 3v.2",
  arrow: "m9 6 6 6-6 6", play: "M6 4v16l13-8z", download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  const path = document.createElementNS(svg.namespaceURI,"path");
  path.setAttribute("d",icons[name]);
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(n => n.prepend(icon(n.dataset.icon)));
document.querySelectorAll("#faults button").forEach(n => n.append(icon("arrow")));

const actions = {
  backup: "Full backup", restore: "Restore copy", delete: "Delete record", update: "Change order total",
  table: "Drop table", database: "Drop database", pitr: "Run PITR demo", status: "Refresh"
};
const titles = {recovery:"Database recovery", pitr:"Point-in-time recovery", activity:"Activity & performance"};
const format = value => Number(value).toLocaleString("en-US");
const size = bytes => (Number(bytes) / 1048576).toFixed(2) + " MiB";
const duration = ms => format(ms) + " ms";
const rows = db => Object.values(db.tables).reduce((sum,t)=>sum+t.rows,0);
let state, busy, error, page;
const promptBox = el("prompt");

function dialog(title, detail, sql, action) {
  el("question").textContent = title;
  el("detail").textContent = detail;
  el("sql").textContent = sql;
  el("yes").hidden = !action;
  el("cancel").textContent = action ? "Cancel" : "Close";
  el("yes").textContent = actions[action] || "";
  el("yes").className = ["restore","pitr"].includes(action) ? "primary" : "danger";
  promptBox.returnValue = "";
  promptBox.onclose = () => {
    if (action && promptBox.returnValue === "yes") run(action);
  };
  promptBox.showModal();
}
function ask(action) {
  if (["status","backup"].includes(action)) return run(action);
  const commands = {
    delete: "DELETE FROM order_details WHERE detail_id = 1;",
    update: "UPDATE orders SET total_amount = total_amount + 1 WHERE order_id = 1;",
    table: "DROP TABLE order_details;", database: "DROP DATABASE " + state.target + ";",
    restore: "Backup file\n" + state.snapshot,
    pitr: "Book #1\n1. Add 5 units\n2. Set stock to 0\n3. Restore and replay only step 1"
  };
  const description = action === "pitr" ? "Run two updates on a separate temporary copy and recover the first change." :
    (action === "restore" ? "Replace all data in " : "This changes only ") + state.target +
    ". The source database stays unchanged.";
  dialog(actions[action] + "?",description,commands[action],action);
}
function cell(tr, label, value, cls="") {
  const td = tr.insertCell();
  td.dataset.label = label;
  td.className = cls;
  if (value instanceof Node) td.append(value);
  else td.textContent = value;
  return td;
}
function badge(text, kind) {
  const span = document.createElement("span");
  span.className = kind;
  if (kind) span.append(icon(kind === "good" ? "check" : "alert"));
  span.append(text);
  return span;
}
function verification(s) {
  const list = el("tables");
  list.replaceChildren();
  const pending = !s.incident && !Object.keys(s.copy.tables).length;
  let matches = 0;
  for (const [name, base] of Object.entries(s.base.tables)) {
    const copy = s.copy.tables[name];
    const tr = list.insertRow();
    const same = copy && copy.sha === base.sha && copy.ddl === base.ddl && copy.rows === base.rows;
    if (same) matches++;
    else if (!pending) tr.className = "changed";
    const link = document.createElement("button");
    link.className = "plain";
    link.textContent = name;
    link.onclick = () => dialog(name,"SHA-256 of ordered rows and the MySQL table definition.",
      "SOURCE\n" + base.sha + "\n\n" + base.ddl + "\n\nTEST COPY\n" +
      (copy ? copy.sha + "\n\n" + copy.ddl : "Unavailable"));
    cell(tr,"Table",link);
    cell(tr,"Source rows",format(base.rows),"num");
    cell(tr,"Copy rows",copy ? format(copy.rows) : "—","num" + (!pending && copy?.rows !== base.rows ? " bad" : ""));
    for (const [key,label] of [["sha","SHA-256"],["ddl","Definition"]]) {
      const mark = pending ? "—" : !copy ? badge("Missing","bad") :
        copy[key] === base[key] ? badge("Match","good") : badge("Different","bad");
      cell(tr,label,mark);
    }
  }
  el("count").textContent = pending ? "No copy yet" : matches + " of 5 tables match";
  el("count").className = "tag " + (pending ? "" : s.match ? "good" : "bad");
  const checks = el("checks");
  checks.replaceChildren();
  if (s.copy.checks) {
    const [wrong, orphans] = s.copy.checks;
    checks.append(badge(wrong+" incorrect order total"+(wrong===1?"":"s"),wrong?"bad":"good"),
      badge(orphans+" orphan details",orphans?"bad":"good"));
  } else checks.textContent = pending ? "Restore a copy to compare data and table definitions." :
    "Integrity checks paused until all five tables are restored.";
}
function activity(s) {
  const list = el("runs");
  list.replaceChildren();
  el("runsTotal").textContent = format(s.history.length) + " operations";
  el("empty").hidden = !!s.history.length;
  for (const r of [...s.history].reverse()) {
    const tr = list.insertRow();
    cell(tr,"Time (UTC)",r.utc.slice(0,19).replace("T"," "));
    cell(tr,"Operation",actions[r.action] || r.action);
    cell(tr,"Duration",duration(r.ms));
    cell(tr,"Dump size",Number(r.bytes) ? format(r.bytes)+" B" : "—");
    cell(tr,"Result",badge(r.status,r.status==="completed" ? "good" : "bad"));
  }
  const means = ["backup","restore"].map(action => {
    const runs = s.history.filter(r => r.status === "completed" && r.action === action);
    return {action,n:runs.length,mean:runs.reduce((v,r)=>v+Number(r.ms),0)/(runs.length||1)};
  });
  el("chart").replaceChildren();
  for (const m of means) {
    const track = document.createElement("div");
    const bar = document.createElement("i");
    bar.className = m.action;
    bar.style.width = 100*m.mean/Math.max(1,...means.map(r=>r.mean))+"%";
    track.append(bar);
    const label = document.createElement("b");
    label.textContent = actions[m.action] + " (" + m.n + ")";
    el("chart").append(label, track, m.n ? duration(m.mean.toFixed(2)) : "No runs");
  }
}
function timeline(p) {
  el("replayState").textContent = p ? "Replay verified" : "Awaiting replay";
  el("replayState").className = "tag" + (p ? " good" : "");
  el("timeline").replaceChildren();
  const steps = {original:"At backup", valid:"After delivery", damaged:"Bad update", full:"Full restore", recovered:"After replay"};
  for (const [key,label] of Object.entries(steps)) {
    const li = document.createElement("li");
    const count = document.createElement("strong");
    count.textContent = p ? p[key] + " units" : "—";
    li.append(label,count);
    el("timeline").append(li);
  }
  el("positions").textContent = p ? p.log+"   /   Start "+p.start+"   /   Stop before "+p.stop+
    "   /   Replay "+duration(p.replay_ms) : "";
  el("range").textContent = !p ? "The demo uses a separate temporary schema. Your test copy stays unchanged." :
    "Replay started at position " + p.start + " and stopped before " +
    p.stop + ". This excluded the incorrect transaction ending at " + p.end +
    ". All five tables match the state immediately after the delivery.";
}
function render(s) {
  el("version").textContent = "MySQL " + s.version;
  el("version").className = "connected";
  el("source").textContent = s.source + " · Read only";
  el("total").textContent = format(rows(s.base)) + " rows";
  const backup = s.history.findLast(r => r.file === s.snapshot && r.action === "backup");
  el("fileSize").textContent = backup ? size(backup.bytes) : "Not created";
  el("filename").textContent = s.snapshot || "No backup in this session";
  el("target").textContent = s.target;
  el("health").textContent = s.match ? "Verified" : s.incident ? "Damaged" : "Not restored";
  el("health").className = s.match ? "good" : s.incident ? "bad" : "";
  el("tip").textContent = s.match ? "Choose one operation on the test copy." : "Restore a verified copy to enable simulations.";
  verification(s);
  activity(s);
  timeline(s.pitr);
}
function hint(s) {
  if (page === "activity") return "Recorded operations across sessions on this machine.";
  if (page === "pitr") return !s.private ? "Start Demo.bat to enable isolated binary log replay." :
    !s.ready ? "Create a full backup in the recovery lab first." :
    s.pitr ? "The delivery was recovered and the bad update was excluded." : "Recover a valid change made after a full backup.";
  if (!s.ready) return "Create a full backup to start the recovery exercise.";
  if (s.match) return "All " + format(rows(s.copy)) + " rows and five table definitions match the source.";
  if (s.incident === "update") return "Order #1 changed from " + format(s.base.example.order_total) + " to " +
    format(s.copy.example.order_total) + ". The row count stayed the same.";
  if (s.incident === "delete") return "Order detail #1 is missing. The copy now has "+format(rows(s.copy))+" rows.";
  if (s.incident === "table") return "The order_details table is missing. Restore the copy to recover 40,000 rows.";
  if (s.incident === "database") return "The test database was dropped. Restore the backup to recreate all five tables.";
  return "Restore the backup into a separate test database.";
}
function ui() {
  page = Object.hasOwn(titles,location.hash.slice(1)) ? location.hash.slice(1) : "recovery";
  for (const [id,title] of Object.entries(titles)) {
    el(id).hidden = id !== page;
    document.querySelector('nav a[href="#'+id+'"]').setAttribute("aria-current",id===page?"page":"false");
    if (id===page) el("title").textContent = title;
  }
  el("message").textContent = busy ? (busy==="status"?"Checking database integrity…":actions[busy]+" in progress…") :
    error || (state && hint(state)) || "Connecting…";
  el("message").className = error ? "bad" : busy ? "busy" : "";
  for (const b of controls) {
    const a = b.dataset.action;
    b.hidden = a==="pitr" ? page!=="pitr" : a!=="status" && page!=="recovery";
    b.disabled = !!busy || (a==="status" ? false : a==="backup" ? !state :
      a==="restore" ? !state?.ready : a==="pitr" ? !state?.ready || !state.private : !state?.match);
    if (["restore","backup"].includes(a)) b.classList.toggle("primary",a===(state?.ready?"restore":"backup"));
  }
  el("export").hidden = page!=="activity" || !state?.history.length;
}
let reconnectTimer;
async function run(action, retries = 6) {
  if (busy) return;
  clearTimeout(reconnectTimer);
  busy = action;
  error = "";
  ui();
  let response;
  try {
    response = await fetch("/api/"+action,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({confirm:state?.target})});
    if (!response.headers.get("Content-Type")?.includes("application/json")) throw Error("Invalid server response.");
    const result = await response.json();
    if (!response.ok) throw Error(result.error || "Operation failed.");
    render(result);
    state = result;
  } catch (e) {
    state = null;
    if (!response) {
      error = "Connection lost. Start Demo.bat if the lab stopped. " +
        (retries ? "Reconnecting…" : "Select Refresh to reconnect.");
      // A request may have finished before the connection failed. Never repeat a write.
      if (retries) reconnectTimer = setTimeout(() => run("status", retries - 1), 4000);
    } else {
      error = e.message + " Refresh to retry. Previous readings may be stale.";
    }
    el("version").className = "";
    el("version").textContent = "Check connection";
    el("health").textContent = "Unavailable";
    el("health").className = "bad";
  } finally {
    busy = null;
    ui();
  }
}
controls.forEach(b=>b.onclick=()=>ask(b.dataset.action));
window.addEventListener("hashchange",()=>{ui(); window.scrollTo(0,0);});
run("status");
