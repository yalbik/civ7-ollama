"""Phase 0.4 probe server: logs whether in-game XHR / WebSocket actually reach localhost."""

from __future__ import annotations

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8765
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class Handler(BaseHTTPRequestHandler):
    def _log_request_details(self) -> None:
        print(f"{self.command} {self.path} from={self.client_address[0]} headers={dict(self.headers)}", flush=True)

    def do_GET(self) -> None:
        self._log_request_details()
        key = self.headers.get("Sec-WebSocket-Key")
        if key:
            accept = base64.b64encode(hashlib.sha1((key + _WS_GUID).encode()).digest()).decode()
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            message = b"hello-from-server"
            self.wfile.write(bytes([0x81, len(message)]) + message)
            self.wfile.flush()
            self.close_connection = True
            return
        self._reply(b'{"probe":"ok"}')

    def do_POST(self) -> None:
        self._log_request_details()
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        print(f"body={body[:200]!r}", flush=True)
        self._reply(b'{"probe":"posted"}')

    def do_OPTIONS(self) -> None:
        self._log_request_details()
        self._reply(b"")

    def _reply(self, payload: bytes) -> None:
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args: object) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
