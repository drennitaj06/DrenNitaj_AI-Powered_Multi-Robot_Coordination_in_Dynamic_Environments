// Thin client for the local dashboard server (robocoord.dashboard.server).
const API = {
  async get(path) {
    const r = await fetch(path, { cache: "no-store" });
    const j = await r.json().catch(() => null);
    if (!r.ok) throw new Error((j && j.error) || `${path}: HTTP ${r.status}`);
    return j;
  },
  async post(path, body = {}) {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({ ok: false, error: `HTTP ${r.status}` }));
    if (!r.ok || j.ok === false) throw new Error(j.error || `HTTP ${r.status}`);
    return j;
  },
  options() { return this.get("/api/options"); },
  state(q) { return this.get(`/api/state?epoch=${q.epoch}&since_event=${q.sinceEvent}&since_series=${q.sinceSeries}&mapkey=${encodeURIComponent(q.mapkey)}`); },
  results() { return this.get("/api/results"); },
  runs() { return this.get("/api/runs"); },
  load(cfg) { return this.post("/api/load", cfg); },
  replay(path) { return this.post("/api/replay", { path }); },
  control(action, value = null) { return this.post("/api/control", { action, value }); },
  exportRuns() { return this.post("/api/runs/export"); },
};
