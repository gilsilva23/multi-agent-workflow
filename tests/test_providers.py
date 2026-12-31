import pytest

from multi_agent.config import load_config
from multi_agent.providers import get_provider


def fake_transport(captured, response):
    def transport(url, headers, payload, timeout):
        captured.update(url=url, headers=headers, payload=payload)
        return response
    return transport


def test_mock_needs_no_key_and_is_deterministic():
    p = get_provider("mock", env={})
    a, b = p.complete("Planner: x", "Task: Demo"), p.complete("Planner: x", "Task: Demo")
    assert a.text == b.text and a.provider == "mock"


def test_claude_request_and_response_shaping():
    captured = {}
    transport = fake_transport(captured, {
        "model": "claude-test", "content": [{"type": "text", "text": "hello"}],
        "usage": {"input_tokens": 11, "output_tokens": 3}})
    p = get_provider("claude", env={"ANTHROPIC_API_KEY": "test-key"},
                     transport=transport)
    resp = p.complete("sys", "user")
    assert resp.text == "hello" and resp.input_tokens == 11
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["headers"]["x-api-key"] == "test-key"
    assert captured["payload"]["system"] == "sys"


def test_claude_without_key_fails_clearly():
    p = get_provider("claude", env={})
    with pytest.raises(RuntimeError, match="API key not set"):
        p.complete("sys", "user")


def test_openai_shaping():
    captured = {}
    transport = fake_transport(captured, {
        "model": "gpt-test",
        "choices": [{"message": {"content": "hi"}}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
    p = get_provider("openai", env={"OPENAI_API_KEY": "k"}, transport=transport)
    resp = p.complete("sys", "user")
    assert resp.text == "hi" and resp.output_tokens == 2
    assert captured["headers"]["Authorization"] == "Bearer k"


def test_azure_openai_requires_endpoint_and_deployment():
    p = get_provider("azure-openai", env={"AZURE_OPENAI_API_KEY": "k"})
    with pytest.raises(RuntimeError, match="AZURE_OPENAI_ENDPOINT"):
        p.complete("sys", "user")


def test_azure_openai_url():
    captured = {}
    transport = fake_transport(captured, {
        "choices": [{"message": {"content": "ok"}}], "usage": {}})
    env = {"AZURE_OPENAI_API_KEY": "k",
           "AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com/",
           "AZURE_OPENAI_DEPLOYMENT": "gpt-4o"}
    resp = get_provider("azure-openai", env=env, transport=transport).complete("s", "u")
    assert resp.text == "ok"
    assert "/openai/deployments/gpt-4o/chat/completions" in captured["url"]
    assert captured["headers"]["api-key"] == "k"


def test_local_provider_no_key():
    captured = {}
    transport = fake_transport(captured, {
        "model": "llama3.1", "message": {"content": "local hi"},
        "prompt_eval_count": 4, "eval_count": 2})
    resp = get_provider("local", env={}, transport=transport).complete("s", "u")
    assert resp.text == "local hi" and resp.provider == "local"


def test_unknown_provider_rejected():
    with pytest.raises(ValueError, match="unknown provider"):
        load_config("nope", env={})


def test_config_redaction_never_shows_key():
    cfg = load_config("claude", env={"ANTHROPIC_API_KEY": "secret-value"})
    assert "secret-value" not in str(cfg.redacted())
    assert cfg.redacted()["api_key"] == "set"
