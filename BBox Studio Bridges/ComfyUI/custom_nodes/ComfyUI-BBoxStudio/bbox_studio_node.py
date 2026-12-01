"""
BBox Studio → ComfyUI bridge node.

HTTP server on 127.0.0.1:18981 receives prompts from BBox Studio.
Wire the STRING output into CLIP Text Encode (positive prompt).

The multiline "received" field is updated live by js/bbox_studio.js as soon as
a prompt arrives — no workflow queue required to see the text.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Tuple

BBOX_COMFY_PORT = 18981
_HOST = "127.0.0.1"

_lock = threading.Lock()
_latest_prompt: str = ""
_prompt_version: int = 0
_server: Optional[ThreadingHTTPServer] = None
_server_thread: Optional[threading.Thread] = None


def get_latest_prompt() -> Tuple[str, int]:
    with _lock:
        return _latest_prompt, _prompt_version


def set_latest_prompt(text: str) -> None:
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
            text, ver = get_latest_prompt()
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
                    text = str(
                        obj.get("prompt") or obj.get("text") or obj.get("json") or ""
                    )
                else:
                    text = str(obj)
            else:
                text = raw.decode("utf-8", errors="replace")
        except Exception:
            text = raw.decode("utf-8", errors="replace")
        set_latest_prompt(text.strip())
        body = b'{"ok":true}'
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_bridge_server() -> None:
    global _server, _server_thread
    if _server is not None:
        return

    def _run():
        global _server
        try:
            _server = ThreadingHTTPServer((_HOST, BBOX_COMFY_PORT), _Handler)
            _server.daemon_threads = True
            _server.serve_forever(poll_interval=0.5)
        except OSError:
            _server = None
        except Exception:
            _server = None

    _server_thread = threading.Thread(
        target=_run, name="BBoxStudioComfyBridge", daemon=True
    )
    _server_thread.start()


start_bridge_server()


class BBoxStudioPrompt:
    """Live prompt from BBox Studio → STRING output for positive encode."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "received": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "dynamicPrompts": False,
                    },
                ),
            },
            "optional": {
                "use_manual_override": ("BOOLEAN", {"default": False}),
                "manual_override": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "dynamicPrompts": False,
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "emit"
    CATEGORY = "BBox Studio"
    OUTPUT_NODE = False

    @classmethod
    def IS_CHANGED(cls, received="", use_manual_override=False, manual_override=""):
        _, ver = get_latest_prompt()
        return f"{ver}:{bool(use_manual_override)}:{hash(manual_override) if manual_override else 0}:{hash(received) if received else 0}"

    def emit(self, received="", use_manual_override=False, manual_override=""):
        if use_manual_override and (manual_override or "").strip():
            return ((manual_override or "").strip(),)
        text, _ = get_latest_prompt()
        if (text or "").strip():
            return (text,)
        return ((received or "").strip(),)


NODE_CLASS_MAPPINGS = {
    "BBoxStudioPrompt": BBoxStudioPrompt,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "BBoxStudioPrompt": "BBox Studio Prompt",
}
