"""OllamaClient — client HTTP pour Ollama (API compatible OpenAI)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from coderanker.agents.llm.client import LLMClient, LLMConfig, LLMMessage, LLMResponse
from coderanker.agents.llm.retry import RetryConfig, retry_with_backoff
from coderanker.core.errors import LLMConnectionError, LLMResponseError


class OllamaClient(LLMClient):
    """Client pour Ollama via son API HTTP /api/chat.

    Compatible avec le format function calling OpenAI.
    Aucune dépendance externe — utilise urllib uniquement.
    """

    provider_name = "ollama"

    def __init__(self, config: LLMConfig | None = None) -> None:
        if config is None:
            config = LLMConfig()
        super().__init__(config)
        self._base_url = config.base_url.rstrip("/")

    # ── Public API ────────────────────────────────────────────────────

    def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None = None,
    ) -> LLMResponse:
        payload = self._build_payload(messages, tools)
        raw = self._post("/api/chat", payload)
        return self._parse_response(raw)

    def is_available(self) -> bool:
        try:
            self._get("/api/tags")
            return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """Liste les modèles disponibles sur ce serveur Ollama."""
        try:
            data = self._get("/api/tags")
            return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []

    # ── Request building ──────────────────────────────────────────────

    def _build_payload(
        self,
        messages: list[LLMMessage],
        tools: list[dict] | None,
    ) -> dict:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [m.to_dict() for m in messages],
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                "num_predict": self.config.max_tokens,
            },
        }
        if tools:
            payload["tools"] = tools
        return payload

    # ── Response parsing ──────────────────────────────────────────────

    def _parse_response(self, raw: dict) -> LLMResponse:
        try:
            msg = raw.get("message", {})
            content = msg.get("content", "") or ""
            finish_reason = "stop"

            # Tool calls — Ollama uses OpenAI-compatible format
            raw_tool_calls = msg.get("tool_calls", []) or []
            tool_calls: list[dict] = []
            if raw_tool_calls:
                finish_reason = "tool_calls"
                for tc in raw_tool_calls:
                    # Normalize: ensure id exists
                    fn = tc.get("function", {})
                    arguments = fn.get("arguments", {})
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            arguments = {}
                    tool_calls.append(
                        {
                            "id": tc.get("id", f"call_{len(tool_calls)}"),
                            "type": "function",
                            "function": {
                                "name": fn.get("name", ""),
                                "arguments": arguments,
                            },
                        }
                    )

            # Token usage
            prompt_tokens = raw.get("prompt_eval_count", 0) or 0
            completion_tokens = raw.get("eval_count", 0) or 0

            # Done reason
            done_reason = raw.get("done_reason", "stop")
            if done_reason == "length":
                finish_reason = "length"

            return LLMResponse(
                content=content,
                tool_calls=tool_calls,
                finish_reason=finish_reason,
                model=raw.get("model", self.config.model),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
        except (KeyError, TypeError) as e:
            raise LLMResponseError(
                f"Failed to parse Ollama response: {e}",
                context={"raw": str(raw)[:500]},
            )

    # ── HTTP helpers ──────────────────────────────────────────────────

    def _retry_config(self) -> RetryConfig:
        extra = self.config.extra if isinstance(self.config.extra, dict) else {}
        return RetryConfig(
            max_retries=extra.get("retry_max_retries", 2),
            initial_delay=extra.get("retry_initial_delay", 0.25),
            factor=extra.get("retry_factor", 2.0),
            max_delay=extra.get("retry_max_delay", 2.0),
        )

    def _post(self, path: str, payload: dict) -> dict:
        url = self._base_url + path
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        def _request() -> dict:
            with urllib.request.urlopen(req, timeout=self.config.timeout) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body)

        try:
            return retry_with_backoff(
                _request,
                self._retry_config(),
                retry_on=(urllib.error.URLError, TimeoutError),
            )
        except urllib.error.URLError as e:
            raise LLMConnectionError(
                f"Cannot connect to Ollama at {self._base_url}: {e}",
                context={"url": url},
            )
        except json.JSONDecodeError as e:
            raise LLMResponseError(f"Invalid JSON from Ollama: {e}")

    def _get(self, path: str) -> dict:
        url = self._base_url + path
        req = urllib.request.Request(url, method="GET")

        def _request() -> dict:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            return retry_with_backoff(
                _request,
                self._retry_config(),
                retry_on=(urllib.error.URLError, TimeoutError),
            )
        except urllib.error.URLError as e:
            raise LLMConnectionError(
                f"Cannot connect to Ollama at {self._base_url}: {e}",
                context={"url": url},
            )
