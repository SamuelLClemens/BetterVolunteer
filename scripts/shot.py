"""Screenshots with headless Chrome over CDP (stdlib only): real layout at phone and desktop widths, saved as PNG files."""
# Usage: uv run python scripts/shot.py [--serve] [--cookie sessionid=<value>] [--ready '<js>'] [--widths 375,1280] [--insets] [--themes light,dark] /en/ /he/
# Prints one line per screenshot: the file path, size, theme and whether the page scrolls sideways.
# Sideways scroll is scrollWidth minus clientWidth: on a phone emulation innerWidth grows with the page, so it hid a 420 px page on a 375 px screen (BV-P1).

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHROME = (  # BV_CHROME, else the first of these that exists (the Mac app, then the Linux names CI has)
    os.environ.get("BV_CHROME")
    or next(
        (
            c
            for c in (
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                shutil.which("google-chrome"),
                shutil.which("chromium"),
            )
            if c and os.path.exists(c)
        ),
        "",
    )
)
# A lazy image far below the fold is never fetched, so WAIT_JS would wait for it for ever: fetch them all first.
EAGER_JS = "document.querySelectorAll('img[loading=lazy]').forEach(i => { i.loading = 'eager'; })"
WAIT_JS = (
    "Promise.all([document.fonts.ready, ...[...document.images].map(i => i.complete ? 1 :"
    " new Promise(r => { i.onload = i.onerror = r; }))]).then(() => 1)"
)


class CDP:
    """Minimal DevTools websocket client: masked client frames and no Origin header."""

    def __init__(self, ws_url):
        host_port, path = ws_url[len("ws://") :].split("/", 1)
        host, port = host_port.rsplit(":", 1)
        self.sock = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        request = (
            f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(request.encode())
        data = b""
        while b"\r\n\r\n" not in data:
            data += self.sock.recv(4096)
        head, self.buf = data.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise RuntimeError(head.decode(errors="replace"))
        self.next_id = 0

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(1 << 20)
            if not chunk:
                raise ConnectionError("DevTools connection closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _send(self, payload, opcode=0x1):
        n = len(payload)
        if n < 126:
            head = struct.pack(">BB", 0x80 | opcode, 0x80 | n)
        elif n < 65536:
            head = struct.pack(">BBH", 0x80 | opcode, 0x80 | 126, n)
        else:
            head = struct.pack(">BBQ", 0x80 | opcode, 0x80 | 127, n)
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def _message(self):
        parts = []
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b2 & 0x80 else None
            payload = self._read(n)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if b1 & 0x0F == 0x9:
                self._send(payload, 0xA)
                continue
            if b1 & 0x0F == 0x8:
                raise ConnectionError("DevTools closed the connection")
            parts.append(payload)
            if b1 & 0x80:
                return json.loads(b"".join(parts))

    def call(self, method, **params):
        self.next_id += 1
        self._send(json.dumps({"id": self.next_id, "method": method, "params": params}).encode())
        while True:
            message = self._message()
            if message.get("id") == self.next_id:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    def value(self, expression, wait=False):
        result = self.call(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=wait
        )
        return result.get("result", {}).get("value")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_http(url, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                return response.read()
        except OSError:
            time.sleep(0.3)
    raise TimeoutError(url)


def start_server(port):
    env = dict(os.environ, DJANGO_SETTINGS_MODULE="config.settings.dev")
    quiet = {"cwd": ROOT, "env": env, "stdout": subprocess.DEVNULL}
    subprocess.run([sys.executable, "scripts/i18n.py", "compile"], check=True, **quiet)
    subprocess.run([sys.executable, "manage.py", "migrate", "--noinput"], check=True, **quiet)
    subprocess.run([sys.executable, "manage.py", "createcachetable"], check=True, **quiet)
    server = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", "--noreload", f"127.0.0.1:{port}"],
        stderr=subprocess.DEVNULL,
        **quiet,
    )
    wait_http(f"http://127.0.0.1:{port}/health")
    return server


def start_chrome():
    port = free_port()
    profile = tempfile.mkdtemp(prefix="bv-shot-")
    args = [
        CHROME,
        "--headless=new",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile}",
    ]
    args += [
        "--no-first-run",
        "--no-default-browser-check",
        "--hide-scrollbars",
        "--force-color-profile=srgb",
    ]
    chrome = subprocess.Popen(
        [*args, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    wait_http(f"http://127.0.0.1:{port}/json/version")
    request = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?about:blank", method="PUT")
    with urllib.request.urlopen(request, timeout=10) as response:
        target = json.loads(response.read())
    return chrome, profile, CDP(target["webSocketDebuggerUrl"])


def shoot(cdp, url, width, theme, out_dir, ready_js=None, insets=False):
    mobile = width < 768
    if insets and mobile:  # iPhone Home Screen: status bar 47 px, home indicator 34 px
        cdp.call("Emulation.setSafeAreaInsetsOverride", insets={"top": 47, "bottom": 34})
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        width=width,
        height=812 if mobile else 900,
        deviceScaleFactor=1,
        mobile=mobile,
    )
    cdp.call(
        "Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}]
    )
    cdp.call("Page.navigate", url="about:blank")
    cdp.call("Page.navigate", url=url)
    ready = f"location.href === {json.dumps(url)} && document.readyState === 'complete'"
    for _ in range(150):
        if cdp.value(ready):
            break
        time.sleep(0.1)
    cdp.value(EAGER_JS)
    cdp.value(WAIT_JS, wait=True)
    for _ in range(200 if ready_js else 0):  # pages that finish drawing late (the map)
        if cdp.value(ready_js):
            break
        time.sleep(0.1)
    overflow = cdp.value(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    sideways = overflow > 0
    slug = url.split("://", 1)[1].split("/", 1)[1].strip("/").replace("/", "-") or "root"
    stem = out_dir / f"{slug}-{width}-{theme}"
    capture(cdp, width, 812 if mobile else 900, Path(f"{stem}-fold.png"))  # first screen, as seen
    height = 0
    for _ in range(3):  # grow the viewport to the page so sticky and fixed bars sit at its edges
        measured = min(int(cdp.call("Page.getLayoutMetrics")["cssContentSize"]["height"]), 8000)
        if measured == height:
            break
        height = measured
        metrics = {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile}
        cdp.call("Emulation.setDeviceMetricsOverride", **metrics)
        cdp.value(
            "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))", wait=True
        )
    path = Path(f"{stem}.png")
    capture(cdp, width, height, path)
    return path, height, sideways, overflow


def capture(cdp, width, height, path):
    clip = {"x": 0, "y": 0, "width": width, "height": height, "scale": 1}
    path.write_bytes(
        base64.b64decode(cdp.call("Page.captureScreenshot", format="png", clip=clip)["data"])
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+")
    parser.add_argument(
        "--serve", action="store_true", help="start a temporary local server for this run"
    )
    parser.add_argument(
        "--cookie",
        action="append",
        help="NAME=VALUE cookie sent to the local site, e.g. a dev session to see signed-in pages; repeat it for more (a session and bv_market=IL)",
    )
    parser.add_argument(
        "--ready", help="JavaScript that is true once the page has finished drawing"
    )
    parser.add_argument(
        "--insets",
        action="store_true",
        help="emulate iPhone safe-area insets (47 top, 34 bottom) at phone widths",
    )
    parser.add_argument("--base", default="http://127.0.0.1:8770")
    parser.add_argument("--widths", default="375,1280")
    parser.add_argument("--themes", default="light")
    parser.add_argument("--out", default=str(ROOT / ".shots"))
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    server, base = None, args.base
    if args.serve:
        port = free_port()
        server, base = start_server(port), f"http://127.0.0.1:{port}"
    chrome, profile, cdp = start_chrome()
    try:
        for cookie in args.cookie or []:
            name, _sep, value = cookie.partition("=")
            cdp.call("Network.setCookie", name=name, value=value, url=base + "/")
        for path in args.paths:
            for width in (int(w) for w in args.widths.split(",")):
                for theme in args.themes.split(","):
                    file, height, sideways, overflow = shoot(
                        cdp, base + path, width, theme, out_dir, args.ready, args.insets
                    )
                    print(
                        f"{file}  ({width}x{height}, {theme}, sideways scroll: {'YES' if sideways else 'no'}, overflow {overflow} px)"
                    )
    finally:
        chrome.terminate()
        if server:
            server.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
