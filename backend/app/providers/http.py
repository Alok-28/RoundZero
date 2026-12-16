import time
from typing import Any

import httpx

from app.providers.base import ProviderError, ProviderUnavailable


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
                raise ProviderError(f"Model provider rejected the request ({response.status_code})")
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
