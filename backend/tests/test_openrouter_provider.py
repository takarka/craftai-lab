import json

import httpx
import pytest

from app.core.errors import ApiError
from app.modules.lab.model_provider import OpenRouterModelProvider


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize(
    ("saved_model", "expected_model"),
    [
        ("google/gemini-2.5-flash", "google/gemini-3.5-flash-lite"),
        ("qwen/qwen-2.5-72b-instruct", "qwen/qwen-2.5-72b-instruct"),
    ],
)
async def test_retired_model_is_resolved_before_the_first_request(monkeypatch, stream, saved_model, expected_model):
    messages = [{"role": "user", "content": "synthetic prompt"}]
    tools = [{"type": "function", "function": {"name": "search_materials"}}]
    payloads = []
    deltas = []

    async def respond(request):
        assert request.url.path == "/api/v1/chat/completions"
        payloads.append(json.loads(request.content))
        if stream:
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"OK"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n',
            )
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})

    async def on_delta(delta):
        deltas.append(delta)

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client)
    provider = OpenRouterModelProvider(api_key="test-only")
    kwargs = dict(model_id=saved_model, messages=messages, tools=tools)
    result = await (provider.complete_stream(**kwargs, on_delta=on_delta) if stream else provider.complete(**kwargs))
    assert result.content == "OK"
    assert deltas == (["OK"] if stream else [])
    assert len(payloads) == 1
    assert payloads[0]["model"] == expected_model
    assert payloads[0]["messages"] == messages
    assert payloads[0]["tools"] == tools
    assert payloads[0]["stream"] is stream


@pytest.mark.parametrize("stream", [False, True])
async def test_upstream_404_stays_safe_and_does_not_retry(monkeypatch, caplog, stream):
    requests = []

    async def respond(request):
        requests.append(request)
        return httpx.Response(404, json={"error": {"message": "private provider details"}})

    async def on_delta(_):
        pytest.fail("An upstream rejection should not emit any delta")

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client)
    provider = OpenRouterModelProvider(api_key="test-only")
    kwargs = dict(model_id="google/gemini-2.5-flash", messages=[{"role": "user", "content": "private prompt"}])
    with pytest.raises(ApiError) as raised:
        await (provider.complete_stream(**kwargs, on_delta=on_delta) if stream else provider.complete(**kwargs))
    assert len(requests) == 1
    assert raised.value.code == "provider.upstream-error"
    assert raised.value.status_code == 502
    assert "404" in raised.value.message
    assert "status=404 model='google/gemini-3.5-flash-lite'" in caplog.text
    for private in ("private provider details", "private prompt", "test-only"):
        assert private not in raised.value.message
        assert private not in caplog.text
