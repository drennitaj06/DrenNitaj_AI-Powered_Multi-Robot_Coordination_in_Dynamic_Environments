// Dependency-free canvas charts: line / step series, stacked areas, bars and grouped bars.
const Charts = (() => {
  const C = { grid: "#eef0f3", axis: "#7b8596", text: "#475467", cursor: "#7c3aed" };

  function setup(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.font = "11px Segoe UI, system-ui, sans-serif";
    return { ctx, w, h };
  }

  function niceMax(v) {
    if (!(v > 0)) return 1;
    if (v <= 1) return v <= 0.5 ? 0.5 : 1;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p;
    return v;
  }
  const fmt = v => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(v >= 10000 ? 0 : 1)}k` : Number.isInteger(v) ? `${v}` : v.toFixed(v < 1 ? 2 : 1));

  function empty(ctx, w, h, msg) {
    ctx.fillStyle = C.axis; ctx.textAlign = "center";
    ctx.fillText(msg, w / 2, h / 2);
  }

  function axes(ctx, w, h, pad, ymax, x0, x1, Y, xlabel) {
    ctx.strokeStyle = C.grid; ctx.lineWidth = 1; ctx.fillStyle = C.axis; ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const v = ymax * i / 4, y = Y(v);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(fmt(v), pad.l - 5, y + 4);
    }
    ctx.textAlign = "left"; ctx.fillText(`${xlabel}${x0}`, pad.l, h - 4);
    ctx.textAlign = "right"; ctx.fillText(`${xlabel}${x1}`, w - pad.r, h - 4);
  }

  function legend(ctx, series, pad, w) {
    let lx = pad.l, ly = 9; ctx.textAlign = "left";
    for (const s of series) {
      const tw = ctx.measureText(s.label).width;
      if (lx + tw + 20 > w - 4) { lx = pad.l; ly += 12; }
      ctx.fillStyle = s.color; ctx.fillRect(lx, ly - 4, 10, s.area ? 8 : 3);
      ctx.fillStyle = C.text; ctx.fillText(s.label, lx + 13, ly + 1);
      lx += tw + 26;
    }
    return ly;
  }

  // series: [{label, color, values, step?, dash?, fill?, width?}] over xs. opts: ymax, cursor, emptyText
  function line(canvas, xs, series, opts = {}) {
    const { ctx, w, h } = setup(canvas);
    if (!xs.length) return empty(ctx, w, h, opts.emptyText || "No data yet");
    const ly = legend(ctx, series, { l: 36 }, w);
    const pad = { l: 36, r: 10, t: ly + 10, b: 16 };
    const vals = series.flatMap(s => s.values.filter(v => v != null));
    const ymax = niceMax(opts.ymax ?? Math.max(1, ...vals));
    const x0 = xs[0], x1 = Math.max(xs[xs.length - 1], x0 + 1);
    const X = x => pad.l + (x - x0) / (x1 - x0) * (w - pad.l - pad.r);
    const Y = y => h - pad.b - Math.min(y, ymax) / ymax * (h - pad.t - pad.b);
    axes(ctx, w, h, pad, ymax, x0, x1, Y, "t=");
    for (const s of series) {
      ctx.strokeStyle = s.color; ctx.lineWidth = s.width || 1.8; ctx.setLineDash(s.dash || []);
      ctx.beginPath(); let started = false, last = null;
      s.values.forEach((v, i) => {
        if (v == null) return;
        const x = X(xs[i]), y = Y(v);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else if (s.step) { ctx.lineTo(x, Y(last)); ctx.lineTo(x, y); }
        else ctx.lineTo(x, y);
        last = v;
      });
      ctx.stroke(); ctx.setLineDash([]);
      if (s.fill && started) {
        ctx.lineTo(X(xs[xs.length - 1]), Y(0)); ctx.lineTo(X(xs[0]), Y(0)); ctx.closePath();
        ctx.fillStyle = s.fill; ctx.fill();
      }
    }
    if (opts.cursor != null) { ctx.strokeStyle = C.cursor; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(X(opts.cursor), pad.t); ctx.lineTo(X(opts.cursor), h - pad.b); ctx.stroke(); }
  }

  // stacked areas: series in stacking order (bottom first)
  function stacked(canvas, xs, series, opts = {}) {
    const { ctx, w, h } = setup(canvas);
    if (!xs.length) return empty(ctx, w, h, opts.emptyText || "No data yet");
    const ly = legend(ctx, series.map(s => ({ ...s, area: true })), { l: 36 }, w);
    const pad = { l: 36, r: 10, t: ly + 10, b: 16 };
    const totals = xs.map((_, i) => series.reduce((a, s) => a + (s.values[i] || 0), 0));
    const ymax = niceMax(opts.ymax ?? Math.max(1, ...totals));
    const x0 = xs[0], x1 = Math.max(xs[xs.length - 1], x0 + 1);
    const X = x => pad.l + (x - x0) / (x1 - x0) * (w - pad.l - pad.r);
    const Y = y => h - pad.b - y / ymax * (h - pad.t - pad.b);
    axes(ctx, w, h, pad, ymax, x0, x1, Y, "t=");
    const base = xs.map(() => 0);
    for (const s of series) {
      ctx.beginPath();
      xs.forEach((x, i) => { const y = Y(base[i] + (s.values[i] || 0)); i ? ctx.lineTo(X(x), y) : ctx.moveTo(X(x), y); });
      for (let i = xs.length - 1; i >= 0; i--) ctx.lineTo(X(xs[i]), Y(base[i]));
      ctx.closePath(); ctx.fillStyle = s.color; ctx.globalAlpha = 0.75; ctx.fill(); ctx.globalAlpha = 1;
      xs.forEach((_, i) => { base[i] += s.values[i] || 0; });
    }
    if (opts.cursor != null) { ctx.strokeStyle = C.cursor; ctx.beginPath(); ctx.moveTo(X(opts.cursor), pad.t); ctx.lineTo(X(opts.cursor), h - pad.b); ctx.stroke(); }
  }

  // bars: [{label, value|null, color}]; opts: ymax, pct, emptyText
  function bars(canvas, items, opts = {}) {
    const { ctx, w, h } = setup(canvas);
    if (!items.length) return empty(ctx, w, h, opts.emptyText || "No data");
    const rotate = items.length > 10, pad = { l: 38, r: 8, t: 10, b: rotate ? 70 : 30 };
    const ymax = opts.ymax ?? niceMax(Math.max(1e-9, ...items.map(i => i.value ?? 0)));
    const step = (w - pad.l - pad.r) / items.length, bw = Math.min(46, step * 0.72);
    const Y = y => h - pad.b - y / ymax * (h - pad.t - pad.b);
    ctx.strokeStyle = C.grid; ctx.fillStyle = C.axis; ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const v = ymax * i / 4, y = Y(v);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillText(opts.pct ? `${Math.round(v * 100)}%` : fmt(v), pad.l - 5, y + 4);
    }
    items.forEach((it, i) => {
      const cx = pad.l + step * i + step / 2;
      ctx.save(); ctx.translate(cx, h - pad.b + 10); if (rotate) ctx.rotate(-0.6);
      ctx.textAlign = rotate ? "right" : "center"; ctx.fillStyle = C.text; ctx.fillText(it.label, 0, 2); ctx.restore();
      if (it.value == null) { ctx.fillStyle = C.axis; ctx.textAlign = "center"; ctx.fillText("n/a", cx, Y(0) - 5); return; }
      ctx.fillStyle = it.color; ctx.fillRect(cx - bw / 2, Y(it.value), bw, Y(0) - Y(it.value));
      if (it.low != null && it.high != null) {
        ctx.strokeStyle = "#334155"; ctx.lineWidth = 1; ctx.beginPath();
        ctx.moveTo(cx, Y(it.low)); ctx.lineTo(cx, Y(it.high)); ctx.moveTo(cx - 4, Y(it.low)); ctx.lineTo(cx + 4, Y(it.low));
        ctx.moveTo(cx - 4, Y(it.high)); ctx.lineTo(cx + 4, Y(it.high)); ctx.stroke();
      }
    });
  }

  // xy lines with log axes: series [{label, color, xs, ys}]
  function loglog(canvas, series, opts = {}) {
    const { ctx, w, h } = setup(canvas);
    if (!series.length) return empty(ctx, w, h, "No data");
    const ly = legend(ctx, series, { l: 44 }, w);
    const pad = { l: 44, r: 12, t: ly + 10, b: 22 };
    const allx = series.flatMap(s => s.xs), ally = series.flatMap(s => s.ys);
    const lx0 = Math.log10(Math.min(...allx)), lx1 = Math.log10(Math.max(...allx));
    const ly0 = Math.floor(Math.log10(Math.min(...ally))), ly1 = Math.ceil(Math.log10(Math.max(...ally)));
    const X = x => pad.l + (Math.log10(x) - lx0) / Math.max(1e-9, lx1 - lx0) * (w - pad.l - pad.r);
    const Y = y => h - pad.b - (Math.log10(y) - ly0) / Math.max(1e-9, ly1 - ly0) * (h - pad.t - pad.b);
    ctx.strokeStyle = C.grid; ctx.fillStyle = C.axis; ctx.textAlign = "right";
    for (let e = ly0; e <= ly1; e++) { const y = Y(10 ** e); ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke(); ctx.fillText(`${10 ** e}`, pad.l - 5, y + 4); }
    ctx.textAlign = "center";
    for (const x of [...new Set(allx)].sort((a, b) => a - b)) ctx.fillText(`${opts.xprefix || ""}${x}`, X(x), h - 6);
    for (const s of series) {
      ctx.strokeStyle = s.color; ctx.fillStyle = s.color; ctx.lineWidth = 1.8; ctx.setLineDash(s.dash || []); ctx.beginPath();
      s.xs.forEach((x, i) => { i ? ctx.lineTo(X(x), Y(s.ys[i])) : ctx.moveTo(X(x), Y(s.ys[i])); }); ctx.stroke(); ctx.setLineDash([]);
      s.xs.forEach((x, i) => { ctx.beginPath(); ctx.arc(X(x), Y(s.ys[i]), 2.5, 0, Math.PI * 2); ctx.fill(); });
    }
  }

  return { line, stacked, bars, loglog };
})();
