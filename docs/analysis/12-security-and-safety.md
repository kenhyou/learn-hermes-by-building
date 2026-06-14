# Hermes Agent Analysis: Security & Safety

The defensive layers that protect the user's machine and data: transparent filesystem snapshots with `/rollback`, path-traversal validation, pre-execution threat scanning, and secret redaction.

**Scope:** checkpoint/rollback, path security, command threat scanning, secret redaction, and how these compose with tool guardrails and approval.

**Source map**
- `tools/checkpoint_manager.py` — transparent shadow-git snapshots before file-mutating ops; rollback.
- `hermes_cli/checkpoints.py` — `hermes checkpoints` status/control; `hermes_cli/backup.py` — `hermes backup` archive of `~/.hermes/`.
- `tools/path_security.py` — shared `resolve() + relative_to()` / `..` traversal checks.
- `tools/tirith_security.py`, `tools/threat_patterns.py`, `tools/url_safety.py`, `tools/osv_check.py` — content-level threat scanning.
- `agent/redact.py` — regex secret masking for logs/output.
- `tools/skills_guard.py`, `tools/skills_ast_audit.py`, `tools/credential_files.py`, `tools/env_probe.py`, `tools/approval.py` — skill scanning, credential-file detection, approval.

> Related: [03-tool-system.md](03-tool-system.md) (loop guardrails, pre-tool checkpoints), [09-cron-and-scheduling.md](09-cron-and-scheduling.md) (assembled-prompt injection scan), [07-skill-engine.md](07-skill-engine.md) (skill safety).

---

## 1. Checkpoints & `/rollback`

`tools/checkpoint_manager.py` creates **automatic filesystem snapshots before file-mutating operations** (`write_file`, `patch`, destructive `terminal` commands), once per conversation turn, and supports rollback to any prior checkpoint (`tools/checkpoint_manager.py:5-8`). Crucially, it is **transparent infrastructure — the LLM never sees it** (`tools/checkpoint_manager.py:10-11`); it's gated by the `checkpoints` config flag or `--checkpoints` CLI flag.

**Storage** is a single shared **shadow git store** at `~/.hermes/checkpoints/` (`tools/checkpoint_manager.py:13-25`), with git objects deduplicated across projects:
```
~/.hermes/checkpoints/store/
    objects/                 — shared git internals
    refs/hermes/<hash16>     — per-project branch tip
    indexes/<hash16>         — per-project git index
    projects/<hash16>.json   — {workdir, created_at, last_touch}
```
The pre-v2 design kept a full shadow repo per working directory; the single store cuts disk and inode cost (`tools/checkpoint_manager.py:27-30`), and legacy per-project repos are auto-migrated on first init.

Users control it via `hermes checkpoints` (`status` and other actions; `hermes_cli/checkpoints.py`) and recover with `/rollback`. `hermes backup` (`hermes_cli/backup.py`) is the broader archive of the whole `~/.hermes/` directory.

## 2. Path security

`tools/path_security.py` centralizes the `resolve() + relative_to()` and `..`-traversal checks that were previously duplicated across `skill_manager_tool`, `skills_tool`, `skills_hub`, `cronjob_tools`, and `credential_files`. Every tool that takes a path routes through these helpers so a single hardened implementation guards against escaping the allowed root.

## 3. Pre-execution threat scanning (Tirith)

`tools/tirith_security.py` wraps the **tirith** binary, run as a subprocess to scan commands for **content-level threats** before execution — homograph/look-alike URLs, pipe-to-interpreter (`curl … | sh`), terminal-injection escape sequences, and similar. The **exit code is the verdict source of truth**. Supporting data lives in `tools/threat_patterns.py`; `tools/url_safety.py` validates URLs and `tools/osv_check.py` checks dependencies against the OSV vulnerability database.

## 4. Secret redaction

`agent/redact.py` applies regex pattern matching to **mask API keys, tokens, and credentials before they reach log files, verbose output, or gateway logs**. Short tokens (< 18 chars) are fully masked; longer tokens preserve a prefix/suffix for debuggability while hiding the middle. This pairs with the redacting log formatter (see [02-runtime-and-state.md](02-runtime-and-state.md) / `hermes_logging.py`).

## 5. How the layers compose

For a single tool call the defensive pipeline is roughly:

```
unwrap tool_call → path_security validate → tirith pre-exec scan →
checkpoint snapshot (file-mutating) → approval (if interactive) →
execute → loop guardrails (after_call) → redact on log/output
```

Skill content gets extra scrutiny: `skills_guard.py` + `skills_ast_audit.py` statically scan skills for dangerous patterns, and the cron path scans the **fully assembled** prompt including loaded skill content (see [09-cron-and-scheduling.md](09-cron-and-scheduling.md)). `tools/approval.py` handles human-in-the-loop permission requests for interactive sessions; non-interactive modes (cron) instead rely on toolset gating + auto-approve.

---

## LBI takeaways

1. Snapshot **before** mutating the filesystem, transparently (the model shouldn't manage it), and keep it cheap with a single deduplicated store.
2. Centralize path-traversal validation in **one** hardened helper; never re-implement per tool.
3. Scan commands for content-level threats pre-exec; trust the scanner's **exit code** as the verdict.
4. Redact secrets at the boundary (logs, gateway, verbose), masking short tokens fully and long tokens partially.
5. Defense is layered: path check → threat scan → checkpoint → approval/gating → guardrails → redaction.
