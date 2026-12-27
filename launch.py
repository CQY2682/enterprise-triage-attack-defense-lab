"""One-click local launcher for the Enterprise Triage Attack-to-Defense Lab.

Uses Python standard library only:
  1. Auto-installs fastapi & uvicorn from requirements.txt only if missing.
  2. Finds 127.0.0.1:8000 or the next free localhost port.
  3. Starts uvicorn (app.main:app) as a child process.
  4. Waits until GET /api/metrics responds HTTP 200.
  5. Opens the UI in an app-style Edge/Chrome window (falling back to default browser).
  6. Gracefully terminates the server on Ctrl+C or window close.
"""

from __future__ import annotations

import argparse
import atexit
import importlib.util
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / "requirements.txt"
HOST = "127.0.0.1"
DEFAULT_PORT = 8000

_server_proc: subprocess.Popen[bytes] | None = None


def ensure_dependencies() -> None:
    missing = [pkg for pkg in ("fastapi", "uvicorn") if importlib.util.find_spec(pkg) is None]
    if not missing:
        return
    print(f"[Launcher] Missing dependencies: {', '.join(missing)}.")
    print(f"[Launcher] Installing from {REQUIREMENTS.name}...")
    res = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS)],
        cwd=str(ROOT),
    )
    if res.returncode != 0:
        raise RuntimeError(
            "Failed to install dependencies automatically. "
            "Check your internet connection or run: pip install -r requirements.txt"
        )


def is_port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(host: str = HOST, start_port: int = DEFAULT_PORT, max_tries: int = 50) -> int:
    for port in range(start_port, start_port + max_tries):
        if is_port_free(host, port):
            return port
    raise RuntimeError(f"No free localhost port found between {start_port} and {start_port + max_tries - 1}.")


def wait_for_health(url: str, proc: subprocess.Popen[bytes], timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    health_url = f"{url}/api/metrics"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Local server exited unexpectedly with code {proc.returncode}.")
        try:
            with opener.open(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for local server at {health_url}.")


def _find_app_browser() -> str | None:
    for name in ("msedge", "chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found

    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local_app, r"Google\Chrome\Application\chrome.exe") if local_app else "",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def open_app_window(url: str) -> None:
    browser = _find_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            pass
    webbrowser.open(url)


def terminate_server(proc: subprocess.Popen[bytes] | None = None) -> None:
    target = proc or _server_proc
    if target is None or target.poll() is not None:
        return
    try:
        target.terminate()
        target.wait(timeout=5)
    except subprocess.TimeoutExpired:
        target.kill()
        target.wait(timeout=3)
    except OSError:
        pass


def _handle_exit_signal(signum: int, _frame: object) -> None:
    print("\n[Launcher] Shutting down local server...")
    terminate_server()
    raise SystemExit(0)


def main() -> int:
    global _server_proc

    parser = argparse.ArgumentParser(description="Launch the Enterprise Triage Lab locally.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Preferred starting port (default: 8000).")
    parser.add_argument("--no-browser", action="store_true", help="Start server without opening a browser window.")
    parser.add_argument("--self-test", action="store_true", help="Start, verify health, and shut down cleanly.")
    args = parser.parse_args()

    os.chdir(ROOT)
    ensure_dependencies()

    port = find_free_port(HOST, args.port)
    if port != args.port:
        print(f"[Launcher] Port {args.port} is busy; using free port {port} instead.")

    url = f"http://{HOST}:{port}"
    print(f"[Launcher] Starting Enterprise Triage Lab on {url}...")

    _server_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
    )

    atexit.register(terminate_server)
    signal.signal(signal.SIGINT, _handle_exit_signal)
    signal.signal(signal.SIGTERM, _handle_exit_signal)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle_exit_signal)

    try:
        wait_for_health(url, _server_proc)
        if args.self_test:
            print(f"[Launcher] Self-test OK: {url}/api/metrics responded 200.")
            terminate_server(_server_proc)
            print("[Launcher] Graceful shutdown verified.")
            return 0

        if not args.no_browser:
            open_app_window(url)

        print("")
        print("===============================================================")
        print(f"  Lab running at {url} — close this window to stop")
        print("===============================================================")
        print("")

        while _server_proc.poll() is None:
            time.sleep(0.5)
        return _server_proc.returncode or 0
    except KeyboardInterrupt:
        print("\n[Launcher] Stopping server...")
        return 0
    finally:
        terminate_server(_server_proc)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(f"[Launcher] ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
