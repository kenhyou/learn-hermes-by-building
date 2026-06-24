"""Phase 9 acceptance test — Skills + Background Self-Improvement.

Asserts: a skill created via the tool is discoverable, name conflicts are
rejected, and a forked review agent cannot call a non-whitelisted tool.
"""

import json

import tools.skill_manage  # noqa: F401 — importing self-registers skill_manage
from agent.background_review import run_background_review
from agent.skills import list_skills
from tools.registry import registry


def test_skill_created_via_tool_is_discoverable(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    result = json.loads(
        registry.dispatch(
            "skill_manage",
            {
                "action": "create",
                "name": "summarize",
                "description": "Summarize text concisely.",
                "body": "Be brief.",
            },
        )
    )
    assert result == {"ok": True, "created": "summarize"}
    assert "summarize" in [s["name"] for s in list_skills()]  # surfaced on demand


def test_skill_name_conflict_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    args = {"action": "create", "name": "dup", "description": "d", "body": "b"}
    registry.dispatch("skill_manage", args)
    second = json.loads(registry.dispatch("skill_manage", args))
    assert "already exists" in second["error"]


class _ReviewProvider:
    """A forked review that tries a non-whitelisted tool, then finishes."""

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
                        "id": "c1",
                        "type": "function",
                        "function": {
                            "name": "calculate",
                            "arguments": '{"op":"add","a":1,"b":1}',
                        },
                    }
                ],
            }
        return {"role": "assistant", "content": "review done"}


def test_forked_review_cannot_call_non_whitelisted_tool(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    fork = run_background_review(parent=None, review_provider=_ReviewProvider())

    assert [d["function"]["name"] for d in fork.tool_definitions] == ["skill_manage"]
    tool_msgs = [m for m in fork.history if m["role"] == "tool"]
    assert "denied" in tool_msgs[0]["content"]  # calculate refused, not executed
