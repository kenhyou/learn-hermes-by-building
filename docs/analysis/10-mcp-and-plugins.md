# Hermes Agent Analysis: MCP & Plugin System

Two extensibility surfaces: the **Model Context Protocol** bridge (Hermes as both MCP server and MCP client) and the **plugin system** (discover-and-load extensions for models, memory, platforms, image/video, context engines, and more).

**Scope:** MCP server (expose messaging as tools), MCP client (consume external servers), and plugin discovery, category-specific loading, and enable semantics.

**Source map**
- `mcp_serve.py` — `hermes mcp serve`; a stdio MCP **server** exposing messaging as tools.
- `tools/mcp_tool.py` — MCP **client**: connect to external servers (stdio / HTTP / SSE), discover their tools, register them into the agent registry, env-var filtering.
- `tools/mcp_oauth.py`, `tools/mcp_oauth_manager.py` — OAuth for MCP servers.
- `hermes_cli/plugins.py`, `hermes_cli/plugins_cmd.py` — plugin loader & `hermes plugins` CLI.
- `hermes_cli/config.py` — version-21 `plugins.enabled` migration and platform-plugin environment-variable metadata injection.
- `providers/`, `plugins/model-providers/`, `plugins/memory/`, `plugins/context_engine/` — category-specific discovery paths outside the general plugin loader.
- `plugins/` — 17 bundled categories (model-providers, memory, platforms, image_gen, video_gen, context_engine, browser, kanban, observability, …).

> Related: [03-tool-system.md](03-tool-system.md) (MCP tools register through the same `ToolRegistry`), [06-memory-and-identity.md](06-memory-and-identity.md) and [11-media-voice-image-video.md](11-media-voice-image-video.md) (single-select plugin slots), [08-gateway-and-ui.md](08-gateway-and-ui.md) (platform plugins).

---

## 1. MCP server — Hermes exposes its messaging as tools

`mcp_serve.py` starts a **stdio MCP server** so any MCP client (Claude Code, Cursor, Codex, …) can drive Hermes's cross-platform messaging (`mcp_serve.py:2-6`). It matches OpenClaw's 9-tool channel-bridge surface plus one Hermes extra (`mcp_serve.py:8-13`):

```
conversations_list, conversation_get, messages_read, attachments_fetch,
events_poll, events_wait, messages_send, permissions_list_open,
permissions_respond   (+ channels_list — Hermes-specific)
```

Launched via `hermes mcp serve`; a client wires it in with `{"mcpServers": {"hermes": {"command": "hermes", "args": ["mcp", "serve"]}}}` (`mcp_serve.py:19-27`). The server reads the session DB and channel directory directly (`_get_session_db`, `_load_channel_directory`), and coerces external inputs defensively at tool boundaries (`_coerce_int`, `mcp_serve.py:118-127`).

## 2. MCP client — Hermes consumes external servers

`tools/mcp_tool.py` is the inverse: it connects **out** to external MCP servers over **stdio, HTTP/StreamableHTTP, or SSE**, discovers their tools, and registers them into the agent's tool registry (`tools/mcp_tool.py:5-6`). Notable concerns:
- Config declares servers by `url` (HTTP/SSE) or command (stdio) (`tools/mcp_tool.py:29-34`).
- **Environment-variable filtering** for stdio subprocesses is a security control so the child server only sees an allow-listed env (`tools/mcp_tool.py:54`).
- All stdio subprocess stderr is redirected into one shared log to avoid corrupting the MCP stdio channel (`tools/mcp_tool.py:103-120`).
- Registered MCP tools use `mcp-*` toolset names; the registry explicitly permits MCP-to-MCP overwrites on server refresh (see [03-tool-system.md](03-tool-system.md)), and `discover_builtin_tools()` excludes `mcp_tool.py` from AST auto-discovery so MCP tools are registered dynamically rather than at import.

## 3. Plugin discovery

Plugins are directories carrying a `plugin.yaml` (or `plugin.yml`) manifest plus an `__init__.py` with `register(ctx)` for general plugins. The general loader in `hermes_cli/plugins.py` discovers four sources (`hermes_cli/plugins.py:5-14`):
1. **Bundled** — `plugins/*` shipped in the repo.
2. **User** — `$HERMES_HOME/plugins/*` (`~/.hermes/plugins/`).
3. **Project** — project-local `.hermes/plugins/` when `HERMES_ENABLE_PROJECT_PLUGINS=1`.
4. **Pip entry points** — packages exposing the `hermes_agent.plugins` entry-point group.

`PluginManager.discover_and_load()` scans and deduplicates manifests by path-derived key (`hermes_cli/plugins.py:1007-1117`). `hermes_cli/config.py` participates in plugin lifecycle in two narrower places:
- The config version-21 migration populates `plugins.enabled` with already-installed user plugins so upgrades do not silently disable them (`hermes_cli/config.py:4492-4544`).
- Bundled platform plugin manifests can contribute optional/required environment-variable metadata for setup prompts (`hermes_cli/config.py:6227-6275`).

## 4. Enable semantics — opt-in allow-list

As of config **version 21**, standalone/user/project/entry-point plugins are opt-in via `plugins.enabled`, but the rule is category-specific rather than universal:

| Plugin kind | Loading semantics | Source anchor |
|-------------|-------------------|---------------|
| `model-provider` | General loader records the manifest, but provider discovery loads the provider profile separately. | `hermes_cli/plugins.py:1143-1156`, `plugins/model-providers/` |
| `exclusive` memory/context-style plugins | General loader records the manifest but does not import it; activation is via category config such as `memory.provider` or `context.engine`. | `hermes_cli/plugins.py:1128-1141`, `plugins/memory/`, `plugins/context_engine/` |
| Bundled `backend` / `platform` plugins | Auto-load so shipped backends and gateway adapters are available out of the box; selection is still controlled by provider/platform config. | `hermes_cli/plugins.py:1158-1168` |
| Standalone, user-installed, project, and entry-point plugins | Require `plugins.enabled` unless explicitly grandfathered by the version-21 migration. | `hermes_cli/plugins.py:1170-1189`, `hermes_cli/config.py:4492-4544` |
| Disabled plugins | `plugins.disabled` wins over every other path. | `hermes_cli/plugins.py:1119-1126` |

Manage the allow-list with `hermes plugins` or by editing `config.yaml`.

## 5. Single-select vs. multi plugin slots

Most plugin categories are **additive** (multiple model providers, platforms, image/video/browser backends can all be registered). Two runtime slots are **single-select** — only one is active at a time:
- **Memory provider** — enforced in `MemoryManager.add_provider` (see [06-memory-and-identity.md](06-memory-and-identity.md)); configured via `memory.provider`.
- **Context engine** — selected by `context.engine`, with engines installed under `plugins/context_engine/<name>/` or user plugin paths (`agent/context_engine.py:9`, `hermes_cli/config.py:1628-1635`).

Bundled categories (`plugins/`): `model-providers`, `memory`, `platforms`, `image_gen`, `video_gen`, `context_engine`, `browser`, `kanban`, `observability`, `web`, `google_meet`, `teams_pipeline`, `spotify`, `disk-cleanup`, `hermes-achievements`, `security-guidance`, `dashboard_auth`.

---

## LBI takeaways

1. MCP is bidirectional: be a **server** (expose your own capabilities) and a **client** (consume others) — keep the two modules separate.
2. For stdio MCP, never leak the parent env: filter it, and keep subprocess stderr off the protocol channel.
3. Do not implement a single plugin-loading rule. Model providers, exclusive providers, bundled backends/platforms, and standalone/user plugins have different activation paths.
4. Use `plugins.enabled` for user/standalone opt-in, `plugins.disabled` as the universal override, and category config for single-select providers.
5. Distinguish **additive** plugin categories from **single-select** ones (memory, context engine) and enforce the single-select rule at registration time.
