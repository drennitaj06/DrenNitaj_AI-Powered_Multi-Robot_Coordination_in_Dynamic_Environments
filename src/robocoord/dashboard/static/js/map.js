// Canvas map renderer: zoom, pan, fit, hover details, click selection and layer toggles.
// Cells are (x, y) with y growing upwards (robocoord.core.grid); rows arrive top row first.
const ROBOT_COLORS = ["#2563eb", "#16a34a", "#9333ea", "#0891b2", "#db2777", "#65a30d", "#ea580c",
  "#4f46e5", "#0d9488", "#c026d3", "#0284c7", "#7c3aed", "#059669", "#be123c", "#a16207", "#1d4ed8"];
const robotColor = i => ROBOT_COLORS[i % ROBOT_COLORS.length];
const OVL = { conflict: "#dc2626", supervisor: "#d97706", shield: "#7c3aed", deadlock: "#0f766e", endpoint: "#0891b2" };
const MODE_TEXT = { idle: "idle", to_pickup: "to pickup", to_dropoff: "carrying (to drop-off)" };

class MapRenderer {
  constructor(canvas, hoverEl, onSelect) {
    this.c = canvas; this.hover = hoverEl; this.onSelect = onSelect;
    this.st = null; this.rows = null;
    // Defaults: a clean map. Paths and trails are opt-in; robots and obstacles are always drawn.
    this.layers = { paths: false, trails: false, tasks: true, overlays: true, labels: true };
    this.selected = null;
    this.scale = 20; this.ox = 0; this.oy = 0; this.userMoved = false; this.dims = null;
    this._bind();
    new ResizeObserver(() => { this.userMoved ? this.draw() : this.fit(); }).observe(canvas.parentElement);
  }

  _bind() {
    let drag = null, moved = false;
    this.c.addEventListener("mousedown", e => { drag = { x: e.clientX, y: e.clientY, ox: this.ox, oy: this.oy }; moved = false; });
    window.addEventListener("mouseup", e => {
      if (drag && !moved && e.target === this.c) this._click(e);
      drag = null;
    });
    window.addEventListener("mousemove", e => {
      if (!drag) return;
      if (Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) > 3) moved = true;
      if (moved) { this.userMoved = true; this.ox = drag.ox + e.clientX - drag.x; this.oy = drag.oy + e.clientY - drag.y; this.draw(); }
    });
    this.c.addEventListener("wheel", e => {
      e.preventDefault(); this.userMoved = true;
      const r = this.c.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
      const ns = Math.min(90, Math.max(2, this.scale * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
      this.ox = mx - (mx - this.ox) * ns / this.scale; this.oy = my - (my - this.oy) * ns / this.scale;
      this.scale = ns; this.draw();
    }, { passive: false });
    this.c.addEventListener("mousemove", e => this._hover(e));
    this.c.addEventListener("mouseleave", () => this.hover.classList.add("hidden"));
  }

  fit() {
    if (!this.st) return;
    this.userMoved = false;
    const w = this.c.clientWidth, h = this.c.clientHeight, W = this.st.frame.width, H = this.st.frame.height;
    this.scale = Math.max(2, Math.min((w - 28) / W, (h - 28) / H));
    this.ox = (w - W * this.scale) / 2; this.oy = (h - H * this.scale) / 2; this.draw();
  }

  update(st, rows) {
    if (rows) this.rows = rows;
    const dims = `${st.frame.width}x${st.frame.height}`;
    this.st = st;
    if (dims !== this.dims) { this.dims = dims; this.fit(); } else this.draw();
  }

  reset() { this.dims = null; this.st = null; this.rows = null; this.selected = null; this.draw(); }

  px(x, y) { const s = this.scale; return [this.ox + (x + .5) * s, this.oy + (this.st.frame.height - 1 - y + .5) * s]; }
  cellAt(mx, my) { return [Math.floor((mx - this.ox) / this.scale), this.st.frame.height - 1 - Math.floor((my - this.oy) / this.scale)]; }

  draw() {
    const c = this.c, dpr = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
    const ctx = c.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    const st = this.st; if (!st || !this.rows) return;
    const f = st.frame, s = this.scale, W = f.width, H = f.height, L = this.layers, sel = this.selected;
    const flags = st.flags || {};

    // floor, walls, grid
    ctx.fillStyle = "#fbfcfd"; ctx.fillRect(this.ox, this.oy, W * s, H * s);
    ctx.fillStyle = "#c3cad5";
    this.rows.forEach((row, r) => { for (let x = 0; x < row.length; x++) if (row[x] === "@") ctx.fillRect(this.ox + x * s, this.oy + r * s, s + .5, s + .5); });
    if (s >= 8) {
      ctx.strokeStyle = "#eef1f4"; ctx.lineWidth = 1; ctx.beginPath();
      for (let x = 0; x <= W; x++) { ctx.moveTo(this.ox + x * s + .5, this.oy); ctx.lineTo(this.ox + x * s + .5, this.oy + H * s); }
      for (let y = 0; y <= H; y++) { ctx.moveTo(this.ox, this.oy + y * s + .5); ctx.lineTo(this.ox + W * s, this.oy + y * s + .5); }
      ctx.stroke();
    }
    ctx.strokeStyle = "#cdd4de"; ctx.strokeRect(this.ox + .5, this.oy + .5, W * s, H * s);

    // map-event cells: blocked by an event (red hatch) / reopened (green dashed)
    for (const [x, y, blocked] of f.event_cells || []) {
      const X = this.ox + x * s, Y = this.oy + (H - 1 - y) * s;
      if (blocked) {
        ctx.fillStyle = "#fca5a5"; ctx.fillRect(X, Y, s, s);
        ctx.strokeStyle = "#dc2626"; ctx.lineWidth = Math.max(1, s * .06); ctx.beginPath();
        for (let k = -s; k < s; k += Math.max(4, s / 3)) { ctx.moveTo(X + Math.max(0, k), Y + Math.max(0, -k)); ctx.lineTo(X + Math.min(s, s + k), Y + Math.min(s, s - k)); }
        ctx.stroke();
      } else {
        ctx.strokeStyle = "#16a34a"; ctx.lineWidth = Math.max(1, s * .08); ctx.setLineDash([3, 3]);
        ctx.strokeRect(X + 1.5, Y + 1.5, s - 3, s - 3); ctx.setLineDash([]);
      }
    }
    for (const [x, y] of flags.map || []) {  // this step's events pulse
      const [cx, cy] = this.px(x, y); ctx.strokeStyle = "#0f172a"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(cx, cy, s * .75, 0, Math.PI * 2); ctx.stroke();
    }

    // tasks: pickup squares, drop-off diamonds (open tasks only)
    if (L.tasks) for (const t of f.tasks) {
      if (t.status === "unreleased" || t.status === "delivered") continue;
      const col = t.robot != null ? robotColor(t.robot) : (t.priority >= 3 ? "#b91c1c" : t.priority === 2 ? "#475569" : "#94a3b8");
      const dim = sel != null && t.robot !== sel ? .35 : 1, lw = Math.max(1.4, s * .1);
      ctx.globalAlpha = dim;
      if (t.status !== "picked") {
        const [px, py] = this.px(...t.pickup), r = s * .3;
        ctx.fillStyle = "#fff"; ctx.strokeStyle = col; ctx.lineWidth = lw;
        ctx.fillRect(px - r, py - r, 2 * r, 2 * r); ctx.strokeRect(px - r, py - r, 2 * r, 2 * r);
        if (t.priority >= 3) { ctx.fillStyle = col; ctx.fillRect(px - r * .45, py - r * .45, r * .9, r * .9); }
      }
      const [dx, dy] = this.px(...t.dropoff), d = s * .36;
      ctx.beginPath(); ctx.moveTo(dx, dy - d); ctx.lineTo(dx + d, dy); ctx.lineTo(dx, dy + d); ctx.lineTo(dx - d, dy); ctx.closePath();
      ctx.fillStyle = t.status === "picked" ? col + "44" : "#fff"; ctx.fill(); ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.stroke();
      ctx.globalAlpha = 1;
    }

    const robots = f.robots, waiting = new Set(flags.waiting || []);
    // actual movement trails (solid, fading)
    if (L.trails && st.trails) st.trails.forEach((tr, i) => {
      if (!tr || tr.length < 2) return;
      const dim = sel != null && i !== sel;
      ctx.lineJoin = "round"; ctx.lineCap = "round";
      for (let k = 1; k < tr.length; k++) {
        if (tr[k][0] === tr[k - 1][0] && tr[k][1] === tr[k - 1][1]) continue;
        const a = (k / tr.length) * (dim ? .25 : .9);
        const [x0, y0] = this.px(...tr[k - 1]), [x1, y1] = this.px(...tr[k]);
        ctx.strokeStyle = robotColor(i); ctx.globalAlpha = a; ctx.lineWidth = Math.max(1.5, s * .12);
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    });
    // planned reference paths (dashed; live only)
    if (L.paths) for (const r of robots) {
      if (!r.path || r.path.length < 2) continue;
      const dim = sel != null && r.id !== sel;
      ctx.strokeStyle = robotColor(r.id); ctx.globalAlpha = dim ? .18 : .7; ctx.lineWidth = Math.max(1.2, s * .07);
      ctx.setLineDash([Math.max(3, s * .25), Math.max(3, s * .2)]); ctx.beginPath();
      r.path.forEach((p, i) => { const [x, y] = this.px(...p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
    }
    // current goals
    for (const r of robots) {
      if (!r.goal || (sel != null && r.id !== sel)) continue;
      const [gx, gy] = this.px(...r.goal);
      ctx.strokeStyle = robotColor(r.id); ctx.lineWidth = Math.max(1.5, s * .08); ctx.setLineDash([s * .15, s * .12]);
      ctx.beginPath(); ctx.arc(gx, gy, s * .5, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]);
    }
    // dynamic obstacles
    f.obstacles.forEach((o, k) => {
      const [x, y] = this.px(...o), r = s * .4;
      ctx.fillStyle = "#334155"; this._rrect(ctx, x - r, y - r, 2 * r, 2 * r, r * .35); ctx.fill();
      if (L.labels && s >= 14) { ctx.fillStyle = "#fff"; ctx.font = `600 ${Math.round(s * .3)}px Segoe UI`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(`o${k}`, x, y + 1); }
    });

    // per-step event overlays
    if (L.overlays) {
      const ring = (x, y, col, rr, dash) => { ctx.strokeStyle = col; ctx.lineWidth = Math.max(2, s * .11); ctx.setLineDash(dash || []); ctx.beginPath(); ctx.arc(x, y, rr, 0, Math.PI * 2); ctx.stroke(); ctx.setLineDash([]); };
      for (const cf of flags.conflicts || []) for (const ent of cf.entities) {
        const m = /^([ro])(\d+)$/.exec(ent); if (!m) continue;
        const p = m[1] === "r" ? robots[+m[2]]?.pos : f.obstacles[+m[2]]; if (!p) continue;
        const [x, y] = this.px(...p); ring(x, y, OVL.conflict, s * .66);
        ctx.strokeStyle = OVL.conflict; ctx.lineWidth = Math.max(1.5, s * .08); const q = s * .2;
        ctx.beginPath(); ctx.moveTo(x + s * .42 - q, y - s * .42 - q); ctx.lineTo(x + s * .42 + q, y - s * .42 + q); ctx.moveTo(x + s * .42 + q, y - s * .42 - q); ctx.lineTo(x + s * .42 - q, y - s * .42 + q); ctx.stroke();
      }
      for (const id of flags.supervisor || []) { const p = robots[id]?.pos; if (p) { const [x, y] = this.px(...p); ring(x, y, OVL.supervisor, s * .78); } }
      for (const id of flags.shield || []) { const p = robots[id]?.pos; if (p) { const [x, y] = this.px(...p); ring(x, y, OVL.shield, s * .9, [4, 3]); } }
      for (const id of new Set(flags.deadlock || [])) { const p = robots[id]?.pos; if (p) { const [x, y] = this.px(...p); ring(x, y, OVL.deadlock, s * .72, [2, 2]); } }
      for (const id of flags.endpoint || []) { const p = robots[id]?.pos; if (p) { const [x, y] = this.px(...p); ring(x, y, OVL.endpoint, s * .72, [6, 2]); } }
    }

    // robots
    for (const r of robots) {
      const [x, y] = this.px(...r.pos), rad = s * .4, col = robotColor(r.id);
      const dim = sel != null && r.id !== sel;
      ctx.globalAlpha = dim ? .45 : 1;
      if (r.id === sel) { ctx.fillStyle = col + "33"; ctx.beginPath(); ctx.arc(x, y, s * .95, 0, Math.PI * 2); ctx.fill(); }
      ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2);
      if (r.mode === "idle") { ctx.fillStyle = "#fff"; ctx.fill(); ctx.strokeStyle = col; ctx.lineWidth = Math.max(1.5, s * .1); ctx.stroke(); }
      else { ctx.fillStyle = col; ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = Math.max(1, s * .06); ctx.stroke(); }
      if (r.mode === "to_dropoff") {  // carrying: small parcel
        const b = rad * .6; ctx.fillStyle = "#fff"; ctx.strokeStyle = col; ctx.lineWidth = 1;
        ctx.fillRect(x + rad * .3, y - rad * 1.05, b, b); ctx.strokeRect(x + rad * .3, y - rad * 1.05, b, b);
      }
      if (waiting.has(r.id)) {  // non-idle and did not move this step
        ctx.fillStyle = "#d97706"; ctx.beginPath(); ctx.arc(x - rad * .75, y - rad * .75, Math.max(2, rad * .32), 0, Math.PI * 2); ctx.fill();
      }
      if (L.labels && s >= 9) {
        ctx.fillStyle = r.mode === "idle" ? col : "#fff"; ctx.font = `700 ${Math.round(Math.min(s * .38, 15))}px Segoe UI`;
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(r.id, x, y + 1);
      }
      ctx.globalAlpha = 1;
    }
  }

  _rrect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }

  _robotAt(x, y) { return this.st.frame.robots.find(r => r.pos[0] === x && r.pos[1] === y); }

  _click(e) {
    if (!this.st) return;
    const rect = this.c.getBoundingClientRect(), [x, y] = this.cellAt(e.clientX - rect.left, e.clientY - rect.top);
    const r = this._robotAt(x, y);
    this.selected = r ? (this.selected === r.id ? null : r.id) : null;
    this.onSelect(this.selected); this.draw();
  }

  _hover(e) {
    const st = this.st; if (!st || !this.rows) return;
    const rect = this.c.getBoundingClientRect(), mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const [x, y] = this.cellAt(mx, my), f = st.frame;
    if (x < 0 || y < 0 || x >= f.width || y >= f.height) { this.hover.classList.add("hidden"); return; }
    const eq = p => p && p[0] === x && p[1] === y, lines = [`<b>Cell (${x}, ${y})</b>`];
    const fl = st.flags || {};
    for (const r of f.robots) if (eq(r.pos)) {
      const s = st.robot_stats?.[r.id] || {};
      lines.push(`<b style="color:${robotColor(r.id)}">Robot ${r.id}</b> · ${MODE_TEXT[r.mode]}${r.task != null ? ` · task ${r.task}` : ""}`);
      if (r.goal) lines.push(`goal (${r.goal[0]}, ${r.goal[1]})${r.path ? ` · planned path ${r.path.length - 1} cells` : ""}`);
      lines.push(`moves ${s.moves ?? 0} · waits ${s.waits ?? 0} · planner calls ${s.planner_calls ?? 0} · deliveries ${s.deliveries ?? 0}`);
      const tags = [];
      if ((fl.waiting || []).includes(r.id)) tags.push("waiting this step");
      if ((fl.supervisor || []).includes(r.id)) tags.push("supervisor changed its action");
      if ((fl.shield || []).includes(r.id)) tags.push("shield stopped its move");
      if ((fl.deviated || []).includes(r.id)) tags.push("off its reference path (T3)");
      if ((fl.deadlock || []).includes(r.id)) tags.push("deadlock resolver event");
      if ((fl.endpoint || []).includes(r.id)) tags.push("endpoint recovery event");
      if (tags.length) lines.push(`<i>${tags.join(" · ")}</i>`);
    }
    f.obstacles.forEach((o, k) => { if (eq(o)) lines.push(`Moving obstacle o${k}`); });
    for (const t of f.tasks) {
      if (t.status === "unreleased" || t.status === "delivered") continue;
      if (eq(t.pickup)) lines.push(`Pickup of task ${t.id} · priority ${t.priority} · ${t.status}${t.robot != null ? ` (robot ${t.robot})` : ""}`);
      if (eq(t.dropoff)) lines.push(`Drop-off of task ${t.id} · priority ${t.priority} · ${t.status}${t.robot != null ? ` (robot ${t.robot})` : ""}`);
    }
    const ev = (f.event_cells || []).find(c => c[0] === x && c[1] === y);
    if (ev) lines.push(ev[2] ? "Blocked by a map event" : "Reopened by a map event");
    else if (this.rows[f.height - 1 - y][x] === "@") lines.push("Static obstacle");
    this.hover.innerHTML = lines.join("<br>"); this.hover.classList.remove("hidden");
    this.hover.style.left = `${Math.min(mx + 14, this.c.clientWidth - 310)}px`; this.hover.style.top = `${Math.min(my + 14, this.c.clientHeight - 120)}px`;
  }
}

// Legend entries drawn as small inline SVGs (matching the canvas symbols).
const LEGEND = [
  ["Robot (filled = busy, ring = idle)", '<circle cx="7" cy="7" r="5" fill="#2563eb"/>'],
  ["Carrying a task", '<circle cx="6" cy="8" r="4.5" fill="#2563eb"/><rect x="8" y="1" width="5" height="5" fill="#fff" stroke="#2563eb"/>'],
  ["Waiting (busy, did not move)", '<circle cx="8" cy="8" r="4.5" fill="#2563eb"/><circle cx="3.5" cy="3.5" r="2.4" fill="#d97706"/>'],
  ["Planned path (live)", '<path d="M1 7h12" stroke="#2563eb" stroke-width="2" stroke-dasharray="3 2"/>'],
  ["Actual movement trail", '<path d="M1 7h12" stroke="#2563eb" stroke-width="3" opacity=".8"/>'],
  ["Pickup", '<rect x="3" y="3" width="8" height="8" fill="#fff" stroke="#475569" stroke-width="2"/>'],
  ["Drop-off", '<path d="M7 1l6 6-6 6-6-6z" fill="#fff" stroke="#475569" stroke-width="2"/>'],
  ["Current goal (selected robot)", '<circle cx="7" cy="7" r="5" fill="none" stroke="#2563eb" stroke-width="2" stroke-dasharray="2 2"/>'],
  ["Moving obstacle", '<rect x="2" y="2" width="10" height="10" rx="3" fill="#334155"/>'],
  ["Static obstacle", '<rect x="1" y="1" width="12" height="12" fill="#c3cad5"/>'],
  ["Cell blocked by map event", '<rect x="1" y="1" width="12" height="12" fill="#fca5a5"/><path d="M1 13L13 1" stroke="#dc2626"/>'],
  ["Cell reopened by map event", '<rect x="2" y="2" width="10" height="10" fill="none" stroke="#16a34a" stroke-width="2" stroke-dasharray="2 2"/>'],
  ["Proposed conflict (cancelled)", '<circle cx="7" cy="7" r="5" fill="none" stroke="#dc2626" stroke-width="2"/>'],
  ["Supervisor change", '<circle cx="7" cy="7" r="5" fill="none" stroke="#d97706" stroke-width="2"/>'],
  ["Shield intervention", '<circle cx="7" cy="7" r="5" fill="none" stroke="#7c3aed" stroke-width="2" stroke-dasharray="3 2"/>'],
  ["Deadlock resolver", '<circle cx="7" cy="7" r="5" fill="none" stroke="#0f766e" stroke-width="2" stroke-dasharray="1.5 1.5"/>'],
  ["Endpoint recovery", '<circle cx="7" cy="7" r="5" fill="none" stroke="#0891b2" stroke-width="2" stroke-dasharray="4 1.5"/>'],
];
