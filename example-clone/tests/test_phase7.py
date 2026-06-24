"""Phase 7 acceptance test — Built-in Memory + Second Provider.

Asserts: a second external memory provider is rejected, the LLM provider is
switchable by config, and the memory snapshot is frozen within a session.
"""

import types

import pytest
from agent.memory_manager import MemoryManager
from agent.provider import GeminiProvider, MockProvider, OpenAIProvider, build_provider
from agent.system_prompt import build_system_prompt


class _FakeMemoryProvider:
    """Minimal external memory provider for tests (satisfies MemoryProvider)."""

    def __init__(self, name: str, text: str) -> None:
        self.name = name
        self._text = text

    def snapshot(self) -> str:
        return self._text


def test_only_one_external_memory_provider_allowed():
    m = MemoryManager()
    m.add_provider(_FakeMemoryProvider("plugin_a", "A"))
    with pytest.raises(ValueError):
        m.add_provider(_FakeMemoryProvider("plugin_b", "B"))


def test_provider_switch_by_config(monkeypatch):
    monkeypatch.setenv("PROVIDER", "mock")
    assert isinstance(build_provider(), MockProvider)

    monkeypatch.setenv("PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    assert isinstance(build_provider(), OpenAIProvider)

    monkeypatch.setenv("PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    assert isinstance(build_provider(), GeminiProvider)


def test_memory_snapshot_is_frozen_within_a_session(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text("v1 memory", encoding="utf-8")
    monkeypatch.setenv("HERMES_HOME", str(home))

    agent = types.SimpleNamespace(memory=MemoryManager())
    prompt1 = build_system_prompt(agent, cwd=str(tmp_path))
    assert "v1 memory" in prompt1  # snapshot captured at build

    (home / "MEMORY.md").write_text("v2 memory", encoding="utf-8")  # mid-session write
    prompt2 = build_system_prompt(agent, cwd=str(tmp_path))
    assert prompt2 is prompt1  # cached — not rebuilt
    assert "v2 memory" not in prompt2  # mid-turn write invisible this session
