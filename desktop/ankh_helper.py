"""D239: tiny local helper inside the Paytience CLIENT app (stdlib only, no engine).

Runs ONLY on 127.0.0.1 with a random per-launch token. The owner's hosted Paytience page (and nothing else: CORS is
pinned to the server's origin) asks it to install + self-test the AnkhReflect NinjaTrader add-on on THIS PC, after the
secondary client pass was entered on the server. The pairing secret reaches the installer only via the ANKH_SECRET
environment variable, is never logged and is redacted from every stored output line. The add-on self-test is Sim-only.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCRIPT_NAME = "Install-AnkhReflect.ps1"
TIME_LIMIT_S = 20 * 60
MAX_LINES = 200
INTERPRETER: list[str] = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
_STATES = ("PASS", "FAIL", "INFO", "WAIT")
_ENV_KEEP = (
    "SYSTEMROOT",
    "WINDIR",
    "PATH",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMDATA",
    "COMSPEC",
    "HOMEDRIVE",
    "HOMEPATH",
    "USERNAME",
    "PSMODULEPATH",
    "HOME",
    "LANG",
)


def addon_dir(bundle: Path) -> Path | None:
    d = bundle / "addon" / "AnkhReflect"
    return d if (d / "setup" / SCRIPT_NAME).is_file() else None


def is_windows() -> bool:
    return sys.platform == "win32"


class Run:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = "idle"
        self.steps: list[dict[str, str]] = []
        self.lines: deque[str] = deque(maxlen=MAX_LINES)
        self.result = ""

    def status(self) -> dict[str, Any]:
        with self.lock:
            return {
                "state": self.state,
                "steps": [dict(s) for s in self.steps],
                "last_lines": list(self.lines),
                "result": self.result,
            }

    def add_line(self, raw: str, secret: str) -> None:
        line = raw.rstrip("\r\n")
        if secret:
            line = line.replace(secret, "••••")
        parts = line.split(" ", 4)
        with self.lock:
            self.lines.append(line)
            if len(parts) >= 4 and parts[0] == "STEP" and parts[3] in _STATES:
                step = {
                    "n": parts[1],
                    "name": parts[2],
                    "state": parts[3],
                    "message": parts[4] if len(parts) > 4 else "",
                }
                for s in self.steps:
                    if s["n"] == step["n"]:
                        s.update(step)
                        break
                else:
                    self.steps.append(step)
            elif len(parts) >= 2 and parts[0] == "RESULT" and parts[1] in ("PASS", "FAIL"):
                self.result = line.split(" ", 2)[2] if len(parts) > 2 else parts[1]


def run_installer(run: Run, cmd: list[str], secret: str) -> None:
    env = {k: v for k, v in os.environ.items() if k.upper() in _ENV_KEEP}
    env["ANKH_SECRET"] = secret
    timed_out = threading.Event()
    code: int | None = None
    try:
        proc = subprocess.Popen(  # noqa: S603 — fixed interpreter + our bundled script, no shell
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        def _kill() -> None:
            timed_out.set()
            proc.kill()

        timer = threading.Timer(TIME_LIMIT_S, _kill)
        timer.daemon = True
        timer.start()
        try:
            assert proc.stdout is not None
            for raw in proc.stdout:
                run.add_line(raw, secret)
            code = proc.wait()
        finally:
            timer.cancel()
    except OSError as e:
        run.add_line(f"cannot start PowerShell ({type(e).__name__})", secret)
    with run.lock:
        if timed_out.is_set():
            run.state, run.result = "fail", f"stopped: took longer than {TIME_LIMIT_S // 60} minutes"
        elif code == 0:
            run.state, run.result = "pass", run.result or "AnkhReflect installed and self-test passed"
        else:
            run.state = "fail"
            default = (
                "NinjaTrader 8 not found — install it and start it once, then try again"
                if code == 2
                else f"setup failed (exit {code})"
            )
            run.result = run.result or default


class Helper:
    def __init__(self, server_url: str, bundle: Path) -> None:
        u = urlsplit(server_url)
        self.origin = f"{u.scheme}://{u.netloc}"
        self.host = u.netloc
        self.bundle = bundle
        self.token = secrets.token_urlsafe(24)
        self.run = Run()
        self.httpd: ThreadingHTTPServer | None = None

    def start(self) -> int:
        helper = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:  # never log requests (a body may hold the secret)
                return

            def _cors(self) -> None:
                if self.headers.get("Origin") == helper.origin:
                    self.send_header("Access-Control-Allow-Origin", helper.origin)
                    self.send_header("Access-Control-Allow-Headers", "content-type, x-helper-token")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST")
                    self.send_header("Access-Control-Allow-Private-Network", "true")
                    self.send_header("Vary", "Origin")

            def _send(self, code: int, body: dict[str, Any]) -> None:
                data = json.dumps(body).encode()
                self.send_response(code)
                self._cors()
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _ok(self) -> bool:
                if self.headers.get("Origin") != helper.origin or self.headers.get("X-Helper-Token") != helper.token:
                    self._send(403, {"detail": "not allowed"})
                    return False
                return True

            def do_OPTIONS(self) -> None:
                self.send_response(204)
                self._cors()
                self.end_headers()

            def do_GET(self) -> None:
                if self.path != "/status":
                    self._send(404, {"detail": "not found"})
                elif self._ok():
                    self._send(200, helper.run.status())

            def do_POST(self) -> None:
                if self.path != "/setup":
                    self._send(404, {"detail": "not found"})
                    return
                if not self._ok():
                    return
                try:
                    n = min(int(self.headers.get("Content-Length", "0")), 4096)
                    body = json.loads(self.rfile.read(n) or b"{}")
                except ValueError:
                    self._send(400, {"detail": "bad request"})
                    return
                code, out = helper.start_setup(str(body.get("secret", "")), str(body.get("server_url", "")))
                self._send(code, out)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True, name="ankh-helper").start()
        return int(self.httpd.server_address[1])

    def start_setup(self, secret: str, server_url: str) -> tuple[int, dict[str, Any]]:
        u = urlsplit(server_url)
        if u.scheme not in ("wss", "ws") or u.netloc != self.host or u.path != "/api/ankh/ws":
            return 400, {"detail": "server address does not match this Paytience server"}
        if len(secret) < 32:
            return 400, {"detail": "pairing secret missing"}
        if not is_windows():
            return 400, {"detail": "the add-on setup only runs on the Windows PC where NinjaTrader 8 is installed"}
        d = addon_dir(self.bundle)
        if d is None:
            return 400, {"detail": f"the add-on setup files ({SCRIPT_NAME}) are not in this Paytience copy"}
        with self.run.lock:
            if self.run.state == "running":
                return 409, {"detail": "the setup is already running"}
            self.run.state, self.run.result, self.run.steps = "running", "", []
            self.run.lines = deque(maxlen=MAX_LINES)
        cmd = [
            *INTERPRETER,
            str(d / "setup" / SCRIPT_NAME),
            "-NonInteractive",
            "-ServerUrl",
            server_url,
            "-SecretFromEnv",
            "ANKH_SECRET",
        ]
        threading.Thread(target=run_installer, args=(self.run, cmd, secret), daemon=True).start()
        return 200, {"started": True}
