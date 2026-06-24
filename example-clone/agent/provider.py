import os
from typing import Any, Protocol

from openai import OpenAI


class Provider(Protocol):
    """OpenAI-compatible chat completion provider."""

    def complete(
        self, messages: list[dict[str, Any]], tools: list[dict] | None = None
    ) -> dict[str, Any]: ...


class MockProvider(Provider):
    def __init__(self, canned_reply: str = "Hello from MockProvider!") -> None:
        self._canned_reply = canned_reply

    def complete(self, messages: list[dict[str, Any]], tools=None):
        return {"role": "assistant", "content": self._canned_reply}


class OpenAICompatProvider(Provider):
    """Base for any OpenAI-compatible chat endpoint (Gemini, OpenAI, local, ...)."""

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def complete(self, messages: list[dict[str, Any]], tools=None):
        kwargs = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        resp = self._client.chat.completions.create(**kwargs)
        msg = resp.choices[0].message
        out = {"role": "assistant", "content": msg.content}
        if msg.tool_calls:
            out["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        return out


class GeminiProvider(OpenAICompatProvider):
    """Gemini via its OpenAI-compatible /openai endpoint."""


class OpenAIProvider(OpenAICompatProvider):
    """OpenAI (or any api.openai.com-shaped endpoint)."""


def build_provider() -> Provider:
    """Construct a provider from env. PROVIDER=mock (default) | gemini."""
    kind = os.environ.get("PROVIDER", "mock")
    if kind == "mock":
        return MockProvider()
    if kind == "gemini":
        return GeminiProvider(
            api_key=os.environ["GEMINI_API_KEY"],
            base_url=os.environ.get(
                "GEMINI_BASE_URL",
                "https://generativelanguage.googleapis.com/v1alpha/openai/",
            ),
            model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite"),
        )
    if kind == "openai":
        return OpenAIProvider(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        )
    raise ValueError(f"Unknown provider {kind!r}; expected mock or gemini")
