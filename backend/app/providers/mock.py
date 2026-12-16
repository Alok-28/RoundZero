from pydantic import BaseModel

from app.providers.base import Generation, Message, SchemaT, Usage


class MockProvider:
    """Deterministic test double. Never selected from runtime configuration."""

    def __init__(self, response: BaseModel) -> None:
        self.response = response
        self.calls: list[list[Message]] = []

    def generate(self, messages: list[Message], schema: type[SchemaT], timeout: float) -> Generation:
        self.calls.append(messages)
        return Generation(data=schema.model_validate(self.response.model_dump()), usage=Usage(), model="mock-test-only")
