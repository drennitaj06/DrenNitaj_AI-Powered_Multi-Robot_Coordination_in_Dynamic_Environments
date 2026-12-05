"""Local HTTP server for the browser dashboard (standard library only).

Binds to ``127.0.0.1`` (never another interface), serves the static UI from ``static/`` and a small
JSON API. The browser polls ``/api/state`` with what it already has (``epoch``, last event and
series index, map key) and receives only the difference, so the simulation thread and the page's
frame rate are independent: a slow page never slows the engine, and the engine never floods the
page.

API (all JSON):

* ``GET /api/options`` — scenarios, algorithms, policy availability, traces, rules.
* ``GET /api/state?epoch=&since_event=&since_series=&mapkey=`` — current frame and deltas.
* ``GET /api/results`` — the tracked E5/E6 analyses (historical, test seeds).
* ``GET /api/runs`` — this session's finished live runs.
* ``POST /api/load`` — ``{scenario, seed, planner, allocator, controller, policy_seed,
  supervisor, shield, record}``: build a live session from t = 0.
* ``POST /api/replay`` — ``{path}``: load a trace JSONL.
* ``POST /api/control`` — ``{action: play|pause|step|back|seek|reset|speed, value}``.
* ``POST /api/runs/export`` — write this session's runs to ``results/dashboard/``.
"""

from __future__ import annotations

import json
import math
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from robocoord.dashboard.model import Dashboard, historical_results

STATIC = Path(__file__).resolve().parent / "static"
MAX_BODY = 64 * 1024


def _clean(x: Any) -> Any:
    """JSON for a browser: NaN and infinities (not valid JSON) become ``null``."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_clean(v) for v in x]
    return x


def make_handler(dash: Dashboard) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "robocoord-dashboard"

        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj: Any, code: int = 200) -> None:
            self._send(
                code,
                json.dumps(_clean(obj), allow_nan=False, default=str).encode(),
                "application/json",
            )

        def _error(self, exc: BaseException, code: int = 400) -> None:
            self._json({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, code)

        def _body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise ValueError("request body too large")
            data = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
            return data

        def do_GET(self) -> None:
            url = urlparse(self.path)
            try:
                if url.path == "/api/options":
                    return self._json(dash.options())
                if url.path == "/api/state":
                    q = {k: v[0] for k, v in parse_qs(url.query).items()}
                    return self._json(
                        dash.state(
                            int(q.get("epoch", -1)),
                            int(q.get("since_event", 0)),
                            int(q.get("since_series", 0)),
                            q.get("mapkey", ""),
                        )
                    )
                if url.path == "/api/results":
                    return self._json(historical_results())
                if url.path == "/api/runs":
                    with dash.lock:
                        return self._json(dash.runs)
            except Exception as exc:  # reported to the page, never a hung request
                return self._error(exc, 500)
            rel = "index.html" if url.path in ("", "/") else url.path.lstrip("/")
            f = (STATIC / rel).resolve()
            if STATIC not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            return self._send(200, f.read_bytes(), ctype)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                body = self._body()
                if path == "/api/load":
                    dash.load_live(body)
                elif path == "/api/replay":
                    dash.load_replay(str(body.get("path", "")))
                elif path == "/api/control":
                    value = body.get("value")
                    dash.control(str(body.get("action")), None if value is None else float(value))
                elif path == "/api/runs/export":
                    return self._json({"ok": True, "file": dash.export_runs()})
                else:
                    return self._json({"ok": False, "error": "unknown endpoint"}, 404)
            except Exception as exc:
                return self._error(exc)
            return self._json({"ok": True})

    return Handler


def make_server(port: int = 8765, dash: Dashboard | None = None) -> ThreadingHTTPServer:
    """A server on 127.0.0.1 (``port = 0`` picks a free port; used by the tests)."""
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(dash or Dashboard()))
    srv.daemon_threads = True
    return srv


def serve(port: int = 8765, open_browser: bool = True, replay: str | None = None) -> int:
    dash = Dashboard()
    if replay:
        dash.load_replay(replay)
    try:
        srv = make_server(port, dash)
    except OSError as exc:
        print(f"dashboard error: cannot listen on 127.0.0.1:{port} ({exc}); try another --port")
        return 2
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"robocoord dashboard: {url}  (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("dashboard stopped")
    finally:
        srv.server_close()
        dash._close()
    return 0
