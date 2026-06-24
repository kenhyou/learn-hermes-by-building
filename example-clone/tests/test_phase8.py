"""Phase 8 acceptance test — Context Compression.

Oversized history → deterministic prune + middle summarization. Asserts tokens
drop under the limit, head/tail are preserved, and one summary replaces the middle.
"""

from agent.context_compressor import ContextCompressor, estimate_tokens
from agent.provider import MockProvider


def _oversized_history():
    return (
        [{"role": "user", "content": "TASK: build the thing"}]  # head
        + [
            {"role": "assistant", "content": f"step {i} " + "x" * 200}  # middle
            for i in range(8)
        ]
        + [
            {"role": "user", "content": "what next?"},  # tail
            {"role": "assistant", "content": "do Y"},
        ]
    )


def _compressor():
    return ContextCompressor(
        MockProvider(canned_reply="MIDDLE SUMMARY"),
        max_tokens=100,
        head_keep=1,
        tail_keep=2,
    )


def test_oversized_history_triggers_and_drops_below_limit():
    comp, history = _compressor(), _oversized_history()
    assert comp.should_compress(history)
    out = comp.compress(history)
    assert estimate_tokens(out) <= comp.max_tokens


def test_head_and_tail_are_preserved():
    out = _compressor().compress(_oversized_history())
    history = _oversized_history()
    assert out[0] == history[0]  # head intact
    assert out[-2:] == history[-2:]  # tail intact (2 messages)


def test_middle_replaced_by_single_summary():
    out = _compressor().compress(_oversized_history())
    assert len(out) == 4  # head(1) + summary(1) + tail(2)
    summary = out[1]
    assert summary["role"] == "system"
    assert "MIDDLE SUMMARY" in summary["content"]
    assert not any("step 3" in (m.get("content") or "") for m in out)  # middle gone


def test_tool_output_pruned_deterministically():
    comp = _compressor()
    history = [
        {"role": "user", "content": "go"},
        {"role": "tool", "tool_call_id": "c1", "content": "Z" * 5000},
        {"role": "assistant", "content": "done"},
    ]
    pruned = comp._prune(history)
    assert len(pruned[1]["content"]) < 5000
    assert pruned[1]["content"].endswith("...[truncated]")


class BigOutputProvider:
    """Emits a large assistant message + a tool call each turn, then a final answer."""

    def __init__(self, turns):
        self.turns = turns
        self.calls = 0

    def complete(self, messages, tools=None):
        self.calls += 1
        if self.calls < self.turns and tools:
            return {
                "role": "assistant",
                "content": "x" * 1000,
                "tool_calls": [
                    {
                        "id": f"c{self.calls}",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": '{"op":"add","a":1,"b":1}',
                        },
                    }
                ],
            }
        return {"role": "assistant", "content": "final"}


def test_compression_fires_during_the_live_loop(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))  # isolate memory/SOUL
    from run_agent import AIAgent

    comp = ContextCompressor(
        MockProvider(canned_reply="LIVE SUMMARY"),
        max_tokens=50,
        head_keep=1,
        tail_keep=2,
    )
    agent = AIAgent(BigOutputProvider(turns=4), max_iterations=10, compressor=comp)

    final = agent.run("start")
    assert final == "final"  # run completed correctly
    assert any(
        "LIVE SUMMARY" in (m.get("content") or "")  # compression actually fired
        for m in agent.history
    )
