# Hermes Agent Analysis — Reading Guide

> Analysis of the **Hermes Agent** reference implementation (`references/hermes-agent/`, v0.16.0, tag `v2026.6.5`).
> These documents are the foundation for the **Learn By Implementation (LBI)** rebuild. Read them in number order for a guided tour, or jump in by role using the table below.

For the high-level project blueprint and the phased LBI roadmap, see [`../../references/analysis_results.md`](../../references/analysis_results.md). Upstream product docs: <https://hermes-agent.nousresearch.com/docs>.

## Reading order

| # | Document | One-line scope |
|---|----------|----------------|
| 01 | [01-system-architecture.md](01-system-architecture.md) | The whole-system map: local, gateway, API/editor, cron, and batch surfaces converging on `AIAgent`, component topology, core data flows. **Start here.** |
| 02 | [02-runtime-and-state.md](02-runtime-and-state.md) | Agent initialization, the multi-turn conversation loop, and SQLite session persistence (FTS5, session lineage). |
| 03 | [03-tool-system.md](03-tool-system.md) | Registry-based tool discovery, schema construction, parallel dispatch, loop guardrails, and the six terminal backends. |
| 04 | [04-provider-adapters.md](04-provider-adapters.md) | Runtime provider resolution, `api_mode` detection, model-provider plugins, credential sourcing, per-vendor adapters, and quirk sanitization. |
| 05 | [05-context-compression.md](05-context-compression.md) | Two-stage context reduction (deterministic pruning + LLM summarization) and the iteration/token budget. |
| 06 | [06-memory-and-identity.md](06-memory-and-identity.md) | System-prompt assembly, global `SOUL.md` identity, project context-file priority, `MEMORY.md`/`USER.md`, and pluggable memory providers. |
| 07 | [07-skill-engine.md](07-skill-engine.md) | The skill library, background self-improvement, and the inactivity-triggered curator. |
| 08 | [08-gateway-and-ui.md](08-gateway-and-ui.md) | Platform adapters (20+), the streaming consumer, interactive TUI, ACP, and the unified command registry. |
| 09 | [09-cron-and-scheduling.md](09-cron-and-scheduling.md) | The cron daemon and natural-language scheduled jobs delivered across platforms. |
| 10 | [10-mcp-and-plugins.md](10-mcp-and-plugins.md) | The MCP server/client bridge and the plugin system, including category-specific loading, enable semantics, and single-select vs. additive slots. |
| 11 | [11-media-voice-image-video.md](11-media-voice-image-video.md) | Voice mode, TTS/transcription, and image/video generation provider registries. |
| 12 | [12-security-and-safety.md](12-security-and-safety.md) | Working-directory snapshots & `/rollback`, path security, threat scanning, and secret redaction. |
| 13 | [13-batch-and-eval.md](13-batch-and-eval.md) | Multiprocessing trajectory generation, trajectory compression, toolset distributions, and SWE eval. |
| 14 | [14-glossary.md](14-glossary.md) | Shared vocabulary for every subsystem doc (terminology reference). |
| 15 | [15-request-lifecycle.md](15-request-lifecycle.md) | End-to-end request lifecycle across entry surfaces, prompt restore, compression, provider calls, tools, persistence, delivery, and background review. |
| 16 | [16-conventions.md](16-conventions.md) | Codebase-wide coding conventions: linting/typing, dependency policy, Windows-safe patterns, input sanitization. |

## Dependency map

How the subsystems lean on each other (read upstream docs first):

```mermaid
flowchart TD
    A01[01 System Architecture] --> A02[02 Runtime & State]
    A02 --> A03[03 Tool System]
    A02 --> A04[04 Provider Adapters]
    A02 --> A05[05 Context Compression]
    A02 --> A06[06 Memory & Identity]
    A06 --> A07[07 Skill Engine]
    A03 --> A07
    A02 --> A08[08 Gateway & UI]
    A08 --> A09[09 Cron & Scheduling]
    A03 --> A10[10 MCP & Plugins]
    A03 --> A11[11 Media]
    A03 --> A12[12 Security & Safety]
    A02 --> A13[13 Batch & Eval]
    A05 --> A13
    A01 --> A15[15 Request Lifecycle]
    A15 --> A02
    A15 --> A03
    A15 --> A04
    A15 --> A05
    A15 --> A06
    A15 --> A08
```

## Entry points by role

- **Core loop implementer** → 01 → 15 → 02 → 05, then 03 for tool dispatch.
- **Tool author** → 03 → 12 (guardrails/safety) → 10 (MCP tools) → 11 (media tools).
- **Provider integrator** → 04 → 02 (where adapters are dispatched) → 14 (provider/runtime glossary).
- **Gateway / platform implementer** → 08 → 09 → 10 (plugin platforms).
- **Memory / identity / skills** → 06 → 07.
- **Research / eval** → 13 → 05 (compression shared with trajectories).
- **End-to-end rebuild planner** → 01 → 15, then follow the subsystem links from the lifecycle stages.

## Entry surfaces cheat sheet

| Surface | Main files | Notes |
|---------|------------|-------|
| CLI / classic console | `cli.py`, `run_agent.py` | Local interactive shell; owns prompt-toolkit UI, slash commands, and direct `AIAgent` calls. |
| React/Ink TUI | `ui-tui/`, `tui_gateway/` | Node terminal UI speaking JSON-RPC to the Python runtime. |
| Gateway / messaging | `gateway/run.py`, `gateway/session.py`, `gateway/platforms/`, `plugins/platforms/` | Long-running multi-platform daemon; native adapters and bundled platform plugins both feed sessions. |
| API server | `gateway/platforms/api_server.py` | HTTP/WebSocket and OpenAI-compatible `/v1/chat/completions` surface over the same session pipeline. |
| ACP editor adapter | `acp_adapter/` | JSON-RPC editor integration that replays session history and maps slash commands to runtime state. |
| Cron | `cron/scheduler.py`, `cron/jobs.py` | Scheduled, non-interactive, auto-approve agent runs with toolset gating. |
| Batch / eval | `batch_runner.py`, `mini_swe_runner.py` | Multiprocessing data/eval runs that reuse `AIAgent` but write trajectories outside `state.db`. |

## Coverage notes

These docs cover the main LBI rebuild spine, but the upstream snapshot also contains feature families that are not yet split into standalone analysis docs:

- **Context references / attachments** — `agent/context_references.py`; currently folded into prompt/runtime discussions, but worth a focused section before implementing rich `@` references.
- **LSP diagnostics** — `agent/lsp/`; should be reviewed before rebuilding editor-grade semantic diagnostics.
- **Delegation, kanban, and goals** — `tools/delegate_tool.py`, `tools/kanban_tools.py`, `hermes_cli/kanban*.py`, `hermes_cli/goals.py`; currently treated as tools/automation rather than a separate subsystem.
- **Browser, web, and Tool Gateway providers** — `agent/browser_provider.py`, `agent/web_search_provider.py`, `tools/browser_*.py`, `tools/web_tools.py`; currently split between tool/provider/plugin docs.
- **Programmatic embedding** — `run_agent.py` and official Python-library guide; represented as an entry surface, but not yet given a dedicated integration walkthrough.

## Conventions used in these docs

- Code references use ``path/file.py:line`` pointing into `references/hermes-agent/`. Line numbers track tag `v2026.6.5`; treat them as anchors and confirm against the current source if it drifts.
- Snippets are illustrative excerpts (trimmed), not full copies.
- Each subsystem doc opens with **Scope** + **Source map**, includes **Related** cross-links, and ends with **LBI takeaways** unless it is a pure reading guide.
