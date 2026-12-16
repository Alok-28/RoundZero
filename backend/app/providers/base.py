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
