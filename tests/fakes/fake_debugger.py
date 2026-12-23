"""Stand-in for the game's UI debugger: ``GET /json`` plus one WebSocket evaluation.

``handler`` receives the decoded JavaScript and returns the reply envelope
(``{"ok": ...}`` or ``{"error": ...}``), or None to drop the connection.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import socketserver
import struct
import threading
import urllib.parse
from collections.abc import Callable
from types import TracebackType
from typing import Any

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_SOURCE = re.compile(r"decodeURIComponent\('([^']*)'\)")


class FakeDebugger:
    def __init__(self, handler: Callable[[str], dict[str, Any] | None]) -> None:
        self.commands: list[str] = []
        fake = self

        class Connection(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                request = self.rfile.readline().decode()
                headers = {}
                while (line := self.rfile.readline().decode().strip()):
                    name, _, value = line.partition(":")
                    headers[name.lower()] = value.strip()
                if request.startswith("GET /json HTTP"):
                    self._send_targets()
                    return
                accept = base64.b64encode(hashlib.sha1((headers["sec-websocket-key"] + _GUID).encode()).digest())
                self.wfile.write(
                    b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n"
                )
                message = json.loads(self._read_frame())
                match = _SOURCE.search(message["params"]["expression"])
                assert match
                javascript = urllib.parse.unquote(match.group(1))
                fake.commands.append(javascript)
                reply = handler(javascript)
                if reply is not None:
                    self._write_frame(json.dumps(
                        {"id": message["id"], "result": {"result": {"type": "string", "value": json.dumps(reply)}}}
                    ).encode())

            def _send_targets(self) -> None:
                body = json.dumps([{"webSocketDebuggerUrl": f"ws://127.0.0.1:{fake.port}/page/0"}]).encode()
                self.wfile.write(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                    + f"Content-Length: {len(body)}\r\n\r\n".encode() + body
                )

            def _read_frame(self) -> bytes:
                _, second = self.rfile.read(2)
                length = second & 0x7F
                if length == 126:
                    length = struct.unpack(">H", self.rfile.read(2))[0]
                elif length == 127:
                    length = struct.unpack(">Q", self.rfile.read(8))[0]
                mask = self.rfile.read(4)
                return bytes(b ^ mask[i % 4] for i, b in enumerate(self.rfile.read(length)))

            def _write_frame(self, data: bytes) -> None:
                if len(data) < 126:
                    header = bytes([0x81, len(data)])
                elif len(data) < 65536:
                    header = bytes([0x81, 126]) + struct.pack(">H", len(data))
                else:
                    header = bytes([0x81, 127]) + struct.pack(">Q", len(data))
                self.wfile.write(header + data)

        self._server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Connection)
        self._server.daemon_threads = True
        self.port: int = self._server.server_address[1]

    def __enter__(self) -> FakeDebugger:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(
        self, kind: type[BaseException] | None, value: BaseException | None, trace: TracebackType | None
    ) -> None:
        self._server.shutdown()
        self._server.server_close()
