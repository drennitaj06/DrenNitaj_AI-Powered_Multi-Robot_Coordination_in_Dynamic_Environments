"""A minimal Chrome DevTools Protocol client (standard library only).

Starts a headless Chromium-family browser (Microsoft Edge or Google Chrome) with a private,
temporary profile, attaches to its first page over a WebSocket, and offers the few calls the
dashboard campaign needs: evaluate JavaScript in the page, navigate, and capture PNG screenshots.
No browser extension, no automation framework and no network access beyond 127.0.0.1.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

BROWSERS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/usr/bin/microsoft-edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
)

# Collects uncaught errors, rejected promises and console.error calls of the page (per document).
ERROR_HOOK = """
window.__campaign_errors = [];
window.addEventListener("error", e => window.__campaign_errors.push("error: " + e.message));
window.addEventListener("unhandledrejection",
  e => window.__campaign_errors.push("unhandled rejection: " + String(e.reason)));
(() => { const ce = console.error.bind(console);
  console.error = (...a) => { window.__campaign_errors.push("console.error: " + a.map(String).join(" ")); ce(...a); }; })();
"""


def find_browser(explicit: str | None = None) -> str:
    for cand in (explicit,) if explicit else BROWSERS:
        if cand and Path(cand).is_file():
            return cand
    for name in ("msedge", "microsoft-edge", "google-chrome", "chromium", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("no Microsoft Edge or Google Chrome found; pass --browser PATH")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _WebSocket:
    """Just enough of RFC 6455 for one local DevTools connection (text frames, client masking)."""

    def __init__(self, url: str) -> None:
        if not url.startswith("ws://"):
            raise ValueError(url)
        host, _, path = url[5:].partition("/")
        h, _, p = host.partition(":")
        self.sock = socket.create_connection((h, int(p)), timeout=300)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            (
                f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("DevTools closed the connection during the handshake")
            resp += chunk
        if b" 101 " not in resp.split(b"\r\n")[0]:
            raise ConnectionError(resp[:200].decode("latin-1"))
        self.buf = resp.split(b"\r\n\r\n", 1)[1]

    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(1 << 20)
            if not chunk:
                raise ConnectionError("DevTools connection closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text: str) -> None:
        data = text.encode()
        mask = os.urandom(4)
        n = len(data)
        head = bytes([0x81])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self) -> str:
        msg = b""
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            msg += self._read(n)
            if b0 & 0x80:
                return msg.decode("utf-8", "replace")

    def close(self) -> None:
        self.sock.close()


class Browser:
    """A headless browser with one page (context manager)."""

    def __init__(self, executable: str, width: int = 1680, height: int = 1050) -> None:
        self.width, self.height = width, height
        self.port = free_port()
        self.profile = tempfile.mkdtemp(prefix="robocoord-campaign-browser-")
        self.proc = subprocess.Popen(
            [
                executable,
                "--headless=new",
                f"--remote-debugging-port={self.port}",
                f"--user-data-dir={self.profile}",
                "--no-first-run",
                "--no-default-browser-check",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._id = 0
        page = None
        for _ in range(150):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json") as r:
                    pages = json.load(r)
                page = next(p for p in pages if p.get("type") == "page")
                break
            except Exception:
                time.sleep(0.2)
        if page is None:
            self.close()
            raise RuntimeError("the headless browser did not start")
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version") as r:
            self.version: dict[str, Any] = json.load(r)
        self.ws = _WebSocket(page["webSocketDebuggerUrl"])
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument", {"source": ERROR_HOOK})
        self.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False},
        )

    def __enter__(self) -> Browser:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return dict(m.get("result", {}))

    def evaluate(self, expression: str) -> Any:
        """Evaluate in the page (promises awaited); a page exception is raised here."""
        r = self.call(
            "Runtime.evaluate",
            {"expression": expression, "awaitPromise": True, "returnByValue": True},
        )
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError(f"page error: {d.get('exception', {}).get('description', d)}")
        return r.get("result", {}).get("value")

    def wait_for(self, expression: str, timeout: float, interval: float = 0.25) -> float:
        """Poll a boolean page expression; returns the seconds waited or raises TimeoutError."""
        t0 = time.monotonic()
        while not self.evaluate(expression):
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(f"timed out after {timeout:.0f} s waiting for {expression}")
            time.sleep(interval)
        return time.monotonic() - t0

    def navigate(self, url: str, settle: float = 2.0) -> None:
        self.call("Page.navigate", {"url": url})
        time.sleep(settle)

    def screenshot_full_page(self) -> bytes:
        """The whole page at its current layout height (CSS pixels = image pixels)."""
        size = self.call("Page.getLayoutMetrics")["cssContentSize"]
        height = max(self.height, round(size["height"]))
        data = self.call(
            "Page.captureScreenshot",
            {
                "format": "png",
                "captureBeyondViewport": True,
                "clip": {"x": 0, "y": 0, "width": self.width, "height": height, "scale": 1},
            },
        )["data"]
        self.evaluate("window.scrollTo(0, 0)")
        return base64.b64decode(data)

    def close(self) -> None:
        """Close the browser through DevTools (``Browser.close`` ends all of its processes; the
        process started here can be only a launcher), then remove the temporary profile."""
        ws = getattr(self, "ws", None)
        if ws is not None:
            with contextlib.suppress(OSError):
                ws.close()
        version = getattr(self, "version", None)
        if version and version.get("webSocketDebuggerUrl"):
            with contextlib.suppress(Exception):
                bws = _WebSocket(version["webSocketDebuggerUrl"])
                bws.send(json.dumps({"id": 1, "method": "Browser.close"}))
                with contextlib.suppress(Exception):
                    bws.recv()
                bws.close()
        if self.proc.poll() is None:
            self.proc.terminate()
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        for _ in range(40):  # the profile is free once every browser process has exited
            shutil.rmtree(self.profile, ignore_errors=True)  # the temporary profile only
            if not os.path.exists(self.profile):
                break
            time.sleep(0.25)
