# Hermes Agent Analysis: Memory & Identity

How Hermes assembles its system prompt, where its "self" (`SOUL.md`) and durable memory (`MEMORY.md` / `USER.md`) come from, how project context files are discovered, and how an optional external memory provider plugs in.

**Scope:** system-prompt tiering, identity/persona, context-file discovery, built-in memory files, and the pluggable memory-provider layer.

**Source map**
- `agent/system_prompt.py` — `build_system_prompt_parts()`, `build_system_prompt()`, `invalidate_system_prompt()`; the three-tier assembly.
- `agent/prompt_builder.py` — context-file scanning (`_scan_context_content`, `_find_hermes_md`, `_strip_yaml_frontmatter`), guidance string constants, `DEFAULT_AGENT_IDENTITY`.
- `agent/memory_manager.py` — `MemoryManager`, `sanitize_context()`, `build_memory_context_block()`, `StreamingContextScrubber`.
- `agent/memory_provider.py`, `plugins/memory/` — `MemoryProvider` interface and external providers (Honcho, Mem0, etc.).
- `agent/context_engine.py`, `plugins/context_engine/` — pluggable context providers.
- `run_agent.py` — `load_soul_md`, `build_context_files_prompt`, `build_environment_hints` (resolved lazily via `system_prompt._ra()`).

> Related: [02-runtime-and-state.md](02-runtime-and-state.md) (where the prompt is built/cached per session), [05-context-compression.md](05-context-compression.md) (the only thing that rebuilds the prompt), [07-skill-engine.md](07-skill-engine.md) (skills prompt block).

---

## 1. The three-tier system prompt

The system prompt is **built once per session and reused across every turn** — only context compression triggers a rebuild. This is the central invariant that keeps the upstream prefix cache warm (`agent/system_prompt.py:3-8`). `build_system_prompt_parts()` (`agent/system_prompt.py:61`) returns three ordered parts joined with `\n\n`:

| Tier | Contents | Volatility |
|------|----------|-----------|
| **stable** | Identity (`SOUL.md` or `DEFAULT_AGENT_IDENTITY`), tool guidance, computer-use guidance, Nous subscription block, tool-use enforcement, per-model operational guidance, skills prompt, environment hints, platform hints | Fixed for the session |
| **context** | Caller-supplied `system_message` + context files (`AGENTS.md`, `.cursorrules`, …) discovered under `TERMINAL_CWD` | Fixed for the session |
| **volatile** | Memory snapshot, `USER.md` profile, external-memory-provider block, timestamp / session / model / provider line | Changes per turn but lives **last** so the cached prefix above it stays valid |

The ordering is deliberate: everything that can change between turns is pushed to the tail so the long stable+context prefix can be cache-hit. The joined string is cached on `agent._cached_system_prompt`; `invalidate_system_prompt()` (`agent/system_prompt.py:366`) is the explicit reset.

## 2. Identity — `SOUL.md`

`SOUL.md` is the **first thing in the prompt** and the primary identity file. `build_system_prompt_parts` tries `load_soul_md()` and only falls back to the hardcoded `DEFAULT_AGENT_IDENTITY` when no soul is present (`agent/system_prompt.py:87-99`):

```python
# agent/system_prompt.py:91
if agent.load_soul_identity or not agent.skip_context_files:
    _soul_content = _r.load_soul_md()
    if _soul_content:
        stable_parts.append(_soul_content)
        _soul_loaded = True
if not _soul_loaded:
    stable_parts.append(DEFAULT_AGENT_IDENTITY)
```

Note the two flags: `load_soul_identity` and `skip_context_files`. Some execution modes (e.g. **cron**) want the `HERMES_HOME` persona but disable cwd project instructions — hence soul and context files are gated independently.

## 3. Context files (project instructions)

Hermes auto-discovers project context files under the working directory and folds them into the **context** tier. Recognized names include `.hermes.md`, `AGENTS.md`, `CLAUDE.md`, `SOUL.md`, and `.cursorrules`. Discovery and sanitization live in `agent/prompt_builder.py`:
- `_find_hermes_md()` (`agent/prompt_builder.py:80`) walks up from the cwd; `_find_git_root()` bounds the search.
- `_strip_yaml_frontmatter()` (`agent/prompt_builder.py:101`) removes frontmatter before injection.
- `_scan_context_content()` (`agent/prompt_builder.py:45`) screens content (injection-aware) before it enters the prompt.

This is gated by `agent.skip_context_files` (`agent/system_prompt.py:290`) so headless modes can opt out.

## 4. Built-in memory — `MEMORY.md` / `USER.md`

The built-in memory provider persists two human-readable files that the agent reads and writes itself:
- **`MEMORY.md`** — preferences, projects, environment, learned facts; folded into the **volatile** tier as a memory snapshot.
- **`USER.md`** — the user profile; "always included when enabled" (`agent/system_prompt.py:308`).

Because these sit in the volatile tail, updating them does not invalidate the cached stable prefix.

## 5. The pluggable memory layer

`MemoryManager` (`agent/memory_manager.py:244`) orchestrates the built-in provider plus **at most one** external provider:

```python
# agent/memory_manager.py:258 — only one external provider is allowed
if not is_builtin:
    if self._has_external:
        logger.warning("Rejected memory provider '%s' — external provider '%s' is already registered ...")
        return
    self._has_external = True
```

- The built-in provider is always first; failures in one provider never block the other (`agent/memory_manager.py:247-248`).
- Tool names are indexed to providers for routing (`_tool_to_provider`), with conflict warnings.
- External providers come from `plugins/memory/` (Honcho, Mem0, SuperMemory, …) and are selected via `memory.provider` in `config.yaml`.

**Lifecycle hooks** (from the module docstring, `agent/memory_manager.py:13-23`):
- `prefetch_all(user_message)` → context to inject before inference.
- `queue_prefetch_all(user_msg)` → async warm-up.
- `sync_all(user_msg, assistant_response)` → write-back after a turn.

**Provider-output hygiene:** provider text is wrapped by `build_memory_context_block()` (`agent/memory_manager.py:227`) with a fenced system note, and `sanitize_context()` (`agent/memory_manager.py:54`) strips fence tags / injected blocks / system notes so a provider can't smuggle prompt structure. `StreamingContextScrubber` (`agent/memory_manager.py:62`) does the same on streamed output.

## 6. Context engines

Beyond memory, `agent/context_engine.py` + `plugins/context_engine/` provide a second single-select plugin slot for building context (also "only one active at a time"; see [10-mcp-and-plugins.md](10-mcp-and-plugins.md)).

---

## LBI takeaways

1. Build the system prompt **once per session** with a stable→context→volatile ordering; never re-render the prefix mid-session.
2. Model identity as a file (`SOUL.md`) with a hardcoded fallback.
3. Keep memory write-back out of the cached prefix (volatile tail).
4. Enforce **one external memory provider**; always keep a built-in provider first and isolate provider failures.
5. Sanitize all provider/context-file content before it reaches the prompt.
