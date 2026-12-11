"""LLM providers: OpenAI-compatible, Anthropic, Ollama."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMConfig:
    provider: str = "openai"  # openai | anthropic | ollama | openai_compatible
    api_key: str = ""
    base_url: str = ""
    model: str = "gpt-4o-mini"

    @classmethod
    def from_env(cls) -> LLMConfig:
        provider = os.environ.get("BH_LLM_PROVIDER", "openai").lower()
        return cls(
            provider=provider,
            api_key=os.environ.get("BH_LLM_API_KEY", os.environ.get("OPENAI_API_KEY", "")),
            base_url=os.environ.get(
                "BH_LLM_BASE_URL",
                os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
            ),
            model=os.environ.get("BH_LLM_MODEL", "gpt-4o-mini"),
        )


class LLMClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str, *, max_tokens: int = 2048) -> str: ...


class OpenAICompatibleClient(LLMClient):
    def __init__(self, config: LLMConfig):
        from openai import OpenAI

        kwargs: dict[str, Any] = {}
        if config.api_key:
            kwargs["api_key"] = config.api_key
        if config.base_url:
            kwargs["base_url"] = config.base_url
        self._client = OpenAI(**kwargs)
        self.model = config.model

    def complete(self, system: str, user: str, *, max_tokens: int = 2048) -> str:
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""


class AnthropicClient(LLMClient):
    def __init__(self, config: LLMConfig):
        import anthropic

        self._client = anthropic.Anthropic(api_key=config.api_key)
        self.model = config.model or "claude-3-5-haiku-latest"

    def complete(self, system: str, user: str, *, max_tokens: int = 2048) -> str:
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        parts = [b.text for b in msg.content if hasattr(b, "text")]
        return "".join(parts)


class OllamaClient(LLMClient):
    def __init__(self, config: LLMConfig):
        self.base = config.base_url.rstrip("/")
        self.model = config.model or "llama3.2"

    def complete(self, system: str, user: str, *, max_tokens: int = 2048) -> str:
        import httpx

        # Ollama is local — not routed through scope guard by default (operator trust)
        resp = httpx.post(
            f"{self.base}/api/chat",
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "stream": False,
            },
            timeout=120.0,
        )
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "")


def create_llm(config: LLMConfig | None = None) -> LLMClient | None:
    config = config or LLMConfig.from_env()
    if config.provider == "anthropic":
        if not config.api_key:
            return None
        return AnthropicClient(config)
    if config.provider == "ollama":
        return OllamaClient(config)
    if config.provider in ("openai", "openai_compatible"):
        if config.provider == "openai" and not config.api_key:
            return None
        return OpenAICompatibleClient(config)
    return OpenAICompatibleClient(config)