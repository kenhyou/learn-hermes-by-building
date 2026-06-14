# Hermes Agent Analysis: Self-Improvement & Skill Engine

This document details how the Hermes Agent compiles experiences into reusable, procedural knowledge through background self-improvement forks, and how it manages and exposes its Markdown-based skill library.

**Scope:** the Markdown skill library, the on-demand skill tools, security scanning, provenance, and the inactivity-triggered curator.

**Source map**
- `tools/skills_tool.py`, `tools/skill_manager_tool.py` — list/view/manage; CRUD with fuzzy patch (`tools/fuzzy_match.py`).
- `agent/curator.py` — inactivity-triggered background maintenance via a forked `AIAgent`.
- `agent/background_review.py` — async review nudges; `tools/skill_provenance.py` — user-vs-agent origin.
- `tools/skills_guard.py`, `tools/skills_ast_audit.py` — safety scanning; `agent/skill_commands.py` — skill slash-command injection.

**Curator anchors** (`agent/curator.py:4-17`): the curator runs **inactivity-triggered (no cron)** — when the last activity was more than `interval_hours` ago, `maybe_run_curator()` spawns a **forked `AIAgent`** that can **pin / archive / consolidate** agent-created skills. It **never auto-deletes — only archives**, and the archive is recoverable. Skill slash commands are injected as a **user message** (not system prompt) so the cached prefix stays warm (see [06-memory-and-identity.md](06-memory-and-identity.md)). Skills are compatible with the **agentskills.io** open standard.

> Related: [06-memory-and-identity.md](06-memory-and-identity.md) (skills prompt block, prompt caching), [12-security-and-safety.md](12-security-and-safety.md) (skill scanning, assembled-prompt injection), [03-tool-system.md](03-tool-system.md) (skill tools registered like any tool).

---

## 1. Background Self-Improvement Loop

At the end of a user turn, the agent can trigger a background evaluation process. It spawns a separate thread to reflect on the conversation and update its own memory and skills.

```
       [Main Agent Turn Finishes]
                   | (Triggers background review)
                   v
     [background_review.py: spawn_background_review_thread]
                   |
                   +---> Inherits parent runtime credentials & prompt cache
                   +---> Binds to memory & skills toolsets
                   +---> Installs _bg_review_auto_deny callback (prevents TUI deadlocks)
                   |
                   v
         [Forked AIAgent Run]
           ├── Whitelist: Only [memory, skills] tools allowed
           ├── Prompt: Analyzes transcript against criteria
           └── Execution: Writes changes to local file systems
                   |
                   v
         [Summarize Actions] --> Print console output (e.g. "💾 Self-improvement review...")
```

### Key Implementation Invariants:
1. **Zero-Side-Effects Fork:** The background review runs inside a daemon thread. It redirects `stdout` and `stderr` to `os.devnull` so that background telemetry remains silent.
2. **Cache-Aligned Inheritance:** The fork inherits the parent's `_cached_system_prompt` and session variables verbatim. This aligns the request bytes with Anthropic's prefix cache key, saving ~26% of model costs for background runs.
3. **Sandbox Whitelisting (`set_thread_tool_whitelist`)**: To prevent the review agent from running arbitrary code, the execution context restricts tool dispatching. If the model attempts to call non-whitelisted tools (such as `terminal`), they are blocked.
4. **Auto-Deny Callback (`_bg_review_auto_deny`)**: An auto-deny approval handler is installed on the thread. If the review agent triggers a guardrail check, it immediately returns a "deny" response rather than waiting for interactive stdin input, which would freeze the main TUI.

---

## 2. Skill Management & Storage Layer

Skills represent narrow, actionable procedures stored locally on disk under `~/.hermes/skills/` (and optional custom directories).

### A. Directory Layout
```
~/.hermes/skills/
├── my-category/                     -- Optional organizational folder
│   └── my-skill-name/               -- Unique skill directory
│       ├── SKILL.md                 -- Standard instructions document (Required)
│       ├── references/              -- Supporting docs (APIs, logs, quirks)
│       ├── templates/               -- Boilerplate configs, template outputs
│       └── scripts/                 -- Deterministic testing/runnable scripts
```

### B. YAML Frontmatter Specification
Every `SKILL.md` file must begin with a YAML frontmatter closed by `---`.
```yaml
---
name: my-skill-name                  # Required, max 64 chars
description: Short summary of skill  # Required, max 1024 chars
version: 1.0.0
platforms: [macos, linux]            # Optional platform constraint
required_environment_variables:       # Optional env requirements
  - name: MY_API_KEY
    prompt: "Please enter key"
---
# Skill title
Procedures and instructions go here...
```

### C. Skill Management Operations (`tools/skill_manager_tool.py`)
The `skill_manage` tool exposes several operations to the agent:
* **`create`**: Validates parameters, validates YAML frontmatter, checks for name conflicts, creates the directories, and writes the `SKILL.md` file.
* **`edit`**: Completely replaces the target `SKILL.md` content.
* **`patch`**: Conducts targeted find-and-replace using a fuzzy matching engine (`tools/fuzzy_match.py`), making updates resilient to minor whitespace or indentation variations.
* **`delete`**: Removes a skill folder. Pinned skills (checked via `_pinned_guard`) cannot be deleted. The model can specify `absorbed_into="umbrella-skill"` to forward lineage tracking.
* **`write_file` / `remove_file`**: Manages supporting files in `references/`, `templates/`, or `scripts/`.

---

## 3. Security Scanning & Safety (`tools/skills_guard.py`)

To prevent the agent from writing dangerous instructions or installing malicious packages via skills:
* **Skills Guard Scan**: If `skills.guard_agent_created` is enabled in config, any newly created or patched skill is scanned via `skills_guard.scan_skill`.
* **Verdict Checks**: The scan inspects code scripts or instructions for suspicious patterns. If dangerous items are detected, the creation/edit is blocked, and the scan details are returned as a tool error, prompting the model to adjust its parameters.

## LBI takeaways

1. Treat skills as file-backed procedural memory with a strict `SKILL.md` contract and optional supporting assets.
2. Surface skill bodies on demand rather than loading every skill into the prompt.
3. Run background self-improvement in a forked, tool-whitelisted agent so foreground turns stay responsive and safe.
4. Track skill provenance and pin/archive semantics; agent-created knowledge needs lifecycle management.
5. Scan agent-created skills before activation because skills become future prompt/tool context.
