"""Provider-agnostic LLM layer.

Every provider exposes ``complete(system, user) -> LLMResponse``. Claude is
the primary target; OpenAI, Azure OpenAI, a local Ollama-style server, and a
deterministic mock (demo mode, no key, no network) sit behind the same
interface so agents never know which one is running.

HTTP uses the standard library only, through an injectable transport so
tests exercise request/response shaping without any network or key.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Callable, Protocol

from .config import ProviderConfig, load_config
from .models import LLMResponse

Transport = Callable[[str, dict, dict, float], dict]  # url, headers, payload, timeout -> json


def _urllib_transport(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed provider URLs)
        return json.loads(resp.read().decode())


def _estimate_tokens(text: str) -> int:
    return max(1, len(text.split()))


class Provider(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str) -> LLMResponse: ...


class MockProvider:
    """Deterministic offline provider for demo mode and tests."""

    name = "mock"
    model = "mock-1"

    def complete(self, system: str, user: str) -> LLMResponse:
        role = system.split(":", 1)[0].strip().lower()
        topic = _topic_from(user)
        if "planner" in role:
            text = (f"Plan for: {topic}\n"
                    "1. Define the goal and audience\n"
                    "2. Gather key facts and constraints\n"
                    "3. Draft a structured response\n"
                    "4. Review for accuracy, clarity, and completeness")
        elif "researcher" in role:
            text = (f"Research notes on {topic}: scope the problem, list the "
                    "main considerations, note risks and trade-offs, and flag "
                    "anything that needs verification before publishing.")
        elif "writer" in role:
            text = (f"# {topic}\n\nThis draft was produced in demo (mock) mode, "
                    "so no model was called and no API key was used. It follows "
                    "the plan and research notes above: state the goal, cover "
                    "the key considerations and trade-offs, and end with "
                    "concrete next steps. Swap in Claude (or another provider) "
                    "with one environment variable to generate real content.")
        elif "reviewer" in role:
            text = "Score: 0.9\nClear structure, follows the plan, no unsupported claims."
        else:
            text = f"[mock] {topic}"
        return LLMResponse(text, self.name, self.model,
                           _estimate_tokens(system + user), _estimate_tokens(text))


def _topic_from(user: str) -> str:
    for line in user.splitlines():
        if line.lower().startswith("task:"):
            return line.split(":", 1)[1].strip() or "the task"
    return (user.strip().splitlines() or ["the task"])[0][:120]


class _HttpProvider:
    name = "http"
    default_model = ""

    def __init__(self, config: ProviderConfig, transport: Transport | None = None):
        self.config = config
        self.model = config.model or self.default_model
        self._transport = transport or _urllib_transport

    def _require_key(self) -> str:
        if not self.config.api_key:
            raise RuntimeError(
                f"{self.name}: API key not set in environment "
                "(see .env.example); use --provider mock for demo mode")
        return self.config.api_key


class ClaudeProvider(_HttpProvider):
    """Anthropic Claude via the Messages API. Primary provider."""

    name = "claude"
    default_model = "claude-sonnet-4-5"

    def complete(self, system: str, user: str) -> LLMResponse:
        key = self._require_key()
        data = self._transport(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
            {"model": self.model, "max_tokens": 2048, "system": system,
             "messages": [{"role": "user", "content": user}]},
            self.config.timeout_s)
        text = "".join(b.get("text", "") for b in data.get("content", [])
                       if b.get("type") == "text")
        usage = data.get("usage", {})
        return LLMResponse(text, self.name, data.get("model", self.model),
                           usage.get("input_tokens", 0), usage.get("output_tokens", 0))


class OpenAIProvider(_HttpProvider):
    name = "openai"
    default_model = "gpt-4o-mini"

    def complete(self, system: str, user: str) -> LLMResponse:
        key = self._require_key()
        base = (self.config.endpoint or "https://api.openai.com/v1").rstrip("/")
        data = self._transport(
            f"{base}/chat/completions", {"Authorization": f"Bearer {key}"},
            {"model": self.model, "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user}]},
            self.config.timeout_s)
        return _chat_response(data, self.name, self.model)


class AzureOpenAIProvider(_HttpProvider):
    name = "azure-openai"
    default_model = ""

    def complete(self, system: str, user: str) -> LLMResponse:
        key = self._require_key()
        if not self.config.endpoint or not self.config.deployment:
            raise RuntimeError("azure-openai: set AZURE_OPENAI_ENDPOINT and "
                               "AZURE_OPENAI_DEPLOYMENT (see .env.example)")
        url = (f"{self.config.endpoint.rstrip('/')}/openai/deployments/"
               f"{self.config.deployment}/chat/completions"
               f"?api-version={self.config.api_version}")
        data = self._transport(
            url, {"api-key": key},
            {"messages": [{"role": "system", "content": system},
                          {"role": "user", "content": user}]},
            self.config.timeout_s)
        return _chat_response(data, self.name, self.config.deployment)


class LocalProvider(_HttpProvider):
    """Local model server with an Ollama-style /api/chat endpoint. No key."""

    name = "local"
    default_model = "llama3.1"

    def complete(self, system: str, user: str) -> LLMResponse:
        base = (self.config.endpoint or "http://localhost:11434").rstrip("/")
        data = self._transport(
            f"{base}/api/chat", {},
            {"model": self.model, "stream": False, "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user}]},
            self.config.timeout_s)
        text = data.get("message", {}).get("content", "")
        return LLMResponse(text, self.name, data.get("model", self.model),
                           data.get("prompt_eval_count", _estimate_tokens(system + user)),
                           data.get("eval_count", _estimate_tokens(text)))


def _chat_response(data: dict, provider: str, model: str) -> LLMResponse:
    choices = data.get("choices") or [{}]
    text = choices[0].get("message", {}).get("content", "")
    usage = data.get("usage", {})
    return LLMResponse(text, provider, data.get("model", model),
                       usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))


_CLASSES = {"claude": ClaudeProvider, "openai": OpenAIProvider,
            "azure-openai": AzureOpenAIProvider, "local": LocalProvider}


def get_provider(provider: str | None = None, env: dict | None = None,
                 transport: Transport | None = None) -> Provider:
    config = load_config(provider, env)
    if config.provider == "mock":
        return MockProvider()
    return _CLASSES[config.provider](config, transport)
