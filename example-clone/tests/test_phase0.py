"""Phase 0 acceptance test — Bootstrap & Harness.

Verifies the walking skeleton: ``AIAgent.run`` returns a non-empty string that
comes from the injected ``MockProvider``. No network, fully deterministic.
"""

from run_agent import AIAgent
from agent.provider import MockProvider


def test_run_returns_non_empty_string():
    """AIAgent.run('hello') returns a non-empty string from MockProvider."""
    agent = AIAgent(MockProvider())
    reply = agent.run("hello")

    assert isinstance(reply, str)
    assert reply != ""


def test_run_returns_the_providers_reply():
    """The string the agent returns is exactly what the provider produced.

    Injecting a known canned reply proves the agent forwards the provider's
    output rather than fabricating its own — the seam works end-to-end.
    """
    provider = MockProvider(canned_reply="pong")
    agent = AIAgent(provider)

    assert agent.run("ping") == "pong"
