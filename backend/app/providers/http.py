import time
from typing import Any

import httpx

from app.providers.base import ProviderError, ProviderUnavailable


def provider_error_detail(response: httpx.Response) -> str:
    """The provider's own short error text (e.g. 'model ... does not exist'), never request content."""
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else error if isinstance(error, str) else None
    code = error.get("code") if isinstance(error, dict) else None
    text = " ".join(str(part) for part in (code, message) if part)
    return f": {text[:200]}" if text else ""


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderUnavailable("Model service timed out")
        try:
            response = httpx.post(url, json=payload, headers=headers, timeout=remaining)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt == 2:
                raise ProviderUnavailable("Model service is unavailable") from exc
        else:
            if response.status_code in (401, 403):
                raise ProviderError("Model provider credentials were rejected")
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == 2:
                    raise ProviderUnavailable("Model service is busy or unavailable")
            elif response.is_error:
                raise ProviderError(f"Model provider rejected the request ({response.status_code}){provider_error_detail(response)}")
            else:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ProviderError("Model provider returned invalid JSON") from exc
                if not isinstance(data, dict):
                    raise ProviderError("Model provider returned invalid JSON")
                return data
        time.sleep(min(0.25 * (2**attempt), max(0, deadline - time.monotonic())))
    raise ProviderUnavailable("Model service is unavailable")
