"""Stub of Ollama's ``/api/tags``, ``/api/show`` and ``/api/chat``."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import TracebackType
from typing import Any

MODEL = "muse-glimmer-1.5:latest"


class FakeOllama:
    def __init__(self) -> None:
        self.models = [MODEL]
        self.show: dict[str, Any] = {
            "capabilities": ["completion", "thinking"],
            "thinking": {"values": ["low", "medium", "high"], "default": "medium"},
            "model_info": {"x.context_length": 1_048_576},
        }
        self.chat_body: bytes = json.dumps({
            "message": {"content": "{}", "thinking": "hm"},
            "prompt_eval_count": 12, "eval_count": 34, "eval_duration": 2_000_000_000,
            "prompt_eval_duration": 1_000_000_000,
        }).encode()
        self.stream_chunks: list[dict[str, Any]] | None = None
        self.delay = 0.0
        self.requests: list[dict[str, Any]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, body: bytes) -> None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                self._send(json.dumps({"models": [{"name": m} for m in fake.models]}).encode())

            def do_POST(self) -> None:
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append({"path": self.path, **request})
                if self.path == "/api/show":
                    self._send(json.dumps(fake.show).encode())
                    return
                time.sleep(fake.delay)
                if request.get("stream") and fake.stream_chunks is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.end_headers()
                    for chunk in fake.stream_chunks:
                        self.wfile.write(json.dumps(chunk).encode() + b"\n")
                    return
                self._send(fake.chat_body)

            def log_message(self, *_args: object) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self) -> FakeOllama:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(
        self, kind: type[BaseException] | None, value: BaseException | None, trace: TracebackType | None
    ) -> None:
        self._server.shutdown()
        self._server.server_close()
