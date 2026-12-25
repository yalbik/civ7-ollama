"""Ollama ``/api/chat`` client with startup validation of the model and thinking level."""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from bridge.config import OllamaConfig


class OllamaError(Exception):
    pass


class OllamaUnavailable(OllamaError):
    pass


class OllamaTimeout(OllamaError):
    pass


class OllamaBadResponse(OllamaError):
    pass


class ModelNotFound(OllamaError):
    pass


@dataclass(frozen=True)
class Reply:
    content: str
    thinking: str
    # Ollama generation stats; zero when the server did not report them.
    # eval_count is every generated token (thinking included); eval_duration
    # is the nanoseconds spent generating, so speed is eval_count / duration.
    prompt_tokens: int = 0
    eval_tokens: int = 0
    eval_duration_ns: int = 0
    prompt_eval_duration_ns: int = 0


class ModelClient(Protocol):
    # timeout None means no socket timeout; the caller decided the cap.
    # on_chunk, when given, receives (thinking piece, content piece) as the
    # model generates them, so the log can show the thought as it happens.
    def chat(self, system: str, user: str, schema: dict[str, Any], *, temperature: float,
             timeout: float | None, on_chunk: Callable[[str, str], None] | None = None) -> Reply: ...


class OllamaClient:
    def __init__(self, config: OllamaConfig) -> None:
        self.config = config
        self.think: bool | str = config.think
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _request(self, path: str, body: dict[str, Any] | None, timeout: float | None) -> Any:
        url = self.config.base_url.rstrip("/") + path
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
        try:
            with self._opener.open(request, timeout=timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise OllamaBadResponse(f"Ollama {path} returned HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise OllamaTimeout(f"Ollama {path} did not answer in time") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise OllamaTimeout(f"Ollama {path} did not answer in time") from exc
            raise OllamaUnavailable(f"Ollama is not reachable at {self.config.base_url}: {exc.reason}") from exc
        except OSError as exc:
            raise OllamaUnavailable(f"Ollama is not reachable at {self.config.base_url}: {exc}") from exc
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise OllamaBadResponse(f"Ollama {path} returned something that is not JSON") from exc

    def installed_models(self) -> list[str]:
        reply = self._request("/api/tags", None, 30)
        return sorted(m["name"] for m in reply.get("models", []))

    def think_levels(self, model: str) -> list[str]:
        shown = self._request("/api/show", {"model": model}, 60)
        return list((shown.get("thinking") or {}).get("values") or [])

    def validate(self, warn: Callable[[str], None]) -> None:
        """Fail loudly on a missing model; never substitute another one."""
        installed = self.installed_models()
        if self.config.model not in installed:
            listing = "\n  ".join(installed) or "(none)"
            raise ModelNotFound(
                f"model '{self.config.model}' is not installed in Ollama. Run "
                f"'ollama pull {self.config.model}' or set ollama.model to one of:\n  {listing}"
            )
        shown = self._request("/api/show", {"model": self.config.model}, 60)
        capabilities = shown.get("capabilities") or []
        thinking = shown.get("thinking") or {}
        levels = thinking.get("values") or []
        self.think = self.config.think
        if self.think is not False and "thinking" not in capabilities:
            warn(f"{self.config.model} cannot think; continuing with thinking off")
            self.think = False
        elif isinstance(self.think, str) and self.think not in levels:
            default = thinking.get("default", True)
            warn(f"thinking level '{self.think}' is not supported (supported: {levels}); using '{default}'")
            self.think = default
        native = next((v for k, v in (shown.get("model_info") or {}).items() if k.endswith(".context_length")), None)
        if native and self.config.num_ctx > native:
            warn(f"num_ctx {self.config.num_ctx} is larger than the model's context of {native}")
        if self.think == "xhigh":
            # Some models (notably qwen4:35b-a3b) reason forever at xhigh and
            # never answer; with an unlimited timeout the turn then hangs.
            warn(f"{self.config.model} at thinking level 'xhigh' may reason indefinitely and never "
                 "answer; prefer 'high' or lower unless this model has been confirmed to finish turns")

    def chat(self, system: str, user: str, schema: dict[str, Any], *, temperature: float,
             timeout: float | None, on_chunk: Callable[[str, str], None] | None = None) -> Reply:
        # timeout_seconds 0 means unlimited: no socket timeout at all, so a
        # slow model finishes instead of being cut off mid-generation.
        cap = self.config.timeout_seconds
        effective = None if cap <= 0 else (cap if timeout is None else min(timeout, cap))
        body = {
            "model": self.config.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": on_chunk is not None,
            "think": self.think,
            "format": schema,
            "keep_alive": self.config.keep_alive,
            "options": {"num_ctx": self.config.num_ctx, "temperature": temperature},
        }
        if on_chunk is None:
            return self._chat_once(body, effective)
        return self._chat_stream(body, effective, on_chunk)

    def _chat_once(self, body: dict[str, Any], timeout: float | None) -> Reply:
        reply = self._request("/api/chat", body, timeout)
        message = reply.get("message") if isinstance(reply, dict) else None
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise OllamaBadResponse("Ollama /api/chat reply has no message content")
        return Reply(content=message["content"], thinking=message.get("thinking") or "",
                     **_stats(reply))

    def _chat_stream(self, body: dict[str, Any], timeout: float | None,
                     on_chunk: Callable[[str, str], None]) -> Reply:
        # Ollama sends one JSON object per line. Each chunk carries only the
        # piece generated since the previous one; the final chunk carries the
        # generation stats. Forward every piece the moment it lands.
        url = self.config.base_url.rstrip("/") + "/api/chat"
        request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        thinking_parts: list[str] = []
        content_parts: list[str] = []
        stats: dict[str, int] = {}
        try:
            with self._opener.open(request, timeout=timeout) as response:
                for line in response:
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except ValueError as exc:
                        raise OllamaBadResponse("Ollama /api/chat stream sent something that is not JSON") from exc
                    message = chunk.get("message") if isinstance(chunk, dict) else None
                    if isinstance(message, dict):
                        piece_thinking = message.get("thinking") or ""
                        piece_content = message.get("content") or ""
                        if piece_thinking:
                            thinking_parts.append(piece_thinking)
                        if piece_content:
                            content_parts.append(piece_content)
                        if piece_thinking or piece_content:
                            on_chunk(piece_thinking, piece_content)
                    if isinstance(chunk, dict) and chunk.get("done"):
                        stats = _stats(chunk)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise OllamaBadResponse(f"Ollama /api/chat returned HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise OllamaTimeout("Ollama /api/chat did not answer in time") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise OllamaTimeout("Ollama /api/chat did not answer in time") from exc
            raise OllamaUnavailable(f"Ollama is not reachable at {self.config.base_url}: {exc.reason}") from exc
        except OSError as exc:
            raise OllamaUnavailable(f"Ollama is not reachable at {self.config.base_url}: {exc}") from exc
        if not "".join(content_parts):
            raise OllamaBadResponse("Ollama /api/chat stream produced no content")
        return Reply(content="".join(content_parts), thinking="".join(thinking_parts), **stats)


def _stats(reply: Any) -> dict[str, int]:
    def as_int(value: Any) -> int:
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    if not isinstance(reply, dict):
        return {}
    return {
        "prompt_tokens": as_int(reply.get("prompt_eval_count")),
        "eval_tokens": as_int(reply.get("eval_count")),
        "eval_duration_ns": as_int(reply.get("eval_duration")),
        "prompt_eval_duration_ns": as_int(reply.get("prompt_eval_duration")),
    }
