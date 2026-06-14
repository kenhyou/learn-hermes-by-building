# Hermes Agent Analysis: MCP & Plugin System

Two extensibility surfaces: the **Model Context Protocol** bridge (Hermes as both MCP server and MCP client) and the **plugin system** (discover-and-load extensions for models, memory, platforms, image/video, context engines, and more).

**Scope:** MCP server (expose messaging as tools), MCP client (consume external servers), and plugin discovery / enable semantics.

**Source map**
- `mcp_serve.py` — `hermes mcp serve`; a stdio MCP **server** exposing messaging as tools.
- `tools/mcp_tool.py` — MCP **client**: connect to external servers (stdio / HTTP / SSE), discover their tools, register them into the agent registry, env-var filtering.
- `tools/mcp_oauth.py`, `tools/mcp_oauth_manager.py` — OAuth for MCP servers.
- `hermes_cli/plugins.py`, `hermes_cli/plugins_cmd.py` — plugin loader & `hermes plugins` CLI.
- `hermes_cli/config.py` — manifest discovery (`plugin.yaml` / `plugin.yml`) and the `plugins.enabled` allow-list.
- `plugins/` — 18 bundled categories (model-providers, memory, platforms, image_gen, video_gen, context_engine, browser, kanban, observability, …).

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

Plugins are directories carrying a `plugin.yaml` (or `plugin.yml`) manifest. They are discovered from three sources:
1. **Bundled** — `plugins/*` shipped in the repo.
2. **User** — `$HERMES_HOME/plugins/*` (`~/.hermes/plugins/`).
3. **Project / entry points** — project-local `.hermes/plugins/` and pip entry points.

Manifest scanning lives in `hermes_cli/config.py` (`:4519-4532`, `:6249-6251`): each child dir is checked for `plugin.yaml` then `plugin.yml`, parsed with `yaml.safe_load`, and keyed by `manifest["name"]` (falling back to the dir name). Failures are swallowed so a malformed manifest can't break CLI import (`hermes_cli/config.py:6231`).

## 4. Enable semantics — opt-in allow-list

As of config **version 21**, plugins are **opt-in**: the loader requires a plugin to appear in `plugins.enabled` before loading (`hermes_cli/config.py:4492-4501`).
- **Bundled** plugins ship **off** for everyone — a user must opt in explicitly.
- Existing **user** plugins are grandfathered on upgrade: the migration populates `plugins.enabled` with currently-installed user plugins not already in `plugins.disabled` (`hermes_cli/config.py:4508-4534`).

Manage with `hermes plugins` or by editing `config.yaml`.

## 5. Single-select vs. multi plugin slots

Most plugin categories are **additive** (multiple model providers, platforms, image/video backends can all be active). Two categories are **single-select** — only one can be active at a time:
- **Memory provider** — enforced in `MemoryManager.add_provider` (see [06-memory-and-identity.md](06-memory-and-identity.md)); configured via `memory.provider`.
- **Context engine** — `plugins/context_engine/<name>/` or `~/.hermes/plugins/` (`hermes_cli/config.py:1633`).

Bundled categories (`plugins/`): `model-providers`, `memory`, `platforms`, `image_gen`, `video_gen`, `context_engine`, `browser`, `kanban`, `observability`, `web`, `google_meet`, `teams_pipeline`, `spotify`, `disk-cleanup`, `hermes-achievements`, `security-guidance`, `dashboard_auth`.

---

## LBI takeaways

1. MCP is bidirectional: be a **server** (expose your own capabilities) and a **client** (consume others) — keep the two modules separate.
2. For stdio MCP, never leak the parent env: filter it, and keep subprocess stderr off the protocol channel.
3. Make plugins **opt-in** via an `enabled` allow-list; ship bundled extensions off by default; grandfather existing user installs on migration.
4. Distinguish **additive** plugin categories from **single-select** ones (memory, context engine) and enforce the single-select rule at registration time.
