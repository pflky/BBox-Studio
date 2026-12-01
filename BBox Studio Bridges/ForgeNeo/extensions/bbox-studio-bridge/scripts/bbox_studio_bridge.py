"""
BBox Studio → Forge Neo / AUTOMATIC1111 silent bridge.

Tab-less extension: starts a local HTTP server on 127.0.0.1:18982.
When BBox Studio POSTs a prompt, the companion JavaScript picks it up and
writes it into the txt2img positive prompt field.

No UI tab is registered — the extension is invisible except for the HTTP bridge.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

BBOX_FORGE_PORT = 18982
_HOST = "127.0.0.1"

_lock = threading.Lock()
_latest_prompt: str = ""
_prompt_version: int = 0
_server: Optional[ThreadingHTTPServer] = None


def get_state():
    with _lock:
        return _latest_prompt, _prompt_version


def set_prompt(text: str) -> None:
    global _latest_prompt, _prompt_version
    text = text if isinstance(text, str) else str(text)
    with _lock:
        _latest_prompt = text
        _prompt_version += 1


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/bbox/ping", "/ping", "/"):
            body = b"ok"
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path in ("/bbox/prompt", "/prompt"):
            text, ver = get_state()
            payload = json.dumps(
                {"prompt": text, "version": ver}, ensure_ascii=False
            ).encode("utf-8")
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        self.send_response(404)
        self._cors()
        self.end_headers()

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/bbox/prompt", "/prompt"):
            self.send_response(404)
            self._cors()
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        text = ""
        try:
            ctype = (self.headers.get("Content-Type") or "").lower()
            if "json" in ctype:
                obj = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(obj, dict):
                    text = str(obj.get("prompt") or obj.get("text") or obj.get("json") or "")
                else:
                    text = str(obj)
            else:
                text = raw.decode("utf-8", errors="replace")
        except Exception:
            text = raw.decode("utf-8", errors="replace")
        set_prompt(text.strip())
        body = b'{"ok":true}'
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _start_server():
    global _server
    if _server is not None:
        return

    def _run():
        global _server
        try:
            httpd = ThreadingHTTPServer((_HOST, BBOX_FORGE_PORT), _Handler)
            httpd.daemon_threads = True
            _server = httpd
            httpd.serve_forever(poll_interval=0.5)
        except OSError:
            _server = None
        except Exception:
            _server = None

    t = threading.Thread(target=_run, name="BBoxStudioForgeBridge", daemon=True)
    t.start()


def _on_app_started(demo=None, app=None):
    _start_server()


# Prefer script_callbacks when available (Forge / A1111)
try:
    from modules import script_callbacks

    script_callbacks.on_app_started(_on_app_started)
except Exception:
    # Fallback: start immediately when the script is imported
    _start_server()

# Also start on import so ping works even before UI is fully up
_start_server()
