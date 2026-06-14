# Hermes Agent Analysis: Request Lifecycle

This document walks one request through Hermes from an external surface to final delivery. It is a cross-subsystem guide for LBI rebuild sequencing: use it to see how the numbered subsystem docs compose at runtime.

**Scope:** end-to-end request lifecycle across entry surfaces, session restore, prompt snapshotting, compression, provider calls, tool dispatch, persistence, delivery, and post-turn background work.

**Source map**
- `cli.py`, `ui-tui/`, `tui_gateway/` — local terminal intake.
- `gateway/run.py`, `gateway/session.py`, `gateway/platforms/api_server.py`, `gateway/stream_consumer.py` — gateway/API intake and delivery.
- `acp_adapter/`, `cron/scheduler.py`, `cron/jobs.py`, `batch_runner.py` — editor, scheduled, and batch/eval intake.
- `run_agent.py`, `agent/agent_init.py`, `agent/conversation_loop.py` — agent shell, runtime setup, and core turn loop.
- `agent/system_prompt.py`, `agent/prompt_builder.py`, `hermes_state.py` — prompt snapshotting, context-file loading, and SQLite persistence.
- `agent/chat_completion_helpers.py`, `agent/*_adapter.py`, `agent/tool_executor.py`, `tools/registry.py` — provider calls and tool execution.

> Related: [01-system-architecture.md](01-system-architecture.md) for topology, [02-runtime-and-state.md](02-runtime-and-state.md) for loop details, [03-tool-system.md](03-tool-system.md) for dispatch, [04-provider-adapters.md](04-provider-adapters.md) for provider runtime, [06-memory-and-identity.md](06-memory-and-identity.md) for prompt state, and [08-gateway-and-ui.md](08-gateway-and-ui.md) for delivery.

---

## 1. Intake Surfaces Normalize Work

All user-visible surfaces ultimately prepare a user message plus runtime/session context for `AIAgent`, but they do not all enter through the same shell:

| Surface | Intake shape | Lifecycle distinction |
|---------|--------------|-----------------------|
| CLI / classic console | Prompt-toolkit input in `cli.py` | Long-lived local process with direct callbacks and slash-command handling. |
| React/Ink TUI | JSON-RPC over stdio via `tui_gateway/` | Node UI is decoupled from Python runtime state. |
| Gateway platforms | Platform event in `gateway/session.py` | Long-running daemon maps platform/user/chat/thread identity to Hermes sessions. |
| API server | HTTP/WebSocket or OpenAI-compatible chat in `gateway/platforms/api_server.py` | External clients drive the same session pipeline through local/remote HTTP. |
| ACP | JSON-RPC editor session in `acp_adapter/` | Editor replays persisted transcript state and maps slash commands to runtime controls. |
| Cron | Due job in `cron/scheduler.py` / `cron/jobs.py` | Fresh non-interactive, auto-approve agent with toolset gating and delivery routing. |
| Batch/eval | Dataset prompt in `batch_runner.py` or SWE task in `mini_swe_runner.py` | Multiprocessing runs reuse `AIAgent` but write trajectory artifacts outside `state.db`. |

Gateway-like surfaces add platform metadata, media markers, delivery targets, and session keys before the core loop sees the turn. Cron additionally builds an assembled prompt and scans it before running without a human in the loop.

## 2. Runtime And Session Are Restored

`agent/agent_init.py` copies the resolved runtime onto `AIAgent`: provider, model, credentials, `api_mode`, toolsets, callbacks, context flags, memory manager, and compression settings. `hermes_state.SessionDB` stores the session row, message history, cached system prompt, token/cost counters, lineage, and compression locks.

For continuing sessions, `agent/conversation_loop.py:_restore_or_build_system_prompt` first tries to load `sessions.system_prompt` from SQLite. Gateway and API paths depend on this because they may construct a fresh `AIAgent` per turn while preserving the exact prompt bytes needed for provider prefix caches.

## 3. Prompt Snapshot Is Built Or Reused

The prompt comes from `agent/system_prompt.py`:

1. **Stable tier** — global `SOUL.md` or `DEFAULT_AGENT_IDENTITY`, tool guidance, model/platform guidance, skills index, environment hints.
2. **Context tier** — caller system message and one project-context source selected by priority (`.hermes.md` / `HERMES.md`, `AGENTS.md`, `CLAUDE.md`, `.cursorrules` / `.cursor/rules/*.mdc`).
3. **Volatile tail** — frozen memory/user profile/provider context snapshot plus date/session/model/provider line.

The complete string is cached on `agent._cached_system_prompt`. Memory updates during the turn are durable, but they do not rewrite the prompt already active in the session unless an explicit invalidation path rebuilds it.

## 4. Compression May Rotate Context

Before the provider call, the loop estimates prompt size. If the context is near the limit, `agent/context_compressor.py` performs deterministic pruning and then LLM summarization of the middle of the conversation. Successful compression can rotate the session through `parent_session_id` lineage and returns a compacted message list plus active system prompt for the next call.

Compression is guarded by SQLite `compression_locks` so concurrent paths do not split the same session twice. Runtime trajectory compression in `trajectory_compressor.py` is separate: it post-processes finished training/eval episodes and does not affect live chat state.

## 5. Provider Call Produces Text And Tools

Provider runtime resolution determines the effective provider/model/config before `api_mode` selects the wire shape:

- `chat_completions` for OpenAI-compatible chat.
- `codex_responses` for Codex/Responses-style endpoints.
- `anthropic_messages` for native and compatible Anthropic Messages endpoints.
- `bedrock_converse` for AWS Bedrock Converse.
- `codex_app_server` for the app-server transport when explicitly selected.

Adapters serialize the cached prompt, message history, tool definitions, reasoning config, and provider-specific quirks. Streaming callbacks pass visible text through think/context scrubbers before UI delivery.

## 6. Tool Calls Dispatch Through One Registry

When a model emits tool calls, `agent/tool_executor.py` unwraps bridge calls, runs pre-tool plugin hooks, applies guardrails, creates checkpoints for mutating calls, and dispatches to handlers registered in `tools/registry.py`.

Parallel dispatch is conservative: only known-safe tools, MCP tools whose server opts in, or path-scoped file tools with non-overlapping paths run concurrently. File-mutating tools and terminal commands also rely on checkpointing, path safety, approvals, and post-call guardrails.

## 7. Persistence And Delivery Finish The Turn

The loop appends assistant/tool results to the in-memory message list, flushes new messages to SQLite, saves JSONL trajectories when enabled, and updates token/cost counters. Gateway delivery then formats the final response through `GatewayStreamConsumer`, which handles streaming previews, chunking, edit-in-place behavior, tool-event rendering, typing indicators, and platform-specific attachment delivery.

After the user-facing response is complete, optional background review can run in a forked `AIAgent` with whitelisted memory/skills tools. This keeps self-improvement out of the foreground turn while still reusing the same runtime architecture.

## LBI takeaways

1. Rebuild Hermes as a narrow core plus many surfaces: every surface should normalize into one agent/session contract.
2. Persist the exact system prompt and restore it before every continuing turn; do not casually rebuild prompt bytes.
3. Keep context compression, provider serialization, and tool dispatch as separate phases with explicit handoff data.
4. Treat delivery as a surface concern: the core loop returns events/results, while gateway/API/TUI/ACP decide how to render them.
5. Add background review last; it depends on stable prompt caching, tool whitelisting, memory/skills, and safe non-interactive execution.

## Related

- [00-README.md](00-README.md) — reading order and role entry points.
- [01-system-architecture.md](01-system-architecture.md) — component map.
- [02-runtime-and-state.md](02-runtime-and-state.md) — loop and SQLite details.
- [08-gateway-and-ui.md](08-gateway-and-ui.md) — platform and UI delivery details.
