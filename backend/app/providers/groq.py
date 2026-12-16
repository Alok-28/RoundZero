import json

from pydantic import ValidationError

from app.providers.base import Generation, Message, ProviderOutputError, SchemaT, Usage
from app.providers.http import post_json


class GroqProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def generate(self, messages: list[Message], schema: type[SchemaT], timeout: float) -> Generation:
        result = post_json(
            "https://api.groq.com/openai/v1/chat/completions",
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": f"Return only JSON matching this schema: {json.dumps(schema.model_json_schema())}"},
                    *[{"role": message.role, "content": message.content} for message in messages],
                ],
                "response_format": {"type": "json_object"},
            },
            {"Authorization": f"Bearer {self.api_key}"},
            timeout,
        )
        try:
            raw = json.loads(result["choices"][0]["message"]["content"])
            data = schema.model_validate(raw)
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
            raise ProviderOutputError("Model returned an invalid structured answer") from exc
        usage = result.get("usage") or {}
        return Generation(
            data=data,
            usage=Usage(usage.get("prompt_tokens"), usage.get("completion_tokens")),
            model=self.model,
        )
