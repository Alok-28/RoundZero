import json

from pydantic import ValidationError

from app.providers.base import (
    Generation,
    Message,
    ProviderOutputError,
    SchemaT,
    Usage,
    coerce_to_schema,
)
from app.providers.http import post_json


class OllamaProvider:
    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, messages: list[Message], schema: type[SchemaT], timeout: float) -> Generation:
        result = post_json(
            f"{self.base_url}/api/chat",
            {
                "model": self.model,
                "messages": [{"role": message.role, "content": message.content} for message in messages],
                "format": schema.model_json_schema(),
                "stream": False,
            },
            {},
            timeout,
        )
        try:
            raw = json.loads(result["message"]["content"])
            data = coerce_to_schema(raw, schema)
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise ProviderOutputError("Model returned an invalid structured answer") from exc
        return Generation(
            data=data,
            usage=Usage(result.get("prompt_eval_count"), result.get("eval_count")),
            model=self.model,
        )
