# Hermes Agent Analysis: Glossary

A shared vocabulary for the rest of the analysis set. Keep this open while reading the other docs. Cross-cutting **coding conventions** now live in their own doc — see [16-conventions.md](16-conventions.md).

**Scope:** terminology reference for the Hermes subsystems documented across `01`–`13`.

> Related: every doc links back here for term definitions. Start at [00-README.md](00-README.md); for engineering conventions see [16-conventions.md](16-conventions.md).

---

## Glossary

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
| **api_mode transports** | See [04-provider-adapters.md](04-provider-adapters.md); each `api_mode` maps to a wire format / adapter family. |
