# Hermes Agent Analysis: Glossary & Conventions

A shared vocabulary for the rest of the analysis set, plus the codebase-wide engineering conventions every module obeys. Keep this open while reading the other docs.

**Scope:** terminology reference + cross-cutting coding conventions (encoding, Windows, surrogate scrubbing, threading/interrupts).

**Source map**
- `hermes_bootstrap.py` — first-import UTF-8 stdio bootstrap.
- `utils.py` — `atomic_json_write` and shared helpers.
- `agent/message_sanitization.py`, `agent/think_scrubber.py` — surrogate/encoding scrubbing.
- `references/analysis_results.md` — original conventions write-up and the LBI phase roadmap (this doc expands its §4).

> Related: every doc links back here for term definitions. Start at [00-README.md](00-README.md).

---

## 1. Glossary

| Term | Meaning |
|------|---------|
| **`AIAgent`** | The single synchronous orchestrator class in `run_agent.py`. CLI, gateway, ACP, cron, and batch all instantiate it. |
| **api_mode** | The provider request shape the agent targets: `anthropic_messages`, `bedrock_converse`, `codex_responses`, `codex_app_server`, or `chat_completions`. Auto-detected at init. See [04-provider-adapters.md](04-provider-adapters.md). |
| **Adapter** | A per-vendor module translating Hermes's internal message/tool format to a provider API (`agent/anthropic_adapter.py`, etc.). |
| **Toolset** | A named group of tools enabled/disabled together (web, terminal, skills, messaging, …). See [03-tool-system.md](03-tool-system.md). |
| **`ToolEntry` / registry** | The metadata record + singleton `ToolRegistry` that collects tool schemas and handlers at import time. |
| **Guardrail** | Per-turn loop detection that warns/blocks repeated identical or no-progress tool calls (`agent/tool_guardrails.py`). |
| **Trajectory** | A full agent episode (messages + tool calls/results) as JSONL, used for training/eval. See [13-batch-and-eval.md](13-batch-and-eval.md). |
| **Context compression** | In-session reduction of conversation history to stay under the model's context window. See [05-context-compression.md](05-context-compression.md). |
| **Skill** | A Markdown procedure (YAML frontmatter + body) in `~/.hermes/skills/`, surfaced on demand. See [07-skill-engine.md](07-skill-engine.md). |
| **Curator** | Inactivity-triggered background process that maintains agent-created skills via a forked `AIAgent`. |
| **SOUL.md** | The agent's primary identity file, first in the system prompt. See [06-memory-and-identity.md](06-memory-and-identity.md). |
| **MEMORY.md / USER.md** | Built-in durable memory and user-profile files. Their prompt content is a frozen session snapshot, not live mid-turn state. |
| **Context files** | Project instruction files auto-discovered under the cwd: `.hermes.md` / `HERMES.md`, `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.cursor/rules/*.mdc`. `SOUL.md` is global identity under `HERMES_HOME`, not project context. |
| **Gateway** | The long-running process bridging native and plugin-backed messaging platforms (Telegram, Discord, Slack, …) to `AIAgent`. See [08-gateway-and-ui.md](08-gateway-and-ui.md). |
| **Platform adapter** | A `BasePlatformAdapter` subclass implementing one messaging platform, either under `gateway/platforms/` or via a platform plugin. |
| **ACP** | Agent Client Protocol — exposes Hermes as a JSON-RPC editor agent (VS Code, Zed, JetBrains). |
| **MCP** | Model Context Protocol — Hermes acts as both server (`mcp_serve.py`) and client (`tools/mcp_tool.py`). See [10-mcp-and-plugins.md](10-mcp-and-plugins.md). |
| **Plugin** | A `plugin.yaml`-manifested extension. Activation is category-specific: user/standalone plugins use `plugins.enabled`, model providers and exclusive providers use their own discovery/config paths, and bundled backend/platform plugins can auto-load. |
| **Checkpoint / rollback** | Transparent shadow-git filesystem snapshot before mutations; `/rollback` restores. See [12-security-and-safety.md](12-security-and-safety.md). |
| **Profile / `HERMES_HOME`** | Profile-aware root (`~/.hermes` or a named profile) isolating config, sessions, skills, logs. |
| **Auxiliary model** | A lightweight secondary model used for summarization, curation, and background review (`agent/auxiliary_client.py`). |

## 2. Coding conventions (cross-cutting)

These rules hold across the whole codebase; honor them in the LBI clone too.

### I. Safe file operations & encoding
- **Explicit UTF-8 everywhere.** Ruff rule `PLW1514` requires every file read/write to pass an explicit `encoding=`. Omitting it defaults to the system locale on Windows (e.g. `cp1252`) and corrupts non-ASCII files (`references/analysis_results.md:120`).
- **Atomic writes.** Use `utils.atomic_json_write` (write-temp-then-rename) for state files so a crash mid-write never leaves a truncated JSON.

### II. Windows compatibility
- **No POSIX-only process calls.** Never use `os.killpg` or `os.kill(pid, 0)`; use **`psutil`** for cross-platform process trees and termination (`references/analysis_results.md:129`).
- **Bootstrap first.** `hermes_bootstrap.py` is imported as the **absolute first import** by every entry point to force UTF-8 console modes on Windows; it's a no-op on POSIX. Entry points wrap the import in a `try/except ModuleNotFoundError` for partial-update resilience (see `batch_runner.py:23-32`).

### III. Surrogate character scrubbing
- Model output and tool results can contain lone UTF-16 surrogates that crash JSON/encoding layers. Hermes scrubs them at boundaries (`agent/message_sanitization.py`, `agent/think_scrubber.py`) before persistence or re-sending.

### IV. Safe threading & interrupt handling
- Interruptions are thread-safe: thread identifiers (`threading.current_thread().ident`) are mapped to interrupt signals so concurrent subagents in separate threads don't interfere (`references/analysis_results.md:140-141`). This underpins the parallel tool executor and `delegate_task`.

### V. Import safety
- `tools/registry.py` and `hermes_constants.py` have **no heavy dependencies** so they're import-safe; tool modules depend on the registry, never the reverse, to avoid import cycles. `agent/__init__.py` is kept minimal.

---

## LBI takeaways

1. Decide encoding/Windows/threading conventions **up front** — they're invasive to retrofit.
2. Make a tiny set of modules **import-safe** and route all others through them.
3. Scrub surrogates and write state atomically at every persistence boundary.
4. For the full phased build order, follow the **LBI Blueprint** in [`../../references/analysis_results.md`](../../references/analysis_results.md) (Phases 1–8: chat shell → tools → loop → registry → providers → SQLite → compression → skills).
