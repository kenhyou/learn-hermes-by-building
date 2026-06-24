"""Tool-call execution — concurrent dispatch with path-overlap serialization
and a per-run failure guardrail.

Trimmed mirror of references/hermes-agent/agent/tool_executor.py (the
concurrent path) + tool_guardrails.py (signature tracking + block threshold).
"""

import concurrent.futures
import json
import threading
from typing import Any

from tools.registry import registry

MAX_TOOL_WORKERS = 8
EXACT_FAILURE_BLOCK_AFTER = 3  # identical call fails this many times → block

# Per-path locks serialize calls that touch the same file. Module-global so the
# same path maps to the same lock across calls. (Grows unbounded — fine for our
# scope; real Hermes scopes locks per working dir / checkpoint manager.)
_path_locks: dict[str, threading.Lock] = {}
_path_locks_guard = threading.Lock()


def _path_lock(path: str) -> threading.Lock:
    with _path_locks_guard:
        return _path_locks.setdefault(path, threading.Lock())


def _parse_call(tc: dict) -> tuple[str, dict]:
    name = tc["function"]["name"]
    try:
        args = json.loads(tc["function"]["arguments"] or "{}")
    except json.JSONDecodeError:
        args = {}
    return name, args


def _signature(name: str, args: dict) -> str:
    """Stable identity of a call: same name + same args → same signature."""
    return name + ":" + json.dumps(args, sort_keys=True)


def _is_failure(result: str) -> bool:
    """A dispatch result is a failure if it's JSON carrying an 'error' key."""
    try:
        parsed = json.loads(result)
    except (json.JSONDecodeError, TypeError):
        return False
    return isinstance(parsed, dict) and "error" in parsed


def _run_one(name: str, args: dict) -> str:
    """Dispatch one call, serializing on its file `path` if it has one."""
    path = args.get("path")
    if path:
        with _path_lock(path):  # same path → one at a time
            return registry.dispatch(name, args)
    return registry.dispatch(name, args)  # no path → freely concurrent


def execute_tool_calls(
    agent, tool_calls: list[dict], failure_counts: dict[str, int]
) -> list[dict[str, Any]]:
    """Run all tool calls for one assistant turn; append results to history.

    * Independent calls run concurrently (<= MAX_TOOL_WORKERS).
    * Calls sharing a file `path` are serialized via a per-path lock.
    * A call whose identical signature has already failed
      EXACT_FAILURE_BLOCK_AFTER times is blocked with a synthetic result.
    """
    parsed = [(tc, *_parse_call(tc)) for tc in tool_calls]
    whitelist = getattr(agent, "tool_whitelist", None)

    # 1) Guardrail gate: block calls whose signature is already over threshold.
    results: dict[str, str] = {}
    runnable: list[tuple[dict, str, dict]] = []
    for tc, name, args in parsed:
        if whitelist is not None and name not in whitelist:
            results[tc["id"]] = json.dumps(
                {"error": f"denied: tool '{name}' is not in the review whitelist"}
            )
        elif failure_counts.get(_signature(name, args), 0) >= EXACT_FAILURE_BLOCK_AFTER:
            results[tc["id"]] = json.dumps(
                {
                    "error": f"blocked: identical call to '{name}' failed "
                    f"{EXACT_FAILURE_BLOCK_AFTER} times; try a different approach"
                }
            )
        else:
            runnable.append((tc, name, args))

    # 2) Run the survivors concurrently.
    if runnable:
        workers = min(len(runnable), MAX_TOOL_WORKERS)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            fut_to_id = {
                ex.submit(_run_one, name, args): tc["id"] for tc, name, args in runnable
            }
            for fut in concurrent.futures.as_completed(fut_to_id):
                results[fut_to_id[fut]] = fut.result()

    # 3) Update failure counts (executed calls only) + append in call order.
    appended = []
    runnable_ids = {tc["id"] for tc, _, _ in runnable}
    for tc, name, args in parsed:
        result = results[tc["id"]]
        if tc["id"] in runnable_ids and _is_failure(result):
            sig = _signature(name, args)
            failure_counts[sig] = failure_counts.get(sig, 0) + 1
        msg = {"role": "tool", "tool_call_id": tc["id"], "content": result}
        agent.history.append(msg)
        appended.append(msg)
    return appended
