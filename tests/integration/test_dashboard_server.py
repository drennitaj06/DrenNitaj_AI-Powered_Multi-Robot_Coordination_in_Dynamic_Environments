"""Browser dashboard over HTTP (``robocoord.dashboard.server``): a real server on an ephemeral
127.0.0.1 port, driven with ``urllib`` as the page drives it."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from robocoord.dashboard import model
from robocoord.dashboard.model import Dashboard
from robocoord.dashboard.server import make_server


@pytest.fixture
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(model, "OUT", tmp_path)
    srv = make_server(0, Dashboard())
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    host, port = srv.server_address[:2]
    assert host == "127.0.0.1"  # never another interface
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()
    srv.server_close()


def get(url: str) -> tuple[int, bytes, str]:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Content-Type", "")


def post(url: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url, json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_static_ui_and_options(base: str) -> None:
    code, body, ctype = get(base + "/")
    assert code == 200 and b"Multi-Robot Coordination" in body and ctype.startswith("text/html")
    for path in ("/js/app.js", "/js/map.js", "/js/charts.js", "/js/api.js", "/css/dashboard.css"):
        assert get(base + path)[0] == 200
    assert get(base + "/../pyproject.toml")[0] == 404  # no path traversal out of static/
    assert get(base + "/%2e%2e/pyproject.toml")[0] == 404
    # clean map by default: planned paths and trails are opt-in layers (purely visual; the
    # server still sends both); the buttons take their state from the renderer
    map_js = get(base + "/js/map.js")[1].decode()
    assert "paths: false, trails: false, tasks: true, overlays: true, labels: true" in map_js
    html = body.decode()
    assert 'data-layer="paths" class="btn btn-toggle"' in html
    assert 'data-layer="trails" class="btn btn-toggle"' in html
    code, body, _ = get(base + "/api/options")
    opts = json.loads(body)
    assert code == 200 and opts["planners"] and opts["controllers"] and "traces" in opts


def test_live_session_over_http(base: str) -> None:
    code, _, _ = get(base + "/api/state?epoch=-1&since_event=0&since_series=0&mapkey=")
    assert code == 200
    code, res = post(
        base + "/api/load",
        {"scenario": "configs/scenarios/demo_delivery.toml", "seed": 10_020, "record": True},
    )
    assert code == 200 and res["ok"]
    for _ in range(3):
        assert post(base + "/api/control", {"action": "step"})[1]["ok"]
    code, body, _ = get(base + "/api/state?epoch=-1&since_event=0&since_series=0&mapkey=")
    st = json.loads(body)
    assert st["mode"] == "live" and st["frame"]["t"] == 3 and st["reset"] is True
    assert st["frame"]["rows"] and len(st["series"]) == 4
    # an up-to-date client receives only the difference
    q = (
        f"epoch={st['epoch']}&since_event={st['events'][-1]['seq']}"
        f"&since_series=4&mapkey={st['frame']['mapkey']}"
    )
    st2 = json.loads(get(base + "/api/state?" + q)[1])
    assert st2["reset"] is False and st2["series"] == [] and st2["events"] == []
    assert "rows" not in st2["frame"]
    code, res = post(base + "/api/control", {"action": "nonsense"})
    assert code == 400 and not res["ok"] and "unknown action" in res["error"]


def test_errors_are_json_and_reported(base: str) -> None:
    code, res = post(base + "/api/load", {"scenario": "level:full", "seed": 20_500})
    assert code == 400 and "test block" in res["error"]
    code, res = post(base + "/api/replay", {"path": "nowhere.jsonl"})
    assert code == 400 and "FileNotFoundError" in res["error"]
    code, res = post(base + "/api/nothing", {})
    assert code == 404 and not res["ok"]


def test_historical_results_are_read_unchanged(base: str) -> None:
    code, body, _ = get(base + "/api/results")
    res = json.loads(body)
    assert code == 200
    if Path("results/final/e5/analysis/analysis.json").is_file():
        assert res["e5"]["records"] == 9750 and res["e5"]["physical_collisions"] == 0
        assert res["e6"]["records"] == 1760 and res["e6"]["scaling"]
