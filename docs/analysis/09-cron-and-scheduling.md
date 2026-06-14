# Hermes Agent Analysis: Cron & Scheduling

How Hermes runs natural-language scheduled jobs — a first-class agent task type that fires on a schedule, spawns a fresh non-interactive agent, and delivers the result across platforms.

**Scope:** the cron tick loop, job records & schedule parsing, the forked auto-approve agent, toolset gating, and delivery.

**Source map**
- `cron/scheduler.py` — `tick()`, the file-based tick lock, `run_job`, `CronPromptInjectionBlocked`, toolset resolution.
- `cron/jobs.py` — job record CRUD, `parse_schedule`, `parse_duration`, `compute_next_run`, skill attachment, delivery routing.
- `cron/__init__.py` — package marker.
- `tools/cronjob_tools.py` — the `cronjob` tool the agent uses to create/update jobs.
- `hermes_cli/cron.py` — CLI surface for managing jobs.

> Related: [08-gateway-and-ui.md](08-gateway-and-ui.md) (the gateway drives the tick and delivers output), [02-runtime-and-state.md](02-runtime-and-state.md) (each job is a fresh `AIAgent`), [12-security-and-safety.md](12-security-and-safety.md) (injection scanning of assembled prompts).

---

## 1. The tick loop

The gateway calls `tick()` every 60 seconds from a background thread (`cron/scheduler.py:4-5`). A **file-based lock** at `~/.hermes/cron/.tick.lock` ensures only one tick runs at a time when multiple processes overlap (`cron/scheduler.py:7-8`), using `fcntl` on Unix and `msvcrt` on Windows (`cron/scheduler.py:24-32`). `tick()` loads due jobs and may run several in parallel threads.

## 2. Job records & scheduling

Jobs are stored as JSON records (`cron/jobs.py`). Key helpers:
- `parse_schedule()` (`cron/jobs.py:209`) and `parse_duration()` (`cron/jobs.py:188`) accept multiple schedule formats.
- `compute_next_run()` (`cron/jobs.py:376`) computes the next fire time from the schedule and `last_run_at`; `_recoverable_oneshot_run_at` (`cron/jobs.py:317`) and `_compute_grace_seconds` (`cron/jobs.py:344`) handle one-shot recovery and grace windows so a missed tick still fires.
- Skills can be attached per job — `_normalize_skill_list` / `_apply_skill_fields` (`cron/jobs.py:71`, `:88`) fold skill content into the job.
- Each job carries `deliver` and `origin` fields (`cron/jobs.py:701-702`); delivery defaults to `"origin"` if known, else `"local"` (`cron/jobs.py:631-633`).

## 3. The forked, non-interactive agent

When a job runs, it spawns a **fresh `AIAgent`** in **auto-approve** mode (no human in the loop). Two execution shapes exist (`cron/jobs.py:587-615`):
- **Agent job** — the job text becomes the user message; the agent runs and its output is delivered.
- **`no_agent` / `script` job** — a classic cron script whose stdout is delivered verbatim (empty stdout = silent).

`delivery_error` is tracked separately from agent error (`cron/jobs.py:911-930`): a job can succeed (agent produced output) yet fail delivery (platform down), and the two are reported independently.

## 4. Safety: toolset gating + injection scanning

Because the cron agent is **non-interactive and auto-approves**, two protections apply:

**Toolset gating** — `_resolve_cron_disabled_toolsets` (`cron/scheduler.py:62`) always disables three toolsets in cron context (`cron/scheduler.py:75`):
- `cronjob` — so a cron agent can't schedule more cron jobs,
- `messaging` — so it can't send arbitrary messages,
- `clarify` — there's no user to answer.

`_resolve_cron_enabled_toolsets` (`cron/scheduler.py:85`) then resolves the allowed set from per-job `enabled_toolsets`, falling back to the per-platform `hermes tools` config for the `cron` platform.

**Assembled-prompt injection scan** — `CronPromptInjectionBlocked` (`cron/scheduler.py:49`) is raised by `_build_job_prompt` when the **fully assembled** prompt (including loaded skill content) trips the injection scanner. This closes a gap where create-time scanning only covered the user-supplied prompt field, letting a malicious skill carry an injection payload into the auto-approve agent (`cron/scheduler.py:54-58`). The exception is caught in `run_job` so the operator sees a clean "job blocked" delivery instead of a scheduler crash.

---

## LBI takeaways

1. A scheduler is just: a locked tick → load due jobs → fork a fresh agent → deliver. Keep it process-safe with a file lock.
2. Run scheduled agents **non-interactively with auto-approve**, and compensate by **removing dangerous toolsets** (self-scheduling, messaging, clarify).
3. Scan the **fully assembled** prompt (including skill content), not just user input, before a non-interactive agent runs.
4. Track agent failure and delivery failure separately.
