"""A deterministic stand-in for the model: takes the first (safe default) value everywhere."""

from __future__ import annotations

import json
from typing import Any

from bridge.ollama_client import Reply


def first_value(schema: dict[str, Any]) -> Any:
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object":
        properties = schema.get("properties", {})
        # Only what is required, so optional notes such as "divergence" stay empty.
        return {name: first_value(properties[name]) for name in schema.get("required", properties)}
    if kind == "array":
        return []
    if kind == "integer":
        return 5
    return ""


class StubModel:
    def chat(self, system: str, user: str, schema: dict[str, Any], *, temperature: float,
             timeout: float | None, on_chunk: Any = None) -> Reply:
        return Reply(content=json.dumps(first_value(schema)), thinking="Stub model: taking the safe default.")
