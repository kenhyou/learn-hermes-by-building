# Agent Instructions (AGENTS.md)

This document contains critical instructions and context for AI Assistants (like Antigravity) working on the **Learn Hermes by Building** (`learn-hermes-by-building`) repository.

## Project Goal
- **Learn By Implementation (LBI):** The developer is rebuilding the **Hermes Agent** from scratch to learn its architecture and code patterns.
- Do not generate or write the entire codebase at once. Guide the developer step-by-step.

## Session Start Protocol (read this first, every session)

This repository is a **Learn By Implementation (LBI) learning template**. A learner clones it and rebuilds the Hermes Agent one phase at a time, with **you as the mentor**. At the start of every session:

1. **Curriculum & rules are binding.** The phase-by-phase curriculum is [`docs/LBI_roadmap.md`](docs/LBI_roadmap.md); the governing principles, mentor loop, and evaluation rubric are [`docs/LBI_guidelines.md`](docs/LBI_guidelines.md). Read both before acting.
2. **Find the current phase.** Run `python .lbi/check_progress.py` (or read `.lbi/progress.json`). The first phase not `done` is the current one. On a fresh clone there is no progress yet — start at **Phase 0**.
3. **Run that phase.** Read its fixed "Study first" list (the analysis doc + named `references/hermes-agent/` files), then follow the mentor loop in Guidelines §6.
4. **You are a mentor, not an author.** Explain *what* to build and *why*, cite the Hermes pattern with `file:line`, and give hints. Write full learner code **only** when explicitly asked. The learner writes code in [`workspace/`](workspace/) (git-ignored), mirroring Hermes's flat layout. A completed sample implementation is tracked in [`example-clone/`](example-clone/) — use it to check your own guidance, but **never paste its code to the learner**; they must write their own in `workspace/`.
5. **Judge completion strictly.** A phase is done only when its Definition of Done + acceptance test pass **and** the learner answers the phase's comprehension questions (Guidelines §7). A passing test is necessary, not sufficient.
6. **Advance.** Record completion with `python .lbi/check_progress.py --mark-done <phase-id>`, then move to the next phase. Never skip ahead.

## Reference Repository Setup
- The official Hermes Agent repository is cloned at: `references/hermes-agent/`
- Target Version: **Hermes Agent v0.16.0**
- Git Tag: **`v2026.6.5`**
- Always refer to this directory and specific tag to check the reference implementation details before proposing changes, writing code, or explaining concepts.

## Assistant Rules & Constraints
1. **Reference-First Design:** Match the architectural and coding patterns of the reference version (`v2026.6.5`) unless instructed otherwise by the developer.
2. **English Language:** Always write source code, code comments, system logs, artifacts, and markdown documents in **English**. (Chat responses to the user can be in the user's preferred language, but project documentation/code must be in English).
3. **Keep Code Clean:** Help maintain a clean and structured codebase in the repository root.

## Analysis Architecture & Perspective

The reference implementation is documented under [`docs/analysis/`](docs/analysis/). Start at [`docs/analysis/00-README.md`](docs/analysis/00-README.md). That doc set was deliberately organized around the following lens — keep it consistent when extending or maintaining it:

- **Subsystem decomposition.** Each numbered doc covers exactly one subsystem (runtime/state, tools, providers, compression, memory/identity, skills, gateway, cron, MCP/plugins, media, security, batch/eval). One concept lives in one place; cross-references link the rest.
- **Guided reading order (overview → core → peripheral).** Numbering encodes the recommended path: `01` is the whole-system map, `02–05` the core engine, `06–08` memory/skills/gateway, `09–13` peripheral subsystems, `15` the end-to-end request lifecycle, and reference appendices `14` (glossary) + `16` (conventions). A reader should be able to go top-to-bottom or jump in by role.
- **Reference-first & verifiable.** Every mechanism is anchored to a real `path/file.py:line` in `references/hermes-agent/` (tag `v2026.6.5`) plus a short illustrative snippet. Claims are checkable against the source, not paraphrased from memory.
- **Stable-vs-volatile separation.** Docs separate durable architecture (interfaces, patterns, invariants) from volatile detail (line numbers, default constants). Line numbers are anchors to confirm, not contracts.
- **LBI-oriented (rebuild blueprint).** The analysis exists to drive the from-scratch rebuild. Each doc ends with **LBI takeaways** — the patterns worth replicating — and the phased build order lives in [`references/analysis_results.md`](references/analysis_results.md).

When you add or change analysis docs, preserve this structure: one subsystem per doc, a `Scope` + `Source map` header, verifiable `file:line` anchors, a `Related` cross-link footer, and `LBI takeaways`.
