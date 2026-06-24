# Learn By Implementation (LBI) Framework Guidelines

This document defines the **principles, scope, and phasing strategy** used to produce the step-by-step **LBI Clone Roadmap** of the Hermes Agent. It is the _guideline for building the plan_ — the detailed phase-by-phase plan table is derived from these rules.

Reference implementation: `references/hermes-agent/` (Hermes Agent **v0.16.0**, tag **`v2026.6.5`**). Subsystem analysis lives in [`docs/analysis/`](analysis/) and is the primary reading material for each phase.

---

## 1. Core Principles

1. **Core-First Path to Hermes Equivalence**: The final direction is a clone that can grow toward the same functional role as the reference Hermes Agent. The roadmap gets there **core-first**: the required phases reproduce the architecture-defining capabilities deeply, while broad peripheral parity is added later through optional mini-LBI modules (see [§3 Scope & Non-Goals](#3-scope--non-goals)). For the elements Hermes promotes as its strengths, the learner should understand the **underlying principle**, not just copy code.
2. **Intermediate Developer Target**: The learner is proficient in Python and understands basic agent-operation code (system prompts, message history, tool calls, LLM API requests). The pacing must let such a person progress without excessive pain — small wins, runnable at every step.
3. **LLM as a Mentor, not an Author**: The AI assistant guides _what_ to implement and _how_, explains concepts, writes test scripts, and gives code hints. It writes full implementation code only when the learner explicitly asks or agrees. The learner does the implementing by default.
4. **Incremental Vertical-Slice Flow**: Work proceeds as a **walking skeleton** — each phase delivers a thin slice that runs **end-to-end, from the lowest layer to the highest**, then grows. A phase starts from a runnable state, adds one capability, validates it with a test/demo, and only then completes. Early phases may use **mocks** (mock LLM provider, mock tools) that later phases replace with real implementations.
5. **Test-Gated Completion (Definition of Done)**: A phase is "done" only when its acceptance criteria are met and a runnable demo/automated test passes. Completion is recorded by the progress tooling ([§4](#4-directory-layout--git-isolation)).
6. **Efficient Phasing over Few Phases**: The number of phases is chosen for **learning efficiency**, not minimization. Boundaries follow the criteria in [§5 Phasing Strategy](#5-phasing-strategy).
7. **Git-Independent Template**: The repository is an LBI _template_. Anyone cloning it implements at their own pace; their **code and progress are never committed** (strict directory + `.gitignore` design, [§4](#4-directory-layout--git-isolation)).
8. **Reference-First Architecture Alignment**: The process is designed so that finishing the phases makes the learner **fluent in the real Hermes codebase**. Therefore directory layout, module namespaces, file names, and code structure in the workspace **prioritize matching Hermes's own choices** over personal preference.

---

## 2. Key Hermes Pillars to Extract & Reimplement

These pillars were extracted by cross-referencing **(a)** the capabilities Hermes promotes as its strengths in the official docs (the "closed learning loop" of memory + skills, model-agnostic providers, extensible tools, multi-platform gateway) and **(b)** the subsystem breakdown in [`docs/analysis/`](analysis/). Each pillar links to the analysis doc to read **before** implementing it.

A subsystem belongs in the core pillar set when it meets at least one of these criteria:

1. **Architecture-defining** — removing it would change how Hermes is structured or how requests flow through the system.
2. **Officially emphasized** — Hermes documentation presents it as a major capability, differentiator, or recommended operating pattern.
3. **Cross-cutting dependency** — multiple other subsystems depend on it, so learning it early unlocks later implementation work.
4. **Principle-rich** — reimplementing it teaches a reusable agent-engineering pattern rather than only a vendor/platform detail.
5. **Representative breadth** — one implementation teaches a pattern that can later be repeated for many providers, platforms, or plugins.

| Pillar                              | Focus                                                                                                                                                | Reference                                              | Read first                                                                       |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------- |
| **A. Multi-Turn Conversation Loop** | The agent turn loop; loop guardrails; turn budget (`IterationBudget`); telemetry (tokens, cost); error recovery (JSON parse, rate limits, timeouts). | `agent/conversation_loop.py`                           | [02](analysis/02-runtime-and-state.md), [05](analysis/05-context-compression.md) |
| **B. Extensible Tool Registry**     | Import-time self-registration; schema construction; AST-gated discovery; parallel dispatch with overlap/guardrail checks.                            | `tools/registry.py`, `agent/tool_executor.py`          | [03](analysis/03-tool-system.md)                                                 |
| **C. Context Compression**          | Deterministic pre-pass pruning (JSON-safe); LLM middle-summarization; budget interplay.                                                              | `agent/context_compressor.py`                          | [05](analysis/05-context-compression.md)                                         |
| **D. Skills & Self-Improvement**    | YAML-frontmatter skills; on-demand surfacing; background self-improvement fork; provenance/guard.                                                    | `tools/skills_tool.py`, `agent/curator.py`             | [07](analysis/07-skill-engine.md)                                                |
| **E. Stateful Persistence**         | SQLite sessions/messages; WAL + write-jitter concurrency; session lineage; resume.                                                                   | `hermes_state.py`                                      | [02](analysis/02-runtime-and-state.md)                                           |
| **F. Gateway & Stream Consumer**    | Platform-adapter contract; **connection & auth** (bot token, polling vs webhook, allowlist/DM pairing); streaming event protocol (thoughts vs commentary); chunking/delivery. | `gateway/`                                             | [08](analysis/08-gateway-and-ui.md)                                              |
| **G. Memory & Identity**            | Three-tier system prompt; global `SOUL.md` identity; `MEMORY.md`/`USER.md`; frozen-snapshot prompt semantics & caching.                              | `agent/system_prompt.py`, `agent/memory_manager.py`    | [06](analysis/06-memory-and-identity.md)                                         |
| **H. Provider & Model Abstraction** | `(provider, model)` runtime resolution; `api_mode` selection; per-vendor adapters; credential sourcing.                                              | `hermes_cli/runtime_provider.py`, `agent/*_adapter.py` | [04](analysis/04-provider-adapters.md)                                           |

> **The "closed learning loop"** (Hermes's headline strength) emerges from **G + D** together: the agent remembers (G) and improves its own skills (D). Treat these two as the conceptual climax of the roadmap.

---

## 3. Scope & Non-Goals

Full Hermes parity remains the long-term north star, but the roadmap should not require every platform, provider, media backend, cron path, MCP path, and batch/eval feature before the learner gets value. The learning target is **core-first parity**: implement the mechanisms that make Hermes work, then expand breadth through optional mini-LBI modules. We tier the work:

- **Core (deep understanding + core functional equivalence)** — Pillars A–H, each implemented well enough to run and understood at the principle level.
- **Breadth, kept minimal** — implement **one** gateway platform (**Telegram** recommended — simplest Bot API, long-poll, no public webhook needed) and **two** providers as representative; the rest are configuration, not new concepts.
- **Optional parity extensions** (after the core, in any order) — MCP server/client, cron scheduling, batch/eval & trajectories, security snapshots/rollback, media (voice/image/video), additional providers, and **additional messengers (Slack, Discord, Matrix, …) — the same `BasePlatformAdapter` contract repeated, not new concepts**. Each maps to an analysis doc ([09](analysis/09-cron-and-scheduling.md)–[13](analysis/13-batch-and-eval.md)) and can be its own mini-LBI later.

This keeps the required phase count reasonable without changing the final direction: a learner can stop after core parity with a working Hermes-like agent, or continue through parity extensions to cover more of the reference surface.

---

## 4. Directory Layout & Git Isolation

The learner's code and progress must stay **out of Git**, while the template (docs, references, progress tooling) stays **in Git**. The workspace **mirrors Hermes's own flat root layout** (Hermes has no `src/` wrapper — `run_agent.py`, `agent/`, `tools/`, `gateway/` live at the top level), to satisfy Principle 8.

```
learn-hermes-by-building/
├── .gitignore                    # Ignores the learner's workspace & progress state
├── README.md                     # Repo overview
├── AGENTS.md / CLAUDE.md         # Assistant instruction rules
├── docs/
│   ├── analysis/                 # Subsystem analyses (read before each phase)
│   ├── LBI_guidelines.md         # This document
│   └── LBI_roadmap.md            # The phase-by-phase plan (derived from this doc)
├── references/
│   └── hermes-agent/             # Read-only reference codebase (tag v2026.6.5)
│
├── workspace/                    # The learner's clone — mirrors Hermes root
│   ├── README.md                 # [TRACKED] the only tracked file in workspace/
│   ├── run_agent.py              # [GIT-IGNORED] AIAgent entry (matches Hermes naming)
│   ├── agent/                    # [GIT-IGNORED] conversation_loop.py, context_compressor.py, ...
│   ├── tools/                    # [GIT-IGNORED] registry.py, tool_executor.py, ...
│   ├── gateway/                  # [GIT-IGNORED] platform adapters, stream consumer
│   └── tests/                    # [GIT-IGNORED] per-phase acceptance tests (test_phaseN.py)
│
├── example-clone/                # [TRACKED] finished sample implementation (Phases 0–10)
│   └── ...                       # same flat layout as workspace/; self-contained, 34 tests pass
│                                 #   — a worked reference to compare against, never to copy from
│
└── .lbi/                         # Progress-tracking harness (ships with the template)
    ├── check_progress.py         # [TRACKED] runs phase tests, shows current phase
    ├── progress.template.json    # [TRACKED] canonical phase list (all not_started)
    └── progress.json             # [GIT-IGNORED] the learner's live status (created on first run)
```

### `.gitignore` rules (already applied)

```gitignore
# Learner's clone code — keep only its guide tracked
/workspace/*
!/workspace/README.md

# Learner's live progress state — the checker + template stay tracked
/.lbi/progress.json
```

### Progress tracking contract

- `progress.json` records, per phase: `id`, `status` (`not_started` | `in_progress` | `done`), and the timestamp / test result that gated completion.
- `check_progress.py` (shipped, tracked) reads the phase list, runs each phase's acceptance test from `workspace/tests/`, and updates `progress.json`. Anyone who clones the repo runs it to see where they are and what is next.

---

## 5. Phasing Strategy

This section is the rule the **roadmap** (`docs/LBI_roadmap.md`) must follow.

### Boundary criteria for a phase

1. **Vertical slice**: the result runs end-to-end (input → loop → output), even if trivial.
2. **One capability increment**: a phase adds a single, nameable capability.
3. **Sittable size**: completable in roughly one focused session by the target learner.
4. **Testable**: it has a concrete Definition of Done and a runnable demo/test.
5. **Mock-aware**: it may stand on mocks, but each mock has a named later phase that replaces it.

### Recommended phase progression (to be detailed in the roadmap)

A walking-skeleton order that introduces each pillar only when the slice needs it. Counts are a recommendation, not a target.

| Phase | Capability (vertical slice)                                                                     | Pillar | Read                                                                             | Example Definition of Done                                               |
| ----: | ----------------------------------------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
|     0 | Bootstrap & harness: workspace scaffold, **mock LLM**, 1-turn echo, progress tooling            | —      | [01](analysis/01-system-architecture.md)                                         | `check_progress.py` runs; echo turn prints a mocked reply                |
|     1 | Single real LLM turn behind a provider seam (**one** provider)                                  | H      | [04](analysis/04-provider-adapters.md)                                           | One prompt → real model reply via a provider abstraction                 |
|     2 | Multi-turn loop with in-memory history + `IterationBudget`                                      | A      | [02](analysis/02-runtime-and-state.md), [05](analysis/05-context-compression.md) | Loop sustains N turns; budget halts runaway                              |
|     3 | Tool registry + one tool + dispatch                                                             | B      | [03](analysis/03-tool-system.md)                                                 | Model calls a registered tool; result re-enters the loop                 |
|     4 | Parallel dispatch + loop guardrails                                                             | B      | [03](analysis/03-tool-system.md)                                                 | Two non-overlapping tools run concurrently; repeated-failure guard fires |
|     5 | SQLite persistence: sessions/messages + resume                                                  | E      | [02](analysis/02-runtime-and-state.md)                                           | Kill & resume a session with history intact                              |
|     6 | System prompt assembly + `SOUL.md` identity + context files                                     | G      | [06](analysis/06-memory-and-identity.md)                                         | Prompt built once/session; identity + project context injected           |
|     7 | Built-in memory (`MEMORY.md`/`USER.md`) + a **second** provider                                 | G, H   | [06](analysis/06-memory-and-identity.md), [04](analysis/04-provider-adapters.md) | Memory snapshot in prompt; switch providers via config                   |
|     8 | Context compression (prune + summarize)                                                         | C      | [05](analysis/05-context-compression.md)                                         | Long session compresses under a token target and keeps running           |
|     9 | Skills + background self-improvement (**closed loop**)                                          | D      | [07](analysis/07-skill-engine.md)                                                | Agent creates/uses a skill; forked review runs whitelisted               |
|    10 | Gateway + streaming consumer (**one** platform, e.g. **Telegram**)                               | F      | [08](analysis/08-gateway-and-ui.md)                                              | Connect via bot token (long-poll/webhook); an **allowlisted** user's message drives a streamed reply |
|   11+ | **Optional modules**: MCP, cron, batch/eval, security/rollback, media, more platforms/providers | —      | [09](analysis/09-cron-and-scheduling.md)–[13](analysis/13-batch-and-eval.md)     | Each as an independent mini-LBI                                          |

> Ordering rationale: the skeleton must be able to _call a model_ (1) and _loop_ (2) before tools (3–4) are worth adding; persistence (5) precedes prompt/memory (6–7) because the prompt is cached **into** the session; compression (8) needs real history to compress; the closed loop (9) needs memory + skills present; the gateway (10) is delivery over an already-working core.

---

## 6. How Each Phase Should Run (mentor loop)

For every phase, the assistant and learner follow the same micro-cycle, consistent with Principles 3–5:

1. **Read** the linked `docs/analysis/` doc and the named Hermes reference files.
2. **Mentor framing**: the assistant states the goal, the Hermes pattern to match, the minimal slice, and where a mock is acceptable.
3. **Implement**: the learner writes code in `workspace/`, matching Hermes's structure/naming; the assistant gives hints or full code only on request.
4. **Validate**: run the phase's demo/test in `workspace/tests/`; meet the Definition of Done (assessed per [§7](#7-evaluation--assessment)).
5. **Record**: `check_progress.py` marks the phase done.
6. **Reflect on Hermes**: confirm the learner can now navigate the corresponding Hermes files — every phase ends by making the real codebase a little more familiar (Principle 8).

---

## 7. Evaluation & Assessment

When a learner finishes a phase and asks "is this good?", the assistant must evaluate against **fixed sources of truth**, not ad-hoc opinion. A sound evaluation combines three things: an **objective test gate**, a **comparison to the reference**, and a **comprehension check**. The first two judge the code; the third judges the learner.

### A. What the evaluation is grounded in (sources of truth)

1. **The phase's Definition of Done / acceptance criteria** (the roadmap contract) — the primary yardstick for "is this phase complete?".
2. **The reference Hermes code** (`references/hermes-agent/` at tag `v2026.6.5`) — the gold standard for structure and behavior; the learner's code is compared against the relevant files.
3. **The matching analysis doc** (`docs/analysis/`) — the distilled principles and invariants for that pillar (the "why"), used to check understanding, not just output.
4. **The learner's artifacts** — `workspace/` code + `workspace/tests/`, and crucially their **actual runtime behavior** when the test/demo is run.

### B. Rubric (criteria)

| # | Criterion | What the assistant checks |
|---|-----------|---------------------------|
| 1 | **Functional correctness** | The vertical slice runs end-to-end; the phase's test/demo actually passes (not trivially). |
| 2 | **Hermes alignment (Reference-First)** | Module boundaries, naming, and file layout match Hermes's choices; the **key pattern** is reproduced (e.g. import-time self-registration, three-tier prompt, `parent_session_id` lineage) rather than an ad-hoc design. |
| 3 | **Principle understanding** | The learner can explain *why* it works (the invariant), not just that it does. Assessed via questions, not code alone. |
| 4 | **Invariants & edge cases** | Hermes-specific concerns (loop guardrails, iteration budget, WAL fallback, surrogate scrubbing, …) are handled — or **knowingly** stubbed/`TODO`-marked for a later phase. |
| 5 | **No regressions (integration)** | The new slice keeps earlier phases working. |
| 6 | **Scope discipline** | Only the thin slice was built — no over-engineering, no silent gaps; mocks are clearly marked for replacement in a named later phase. |
| 7 | **Conventions** | Follows [16-conventions.md](analysis/16-conventions.md) (explicit UTF-8, Windows-safe patterns, import safety, readability). |
| 8 | **Test quality** | The test meaningfully exercises the capability rather than passing vacuously. |

Weighting shifts by phase: early phases lean on **#1, #6**; later pillars (memory, skills, gateway) lean on **#2, #3, #4**.

### C. How the verdict is delivered

Prefer a three-part report over a bare pass/fail:

1. **DoD verdict** — each acceptance item marked ✅/❌ with evidence (test output, code line).
2. **Hermes gap notes** — "Hermes does X here, your code does Y → meaning/risk," citing the reference `file:line`.
3. **Comprehension questions** — 2–3 targeted "why" questions (e.g. *why does the volatile tier come last?*) to confirm the learner — not the mentor — owns the understanding.

### D. Guardrails for fair assessment

- **Equivalence ≠ identical code.** Judge against Hermes's architectural *decisions and behavior*, not byte-for-byte sameness. Reasonable variation is fine if the learner can justify it.
- **Code cannot prove understanding.** Because the mentor may have supplied hints or full code (Principle 3), the **comprehension questions are mandatory** — without them, evaluation rewards copy-paste.
- **Anchor on automated tests.** Layer qualitative judgment on top of an objective, runnable test; a phase with no test drifts into subjectivity, so every phase ships a test (Principle 5).

---

## 8. Summary of Intent

- Learn by **building a Hermes-equivalent core**, principle-first, on the pillars in [§2](#2-key-hermes-pillars-to-extract--reimplement).
- Keep it **achievable** for an intermediate Python/agent developer via vertical slices, mocks, and test-gated completion ([§1](#1-core-principles), [§5](#5-phasing-strategy)).
- Stay a **reusable, git-clean template** where progress and learner code live outside version control ([§4](#4-directory-layout--git-isolation)).
- Finish fluent in **Hermes itself** by mirroring its structure and reading its analysis docs at every step ([§6](#6-how-each-phase-should-run-mentor-loop)).
- Evaluate each phase against **fixed sources of truth** — the DoD, the reference code, and a comprehension check — never ad-hoc opinion ([§7](#7-evaluation--assessment)).
