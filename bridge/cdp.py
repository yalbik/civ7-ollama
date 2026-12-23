"""Client for the game's UI debugger (Chrome DevTools Protocol, TCP 9444).

The UI debugger stays available in hotseat games, where the game closes
FireTuner (see ``spikes.md`` 0.2). ``ghost-ng/FiretunerTerminal`` documented
this behaviour first.

Every call opens its own WebSocket, so UI reloads never leave a stale socket
behind. A call that may already have reached the game is only re-sent when it
is marked idempotent, so an operation request can never be issued twice.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Any

import websocket

DEFAULT_PORT = 9444


class GameLinkError(Exception):
    pass


class GameConnectionError(GameLinkError):
    pass


class GameTimeout(GameLinkError):
    pass


class GameJsError(GameLinkError):
    """The evaluated JavaScript threw."""


def wrap_javascript(js: str) -> str:
    """Wrap ``js`` so it always returns a JSON string holding ``ok`` or ``error``."""
    encoded = urllib.parse.quote(js, safe="")
    return (
        "(()=>{try{"
        f"const v=(0,eval)(decodeURIComponent('{encoded}'));"
        "return JSON.stringify({ok:v===undefined?null:v})"
        "}catch(e){return JSON.stringify({error:String(e)+(e&&e.stack?' '+e.stack:'')})}})()"
    )


class GameLink:
    def __init__(self, host: str = "127.0.0.1", port: int = DEFAULT_PORT, connect_timeout: float = 5.0) -> None:
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout

    def _connect(self) -> websocket.WebSocket:
        url = f"http://{self.host}:{self.port}/json"
        try:
            # The debugger is local; never route it through a system proxy.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(url, timeout=self.connect_timeout) as response:
                targets = json.load(response)
            if not targets:
                raise GameConnectionError("the UI debugger has no page to attach to")
            return websocket.create_connection(
                targets[0]["webSocketDebuggerUrl"],
                timeout=self.connect_timeout,
                suppress_origin=True,
                http_no_proxy=[self.host],
            )
        except (OSError, ValueError, KeyError, websocket.WebSocketException) as exc:
            raise GameConnectionError(f"cannot reach the game UI debugger at {url}: {exc}") from exc

    def call(self, js: str, *, timeout: float = 30.0, idempotent: bool = True) -> Any:
        """Evaluate ``js`` in the game UI and return its JSON-decoded value."""
        attempts = 3
        for attempt in range(1, attempts + 1):
            sent = False
            socket_: websocket.WebSocket | None = None
            try:
                socket_ = self._connect()
                socket_.settimeout(timeout)
                sent = True
                socket_.send(json.dumps({
                    "id": 1,
                    "method": "Runtime.evaluate",
                    "params": {"expression": wrap_javascript(js), "returnByValue": True},
                }))
                return self._read_result(socket_, timeout)
            except websocket.WebSocketTimeoutException as exc:
                raise GameTimeout(f"the game did not answer within {timeout:.0f} s") from exc
            except (GameConnectionError, OSError, websocket.WebSocketException) as exc:
                if attempt == attempts or (sent and not idempotent):
                    raise GameConnectionError(str(exc)) from exc
                time.sleep(0.5 * attempt)
            finally:
                if socket_ is not None:
                    socket_.close()
        raise AssertionError("unreachable")

    @staticmethod
    def _read_result(socket_: websocket.WebSocket, timeout: float) -> Any:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            raw = socket_.recv()
            if not raw:
                raise GameConnectionError("the UI debugger closed the connection")
            message = json.loads(raw)
            if message.get("id") != 1:
                continue
            result = message.get("result", {})
            if "error" in message or "exceptionDetails" in result:
                raise GameJsError(json.dumps(message.get("error") or result["exceptionDetails"])[:800])
            reply = json.loads(result["result"]["value"])
            if "error" in reply:
                raise GameJsError(reply["error"][:800])
            return reply["ok"]
        raise GameTimeout(f"the game did not answer within {timeout:.0f} s")
