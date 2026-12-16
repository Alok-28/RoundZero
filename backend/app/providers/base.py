from dataclasses import dataclass
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True)
class Generation:
    data: BaseModel
    usage: Usage
    model: str


class ProviderError(Exception):
    """A provider failed without exposing private request data."""


class ProviderUnavailable(ProviderError):
    """A transient outage or timeout."""


class ProviderOutputError(ProviderError):
    """A provider returned an invalid structured response."""


class LLMProvider(Protocol):
    def generate(
        self, messages: list[Message], schema: type[SchemaT], timeout: float
    ) -> Generation: ...


def schema_fields_prompt(schema: type[BaseModel]) -> str:
    """Plain field list for JSON-mode providers; small models often echo a raw JSON Schema back."""
    lines = []
    properties = schema.model_json_schema().get("properties", {})
    required = set(schema.model_json_schema().get("required", []))
    for name, spec in properties.items():
        kind = spec.get("type") or " or ".join(str(option.get("type")) for option in spec.get("anyOf", []) if option.get("type")) or "value"
        if "enum" in spec:
            kind = " | ".join(f'"{value}"' for value in spec["enum"])
        lines.append(f"- {name} ({kind}{', required' if name in required else ', optional'})")
    return "Return ONE JSON object (an instance, not a schema) with exactly these keys:\n" + "\n".join(lines)


def coerce_to_schema(raw: object, schema: type[SchemaT]) -> SchemaT:
    """Validate model JSON leniently: unwrap a single wrapper object and drop unknown keys."""
    fields = set(schema.model_fields)
    if isinstance(raw, dict) and not fields & raw.keys() and len(raw) == 1:
        inner = next(iter(raw.values()))
        if isinstance(inner, dict):
            raw = inner
    if isinstance(raw, dict):
        raw = {key: value for key, value in raw.items() if key in fields}
    return schema.model_validate(raw)


def describe_error(exc: BaseException | None) -> str:
    """Log-safe summary: error type and field locations only, never the model's or user's text."""
    if exc is None:
        return "unknown"
    errors = getattr(exc, "errors", None)
    if callable(errors):
        try:
            return "; ".join(f"{'.'.join(map(str, item.get('loc', ()))) or 'root'}: {item.get('type')}" for item in errors()[:6])
        except Exception:  # noqa: BLE001 - logging must never fail the request
            pass
    return type(exc).__name__

