import json
import os
import platform
import socket
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

START_TIME = time.time()
PINGS = 0


def is_rootfs_readonly() -> bool:
    try:
        with open("/deployable_ro_probe", "w", encoding="utf-8") as f:
            f.write("x")
        os.remove("/deployable_ro_probe")
        return False
    except OSError:
        return True


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Status Board — Hosted on Deployable</title>
  <style>
    body { margin: 0; font-family: system-ui, sans-serif; background: #0c1222; color: #f1f5f9; padding: 32px; max-width: 700px; margin-inline: auto; }
    h1 { margin: 0 0 6px; color: #34d399; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 20px 0; }
    .card { background: #162033; border: 1px solid #2b3b55; border-radius: 10px; padding: 14px; }
    .label { color: #94a3b8; font-size: 0.78rem; text-transform: uppercase; }
    .val { font-size: 1.2rem; font-weight: 700; margin-top: 4px; color: #e2e8f0; }
    button { background: #059669; color: #fff; border: 0; border-radius: 8px; padding: 10px 16px; font-weight: 600; cursor: pointer; }
  </style>
</head>
<body>
  <h1>Status Board (Python 3.12)</h1>
  <div class="cards" id="cards">Loading...</div>
  <button onclick="sendPing()">Send Live Ping</button>
  <script>
    async function load() {
      const res = await fetch('./api/status');
      const d = await res.json();
      const items = [
        ['Runtime', 'Python ' + d.python],
        ['Container UID', d.uid + (d.uid > 0 ? ' (non-root)' : ' (ROOT)')],
        ['Read-Only RootFS', d.readOnlyRootFs ? 'Enforced' : 'Writable'],
        ['APP_ENV', d.env],
        ['Hostname', d.hostname],
        ['Live Pings', d.pings]
      ];
      document.getElementById('cards').innerHTML = items
        .map(([k, v]) => '<div class="card"><div class="label">' + k + '</div><div class="val">' + v + '</div></div>')
        .join('');
    }
    async function sendPing() {
      await fetch('./api/ping', { method: 'POST' });
      load();
    }
    load();
  </script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", ""):
            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/healthz":
            self._send_json(200, {"ok": True, "app": "status-board"})
            return
        if self.path == "/api/status":
            self._send_json(200, {
                "app": "status-board",
                "python": platform.python_version(),
                "uid": os.getuid(),
                "readOnlyRootFs": is_rootfs_readonly(),
                "env": os.environ.get("APP_ENV", "development"),
                "hostname": socket.gethostname(),
                "uptimeSeconds": round(time.time() - START_TIME, 1),
                "pings": PINGS,
            })
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        global PINGS
        if self.path == "/api/ping":
            PINGS += 1
            print(f"status-board ping #{PINGS} handled by uid={os.getuid()}", flush=True)
            self._send_json(200, {"pings": PINGS})
            return
        self._send_json(404, {"error": "not found"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"status-board listening on :{port} uid={os.getuid()} ro_rootfs={is_rootfs_readonly()}", flush=True)
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
