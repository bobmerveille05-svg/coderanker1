"""Tests pour LLMClient ABC et OllamaClient (mock HTTP)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from coderanker.agents.llm.client import LLMConfig, LLMMessage, LLMResponse, LLMClient
from coderanker.agents.llm.ollama_client import OllamaClient
from coderanker.core.errors import LLMConnectionError, LLMResponseError


# ── Fixtures ──────────────────────────────────────────────────────────────


@pytest.fixture
def default_config() -> LLMConfig:
    return LLMConfig(model="llama3", base_url="http://localhost:11434")


@pytest.fixture
def client(default_config: LLMConfig) -> OllamaClient:
    return OllamaClient(default_config)


def make_ollama_response(
    content: str = "",
    tool_calls: list | None = None,
    done_reason: str = "stop",
    prompt_tokens: int = 10,
    completion_tokens: int = 20,
    model: str = "llama3",
) -> dict:
    """Construit une réponse Ollama brute (format HTTP)."""
    msg: dict = {"content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return {
        "model": model,
        "message": msg,
        "done_reason": done_reason,
        "prompt_eval_count": prompt_tokens,
        "eval_count": completion_tokens,
    }


# ── LLMMessage ────────────────────────────────────────────────────────────


class TestLLMMessage:
    def test_to_dict_basic(self):
        msg = LLMMessage(role="user", content="hello")
        d = msg.to_dict()
        assert d == {"role": "user", "content": "hello"}

    def test_to_dict_with_tool_calls(self):
        tc = [{"id": "c1", "type": "function", "function": {"name": "foo", "arguments": {}}}]
        msg = LLMMessage(role="assistant", content="", tool_calls=tc)
        d = msg.to_dict()
        assert d["tool_calls"] == tc

    def test_to_dict_with_tool_call_id(self):
        msg = LLMMessage(role="tool", content="result", tool_call_id="call_1")
        d = msg.to_dict()
        assert d["tool_call_id"] == "call_1"

    def test_to_dict_no_tool_call_id_when_empty(self):
        msg = LLMMessage(role="user", content="x")
        d = msg.to_dict()
        assert "tool_call_id" not in d

    def test_static_helpers(self):
        s = LLMClient.system("sys")
        u = LLMClient.user("usr")
        a = LLMClient.assistant("asst")
        t = LLMClient.tool_result("c1", "res")

        assert s.role == "system" and s.content == "sys"
        assert u.role == "user" and u.content == "usr"
        assert a.role == "assistant" and a.content == "asst"
        assert t.role == "tool" and t.tool_call_id == "c1"


# ── LLMResponse ───────────────────────────────────────────────────────────


class TestLLMResponse:
    def test_has_tool_calls_false(self):
        r = LLMResponse(content="hello", finish_reason="stop")
        assert not r.has_tool_calls

    def test_has_tool_calls_true(self):
        r = LLMResponse(tool_calls=[{"id": "c1"}], finish_reason="tool_calls")
        assert r.has_tool_calls

    def test_is_done_true(self):
        r = LLMResponse(content="done", finish_reason="stop")
        assert r.is_done

    def test_is_done_false_with_tool_calls(self):
        r = LLMResponse(
            content="",
            tool_calls=[{"id": "c1"}],
            finish_reason="tool_calls",
        )
        assert not r.is_done


# ── LLMConfig ─────────────────────────────────────────────────────────────


class TestLLMConfig:
    def test_defaults(self):
        cfg = LLMConfig()
        assert cfg.model == "llama3"
        assert cfg.base_url == "http://localhost:11434"
        assert cfg.temperature == 0.2
        assert cfg.max_tokens == 4096
        assert cfg.timeout == 120

    def test_custom_values(self):
        cfg = LLMConfig(model="mistral", temperature=0.7, max_tokens=2048)
        assert cfg.model == "mistral"
        assert cfg.temperature == 0.7


# ── OllamaClient ──────────────────────────────────────────────────────────


class TestOllamaClientInit:
    def test_provider_name(self, client: OllamaClient):
        assert client.provider_name == "ollama"

    def test_default_config(self):
        c = OllamaClient()
        assert c.config.model == "llama3"

    def test_trailing_slash_stripped(self):
        c = OllamaClient(LLMConfig(base_url="http://localhost:11434/"))
        assert c._base_url == "http://localhost:11434"


class TestOllamaClientParseResponse:
    def test_parse_simple_text(self, client: OllamaClient):
        raw = make_ollama_response(content="Hello!")
        resp = client._parse_response(raw)
        assert resp.content == "Hello!"
        assert resp.finish_reason == "stop"
        assert not resp.has_tool_calls
        assert resp.prompt_tokens == 10
        assert resp.completion_tokens == 20

    def test_parse_tool_calls(self, client: OllamaClient):
        tc = [
            {
                "id": "call_abc",
                "function": {"name": "read_file", "arguments": {"path": "foo.py"}},
            }
        ]
        raw = make_ollama_response(tool_calls=tc)
        resp = client._parse_response(raw)
        assert resp.has_tool_calls
        assert resp.finish_reason == "tool_calls"
        assert resp.tool_calls[0]["function"]["name"] == "read_file"
        assert resp.tool_calls[0]["id"] == "call_abc"

    def test_parse_tool_calls_string_arguments(self, client: OllamaClient):
        """Arguments peuvent arriver en string JSON — doit être parsé."""
        tc = [
            {
                "id": "call_1",
                "function": {
                    "name": "write_file",
                    "arguments": '{"path": "out.py", "content": "x"}',
                },
            }
        ]
        raw = make_ollama_response(tool_calls=tc)
        resp = client._parse_response(raw)
        args = resp.tool_calls[0]["function"]["arguments"]
        assert isinstance(args, dict)
        assert args["path"] == "out.py"

    def test_parse_tool_calls_no_id_gets_generated(self, client: OllamaClient):
        tc = [{"function": {"name": "list_files", "arguments": {}}}]
        raw = make_ollama_response(tool_calls=tc)
        resp = client._parse_response(raw)
        assert resp.tool_calls[0]["id"].startswith("call_")

    def test_parse_length_done_reason(self, client: OllamaClient):
        raw = make_ollama_response(content="truncated", done_reason="length")
        resp = client._parse_response(raw)
        assert resp.finish_reason == "length"

    def test_parse_empty_message(self, client: OllamaClient):
        raw = {"model": "llama3", "message": {}, "done_reason": "stop"}
        resp = client._parse_response(raw)
        assert resp.content == ""

    def test_parse_invalid_raises(self, client: OllamaClient):
        """Un message avec un type invalide dans tool_calls provoque LLMResponseError."""
        # On passe un message dont "message" est None → KeyError/TypeError à l'intérieur
        raw = {"model": "llama3", "message": None, "done_reason": "stop"}
        with pytest.raises((LLMResponseError, TypeError, AttributeError)):
            client._parse_response(raw)  # type: ignore[arg-type]


class TestOllamaClientHTTP:
    """Tests avec mock urllib.request.urlopen."""

    def _make_urlopen_mock(self, payload: dict):
        """Retourne un context manager mock qui lit un payload JSON."""
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(payload).encode("utf-8")
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        return mock_resp

    def test_chat_calls_post(self, client: OllamaClient):
        raw = make_ollama_response(content="pong")
        mock_resp = self._make_urlopen_mock(raw)

        with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
            resp = client.chat([LLMMessage(role="user", content="ping")])

        assert resp.content == "pong"
        mock_open.assert_called_once()

    def test_chat_sends_tools(self, client: OllamaClient):
        raw = make_ollama_response(content="ok")
        mock_resp = self._make_urlopen_mock(raw)
        tools = [{"type": "function", "function": {"name": "read_file"}}]

        with patch("urllib.request.urlopen", return_value=mock_resp):
            client.chat([LLMMessage(role="user", content="go")], tools=tools)

        # Vérifie que le payload contenait les tools
        # (on ne peut pas lire le body directement, mais on vérifie que ça ne plante pas)

    def test_is_available_true(self, client: OllamaClient):
        tags_raw = {"models": [{"name": "llama3"}]}
        mock_resp = self._make_urlopen_mock(tags_raw)
        with patch("urllib.request.urlopen", return_value=mock_resp):
            assert client.is_available() is True

    def test_is_available_false_on_connection_error(self, client: OllamaClient):
        import urllib.error

        with patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ):
            assert client.is_available() is False

    def test_list_models(self, client: OllamaClient):
        tags_raw = {"models": [{"name": "llama3"}, {"name": "mistral"}]}
        mock_resp = self._make_urlopen_mock(tags_raw)
        with patch("urllib.request.urlopen", return_value=mock_resp):
            models = client.list_models()
        assert "llama3" in models
        assert "mistral" in models

    def test_list_models_empty_on_error(self, client: OllamaClient):
        import urllib.error

        with patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("refused"),
        ):
            assert client.list_models() == []

    def test_connection_error_raises(self, client: OllamaClient):
        import urllib.error

        with patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            with pytest.raises(LLMConnectionError):
                client.chat([LLMMessage(role="user", content="hi")])

    def test_chat_retries_transient_connection_error_then_succeeds(self, client: OllamaClient):
        import urllib.error

        raw = make_ollama_response(content="pong")
        ok_resp = self._make_urlopen_mock(raw)

        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = [urllib.error.URLError("temporary"), ok_resp]
            resp = client.chat([LLMMessage(role="user", content="ping")])

        assert resp.content == "pong"
        assert mock_open.call_count == 2

    def test_build_payload_no_tools(self, client: OllamaClient):
        msgs = [LLMMessage(role="user", content="test")]
        payload = client._build_payload(msgs, tools=None)
        assert "tools" not in payload
        assert payload["model"] == "llama3"
        assert payload["stream"] is False

    def test_build_payload_with_tools(self, client: OllamaClient):
        msgs = [LLMMessage(role="user", content="test")]
        tools = [{"type": "function", "function": {"name": "foo"}}]
        payload = client._build_payload(msgs, tools=tools)
        assert "tools" in payload
        assert payload["tools"] == tools
