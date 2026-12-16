import httpx
import pytest

from app.providers.base import ProviderError
from app.providers.http import post_json


def response(status: int, body: dict[str, object]) -> httpx.Response:
    return httpx.Response(status, json=body, request=httpx.Request("POST", "http://localhost/test"))


def test_transient_error_retries_then_succeeds(monkeypatch) -> None:
    calls = iter([response(503, {}), response(200, {"ok": True})])
    monkeypatch.setattr("app.providers.http.httpx.post", lambda *args, **kwargs: next(calls))
    monkeypatch.setattr("app.providers.http.time.sleep", lambda seconds: None)

    assert post_json("http://localhost/test", {}, {}, 2) == {"ok": True}


def test_invalid_credentials_do_not_retry(monkeypatch) -> None:
    called = 0

    def reject(*args, **kwargs) -> httpx.Response:
        nonlocal called
        called += 1
        return response(401, {})

    monkeypatch.setattr("app.providers.http.httpx.post", reject)

    with pytest.raises(ProviderError, match="credentials"):
        post_json("http://localhost/test", {}, {}, 2)
    assert called == 1


def test_provider_rejection_includes_the_providers_reason(monkeypatch) -> None:
    import httpx
    import pytest

    from app.providers.base import ProviderError
    from app.providers.http import post_json

    body = {"error": {"message": "The model `x` does not exist or you do not have access to it.", "code": "model_not_found"}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(404, json=body))
    with pytest.raises(ProviderError, match="model_not_found The model `x` does not exist"):
        post_json("https://example.test", {}, {}, 5)
