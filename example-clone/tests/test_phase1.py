import os
from run_agent import AIAgent
from agent.provider import MockProvider, build_provider


def test_agent_returns_injected_providers_reply():
    """The loop calls provider.complete(); the provider's text reaches output."""
    agent = AIAgent(MockProvider(canned_reply="Mock reply"))
    reply = agent.run("hello")
    assert reply == "Mock reply"


def test_build_provider_defaults_to_mock(monkeypatch):
    """With PROVIDER unset, the factory yields MockProvider (offline-safe)."""
    monkeypatch.delenv("PROVIDER", raising=False)
    assert isinstance(build_provider(), MockProvider)
