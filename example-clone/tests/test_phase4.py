"""Phase 4 acceptance test — Parallel Dispatch + Loop Guardrails.

Drives execute_tool_calls directly with probe tools: proves disjoint-path
calls run concurrently, same-path calls serialize, and an identical failing
call is blocked after the threshold with a synthetic result.
"""

import json
import threading
import time
import types

from agent.tool_executor import EXACT_FAILURE_BLOCK_AFTER, execute_tool_calls
from tools.registry import register


class ConcurrencyProbe:
    """Records the max number of handler invocations running at once."""

    def __init__(self):
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def handler(self, args, **kwargs):
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.05)  # hold the slot open long enough to overlap
        with self._lock:
            self.active -= 1
        return "ok"


def _call(call_id, name, args):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def _agent():
    return types.SimpleNamespace(history=[])


def test_disjoint_paths_run_concurrently():
    probe = ConcurrencyProbe()
    register(
        "probe_disjoint",
        {"description": "probe", "parameters": {"type": "object"}},
        probe.handler,
    )
    agent = _agent()
    execute_tool_calls(
        agent,
        [
            _call("a", "probe_disjoint", {"path": "file_a"}),
            _call("b", "probe_disjoint", {"path": "file_b"}),
        ],
        {},
    )
    assert probe.max_active == 2  # different paths overlapped


def test_same_path_calls_are_serialized():
    probe = ConcurrencyProbe()
    register(
        "probe_same",
        {"description": "probe", "parameters": {"type": "object"}},
        probe.handler,
    )
    agent = _agent()
    execute_tool_calls(
        agent,
        [
            _call("a", "probe_same", {"path": "shared"}),
            _call("b", "probe_same", {"path": "shared"}),
        ],
        {},
    )
    assert probe.max_active == 1  # same path never overlapped


def test_identical_failing_call_is_blocked_after_threshold():
    runs = {"n": 0}

    def always_fail(args, **kwargs):
        runs["n"] += 1
        return json.dumps({"error": "nope"})

    register(
        "failer",
        {"description": "always fails", "parameters": {"type": "object"}},
        always_fail,
    )
    agent = _agent()
    failure_counts: dict[str, int] = {}
    call = _call("c", "failer", {"x": 1})

    # Repeat the identical failing call once past the block threshold.
    for _ in range(EXACT_FAILURE_BLOCK_AFTER + 1):
        execute_tool_calls(agent, [call], failure_counts)

    assert runs["n"] == EXACT_FAILURE_BLOCK_AFTER  # stopped executing at the cap
    blocked = [m for m in agent.history if "blocked" in m["content"]]
    assert len(blocked) == 1  # one synthetic block result
