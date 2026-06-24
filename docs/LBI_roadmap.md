# LBI Roadmap — Hermes Agent Learning Curriculum

The phase-by-phase curriculum for rebuilding the Hermes Agent by hand. It is derived from and governed by [`LBI_guidelines.md`](LBI_guidelines.md) — read that first. Reference implementation: [`../references/hermes-agent/`](../references/hermes-agent/) (v0.16.0, tag `v2026.6.5`); subsystem analyses in [`analysis/`](analysis/).

> **Why this document is prescriptive.** The learning result must be the **same regardless of which LLM agent** mentors the session. To achieve that, every phase fixes its **reading list, build target, Definition of Done, acceptance test, the Hermes pattern to match, and the comprehension questions**. The mentor LLM has little discretion over *what* is learned or *how* completion is judged — only over explanation style. Any agent that follows this file produces the same path and the same bar.

---

## How to use this roadmap (instructions for the mentor LLM — any model)

Follow these rules verbatim for every session, regardless of which model you are:

1. **Work strictly in phase order.** Do not start Phase N+1 until Phase N is marked `done` in `.lbi/progress.json`.
2. **Begin each phase by reading the fixed list** under "Study first" — the named analysis doc and the named Hermes reference files. Ground your guidance in them; cite `file:line` from `references/hermes-agent/`.
3. **You are a mentor, not an author** (Guidelines §1.3). Explain *what* to build and *why*, point to the Hermes pattern, and give hints. Write full code **only** when the learner explicitly asks. The learner writes code in `workspace/`.
4. **Match Hermes's structure** (Guidelines §1.8). The learner's files/namespaces mirror Hermes's flat layout.
5. **Mocks are allowed only where the phase says so**, and every mock must name the later phase that replaces it.
6. **Judge completion only against the phase's Definition of Done + acceptance test**, then **evaluate per Guidelines §7** (DoD verdict → Hermes gap notes → comprehension questions). 
7. **Ask all of the phase's comprehension questions** before marking it done. These are fixed so the bar is identical across agents and learners. Code passing the test is necessary but **not sufficient** — the learner must answer.
8. **Record** the result via `check_progress.py` (updates `.lbi/progress.json`).

Per-phase template: **Goal · Pillar / Study first · Build (thin slice) · Mocks allowed · Definition of Done · Acceptance test · Hermes pattern to match · Comprehension checkpoint.**

---

## Prerequisites & setup

- Python 3.11–3.13. **Always work inside a virtual environment** — create and activate one at the repo root before anything else, and install `pytest` (the acceptance tests + `check_progress.py` use it):
  ```sh
  python -m venv .venv
  source .venv/bin/activate        # Windows: .venv\Scripts\activate
  pip install pytest
  ```
  The `.venv/` directory is git-ignored. Run `python .lbi/check_progress.py` and all phase work with this venv active.
- One LLM provider key for the model used from Phase 1 on (an OpenAI-compatible endpoint is simplest). Keep it in `workspace/.env` (git-ignored).
- A Telegram bot token (from `@BotFather`) is needed only at Phase 10.
- The progress harness (`.lbi/check_progress.py`, `.lbi/progress.template.json`) and the git-ignore rules **ship with the template**. Your live `.lbi/progress.json` is created from the template on first run and is git-ignored. **Phase 0** scaffolds `workspace/`.
- A **finished sample implementation** of every phase is tracked in [`../example-clone/`](../example-clone/) — a worked reference to compare against if you get stuck. Write your own code in `workspace/` first; the harness runs `workspace/tests/`, not the sample.

---

## Phase index

| Phase | id | Capability (vertical slice) | Pillar | Study first |
|------:|-----|------------------------------|--------|-------------|
| 0 | `phase-0` | Bootstrap: scaffold `workspace/`, mock LLM, 1-turn echo, first test | — | [01](analysis/01-system-architecture.md) |
| 1 | `phase-1` | Single real LLM turn behind a provider seam (one provider) | H | [04](analysis/04-provider-adapters.md) |
| 2 | `phase-2` | Multi-turn loop + in-memory history + `IterationBudget` | A | [02](analysis/02-runtime-and-state.md), [05](analysis/05-context-compression.md) |
| 3 | `phase-3` | Tool registry + one tool + dispatch | B | [03](analysis/03-tool-system.md) |
| 4 | `phase-4` | Parallel dispatch + loop guardrails | B | [03](analysis/03-tool-system.md) |
| 5 | `phase-5` | SQLite persistence: sessions/messages + resume | E | [02](analysis/02-runtime-and-state.md) |
| 6 | `phase-6` | System prompt assembly + `SOUL.md` + context files | G | [06](analysis/06-memory-and-identity.md) |
| 7 | `phase-7` | Built-in memory (`MEMORY.md`/`USER.md`) + a 2nd provider | G, H | [06](analysis/06-memory-and-identity.md), [04](analysis/04-provider-adapters.md) |
| 8 | `phase-8` | Context compression (prune + summarize) | C | [05](analysis/05-context-compression.md) |
| 9 | `phase-9` | Skills + background self-improvement (closed loop) | D | [07](analysis/07-skill-engine.md) |
| 10 | `phase-10` | Gateway + streaming + one messenger (Telegram) | F | [08](analysis/08-gateway-and-ui.md) |
| 11+ | `phase-opt-*` | Optional parity extensions (MCP, cron, batch, security, media, more platforms) | — | [09](analysis/09-cron-and-scheduling.md)–[13](analysis/13-batch-and-eval.md) |

---

## Phase 0 — Bootstrap & Harness  ·  `phase-0`

- **Goal:** A runnable skeleton: the learner can send one message and get a (mocked) reply, and `check_progress.py` works.
- **Pillar:** — (foundation) · **Study first:** [01-system-architecture.md](analysis/01-system-architecture.md); `references/hermes-agent/run_agent.py` (the `AIAgent` shell), `references/hermes-agent/hermes_bootstrap.py`.
- **Build (thin slice):** The progress harness already ships with the template (`.lbi/check_progress.py`, `.lbi/progress.template.json`) and the git-ignore rules are set (Guidelines §4) — you do **not** build those. Scaffold `workspace/` mirroring Hermes's flat root (`run_agent.py`, `agent/`, `tools/`, `gateway/`, `tests/`), write a minimal `AIAgent` whose `run(user_message)` returns a reply from a `MockProvider` (canned string), add `test_phase0.py`, and run `python .lbi/check_progress.py`.
- **Mocks allowed:** `MockProvider` (replaced in **Phase 1**).
- **Definition of Done:**
  - `python -m workspace.run_agent` (or equivalent) takes a user string and prints the mocked reply.
  - `python .lbi/check_progress.py` shows `phase-0` with `test:pass`.
  - `git status` shows **no** `workspace/` code (only `workspace/README.md`) and no `progress.json` staged.
- **Acceptance test (`workspace/tests/test_phase0.py`):** calling `AIAgent.run("hello")` returns a non-empty string from `MockProvider`.
- **Hermes pattern to match:** one `AIAgent` orchestrator shell that all surfaces will later reuse; bootstrap-first import.
- **Comprehension checkpoint (ask all):**
  1. Why does every Hermes entry surface (CLI, gateway, cron, batch) funnel into a single `AIAgent` instead of separate engines?
  2. Why start with a mock provider instead of a real API call?
  3. Why must `workspace/` and progress state be git-ignored for this to be a reusable template?

## Phase 1 — Single Real LLM Turn Behind a Provider Seam  ·  `phase-1`

- **Goal:** Replace the mock with a real model call, isolated behind a provider abstraction.
- **Pillar:** H · **Study first:** [04-provider-adapters.md](analysis/04-provider-adapters.md); `agent/agent_init.py` (`api_mode` detection), `agent/chat_completion_helpers.py`.
- **Build (thin slice):** A provider seam (e.g. `agent/provider.py`) with a `chat_completions`-style call to **one** OpenAI-compatible endpoint, selected by config. `AIAgent.run` uses it for a single turn. Keep `MockProvider` implementing the same interface for tests.
- **Mocks allowed:** `MockProvider` in tests (so tests need no network).
- **Definition of Done:**
  - A real prompt returns a real model reply through the provider abstraction.
  - The provider/model is chosen from config, not hardcoded in the loop.
  - Tests run offline against `MockProvider`.
- **Acceptance test (`test_phase1.py`):** the loop calls `provider.complete(messages)`; with `MockProvider` injected, the returned text appears in the agent's output. (A separate, manually-run script hits the real API.)
- **Hermes pattern to match:** provider/model resolution is **separate** from the conversation loop; the loop depends on an interface, not a vendor.
- **Comprehension checkpoint:**
  1. What is `api_mode` and why does Hermes pick it from provider name + base URL rather than hardcoding one wire format?
  2. Why keep provider resolution out of `conversation_loop`?
  3. What must the `MockProvider` and the real provider share for the swap to be safe?

## Phase 2 — Multi-Turn Loop + History + Iteration Budget  ·  `phase-2`

- **Goal:** A real conversation loop that sustains multiple turns and cannot run away.
- **Pillar:** A · **Study first:** [02-runtime-and-state.md](analysis/02-runtime-and-state.md), [05-context-compression.md](analysis/05-context-compression.md); `agent/conversation_loop.py`, `agent/iteration_budget.py`.
- **Build (thin slice):** `agent/conversation_loop.py` with an in-memory message history, a turn loop, and an `IterationBudget` (consume/refund, default cap). Add a budget **grace call** when exhausted, and basic error handling (e.g. retry on a malformed response).
- **Mocks allowed:** scripted `MockProvider` returning a fixed sequence (to drive N turns deterministically).
- **Definition of Done:**
  - The loop sustains a multi-turn exchange with growing history.
  - Exceeding `max_iterations` halts the loop (no infinite run).
  - On exhaustion, exactly one final text-only grace call is made.
- **Acceptance test (`test_phase2.py`):** with a mock that always requests another turn, the loop stops at the budget and emits a grace message.
- **Hermes pattern to match:** iteration budget is tracked **per agent**, separate from token budget; `refund()` exempts housekeeping calls.
- **Comprehension checkpoint:**
  1. Why is the iteration budget separate from the token/context budget?
  2. What is the budget grace call for, and why text-only?
  3. Which operations deserve a `refund()` and why?

## Phase 3 — Tool Registry + One Tool + Dispatch  ·  `phase-3`

- **Goal:** The model can call a registered tool and the result re-enters the loop.
- **Pillar:** B · **Study first:** [03-tool-system.md](analysis/03-tool-system.md); `tools/registry.py`, `model_tools.py`, `agent/tool_executor.py`.
- **Build (thin slice):** A `ToolRegistry` with import-time `register()` and a `ToolEntry`; `get_tool_definitions()` and `handle_function_call()`; one real tool (e.g. `read_file` or a calculator). Wire single (sequential) dispatch into the loop.
- **Mocks allowed:** a mock provider that emits a tool call then a final answer.
- **Definition of Done:**
  - A tool self-registers at import; its schema is offered to the model.
  - A model tool call is dispatched, executed, and its result appended; the loop continues to a final answer.
- **Acceptance test (`test_phase3.py`):** mock requests the tool with args → handler runs → tool result message is in history → final answer returned.
- **Hermes pattern to match:** import-time self-registration (no central hardcoded list); AST-gated discovery of tool modules.
- **Comprehension checkpoint:**
  1. Why does Hermes register tools at import time instead of a hand-maintained list?
  2. Why AST-gate discovery (scan for a top-level `register(...)`) instead of importing every module?
  3. How does a tool result get back into the model's context?

## Phase 4 — Parallel Dispatch + Loop Guardrails  ·  `phase-4`

- **Goal:** Run independent tool calls concurrently and stop repetitive failure loops.
- **Pillar:** B · **Study first:** [03-tool-system.md](analysis/03-tool-system.md); `agent/tool_executor.py` (concurrent path), `agent/tool_guardrails.py`.
- **Build (thin slice):** Concurrent execution (thread pool, ≤8 workers) with a path-overlap check so file-mutating calls don't race. A per-turn guardrail: identical repeated failures → warn, then block; no-progress read loops → warn.
- **Mocks allowed:** tools with controllable success/failure for the guardrail test.
- **Definition of Done:**
  - Two non-overlapping tool calls execute concurrently.
  - Overlapping (same-path) calls are serialized.
  - An identical failing call repeated past the threshold is blocked with a synthetic result.
- **Acceptance test (`test_phase4.py`):** assert concurrency for disjoint paths; assert the guardrail fires after the configured count.
- **Hermes pattern to match:** conservative parallelism (known-safe / non-overlapping only); guardrail thresholds from config.
- **Comprehension checkpoint:**
  1. Why are only non-overlapping / known-safe tools run in parallel?
  2. What problem do loop guardrails solve that a well-behaved model would not?
  3. Why inject a synthetic tool result on a hard block instead of just dropping the call?

## Phase 5 — SQLite Persistence + Resume  ·  `phase-5`

- **Goal:** Sessions and messages survive a restart.
- **Pillar:** E · **Study first:** [02-runtime-and-state.md](analysis/02-runtime-and-state.md); `hermes_state.py`.
- **Build (thin slice):** A `SessionDB` with `sessions` and `messages` tables, WAL mode (with a DELETE fallback), message persistence, and resume-by-session-id. Include `parent_session_id` as a column even if compression isn't built yet.
- **Mocks allowed:** none (use a temp SQLite file in tests).
- **Definition of Done:**
  - Messages are written per turn and reloaded on resume.
  - Killing the process and resuming the session restores history.
  - WAL is enabled via `journal_mode=WAL` with a graceful fallback.
- **Acceptance test (`test_phase5.py`):** write a session, open a new `SessionDB` on the same file, resume, assert history matches.
- **Hermes pattern to match:** WAL + `BEGIN IMMEDIATE` + jittered retry for concurrency; compression modeled as `parent_session_id` lineage, not in-place rewrite.
- **Comprehension checkpoint:**
  1. Why WAL plus jittered `BEGIN IMMEDIATE` retries instead of relying on SQLite's default lock timeout?
  2. Why does `journal_mode=WAL` need a fallback path?
  3. Why model compression as a new child session via `parent_session_id` rather than deleting old messages?

## Phase 6 — System Prompt Assembly + Identity + Context Files  ·  `phase-6`

- **Goal:** A correctly tiered, cached-once system prompt with `SOUL.md` identity and project context.
- **Pillar:** G · **Study first:** [06-memory-and-identity.md](analysis/06-memory-and-identity.md); `agent/system_prompt.py`, `agent/prompt_builder.py`.
- **Build (thin slice):** Three-tier assembly (stable → context → volatile). Load `SOUL.md` from `HERMES_HOME` as identity (fallback to a default). Discover **one** project context file (first-match-wins: `.hermes.md`/`HERMES.md` → `AGENTS.md` → `CLAUDE.md` → `.cursorrules`). Build the prompt **once per session** and cache it.
- **Mocks allowed:** fixture `SOUL.md` / context files in a temp dir.
- **Definition of Done:**
  - The prompt is assembled once and reused across turns (not rebuilt each turn).
  - `SOUL.md` (from `HERMES_HOME`) appears first; exactly one project-context source is injected by priority.
  - The volatile tier (timestamp/session line) sits last.
- **Acceptance test (`test_phase6.py`):** assert single build per session; assert priority order picks one source; assert `SOUL.md` is sourced from `HERMES_HOME`, not cwd.
- **Hermes pattern to match:** cache-once invariant for prefix-cache warmth; identity (`SOUL.md`, global) is **separate** from project context (cwd).
- **Comprehension checkpoint:**
  1. Why is the prompt built once per session and not regenerated per turn?
  2. Why is `SOUL.md` global (`HERMES_HOME`) and kept separate from cwd context files?
  3. Why does everything volatile go to the **tail** of the prompt?

## Phase 7 — Built-in Memory + Second Provider  ·  `phase-7`

- **Goal:** Durable memory in the prompt, and a provider you can switch by config.
- **Pillar:** G, H · **Study first:** [06-memory-and-identity.md](analysis/06-memory-and-identity.md), [04-provider-adapters.md](analysis/04-provider-adapters.md); `agent/memory_manager.py`.
- **Build (thin slice):** A built-in memory provider reading/writing `MEMORY.md` / `USER.md`, folded into the volatile tier as a **session-start snapshot**. A `MemoryManager` that allows the built-in provider plus **at most one** external provider. Add a **second** LLM provider and switch via config.
- **Mocks allowed:** the second provider may be a second `MockProvider` for tests.
- **Definition of Done:**
  - `MEMORY.md` content appears in the prompt as a frozen snapshot (a mid-turn write does not alter the active prompt).
  - Registering a second external memory provider is rejected.
  - Switching the LLM provider via config changes which backend the loop calls.
- **Acceptance test (`test_phase7.py`):** assert one-external-provider rejection; assert provider switch by config; assert memory snapshot is fixed within a session.
- **Hermes pattern to match:** memory is a frozen prompt snapshot (durable write-back, visible next session); exactly one external provider; built-in provider always first.
- **Comprehension checkpoint:**
  1. Why is prompt memory a frozen snapshot rather than live mid-turn state?
  2. Why allow only one external memory provider?
  3. What had to be true in Phase 1 for adding a second provider here to be easy?

## Phase 8 — Context Compression  ·  `phase-8`

- **Goal:** Long conversations stay under the context window and keep running.
- **Pillar:** C · **Study first:** [05-context-compression.md](analysis/05-context-compression.md); `agent/context_compressor.py`.
- **Build (thin slice):** Two-stage compression — deterministic pre-pass pruning (JSON-safe truncation/dedup), then LLM summarization of the **middle** while protecting head and tail. Trigger before the provider call when near the limit; rebuild the active prompt after compressing.
- **Mocks allowed:** a mock summarizer (auxiliary model) returning a canned summary.
- **Definition of Done:**
  - A session that exceeds the threshold is compressed and continues correctly.
  - Head and tail messages are preserved; only the middle is summarized.
  - The post-compression prompt is rebuilt (ties to Phase 6's cache invariant).
- **Acceptance test (`test_phase8.py`):** feed an oversized history → assert token count drops under target, head/tail intact, a summary message replaces the middle.
- **Hermes pattern to match:** deterministic pruning before any LLM cost; summary is **background reference**, not new instructions.
- **Comprehension checkpoint:**
  1. Why prune deterministically before summarizing with an LLM?
  2. Why protect the head and tail and compress only the middle?
  3. How does compression interact with the once-per-session prompt cache from Phase 6?

## Phase 9 — Skills + Background Self-Improvement (Closed Loop)  ·  `phase-9`

- **Goal:** The agent can create/use skills and improve them in a safe background pass — the closed learning loop.
- **Pillar:** D · **Study first:** [07-skill-engine.md](analysis/07-skill-engine.md); `tools/skills_tool.py`, `tools/skill_manager_tool.py`, `agent/curator.py`, `agent/background_review.py`.
- **Build (thin slice):** Markdown skills with YAML frontmatter under `~/.hermes/skills/`, surfaced **on demand**; a `skill_manage` tool (create/edit/patch/delete) with a name-conflict and frontmatter check. A background review that runs a **forked** agent restricted to a memory/skills **whitelist** with an **auto-deny** approval handler.
- **Mocks allowed:** mock provider for the forked review; a fixture skills dir.
- **Definition of Done:**
  - A skill can be created and later surfaced/used on demand.
  - The background review runs in a fork limited to whitelisted tools and never blocks on input (auto-deny).
  - A dangerous skill is blocked by a guard scan (if enabled).
- **Acceptance test (`test_phase9.py`):** create a skill via the tool; assert it is discoverable; assert the forked review cannot call a non-whitelisted tool (e.g. `terminal`).
- **Hermes pattern to match:** file-backed procedural memory; forked, tool-whitelisted, auto-deny self-improvement so foreground turns stay responsive and safe.
- **Comprehension checkpoint:**
  1. Why surface skill bodies on demand instead of loading all into the prompt?
  2. Why does the background review run in a fork with a tool whitelist and an auto-deny handler?
  3. Why scan agent-created skills before activation?

## Phase 10 — Gateway + Streaming + One Messenger (Telegram)  ·  `phase-10`

- **Goal:** A real messenger drives the agent end-to-end with streamed replies.
- **Pillar:** F · **Study first:** [08-gateway-and-ui.md](analysis/08-gateway-and-ui.md); `gateway/platforms/base.py` (the adapter contract), `gateway/platforms/telegram.py`, `gateway/stream_consumer.py`.
- **Build (thin slice):** A `BasePlatformAdapter`-style contract and **one** concrete adapter for **Telegram**: connect via bot token (long-poll `getUpdates`), an **allowlist / DM-pairing** authorization check, route an inbound message to a session, and deliver a **streamed** reply via a stream consumer (separate thinking vs commentary, chunk long messages).
- **Mocks allowed:** a fake Telegram transport in tests (no real network); real bot token only for the manual demo.
- **Definition of Done:**
  - The agent connects with a bot token and receives messages.
  - Only allowlisted users are served; others are refused.
  - An inbound message produces a streamed reply through the stream consumer.
- **Acceptance test (`test_phase10.py`):** with a fake transport, an allowlisted user's message yields a streamed reply; a non-allowlisted user is rejected.
- **Hermes pattern to match:** one adapter contract for every platform; authorization (allowlist/pairing) at the gateway; delivery concerns (chunking, edit-in-place, thoughts vs commentary) live outside the core loop.
- **Comprehension checkpoint:**
  1. Why build every platform against one `BasePlatformAdapter` contract?
  2. Why enforce an allowlist / DM pairing at the gateway rather than inside the loop?
  3. Why separate "thinking" from "commentary" in the streaming consumer?

---

## Phase 11+ — Optional Parity Extensions  ·  `phase-opt-*`

After the core, each is an independent mini-LBI reusing the same per-phase template. Pick any order; each maps to an analysis doc:

- **MCP server & client** → [10-mcp-and-plugins.md](analysis/10-mcp-and-plugins.md)
- **Cron scheduling** → [09-cron-and-scheduling.md](analysis/09-cron-and-scheduling.md)
- **Security: snapshots & `/rollback`** → [12-security-and-safety.md](analysis/12-security-and-safety.md)
- **Media: voice / image / video** → [11-media-voice-image-video.md](analysis/11-media-voice-image-video.md)
- **Batch / eval & trajectories** → [13-batch-and-eval.md](analysis/13-batch-and-eval.md)
- **Additional messengers** (Slack, Discord, Matrix, …) — the **same `BasePlatformAdapter` contract repeated**, not new concepts.

For each, define its own Goal / DoD / acceptance test / comprehension questions in the same style before starting.

---

## Progress tracking

`.lbi/check_progress.py` and `.lbi/progress.template.json` ship tracked. On first run the checker creates the git-ignored `.lbi/progress.json` from the template — one record per phase id (`phase-0` … `phase-10`): `status` (`not_started` | `in_progress` | `done`) and `test_passed`. `check_progress.py` runs each phase's `workspace/tests/test_phaseN.py` (objective gate); the mentor sets `status` to `done` via `--mark-done <phase-id>` only after the comprehension check (a passing test is necessary, not sufficient). Anyone who clones the repo runs `python .lbi/check_progress.py` to see exactly where they are and what comes next — the same sequence, the same bar, with any mentor LLM.
