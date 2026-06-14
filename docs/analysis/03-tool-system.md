# Hermes Agent Analysis: Tool Registry & Execution Pipeline

This document details how the Hermes Agent registers executable capabilities, coordinates concurrent execution of tool calls, handles structural errors, and enforces runtime loop guardrails.

**Scope:** tool registration & discovery, schema construction, the parallel/sequential dispatch pipeline, loop guardrails, and the pluggable terminal execution backends.

**Source map**
- `tools/registry.py` — `ToolRegistry` singleton, `ToolEntry`, `register()`, `discover_builtin_tools()`, `check_fn` TTL cache.
- `model_tools.py` — public API (`get_tool_definitions()`, `handle_function_call()`), async bridging, AST-gated discovery.
- `agent/tool_executor.py` — `execute_tool_calls_concurrent` / `_sequential`, `_MAX_TOOL_WORKERS`.
- `agent/tool_guardrails.py` — `ToolCallSignature`, `ToolCallGuardrailConfig`, per-turn loop detection.
- `agent/tool_dispatch_helpers.py`, `agent/error_classifier.py`, `agent/tool_result_classification.py` — formatting, error/outcome classification.
- `tools/environments/` — `base.py` + 6 backends (`local`, `docker`, `ssh`, `modal`, `daytona`, `singularity`) and `file_sync.py`.

> Related: see [02-runtime-and-state.md](02-runtime-and-state.md) for where the loop calls into the executor, [12-security-and-safety.md](12-security-and-safety.md) for checkpoints/guardrails, and [10-mcp-and-plugins.md](10-mcp-and-plugins.md) for MCP-registered tools.

---

## 1. Declarative & Extensible Tool Registry

The tool discovery and registration mechanism is managed in `tools/registry.py`. The registry acts as the single source of truth, removing the need for hardcoded schemas.

```
       [Tool Module: tools/file_tools.py]
                        |
                        v
     (Registration: registry.register("write_file", ...))
                        |
                        v
        [Registry: tools/registry.py (Singleton)]
          ├── ToolEntry (Metadata, schemas, triggers)
          └── cache_fn (30s TTL requirements cache)
                        ^
                        | (discover_builtin_tools)
        [Loader: model_tools.py (AST Parsing)]
```

### A. Automatic Module Discovery & Importing
* **AST Scanning (`_module_registers_tools`)**: `discover_builtin_tools()` (`tools/registry.py:57`) globs `tools/*.py`, skips `__init__.py`, `registry.py`, and `mcp_tool.py`, and uses Python's `ast` parser to keep only files that contain a top-level `registry.register(...)` call. Helper modules without a registration are never imported.
* **Dynamic Importing:** Surviving modules are imported via `importlib.import_module`, which triggers their import-time `register()` side effects (`tools/registry.py:68-73`).

```python
# tools/registry.py:60
module_names = [
    f"tools.{path.stem}"
    for path in sorted(tools_path.glob("*.py"))
    if path.name not in {"__init__.py", "registry.py", "mcp_tool.py"}
    and _module_registers_tools(path)
]
```

### B. Registry Decorator & Schema Construction
* **`ToolEntry` Structure** (`tools/registry.py:77`): a `__slots__` record with `name`, `toolset`, `schema` (JSON Schema for LLM input), `handler`, `check_fn`, `requires_env`, `is_async`, `description`, `emoji`, `max_result_size_chars`, and `dynamic_schema_overrides`.
* **`register()` semantics** (`tools/registry.py:234`): called at import time by each tool file. Registrations that would shadow a tool from a *different* toolset are **rejected** unless `override=True` (plugin opt-in) — except MCP-to-MCP overwrites, which are allowed for server refresh. The `ToolRegistry` guards mutations with an `RLock` and bumps a monotonic `_generation` counter (`tools/registry.py:167`) so callers like `get_tool_definitions()` can memoize against it.
* **Requirements Cache (TTL cache)**: `check_fn` callables probe external state (Docker daemon, Modal SDK, Playwright binary). `_check_fn_cached` (`tools/registry.py:126`) memoizes results for `_CHECK_FN_TTL_SECONDS = 30.0`; `invalidate_check_fn_cache()` clears it after `hermes tools enable` and similar config changes.
* **Schema Overrides:** `dynamic_schema_overrides` is a zero-arg callable merged on top of the base schema at `get_definitions()` time — e.g. `delegate_task` reflects the user's current `delegation.max_concurrent_children` / `max_spawn_depth` so the model is never told the wrong limits (`tools/registry.py:99-106`).

### C. Pluggable Terminal Backends
The single `terminal` tool fronts six interchangeable execution environments behind `tools/environments/base.py`: `local.py` (POSIX + Windows subprocess), `docker.py`, `ssh.py`, `modal.py` (+ `managed_modal.py`, `modal_utils.py`), `daytona.py`, and `singularity.py`. `file_sync.py` handles cross-environment file transfer. The active backend is bound per session (e.g. via `TERMINAL_ENV`), so the same tool schema runs identically whether the command lands on the local host or a remote container.

---

## 2. Execution Pipeline & Parallel Dispatch

When the LLM yields a tool calls array, the agent dispatches it via `execute_tool_calls_concurrent` or `execute_tool_calls_sequential` inside `agent/tool_executor.py`.

```
                    [Model Tool Calls Payload]
                                |
                                v
               [Scrub Tool Search / Bridge Wrappers]
                                |
                                v
                 [Evaluate Pre-Tool Call Blocks]
                                |
                                v
               [Execute Checkpoint Manager Snapshots]
                                |
                                v
         +----------------------+----------------------+
         | (Single / Sequential)                       | (Parallel - max 8 threads)
         v                                             v
   [Sequential Loop]                           [ThreadPoolExecutor]
   - Execute one-by-one                        - Run calls concurrently
   - Abort remaining on interrupt              - Deduplicate file paths
                                               - Check overlap locks
```

### A. Pre-Execution Hook and Path Checkpointing
1. **Tool Search Unwrapping:** The LLM sometimes invokes a bridge tool (`tool_call`). Before execution, this call is unwrapped to extract the real target tool name and arguments. This ensures that hooks and guardrails analyze the actual command instead of the wrapper.
2. **Pre-flight Checkpoints:** For file-mutating tools (`write_file`, `patch`) or destructive shell commands, the agent runs `agent._checkpoint_mgr.ensure_checkpoint` to back up files before running the tool, enabling rollbacks in case of failure.

### B. Parallel Execution (`execute_tool_calls_concurrent`)
* **Thread Pool:** `execute_tool_calls_concurrent` (`agent/tool_executor.py`) sizes the pool as `min(len(runnable_calls), _MAX_TOOL_WORKERS)` (`agent/tool_executor.py:483`), capped at 8 workers.
* **Context Propagation:** Callbacks, approval contexts, and thread-local variables are propagated to worker threads using `propagate_context_to_thread` to maintain security context across threads.
* **Overlap Checks:** If multiple concurrent tool calls target overlapping paths, they are scheduled sequentially or locked to prevent write race conditions.
* **Activity Heartbeats:** While long-running concurrent tools execute, the worker threads run `set_activity_callback` to send progress heartbeats, keeping gateway connections from timing out.

---

## 3. Loop Guardrails & Circuit Breakers

To prevent infinite loops from repeating failing calls or reading identical static content, `agent/tool_guardrails.py` implements a Turn-Level Guardrail Controller.

### A. Signature-Based Tracking
* **`ToolCallSignature`**: Combines the tool name and a SHA-256 hash of its JSON-serialized, key-sorted arguments. This creates a unique signature for each specific call.

### B. Loop Detection Actions
Thresholds are defined on `ToolCallGuardrailConfig` (`agent/tool_guardrails.py:64`) and overridable via the `tool_loop_guardrails` section of `config.yaml`. Defaults:

| Signal | Warn after | Block/halt after |
|--------|-----------|------------------|
| Exact-args failure (same signature) | 2 (`exact_failure_warn_after`) | 5 (`exact_failure_block_after`) |
| Same-tool failures | 3 (`same_tool_failure_warn_after`) | 8 (`same_tool_failure_halt_after`) |
| Idempotent no-progress (same output hash) | 2 (`no_progress_warn_after`) | 5 (`no_progress_block_after`) |

The controller processes tool results through `after_call` and makes one of three decisions:
1. **`warn`**: a recovery hint is appended to the tool result (exact-failure advice, or a "stop retrying / change query" nudge for read-only tools like `read_file`, `web_search`).
2. **`block` / `halt`**: when `warnings_enabled`/hard-stop thresholds are crossed, a synthetic tool result carrying the error is injected and the call is not re-run.

```python
# Guidance injected when a loop is detected:
[Tool loop warning: repeated_exact_failure_warning; count=2; 
write_file has failed 2 times with identical arguments. 
This looks like a loop; inspect the error and change strategy instead of retrying it unchanged.]
```

## LBI takeaways

1. Keep tool metadata in one registry and make tool modules self-register at import time.
2. Use AST-gated discovery so helper modules are not imported for side effects.
3. Decide parallelism before dispatch using tool safety, MCP opt-in, and path-overlap checks.
4. Snapshot file mutations before execution; rollback should be infrastructure, not a model-managed tool habit.
5. Add per-turn loop guardrails early so repeated failures produce recovery hints or synthetic blocks instead of runaway calls.
