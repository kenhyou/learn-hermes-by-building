"""Phase 3 acceptance test — Tool Registry + One Tool + Dispatch.

Verifies the end-to-end tool path: the registered tool's schema is offered to
the model, a model tool call is dispatched, its result re-enters history as a
`tool` message, and the loop continues to a final answer. Fully offline.
"""

from run_agent import AIAgent


class ToolThenAnswerProvider:
    """Call 1: request the calculator. Call 2: produce the final text answer."""

    def __init__(self):
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1
        if self.calls == 1:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": '{"op":"mul","a":6,"b":7}',
                        },
                    }
                ],
            }
        return {"role": "assistant", "content": "The answer is 42."}


def test_calculator_schema_is_offered_to_the_model():
    """The self-registered tool's schema reaches the agent's tool definitions."""
    agent = AIAgent(ToolThenAnswerProvider())
    names = [d["function"]["name"] for d in agent.tool_definitions]
    assert "calculate" in names


def test_tool_call_is_dispatched_and_result_feeds_back():
    """A model tool call is executed, its result appended, loop reaches a final answer."""
    p = ToolThenAnswerProvider()
    agent = AIAgent(p)
    final = agent.run("what is 6*7?")

    tool_msgs = [m for m in agent.history if m["role"] == "tool"]
    assert len(tool_msgs) == 1
    assert tool_msgs[0]["content"] == "42"          # calculator actually ran
    assert tool_msgs[0]["tool_call_id"] == "call_1"  # result tied to the call

    assert final == "The answer is 42."             # loop continued past the tool
    assert p.calls == 2                              # one tool turn + one answer turn
