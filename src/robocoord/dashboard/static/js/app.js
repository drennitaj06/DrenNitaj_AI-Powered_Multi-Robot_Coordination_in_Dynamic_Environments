// Dashboard controller: configuration, polling (deltas only), KPIs, robots, charts, log, runs, results.
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = v => (v == null ? null : `${(v * 100).toFixed(1)}%`);
const fx = (v, d = 1) => (v == null ? null : Number(v).toFixed(d));
const LEARNED = ["madql", "mappo", "ippo"];
const PLANNER = { astar: "A*", rrtstar: "RRT*" };

const S = {
  opts: null, q: { epoch: -1, sinceEvent: 0, sinceSeries: 0, mapkey: "" },
  series: [], events: [], rows: null, last: null, filter: "all", failures: 0,
  lastCharts: 0, tab: "sim", runsSeen: -1, results: null, src: "live", seeking: false,
};
const map = new MapRenderer($("map"), $("hover"), id => { renderSelection(); renderRobots(S.last); });

function banner(msg, kind = "err") { const b = $("banner"); if (msg) { b.textContent = msg; b.className = `banner ${kind === "info" ? "info" : ""}`; } else b.className = "banner hidden"; }
function option(sel, value, label, disabled = false, title = "") { const o = document.createElement("option"); o.value = value; o.textContent = label; o.disabled = disabled; if (title) o.title = title; sel.appendChild(o); return o; }
async function act(fn) { try { banner(null); await fn(); } catch (e) { banner(e.message); } }

// ================================================================== configuration
async function init() {
  renderLegend(); bindUI();
  try { S.opts = await API.options(); } catch (e) { banner(`Dashboard server not reachable: ${e.message}`); setConn(false); poll(); return; }
  const o = S.opts, groups = {};
  for (const sc of o.scenarios) {
    const g = groups[sc.group] || (groups[sc.group] = Object.assign(document.createElement("optgroup"), { label: sc.group }));
    const el = option(g, sc.value, sc.available === false ? `${sc.label} — unavailable` : sc.label, sc.available === false, sc.reason || sc.note);
    el.dataset.seed = sc.seed ?? "";
  }
  Object.values(groups).forEach(g => $("sel-scenario").appendChild(g));
  for (const [k, v] of Object.entries(o.planners)) option($("sel-planner"), k, v);
  for (const [k, v] of Object.entries(o.allocators)) option($("sel-allocator"), k, v);
  for (const [k, v] of Object.entries(o.controllers)) {
    const avail = !LEARNED.includes(k) || Object.values(o.policies[k]).some(p => p.available);
    const why = LEARNED.includes(k) ? Object.values(o.policies[k]).find(p => !p.available)?.reason : "";
    option($("sel-controller"), k, avail ? v : `${v} — unavailable`, !avail, avail ? "" : why);
  }
  $("sel-scenario").value = "level:full";
  $("rules").textContent = `${o.rules.resolver} ${o.rules.change}`;
  const tb = Object.entries(o.test_blocks).map(([k, [a, b]]) => `${k} ${a}–${b}`).join(", ");
  $("seed-note").textContent = `Held-out test seeds are refused (${tb}).`;
  showScenario(); onController(); renderTraces(o.traces);
  poll();
}

function scenarioEntry() { return S.opts?.scenarios.find(s => s.value === $("sel-scenario").value); }
function showScenario() {
  const sc = scenarioEntry(); if (!sc) return;
  $("scen-note").textContent = sc.note || "";
  const i = sc.info || {};
  const rows = [["Map", i.width ? `${i.width} × ${i.height} (${i.free_cells} free)` : null], ["Robots", i.robots], ["Scheduled tasks", i.scheduled_tasks],
    ["Task arrivals", i.arrivals], ["Moving obstacles", i.dynamic_obstacles != null ? `${i.dynamic_obstacles}${i.obstacle_models?.length ? ` (${i.obstacle_models.join(", ")})` : ""}` : null],
    ["Map events", i.map_events], ["Priority levels", i.priorities], ["Horizon", i.max_steps]];
  $("scen-info").innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v == null ? "—" : esc(v)}</dd>`).join("") +
    `<dt></dt><dd class="note">${sc.value.startsWith("level:") ? "generated per seed; shown for seed 10020" : "read at seed 10020"}</dd>`;
}

function onController() {
  const c = $("sel-controller").value, learned = LEARNED.includes(c), sel = $("sel-policy");
  sel.innerHTML = ""; $("lbl-policy").classList.toggle("hidden", !learned);
  if (learned) for (const [seed, p] of Object.entries(S.opts.policies[c])) option(sel, seed, p.available ? `Seed ${seed}` : `Seed ${seed} — unavailable`, !p.available, p.reason || "");
  if (learned) { const first = [...sel.options].find(x => !x.disabled); if (first) sel.value = first.value; }
  $("policy-note").textContent = learned ? "Median policies (MADQL seed 2, MAPPO seed 3, IPPO seed 3) are committed in models/; other seeds need the local training results." : "";
  const rsd = $("tg-rsd"); rsd.disabled = !learned; if (!learned) rsd.checked = false;
  $("rsd-note").textContent = learned ? "Execution Supervisor R+S (frozen Stage 3a parameters) + deadlock resolver."
    : "Applies to learned controllers only (the evaluation's rule)." + (c === "baseline" ? " The baseline already runs with its deadlock resolver." : "");
}

function currentConfig() {
  return { scenario: $("sel-scenario").value, seed: +$("inp-seed").value, planner: $("sel-planner").value,
    allocator: $("sel-allocator").value, controller: $("sel-controller").value, policy_seed: +($("sel-policy").value || 1),
    supervisor: $("tg-rsd").checked, shield: $("tg-shield").checked, record: $("tg-record").checked };
}

function renderTraces(traces) {
  const sel = $("sel-trace"); sel.innerHTML = "";
  if (!traces.length) option(sel, "", "No traces in results/dashboard/traces or results/scratch", true);
  for (const t of traces) option(sel, t.path, `${t.modified}  ${t.path.split("/").slice(-1)[0]}  (${(t.size / 1024).toFixed(0)} kB)`, false, t.path);
}

function bindUI() {
  document.querySelectorAll(".tab").forEach(b => b.onclick = () => showTab(b.dataset.tab));
  document.querySelectorAll("#src-seg button").forEach(b => b.onclick = async () => {
    S.src = b.dataset.src; document.querySelectorAll("#src-seg button").forEach(x => x.classList.toggle("on", x === b));
    $("cfg-live").classList.toggle("hidden", S.src !== "live"); $("cfg-replay").classList.toggle("hidden", S.src !== "replay");
    if (S.src === "replay" && S.opts) { try { renderTraces((await API.options()).traces); } catch (_) { /* keep the old list */ } }
  });
  $("sel-scenario").onchange = () => { const s = $("sel-scenario").selectedOptions[0]?.dataset.seed; if (s) $("inp-seed").value = s; showScenario(); };
  $("sel-controller").onchange = onController;
  $("sel-trace").onchange = () => { $("inp-trace").value = $("sel-trace").value; };
  $("btn-load").onclick = () => act(async () => {
    const b = $("btn-load"); b.disabled = true; b.textContent = "Building the system…";
    try { await API.load(currentConfig()); localReset(); } finally { b.disabled = false; b.textContent = "Apply and start from t = 0"; }
  });
  $("btn-replay").onclick = () => act(async () => { const p = $("inp-trace").value.trim(); if (!p) throw new Error("choose or type a trace path"); await API.replay(p); localReset(); });
  $("btn-play").onclick = () => act(() => API.control("play"));
  $("btn-pause").onclick = () => act(() => API.control("pause"));
  $("btn-step").onclick = () => act(() => API.control("step"));
  $("btn-back").onclick = () => act(() => API.control("back"));
  $("btn-reset").onclick = () => act(async () => { await API.control("reset"); });
  const speedVal = () => { const v = +$("rng-speed").value; return v > 30 ? 0 : v <= 20 ? v : (v - 20) * 10 + 20; };
  $("rng-speed").oninput = () => { const v = speedVal(); $("speed-val").textContent = v ? `${v} steps/s` : "max"; };
  $("rng-speed").onchange = () => act(() => API.control("speed", speedVal()));
  $("rng-seek").oninput = () => { S.seeking = true; $("tl-left").textContent = `index ${$("rng-seek").value}`; };
  $("rng-seek").onchange = () => act(async () => { await API.control("seek", +$("rng-seek").value); S.seeking = false; });
  $("btn-fit").onclick = () => map.fit();
  // button state follows the renderer's layer state (one source of the defaults)
  document.querySelectorAll("#layers [data-layer]").forEach(b => b.classList.toggle("on", !!map.layers[b.dataset.layer]));
  document.querySelectorAll("#layers [data-layer]").forEach(b => b.onclick = () => { const k = b.dataset.layer; map.layers[k] = !map.layers[k]; b.classList.toggle("on", map.layers[k]); map.draw(); });
  $("btn-unselect").onclick = () => { map.selected = null; map.draw(); renderSelection(); renderRobots(S.last); };
  $("btn-export").onclick = () => act(async () => { const r = await API.exportRuns(); banner(`Saved ${r.file}`, "info"); });
  const f = $("filters");
  for (const [k, l] of [["all", "All"], ["task", "Tasks"], ["plan", "Planning"], ["conflict", "Conflicts"], ["layers", "Supervisor/Shield"], ["resolver", "Resolver/Recovery"], ["map", "Map"]]) {
    const b = document.createElement("button"); b.textContent = l; b.className = k === "all" ? "on" : "";
    b.onclick = () => { S.filter = k; [...f.children].forEach(x => x.classList.toggle("on", x === b)); renderLog(true); }; f.appendChild(b);
  }
  document.addEventListener("keydown", e => {
    if (["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName) || S.tab !== "sim") return;
    if (e.key === " ") { e.preventDefault(); act(() => API.control(S.last?.running ? "pause" : "play")); }
    else if (e.key === "ArrowRight") act(() => API.control("step"));
    else if (e.key === "ArrowLeft" && S.last?.mode === "replay") act(() => API.control("back"));
    else if (e.key === "f" || e.key === "F") map.fit();
    else if (e.key === "r" || e.key === "R") act(() => API.control("reset"));
  });
}

function showTab(t) {
  S.tab = t; document.querySelectorAll(".tab").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
  for (const k of ["sim", "runs", "results"]) $(`tab-${k}`).classList.toggle("hidden", k !== t);
  if (t === "runs") loadRuns(); if (t === "results") loadResults(); if (t === "sim") { map.draw(); S.lastCharts = 0; }
}

function localReset() { S.q = { epoch: -1, sinceEvent: 0, sinceSeries: 0, mapkey: "" }; S.series = []; S.events = []; map.reset(); $("log").innerHTML = ""; }

// ================================================================== polling
function setConn(ok) { const c = $("conn"); c.textContent = ok ? "connected" : "disconnected"; c.className = `pill ${ok ? "pill-ok" : "pill-err"}`; }
async function poll() {
  let delay = 120;
  try {
    const st = await API.state(S.q);
    S.failures = 0; setConn(true); ingest(st);
    if (!st.running) delay = 300;
  } catch (e) {
    S.failures++; setConn(false); delay = 1500;
    if (S.failures === 3) banner("Lost the connection to the dashboard server. Is `python -m robocoord dashboard` still running?");
  }
  setTimeout(poll, delay);
}

function ingest(st) {
  S.last = st;
  if (st.error) banner(st.error);
  $("runs-count").textContent = st.runs ?? 0;
  if (S.tab === "runs" && st.runs !== S.runsSeen) loadRuns();
  renderHeader(st);
  if (!st.frame) { $("empty").classList.remove("hidden"); return; }
  $("empty").classList.add("hidden");
  if (st.reset) { S.series = []; S.events = []; }
  S.q.epoch = st.epoch;
  if (st.frame.rows) { S.rows = st.frame.rows; }
  S.q.mapkey = st.frame.mapkey;
  if (st.series.length) { S.series = S.series.slice(0, st.series_from).concat(st.series); S.q.sinceSeries = S.series.length; }
  if (st.events.length) { S.events.push(...st.events); S.q.sinceEvent = S.events[S.events.length - 1].seq; if (S.events.length > 3000) S.events.splice(0, S.events.length - 3000); }
  map.update(st, st.frame.rows || (map.rows ? null : S.rows));
  renderTimeline(st); renderKPIs(st); renderRobots(st); renderSelection(); renderFlash(st);
  if (st.reset || st.events.length) renderLog(st.reset);
  const now = performance.now();
  if (now - S.lastCharts > 250 || !st.running) { S.lastCharts = now; renderCharts(st); }
}

const STATUS = { ready: ["Ready (t = 0)", "pill-idle"], running: ["Running", "pill-run"], paused: ["Paused", "pill-warn"], completed: ["Completed: all delivered", "pill-ok"],
  horizon: ["Horizon reached", "pill-warn"], error: ["Error", "pill-err"], replaying: ["Replaying", "pill-replay"], "replay-paused": ["Replay paused", "pill-warn"], "replay-end": ["End of trace", "pill-ok"] };

function renderHeader(st) {
  const m = $("hdr-mode");
  m.textContent = st.mode === "live" ? "Live engine" : st.mode === "replay" ? "Trace replay" : "none";
  m.className = `pill ${st.mode === "live" ? "pill-run" : st.mode === "replay" ? "pill-replay" : "pill-idle"}`;
  const [label, cls] = STATUS[st.status] || ["—", "pill-idle"];
  $("hdr-status").textContent = label; $("hdr-status").className = `pill ${cls}`;
  $("hdr-step").textContent = st.frame ? `${st.frame.t} / ${st.frame.max_steps}` : "—";
  const c = st.config || {}, chips = [];
  const chip = (k, v, cls = "") => chips.push(`<span class="chip ${cls}"><span class="k">${k}</span><span class="v">${esc(v)}</span></span>`);
  if (st.mode === "live") {
    chip("Scenario", c.scenario); chip("Seed", c.seed); chip("Planner", PLANNER[c.planner] || c.planner); chip("Allocator", c.allocator);
    chip("Controller", c.controller + (c.policy_seed ? ` (seed ${c.policy_seed})` : ""));
    chip("R+S+D", c.rsd ? "on" : "off", c.rsd ? "on" : "off"); chip("Shield", c.shield ? "predictive" : "off", c.shield ? "on" : "off");
    chip("Deadlock resolver", c.deadlock_resolver ? "on" : "off", c.deadlock_resolver ? "on" : "off"); chip("Endpoint recovery", "on", "on");
    if (c.scenario_info) chip("Map", `${c.scenario_info.width}×${c.scenario_info.height}, ${c.scenario_info.robots} robots, horizon ${c.scenario_info.max_steps}`);
    chip("Recording", c.record ? c.record.split(/[\\/]/).slice(-1)[0] : "off", c.record ? "on" : "off");
  } else if (st.mode === "replay") {
    chip("Trace", (c.trace || "").split(/[\\/]/).slice(-1)[0]); chip("Scenario", c.scenario ?? "—"); chip("Seed", c.seed ?? "—");
    chip("Coordinator", c.coordinator ?? "—"); chip("Shield", c.shield ?? "off", c.shield ? "on" : "off");
    chip("Note", "controller and supervisor are not stored in traces");
  }
  $("cfgbar").innerHTML = chips.join("");
  $("btn-back").disabled = st.mode !== "replay";
  $("foot-src").textContent = st.mode === "replay" ? `Replay of ${c.trace}.` : "";
}

function renderTimeline(st) {
  const r = $("rng-seek");
  r.max = st.last_index; r.disabled = st.mode !== "replay";
  if (!S.seeking) r.value = st.cursor;
  $("tl-left").textContent = `t = ${st.frame.t}`;
  $("tl-right").textContent = st.mode === "replay" ? `/ ${S.series[st.last_index]?.t ?? st.last_index} (trace end) · horizon ${st.frame.max_steps}` : `/ ${st.frame.max_steps} (horizon)`;
}

// ================================================================== KPIs
function kpi(k, v, sub = "", cls = "", span = "", title = "") {
  return `<div class="kpi ${cls} ${span}" title="${esc(title)}"><div class="k">${k}</div><div class="v">${v == null ? '<span class="na">not available</span>' : v}</div>${sub ? `<div class="s">${sub}</div>` : ""}</div>`;
}
function renderKPIs(st) {
  const M = st.metrics, r = M.records, e = M.engine, ts = M.trace_summary, f = st.frame, c = st.config || {};
  const live = st.mode === "live";
  $("kpi-source").textContent = live ? "engine + step records" : "trace step records";
  const prog = f.t / f.max_steps, done = ["completed", "horizon", "replay-end"].includes(st.status);
  const released = r.released, delivered = r.delivered, open = r.open, unrel = Math.max(0, r.tasks_known - r.released);
  const completion = live ? e.completion_rate : (released ? delivered / released : null);
  const arrived = r.tasks_known - M.scheduled_tasks;
  const n = M.robots, busy = n - r.idle;
  const kinds = Object.entries(r.by_kind_cum).filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(" · ") || "none";
  const trig = Object.entries(r.by_trigger_cum).filter(([k]) => k !== "T1").sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, v]) => `${k} ${v}`).join(" · ");
  const collisions = live ? e.physical_collisions : ts ? ts.physical_collisions : null;
  const supOn = live ? c.rsd : null, shOn = live ? c.shield : !!c.shield;
  const activity = `<div class="bar">${[["to_dropoff", "#15803d"], ["to_pickup", "#2563eb"], ["idle", "#cbd2db"]].map(([k, col]) => `<i style="width:${100 * r[k] / n}%;background:${col}"></i>`).join("")}</div>`;
  $("kpis").innerHTML = [
    kpi("Horizon progress", `${(100 * prog).toFixed(0)}%`, `t ${f.t} of ${f.max_steps}${done && f.t < f.max_steps ? " · ended early" : ""}`, "", "",
        "Simulation time progress t / horizon. An episode ends earlier when every task is delivered and no arrivals remain."),
    kpi("Simulation step", `${f.t}`, `of ${f.max_steps} (horizon)`),
    kpi("Tasks created", r.tasks_known, `${M.scheduled_tasks} scheduled + ${arrived} arrived`, "", "", "Tasks that exist so far: scheduled in the scenario plus Bernoulli arrivals. Not robot commands."),
    kpi("Delivered (completed)", delivered, `picked ${r.picked}`, delivered ? "good" : ""),
    kpi("Remaining", open + unrel, `open ${open} · not yet released ${unrel}`, "", "", "Open = released and not yet delivered; not yet released = scheduled tasks whose release time has not come."),
    kpi("Released", released, "available for allocation"),
    kpi("Completion", pct(completion), "delivered ÷ released", completion == null ? "" : completion >= .99 ? "good" : (done && completion < .9 ? "warn" : "")),
    kpi("Robots", n, `${busy} busy · ${r.idle} idle`),
    kpi("Robot activity", `${r.to_pickup} · ${r.to_dropoff} · ${r.waiting}`, "to pickup · carrying · waiting" + activity, "", "", "Waiting = busy robots that did not move this step (blocked, yielding or stopped)."),
    kpi("Proposed conflicts", r.conflicts_cum, kinds, r.conflicts_cum ? "warn" : "good", "", "Conflicts in the joint proposal reaching the arbiter; every one is cancelled before motion."),
    kpi("Physical collisions", collisions, live ? "after arbitration (G1)" : (ts ? "trace summary" : "in the trace summary at the end"), collisions === 0 ? "good" : collisions ? "bad" : "", "",
        "The engine checks the physical invariant every step and aborts on any violation."),
    kpi("Planner calls", r.planner_calls_cum, live && e.planner_calls !== r.planner_calls_cum ? `engine: ${e.planner_calls}` : "A* / RRT* queries"),
    kpi("Replans", r.replans_cum, trig || "triggers T2–T8", "", "", "Planner calls with a trigger other than T1 (a new goal from the allocation)."),
    kpi("Map events", r.map_events_cum, `cells blocked or reopened · ${f.obstacles.length} moving obstacles`, "", "", "Dynamic map changes (block / unblock). Moving obstacles move every step and are not counted as events."),
    kpi("Supervisor", supOn === false ? "off" : r.supervisor_cum, supOn === false ? "R+S+D not configured" : "actions changed by R+S", supOn && r.supervisor_cum ? "warn" : ""),
    kpi("Shield", live && !shOn ? "off" : r.shield_cum, live && !shOn ? "not configured" : "moves replaced by stay", shOn && r.shield_cum ? "warn" : ""),
    kpi("Steps per second", M.rate.compute_steps_per_s ?? (live ? "—" : null), live ? (M.rate.achieved_steps_per_s != null ? `achieved ${M.rate.achieved_steps_per_s}/s · ${M.rate.mean_step_ms} ms/step` : `${M.rate.mean_step_ms ?? "—"} ms per step (engine + frame)`) : "not measured in replay", "", "",
        "Compute rate of the dashboard session over the last 20 steps (engine step + frame building). Achieved = steps actually run per second while playing (limited by the speed setting)."),
    kpi("Resolver / recovery", `${r.deadlock_cum} · ${r.endpoint_cum}`, "deadlock events · endpoint-recovery events"),
    live ? kpi("Utilisation", pct(e.utilisation), `mean flow time ${fx(e.mean_flow_time) ?? "—"} steps`) : kpi("Steps in trace", st.last_index, M.trace_complete ? "complete episode (summary record present)" : "no summary record: recording stopped mid-episode"),
  ].join("");
}

// ================================================================== robots + selection
function renderRobots(st) {
  if (!st || !st.frame) return;
  const fl = st.flags || {}, rs = st.robot_stats || [], has = (k, i) => (fl[k] || []).includes(i);
  $("robots-table").querySelector("thead").innerHTML = "<tr><th>Robot</th><th>State</th><th>Task</th><th class='num'>Moves</th><th class='num'>Waits</th><th class='num'>Calls</th><th class='num'>Deliv.</th><th>This step</th></tr>";
  $("robots-table").querySelector("tbody").innerHTML = st.frame.robots.map(r => {
    const s = rs[r.id] || {}, wait = has("waiting", r.id);
    const tags = [(fl.conflicts || []).some(c => c.entities.includes(`r${r.id}`)) ? '<span class="flag f-conf">conflict</span>' : "",
      has("supervisor", r.id) ? '<span class="flag f-sup">sup</span>' : "", has("shield", r.id) ? '<span class="flag f-sh">shield</span>' : "",
      has("deadlock", r.id) ? '<span class="flag f-dl">deadlock</span>' : "", has("endpoint", r.id) ? '<span class="flag f-ep">recovery</span>' : "",
      has("deviated", r.id) ? '<span class="flag f-dev">T3</span>' : ""].join("");
    return `<tr data-id="${r.id}" class="${map.selected === r.id ? "sel" : ""}"><td><span class="dot" style="background:${robotColor(r.id)}"></span> R${r.id}</td>
      <td><span class="tag tag-${r.mode}">${MODE_TEXT[r.mode]}</span>${wait ? ' <span class="tag tag-wait">waiting</span>' : ""}</td>
      <td>${r.task ?? "—"}</td><td class="num">${s.moves ?? 0}</td><td class="num">${s.waits ?? 0}</td><td class="num">${s.planner_calls ?? 0}</td><td class="num">${s.deliveries ?? 0}</td><td>${tags}</td></tr>`;
  }).join("");
  $("robots-table").querySelectorAll("tbody tr").forEach(tr => tr.onclick = () => {
    const id = +tr.dataset.id; map.selected = map.selected === id ? null : id; map.draw(); renderSelection(); renderRobots(S.last);
  });
}

function renderSelection() {
  const st = S.last, id = map.selected, panel = $("sel-panel");
  if (id == null || !st?.frame) { panel.classList.add("hidden"); return; }
  const r = st.frame.robots[id]; if (!r) { panel.classList.add("hidden"); return; }
  const s = st.robot_stats?.[id] || {}, task = st.frame.tasks.find(t => t.id === r.task);
  panel.classList.remove("hidden");
  const evs = S.events.filter(e => e.robots.includes(id)).slice(-25).reverse();
  $("sel-body").innerHTML = `<dl>
    <dt>Robot</dt><dd><span class="dot" style="background:${robotColor(id)}"></span> R${id} · ${MODE_TEXT[r.mode]}</dd>
    <dt>Position</dt><dd>(${r.pos[0]}, ${r.pos[1]})</dd>
    <dt>Task</dt><dd>${task ? `#${task.id} · priority ${task.priority} · ${task.status} · pickup (${task.pickup}) → drop-off (${task.dropoff})` : "none"}</dd>
    <dt>Goal</dt><dd>${r.goal ? `(${r.goal[0]}, ${r.goal[1]})` : "—"}</dd>
    <dt>Planned path</dt><dd>${r.path ? `${r.path.length - 1} cells` : st.mode === "replay" ? "not stored in traces" : "none"}</dd>
    <dt>Counters</dt><dd>moves ${s.moves} · waits ${s.waits} · planner calls ${s.planner_calls} · deliveries ${s.deliveries}</dd>
    <dt>Interventions</dt><dd>conflicts ${s.conflicts} · supervisor ${s.supervisor} · shield ${s.shield}</dd></dl>
    <ul class="evs">${evs.map(e => `<li><span class="mono">t${e.t}</span> ${esc(e.text)}</li>`).join("") || "<li>No events yet for this robot.</li>"}</ul>`;
}

function renderFlash(st) {
  const fl = st.flags || {}, items = [];
  if (fl.conflicts?.length) items.push([`${fl.conflicts.length} proposed conflict${fl.conflicts.length > 1 ? "s" : ""} cancelled`, OVL.conflict]);
  if (fl.supervisor?.length) items.push([`supervisor changed ${fl.supervisor.length} action${fl.supervisor.length > 1 ? "s" : ""}`, OVL.supervisor]);
  if (fl.shield?.length) items.push([`shield stopped ${fl.shield.length} move${fl.shield.length > 1 ? "s" : ""}`, OVL.shield]);
  if (fl.map?.length) items.push([`map event: ${fl.map.map(([x, y, k]) => `(${x}, ${y}) ${k === "block" ? "blocked" : "reopened"}`).join(", ")}`, "#0f172a"]);
  if (fl.deadlock?.length) items.push(["deadlock resolver acted", OVL.deadlock]);
  if (fl.endpoint?.length) items.push(["endpoint recovery acted", OVL.endpoint]);
  $("stepflash").innerHTML = items.map(([t, c]) => `<span class="fl" style="color:${c}">t${st.frame.t}: ${esc(t)}</span>`).join("");
}

// ================================================================== log
const LOG_GROUPS = { task: ["task", "deliver", "done", "alloc"], plan: ["plan"], conflict: ["conflict"], layers: ["supervisor", "shield"],
  resolver: ["deadlock", "endpoint"], map: ["map"] };
function renderLog() {
  const items = S.events.filter(e => S.filter === "all" || LOG_GROUPS[S.filter].includes(e.kind)).slice(-300).reverse();
  $("log").innerHTML = items.map(e => `<li><span class="t">t${e.t}</span><span class="k k-${e.kind}"></span><span>${esc(e.text)}</span></li>`).join("")
    || `<li><span></span><span></span><span class="note">No events of this type yet.</span></li>`;
}

// ================================================================== charts
function renderCharts(st) {
  if (S.tab !== "sim") return;
  const h = S.series, xs = h.map(p => p.t), cur = st.mode === "replay" ? st.frame.t : null;
  Charts.line($("ch-tasks"), xs, [
    { label: "Created", color: "#94a3b8", values: h.map(p => p.tasks_known), step: true, dash: [4, 3] },
    { label: "Released", color: "#2563eb", values: h.map(p => p.released), step: true },
    { label: "Delivered", color: "#15803d", values: h.map(p => p.delivered), step: true, fill: "rgba(21,128,61,.08)" },
    { label: "Open", color: "#d97706", values: h.map(p => p.open), step: true }], { cursor: cur });
  Charts.stacked($("ch-activity"), xs, [
    { label: "Carrying", color: "#15803d", values: h.map(p => p.to_dropoff) },
    { label: "To pickup", color: "#2563eb", values: h.map(p => p.to_pickup) },
    { label: "Idle", color: "#cbd2db", values: h.map(p => p.idle) }], { ymax: st.metrics.robots, cursor: cur });
  const kc = { RRv: "#dc2626", RRs: "#f97316", ROv: "#7c3aed", ROs: "#a855f7", INV: "#475467" };
  Charts.line($("ch-conflicts"), xs, Object.keys(kc).map(k => ({ label: k, color: kc[k], values: h.map(p => p.by_kind_cum[k]), step: true })), { cursor: cur });
  Charts.line($("ch-planning"), xs, [
    { label: "Planner calls", color: "#94a3b8", values: h.map(p => p.planner_calls), width: 1.2 },
    { label: "Replans (T2–T8)", color: "#2563eb", values: h.map(p => p.replans), width: 1.4 },
    { label: "Waiting robots", color: "#d97706", values: h.map(p => p.waiting), width: 1.2, dash: [3, 2] }], { cursor: cur });
  Charts.line($("ch-interv"), xs, [
    { label: "Supervisor", color: OVL.supervisor, values: h.map(p => p.supervisor_cum), step: true },
    { label: "Shield", color: OVL.shield, values: h.map(p => p.shield_cum), step: true },
    { label: "Deadlock", color: OVL.deadlock, values: h.map(p => p.deadlock_cum), step: true },
    { label: "Recovery", color: OVL.endpoint, values: h.map(p => p.endpoint_cum), step: true },
    { label: "Map events", color: "#0f172a", values: h.map(p => p.map_events_cum), step: true, dash: [3, 2] }], { cursor: cur });
  const walls = h.map(p => p.wall_ms);
  if (st.mode === "replay") {
    Charts.line($("ch-rate"), [], [], { emptyText: "Wall-clock times are not stored in traces (live only)" });
  } else {
    Charts.line($("ch-rate"), xs.slice(1), [{ label: "ms per step (engine step + frame building)", color: "#0891b2", values: walls.slice(1), width: 1.2 }]);
  }
}

// ================================================================== session runs
async function loadRuns() {
  let runs; try { runs = await API.runs(); } catch (e) { banner(e.message); return; }
  S.runsSeen = runs.length;
  const cols = [["#", r => r.id], ["Scenario", r => r.scenario], ["Seed", r => r.seed], ["Planner", r => PLANNER[r.planner]], ["Allocator", r => r.allocator],
    ["Controller", r => r.controller + (r.policy_seed ? ` s${r.policy_seed}` : "")], ["R+S+D", r => (r.rsd ? "on" : "off")], ["Shield", r => (r.shield ? "on" : "off")],
    ["Steps", r => r.steps, 1], ["End", r => (r.terminated ? "all delivered" : "horizon")], ["Delivered", r => `${r.delivered}/${r.released}`, 1],
    ["Completion", r => pct(r.completion), 1], ["Mean flow", r => fx(r.mean_flow_time) ?? "n/a", 1], ["Conflicts", r => r.conflicts_total, 1],
    ["Conf./100 robot-steps", r => fx(r.conflicts_per_100, 2), 1], ["Collisions", r => r.physical_collisions, 1], ["Planner calls", r => r.planner_calls, 1],
    ["Replans", r => r.replans, 1], ["Supervisor changes", r => r.supervisor_changes, 1], ["Shield int.", r => r.shield_interventions, 1], ["ms/step", r => fx(r.mean_step_ms, 2), 1]];
  $("runs-table").querySelector("thead").innerHTML = `<tr>${cols.map(c => `<th class="${c[2] ? "num" : ""}">${c[0]}</th>`).join("")}</tr>`;
  $("runs-table").querySelector("tbody").innerHTML = runs.length ? runs.slice().reverse().map(r => `<tr>${cols.map(c => `<td class="${c[2] ? "num" : ""}">${esc(c[1](r))}</td>`).join("")}</tr>`).join("")
    : `<tr class="empty-row"><td colspan="${cols.length}">Runs appear here when a live episode finishes (all delivered or horizon reached).</td></tr>`;
  Charts.bars($("ch-runs"), runs.slice(-16).map(r => ({ label: `#${r.id} ${r.controller}`, value: r.completion, color: r.rsd ? OVL.supervisor : "#2563eb" })), { ymax: 1, pct: true, emptyText: "Finish a live run to compare" });
}

// ================================================================== historical results
async function loadResults() {
  if (!S.results) { try { S.results = await API.results(); } catch (e) { banner(e.message); return; } }
  const R = S.results;
  if (!R.available) { $("res-note").textContent = "No tracked analyses found (results/final/e5, e6)."; return; }
  $("res-note").innerHTML = `Source: <code>${esc(R.e5?.source)}</code> (${R.e5?.records} episodes) and <code>${esc(R.e6?.source)}</code> (${R.e6?.records} episodes): held-out test seeds, protocol Revision 4, analysis v2. Historical evidence, shown unchanged and never mixed with live measurements. Paired statistics and confidence intervals are in <code>docs/05</code>.`;
  if (R.e5) {
    const fl = $("e5-filters");
    if (!fl.children.length) {
      for (const [key, vals] of [["level", ["full", "obstacles", "static"]], ["planner", ["astar", "rrtstar"]], ["allocator", ["auction", "sequential"]]]) {
        const sel = document.createElement("select"); sel.dataset.key = key;
        for (const v of [...new Set(R.e5.rows.map(r => r[key]))]) option(sel, v, `${key}: ${v}`);
        if (vals[0] && [...sel.options].some(o => o.value === vals[0])) sel.value = vals[0];
        sel.onchange = () => drawE5(); fl.appendChild(sel);
      }
    }
    drawE5();
  }
  if (R.e6) {
    const col = { baseline: "#475467", "madql-hist-s2": "#d97706", "mappo-v5-s3": "#2563eb", "ippo-v5-s3": "#15803d" };
    Charts.loglog($("ch-e6"), R.e6.scaling.map(s => ({ label: `${s.controller} · ${PLANNER[s.planner]} (exp. ${fx(s.exponent, 2)})`, color: col[s.controller] || "#64748b",
      dash: s.planner === "rrtstar" ? [4, 3] : [], xs: s.N, ys: s.wall_ms_per_step })), { xprefix: "N=" });
    const cols = [["Controller", r => r.controller], ["Planner", r => PLANNER[r.planner]], ["N", r => r.N.join(", ")], ["ms/step", r => r.wall_ms_per_step.map(v => v.toFixed(1)).join(", ")],
      ["Exponent [CI]", r => `${fx(r.exponent, 2)} [${fx(r.low, 2)}, ${fx(r.high, 2)}]`]];
    $("e6-table").querySelector("thead").innerHTML = `<tr>${cols.map(c => `<th>${c[0]}</th>`).join("")}</tr>`;
    $("e6-table").querySelector("tbody").innerHTML = R.e6.scaling.map(r => `<tr>${cols.map(c => `<td>${esc(c[1](r))}</td>`).join("")}</tr>`).join("");
  }
}
function drawE5() {
  const R = S.results, f = {}; $("e5-filters").querySelectorAll("select").forEach(s => f[s.dataset.key] = s.value);
  const rows = R.e5.rows.filter(r => r.level === f.level && r.planner === f.planner && r.allocator === f.allocator);
  const armCol = { "off-rule": "#475467", "off-learned": "#2563eb", rsd: "#d97706", shield: "#7c3aed" };
  Charts.bars($("ch-e5"), rows.map(r => ({ label: `${r.family} ${r.arm.replace("off-", "")}`, value: r.completion, color: armCol[r.arm] || "#64748b" })), { ymax: 1, pct: true });
  const cols = [["Arm", r => r.arm], ["Family", r => r.family], ["Episodes", r => r.episodes, 1], ["Completion", r => pct(r.completion), 1], ["Conflicts/100", r => fx(r.conflicts_per_100, 2), 1],
    ["RR/ep.", r => fx(r.rr_per_episode, 1), 1], ["RO/ep.", r => fx(r.ro_per_episode, 2), 1], ["Flow (delivered)", r => fx(r.flow_time_delivered_only, 1), 1], ["Truncated", r => r.truncated, 1]];
  $("e5-table").querySelector("thead").innerHTML = `<tr>${cols.map(c => `<th class="${c[2] ? "num" : ""}">${c[0]}</th>`).join("")}</tr>`;
  $("e5-table").querySelector("tbody").innerHTML = rows.map(r => `<tr>${cols.map(c => `<td class="${c[2] ? "num" : ""}">${esc(c[1](r))}</td>`).join("")}</tr>`).join("")
    || `<tr class="empty-row"><td colspan="${cols.length}">No E5 cell for this combination.</td></tr>`;
}

function renderLegend() { $("legend").innerHTML = LEGEND.map(([t, svg]) => `<span><svg viewBox="0 0 14 14">${svg}</svg>${t}</span>`).join(""); }

window.addEventListener("resize", () => { S.lastCharts = 0; if (S.last?.frame) renderCharts(S.last); });
init();
