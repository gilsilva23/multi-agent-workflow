"""Configuration from environment variables only. No secrets in code or repo."""
from __future__ import annotations

import os
from dataclasses import dataclass

PROVIDERS = ("mock", "claude", "openai", "azure-openai", "local")


@dataclass(frozen=True)
class ProviderConfig:
    provider: str = "mock"
    model: str = ""
    api_key: str = ""
    endpoint: str = ""
    deployment: str = ""
    api_version: str = "2024-10-21"
    timeout_s: float = 60.0

    def redacted(self) -> dict:
        """Safe-to-print view: never includes the key itself."""
        return {
            "provider": self.provider,
            "model": self.model or "(provider default)",
            "api_key": "set" if self.api_key else "not set",
            "endpoint": self.endpoint or "(provider default)",
            "deployment": self.deployment or "-",
        }


def load_config(provider: str | None = None, env: dict | None = None) -> ProviderConfig:
    env = os.environ if env is None else env
    name = (provider or env.get("LLM_PROVIDER") or "mock").strip().lower()
    if name not in PROVIDERS:
        raise ValueError(f"unknown provider {name!r}; choose one of {PROVIDERS}")
    if name == "claude":
        return ProviderConfig(name, model=env.get("CLAUDE_MODEL", ""),
                              api_key=env.get("ANTHROPIC_API_KEY", ""))
    if name == "openai":
        return ProviderConfig(name, model=env.get("OPENAI_MODEL", ""),
                              api_key=env.get("OPENAI_API_KEY", ""),
                              endpoint=env.get("OPENAI_BASE_URL", ""))
    if name == "azure-openai":
        return ProviderConfig(
            name, model=env.get("AZURE_OPENAI_MODEL", ""),
            api_key=env.get("AZURE_OPENAI_API_KEY", ""),
            endpoint=env.get("AZURE_OPENAI_ENDPOINT", ""),
            deployment=env.get("AZURE_OPENAI_DEPLOYMENT", ""),
            api_version=env.get("AZURE_OPENAI_API_VERSION", "2024-10-21"))
    if name == "local":
        return ProviderConfig(name, model=env.get("LOCAL_MODEL", "llama3.1"),
                              endpoint=env.get("LOCAL_BASE_URL", "http://localhost:11434"))
    return ProviderConfig("mock", model="mock-1")
