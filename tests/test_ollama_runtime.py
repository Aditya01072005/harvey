import json
import logging

import httpx
import pytest
from pydantic import ValidationError

from sellbird.config import BrainConfig
from sellbird.ollama_runtime import (
    DEFAULT_MODEL,
    OLLAMA_URL,
    OllamaRuntime,
    OllamaRuntimeError,
)
from sellbird.brain import Brain


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_successful_inference_uses_local_non_streaming_api(caplog):
    caplog.set_level(logging.INFO, logger="sellbird.ollama")
    caplog.set_level("INFO")
    seen = {}

    def handle(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "response": "Local answer", "prompt_eval_count": 12, "eval_count": 7,
        })

    async with _client(handle) as client:
        runtime = OllamaRuntime(client=client)
        answer = await runtime(
            "fictional prompt", agent="writer", task="draft",
            timeout=3, expect_json=False,
        )

    assert answer == "Local answer"
    assert seen["url"] == f"{OLLAMA_URL}/api/generate"
    assert seen["body"] == {
        "model": DEFAULT_MODEL,
        "prompt": "fictional prompt",
        "stream": False,
        "think": False,
        "options": {"temperature": 0.2, "num_ctx": 4096},
    }
    assert "model=qwen3:4b" in caplog.text
    assert "task=draft" in caplog.text
    assert "input_tokens=12" in caplog.text and "output_tokens=7" in caplog.text
    assert "fictional prompt" not in caplog.text


@pytest.mark.asyncio
async def test_json_request_uses_ollama_json_format():
    seen = {}

    def handle(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"response": '{"ok": true}'})

    async with _client(handle) as client:
        result = await OllamaRuntime(client=client)(
            "return an object", agent="", task="structured",
            timeout=3, expect_json=True,
        )

    assert result == '{"ok": true}'
    assert seen["body"]["format"] == "json"


@pytest.mark.asyncio
async def test_preflight_reports_unavailable_ollama():
    def handle(request):
        raise httpx.ConnectError("connection refused", request=request)

    async with _client(handle) as client:
        with pytest.raises(OllamaRuntimeError, match="Ollama is unavailable"):
            await OllamaRuntime(client=client).preflight()


@pytest.mark.asyncio
async def test_preflight_reports_missing_local_model():
    def handle(request):
        return httpx.Response(200, json={"models": [{"name": "other:latest"}]})

    async with _client(handle) as client:
        with pytest.raises(OllamaRuntimeError, match="ollama pull qwen3:4b"):
            await OllamaRuntime(client=client).preflight()


@pytest.mark.asyncio
async def test_inference_timeout_is_a_clear_failure():
    def handle(request):
        raise httpx.ReadTimeout("timed out", request=request)

    async with _client(handle) as client:
        with pytest.raises(OllamaRuntimeError, match="timed out after 0.01 seconds"):
            await OllamaRuntime(client=client)(
                "prompt", agent="", task="timeout", timeout=0.01, expect_json=False,
            )


def test_remote_providers_and_cloud_models_are_rejected():
    for provider in ("claude", "codex", "openai"):
        with pytest.raises(ValidationError):
            BrainConfig(provider=provider)
    for model in ("https://example.com/model", "vendor/model:latest", "qwen3:cloud"):
        with pytest.raises(ValidationError):
            BrainConfig(model=model)


@pytest.mark.asyncio
async def test_brain_recovers_after_ollama_outage_without_fallback():
    seen = []
    health_checks = 0

    def handle(request):
        nonlocal health_checks
        seen.append(str(request.url))
        if request.url.path == "/api/tags":
            health_checks += 1
            if health_checks == 1:
                raise httpx.ConnectError("connection refused", request=request)
            return httpx.Response(200, json={"models": [{"name": DEFAULT_MODEL}]})
        return httpx.Response(200, json={"response": "recovered"})

    async with _client(handle) as client:
        brain = Brain(state=None)
        brain.runtime = OllamaRuntime(client=client)
        brain.transport = brain.runtime

        assert await brain.preflight()
        assert brain.paused_reason
        assert await brain.think("pending task") == ""
        assert not any(url.endswith("/api/generate") for url in seen)

        assert await brain.preflight() == ""
        assert brain.paused_reason == ""
        assert await brain.think("pending task") == "recovered"

    assert seen == [
        f"{OLLAMA_URL}/api/tags",
        f"{OLLAMA_URL}/api/tags",
        f"{OLLAMA_URL}/api/generate",
    ]


@pytest.mark.asyncio
async def test_structured_output_schema():
    import json
    import httpx

    from sellbird.ollama_runtime import OllamaRuntime

    schema = {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "score": {"type": "integer"},
        },
        "required": ["summary", "score"],
        "additionalProperties": False,
    }

    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))

        return httpx.Response(
            200,
            json={
                "response": json.dumps({
                    "summary": "Test result",
                    "score": 80,
                }),
                "prompt_eval_count": 50,
                "eval_count": 20,
            },
        )

    transport = httpx.MockTransport(handler)

    async with httpx.AsyncClient(
        transport=transport
    ) as client:

        runtime = OllamaRuntime(
            model="qwen3:4b",
            client=client,
        )

        result = await runtime(
            "Generate a structured response",
            agent="test",
            task="schema_test",
            timeout=30,
            expect_json=True,
            json_schema=schema,
        )

    assert captured["format"] == schema
    assert captured["options"]["temperature"] == 0.0
    assert captured["model"] == "qwen3:4b"
    assert captured["stream"] is False
    assert captured["think"] is False
    assert json.loads(result)["score"] == 80