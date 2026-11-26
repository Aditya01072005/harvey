"""Local-only Ollama inference transport."""

import inspect
import logging
import re
import time
from collections.abc import Awaitable, Callable

import httpx

logger = logging.getLogger("sellbird.ollama")

OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3:4b"
_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CLOUD_MODEL_RE = re.compile(r"(^|[.:_-])cloud($|[.:_-])", re.IGNORECASE)


class OllamaRuntimeError(RuntimeError):
    """Ollama is unavailable or cannot serve the configured local model."""


def validate_local_model(model: str) -> str:
    model = str(model or DEFAULT_MODEL).strip()
    if not _MODEL_RE.fullmatch(model) or _CLOUD_MODEL_RE.search(model):
        raise ValueError(
            "Ollama model must be a local model name; remote and cloud models "
            "are not supported."
        )
    return model


class OllamaRuntime:
    """Ollama /api/generate adapter; the address is intentionally not configurable."""

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        *,
        on_call: Callable[..., Awaitable[None] | None] | None = None,
        client: httpx.AsyncClient | None = None,
    ):
        self.model = validate_local_model(model)
        self.on_call = on_call
        self._client = client

    async def _request(self, method: str, path: str, *, timeout: float, **kwargs):
        if self._client is not None:
            return await self._client.request(
                method, f"{OLLAMA_URL}{path}", timeout=timeout, **kwargs
            )
        async with httpx.AsyncClient(
            timeout=timeout, trust_env=False, follow_redirects=False
        ) as client:
            return await client.request(
                method, f"{OLLAMA_URL}{path}", timeout=timeout, **kwargs
            )

    async def preflight(self, timeout: float = 10.0) -> None:
        try:
            response = await self._request("GET", "/api/tags", timeout=timeout)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OllamaRuntimeError(
                "Ollama is unavailable at http://127.0.0.1:11434; start Ollama "
                "and retry."
            ) from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            raise OllamaRuntimeError("Ollama returned an invalid local model list.")
        available = {
            entry.get("name") or entry.get("model")
            for entry in payload["models"]
            if isinstance(entry, dict)
        }
        if self.model not in available:
            raise OllamaRuntimeError(
                f"Local Ollama model '{self.model}' is missing. Pull it with "
                f"`ollama pull {self.model}`."
            )

    async def __call__(
        self,
        prompt: str,
        *,
        agent: str,
        task: str,
        timeout: float,
        expect_json: bool,
        json_schema: dict | None = None,
    ) -> str:
        started = time.monotonic()
        input_tokens = output_tokens = 0
        success = False
        try:
            body = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "think": False,
                "options": {"temperature": 0.2, "num_ctx": 4096},
            }
            if json_schema is not None:
                body["format"] = json_schema
                body["options"]["temperature"] = 0.0
            elif expect_json:
                body["format"] = "json"
            try:
                response = await self._request(
                    "POST", "/api/generate", timeout=timeout, json=body
                )
                response.raise_for_status()
                payload = response.json()
            except httpx.TimeoutException as exc:
                raise OllamaRuntimeError(
                    f"Ollama inference timed out after {timeout:g} seconds."
                ) from exc
            except (httpx.HTTPError, ValueError) as exc:
                raise OllamaRuntimeError(
                    "Ollama inference failed; check the local Ollama service."
                ) from exc
            if not isinstance(payload, dict):
                raise OllamaRuntimeError("Ollama returned an invalid inference response.")
            if payload.get("error"):
                raise OllamaRuntimeError(f"Ollama inference failed: {payload['error']}")
            result = payload.get("response")
            if not isinstance(result, str):
                raise OllamaRuntimeError("Ollama response did not contain generated text.")
            input_tokens = int(payload.get("prompt_eval_count") or 0)
            output_tokens = int(payload.get("eval_count") or 0)
            success = True
            return result
        finally:
            duration_ms = int((time.monotonic() - started) * 1000)
            logger.info(
                "Ollama inference model=%s task=%s agent=%s duration_ms=%d "
                "input_tokens=%d output_tokens=%d success=%s",
                self.model, task, agent, duration_ms, input_tokens, output_tokens, success,
            )
            if self.on_call:
                outcome = self.on_call(
                    model=self.model,
                    task=task,
                    agent=agent,
                    duration_ms=duration_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    success=success,
                )
                if inspect.isawaitable(outcome):
                    await outcome
