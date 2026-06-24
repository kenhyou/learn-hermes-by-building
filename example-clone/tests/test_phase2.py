"""Phase 2 acceptance test — Multi-Turn Loop + History + Iteration Budget.

Migrated to the Phase 3 provider contract: providers return an assistant
*message dict* (OpenAI shape) and the loop continues on `tool_calls` rather
than the old `[[CONTINUE]]` text marker. The behavior under test is unchanged —
growing history, budget halt, one grace call, and refund on malformed replies.
"""

from run_agent import AIAgent


def _tool_call_msg(call_id):
    """An assistant message that requests the `calculate` tool (drives a turn)."""
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {
                    "name": "calculate",
                    "arguments": '{"op":"add","a":1,"b":1}',
                },
            }
        ],
    }


class ScriptedProvider:
    """Returns a fixed sequence of assistant messages; counts calls."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, messages, tools=None):
        reply = self.replies[self.calls]
        self.calls += 1
        return reply


class AlwaysToolCallProvider:
    """Requests a tool whenever tools are offered; answers with text when none
    are (i.e. on the text-only grace call). This is what lets the runaway loop
    terminate: with tools stripped, the model can only produce a final answer.
    """

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1
        if tools:
            return _tool_call_msg(f"c{self.calls}")
        return {"role": "assistant", "content": f"final (call {self.calls})"}


class FlakyThenGoodProvider:
    """One malformed (empty) reply, then a good final answer."""

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1
        if self.calls == 1:
            return {"role": "assistant", "content": ""}
        return {"role": "assistant", "content": "recovered"}


def test_history_grows_across_a_turn():
    """User message goes in, the assistant message lands at the tail of history."""
    agent = AIAgent(ScriptedProvider([{"role": "assistant", "content": "done"}]))
    agent.run("hello")
    assert agent.history[0] == {"role": "user", "content": "hello"}
    assert agent.history[-1] == {"role": "assistant", "content": "done"}


def test_loop_runs_several_turns_then_stops_on_a_final_reply():
    """Two tool-call turns, then a plain-text answer ends the loop."""
    p = ScriptedProvider(
        [_tool_call_msg("c1"), _tool_call_msg("c2"),
         {"role": "assistant", "content": "final answer"}]
    )
    agent = AIAgent(p, max_iterations=10)
    assert agent.run("go") == "final answer"
    assert p.calls == 3  # stopped as soon as a non-tool-call reply arrived


def test_runaway_loop_halts_at_budget_with_one_grace_call():
    """A provider that always wants another tool stops at the budget + 1 grace call."""
    p = AlwaysToolCallProvider()
    agent = AIAgent(p, max_iterations=3)
    final = agent.run("go")
    assert p.calls == 4  # 3 budgeted tool-call turns + exactly 1 grace call
    assert "call 4" in final  # the grace (text-only) reply is what we returned


def test_malformed_response_is_retried_without_charging_budget():
    """With only ONE real turn allowed, a refunded malformed reply still lets the
    good second call through — proving refund() didn't charge the bad attempt."""
    p = FlakyThenGoodProvider()
    agent = AIAgent(p, max_iterations=1)
    assert agent.run("go") == "recovered"
    assert p.calls == 2
