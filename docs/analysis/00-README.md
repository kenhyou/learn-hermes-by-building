# Hermes Agent Analysis — Reading Guide

> Analysis of the **Hermes Agent** reference implementation (`references/hermes-agent/`, v0.16.0, tag `v2026.6.5`).
> These documents are the foundation for the **Learn By Implementation (LBI)** rebuild. Read them in number order for a guided tour, or jump in by role using the table below.

For the high-level project blueprint and the phased LBI roadmap, see [`../../references/analysis_results.md`](../../references/analysis_results.md). Upstream product docs: <https://hermes-agent.nousresearch.com/docs>.

## Reading order

| # | Document | One-line scope |
|---|----------|----------------|
| 01 | [01-system-architecture.md](01-system-architecture.md) | The whole-system map: entry points (CLI / Gateway / ACP) converging on a single `AIAgent`, component topology, core data flows. **Start here.** |
| 02 | [02-runtime-and-state.md](02-runtime-and-state.md) | Agent initialization, the multi-turn conversation loop, and SQLite session persistence (FTS5, session lineage). |
| 03 | [03-tool-system.md](03-tool-system.md) | Registry-based tool discovery, schema construction, parallel dispatch, loop guardrails, and the six terminal backends. |
| 04 | [04-provider-adapters.md](04-provider-adapters.md) | The `(provider, model)` resolver, `api_mode` detection, per-vendor adapters, credential sourcing, and quirk sanitization. |
| 05 | [05-context-compression.md](05-context-compression.md) | Two-stage context reduction (deterministic pruning + LLM summarization) and the iteration/token budget. |
| 06 | [06-memory-and-identity.md](06-memory-and-identity.md) | System-prompt assembly, `SOUL.md` identity, context-file discovery, `MEMORY.md`/`USER.md`, and pluggable memory providers. |
| 07 | [07-skill-engine.md](07-skill-engine.md) | The skill library, background self-improvement, and the inactivity-triggered curator. |
| 08 | [08-gateway-and-ui.md](08-gateway-and-ui.md) | Platform adapters (20+), the streaming consumer, interactive TUI, ACP, and the unified command registry. |
| 09 | [09-cron-and-scheduling.md](09-cron-and-scheduling.md) | The cron daemon and natural-language scheduled jobs delivered across platforms. |
| 10 | [10-mcp-and-plugins.md](10-mcp-and-plugins.md) | The MCP server/client bridge and the three-source plugin system (single-select vs. multi). |
| 11 | [11-media-voice-image-video.md](11-media-voice-image-video.md) | Voice mode, TTS/transcription, and image/video generation provider registries. |
| 12 | [12-security-and-safety.md](12-security-and-safety.md) | Working-directory snapshots & `/rollback`, path security, threat scanning, and secret redaction. |
| 13 | [13-batch-and-eval.md](13-batch-and-eval.md) | Multiprocessing trajectory generation, trajectory compression, toolset distributions, and SWE eval. |
| 14 | [14-glossary-and-conventions.md](14-glossary-and-conventions.md) | Shared vocabulary plus the codebase-wide coding conventions (UTF-8/surrogate safety, Windows, threading). |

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
```

## Entry points by role

- **Core loop implementer** → 01 → 02 → 05, then 03 for tool dispatch.
- **Tool author** → 03 → 12 (guardrails/safety) → 10 (MCP tools) → 11 (media tools).
- **Provider integrator** → 04 → 02 (where adapters are dispatched) → 14 (api_mode glossary).
- **Gateway / platform implementer** → 08 → 09 → 10 (plugin platforms).
- **Memory / identity / skills** → 06 → 07.
- **Research / eval** → 13 → 05 (compression shared with trajectories).

## Conventions used in these docs

- Code references use ``path/file.py:line`` pointing into `references/hermes-agent/`. Line numbers track tag `v2026.6.5`; treat them as anchors and confirm against the current source if it drifts.
- Snippets are illustrative excerpts (trimmed), not full copies.
- Each doc opens with **Scope** + **Source map** and closes with **Related** cross-links.
