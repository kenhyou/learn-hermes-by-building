# Hermes Agent Analysis: Memory & Identity

How Hermes assembles its system prompt, where its "self" (`SOUL.md`) and durable memory (`MEMORY.md` / `USER.md`) come from, how project context files are discovered, and how an optional external memory provider plugs in.

**Scope:** system-prompt tiering, identity/persona, context-file discovery, built-in memory files, and the pluggable memory-provider layer.

**Source map**
- `agent/system_prompt.py` — `build_system_prompt_parts()`, `build_system_prompt()`, `invalidate_system_prompt()`; the three-tier assembly.
- `agent/prompt_builder.py` — context-file scanning (`_scan_context_content`, `_find_hermes_md`, `_strip_yaml_frontmatter`), global `SOUL.md` loading, guidance string constants, `DEFAULT_AGENT_IDENTITY`.
- `agent/subdirectory_hints.py` — progressive loading of nested `AGENTS.md`, `CLAUDE.md`, and `.cursorrules` hints when tools touch subdirectories.
- `agent/memory_manager.py` — `MemoryManager`, `sanitize_context()`, `build_memory_context_block()`, `StreamingContextScrubber`.
- `agent/memory_provider.py`, `plugins/memory/` — `MemoryProvider` interface and external providers (Honcho, Mem0, etc.).
- `agent/context_engine.py`, `plugins/context_engine/` — pluggable context providers.
- `run_agent.py` — `load_soul_md`, `build_context_files_prompt`, `build_environment_hints` (resolved lazily via `system_prompt._ra()`).

> Related: [02-runtime-and-state.md](02-runtime-and-state.md) (where the prompt is built/cached per session), [05-context-compression.md](05-context-compression.md) (the main in-loop prompt rebuild path), [07-skill-engine.md](07-skill-engine.md) (skills prompt block).

---

## 1. The three-tier system prompt

The system prompt is **built once per session and reused across normal turns** — context compression is the main in-loop path that rebuilds the active prompt, and other changes require explicit invalidation. This is the central invariant that keeps the upstream prefix cache warm (`agent/system_prompt.py:3-8`). `build_system_prompt_parts()` (`agent/system_prompt.py:61`) returns three ordered parts joined with `\n\n`:

| Tier | Contents | Volatility |
|------|----------|-----------|
| **stable** | Identity (`SOUL.md` or `DEFAULT_AGENT_IDENTITY`), tool guidance, computer-use guidance, Nous subscription block, tool-use enforcement, per-model operational guidance, skills prompt, environment hints, platform hints | Fixed for the session |
| **context** | Caller-supplied `system_message` + context files (`AGENTS.md`, `.cursorrules`, …) discovered under `TERMINAL_CWD` | Fixed for the session |
| **volatile** | Memory snapshot, `USER.md` profile, external-memory-provider block, timestamp / session / model / provider line | May change between sessions or explicit prompt rebuilds, but is frozen inside a normal session |

The ordering is deliberate: everything most likely to change is pushed to the tail so the long stable+context prefix can be cache-hit when the prompt is rebuilt. The joined string is cached on `agent._cached_system_prompt`; `invalidate_system_prompt()` (`agent/system_prompt.py:366`) is the explicit reset. This means memory writes made during a turn do **not** automatically alter the active prompt; they become visible in the next session or after an explicit rebuild path such as compression.

## 2. Identity — `SOUL.md`

`SOUL.md` is the **first thing in the prompt** and the primary identity file. It is loaded from `HERMES_HOME/SOUL.md`, not from the project working directory (`agent/prompt_builder.py:1369-1383`). `build_system_prompt_parts` tries `load_soul_md()` and only falls back to the hardcoded `DEFAULT_AGENT_IDENTITY` when no soul is present (`agent/system_prompt.py:87-99`):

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

Hermes auto-discovers project context files under the working directory and folds one top-level project-context source into the **context** tier. The priority order is first match wins (`agent/prompt_builder.py:1482-1509`):
1. `.hermes.md` / `HERMES.md` — walks upward from cwd to the git root.
2. `AGENTS.md` / `agents.md` — cwd only.
3. `CLAUDE.md` / `claude.md` — cwd only.
4. `.cursorrules` plus `.cursor/rules/*.mdc` — cwd only.

`SOUL.md` is deliberately separate: it comes from `HERMES_HOME` and is used for identity, not as a project context file (`agent/prompt_builder.py:1491-1517`).

Discovery and sanitization live in `agent/prompt_builder.py`:
- `_find_hermes_md()` (`agent/prompt_builder.py:80`) walks up from the cwd; `_find_git_root()` bounds the search.
- `_strip_yaml_frontmatter()` (`agent/prompt_builder.py:101`) removes frontmatter before injection.
- `_scan_context_content()` (`agent/prompt_builder.py:45`) screens content (injection-aware) before it enters the prompt.

This is gated by `agent.skip_context_files` (`agent/system_prompt.py:290`) so headless modes can opt out.

After the initial prompt build, `agent/subdirectory_hints.py` can progressively load nested `AGENTS.md`, `CLAUDE.md`, and `.cursorrules` files from subdirectories that tools actually touch. Those hints are delivered through tool-result context, not by rebuilding the cached system prompt.

## 4. Built-in memory — `MEMORY.md` / `USER.md`

The built-in memory provider persists two human-readable files that the agent reads and writes itself:
- **`MEMORY.md`** — preferences, projects, environment, learned facts; folded into the volatile prompt tail as a session-start snapshot.
- **`USER.md`** — the user profile; "always included when enabled" (`agent/system_prompt.py:308`).

Because these sit in the cached prompt tail, updating them during a turn does not mutate the prompt already sent in this session. The write-back is still durable; the updated content appears in later sessions or after `invalidate_system_prompt()` reloads memory from disk.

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

1. Build the system prompt **once per session** with a stable→context→volatile ordering; rebuild only through explicit invalidation paths.
2. Model identity as a global `HERMES_HOME/SOUL.md` file with a hardcoded fallback; keep it separate from project context.
3. Treat memory as a frozen prompt snapshot during a normal session; write-back is durable but visible later.
4. Enforce **one external memory provider**; always keep a built-in provider first and isolate provider failures.
5. Sanitize all provider/context-file content before it reaches the prompt.
