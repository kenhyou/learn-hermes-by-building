# CLAUDE.md

Guidance for **Claude Code** working in the **Learn Hermes by Building** (`learn-hermes-by-building`) repository.

> **Single source of truth:** the full instructions, constraints, and reference setup live in [AGENTS.md](AGENTS.md). Read it first — this file does not duplicate it, it only highlights the essentials and the analysis-architecture perspective.
>
> **This is a learning template.** Every session, follow the **Session Start Protocol** in [AGENTS.md](AGENTS.md): find the learner's current phase with `python .lbi/check_progress.py`, mentor that phase from [`docs/LBI_roadmap.md`](docs/LBI_roadmap.md), and evaluate per [`docs/LBI_guidelines.md`](docs/LBI_guidelines.md) §7. On a fresh clone, start at Phase 0.

## Essentials (see AGENTS.md for detail)

- **Project goal — Learn By Implementation (LBI):** rebuild the **Hermes Agent** from scratch to learn its architecture. Do **not** generate the whole codebase at once; guide the developer step by step.
- **Reference repo:** the official Hermes Agent is cloned at [`references/hermes-agent/`](references/hermes-agent/) — version **v0.16.0**, tag **`v2026.6.5`**. Check it before proposing changes, writing code, or explaining concepts.
- **Reference-First Design:** match the reference version's architecture and coding patterns unless told otherwise.
- **English for artifacts:** all source code, comments, logs, and markdown docs in **English** (chat replies may be in the user's language).
- **Analysis docs:** the reference implementation is broken down in [`docs/analysis/`](docs/analysis/) — start at [`docs/analysis/00-README.md`](docs/analysis/00-README.md).
- **Sample implementation:** a finished clone of all phases (0–10) is tracked at [`example-clone/`](example-clone/). Use it to verify your own guidance; never paste its code to the learner — they write fresh code in `workspace/`.

## Analysis Architecture & Perspective

The [`docs/analysis/`](docs/analysis/) set was deliberately organized around the following lens. Preserve it when extending or maintaining the docs:

- **Subsystem decomposition.** Each numbered doc covers exactly one subsystem (runtime/state, tools, providers, compression, memory/identity, skills, gateway, cron, MCP/plugins, media, security, batch/eval). One concept lives in one place; cross-references link the rest.
- **Guided reading order (overview → core → peripheral).** Numbering encodes the path: `01` is the whole-system map, `02–05` the core engine, `06–08` memory/skills/gateway, `09–13` peripheral subsystems, `15` the end-to-end request lifecycle, and reference appendices `14` (glossary) + `16` (conventions). Readable top-to-bottom or by role.
- **Reference-first & verifiable.** Every mechanism is anchored to a real `path/file.py:line` in `references/hermes-agent/` (tag `v2026.6.5`) plus a short illustrative snippet — checkable against source, not paraphrased from memory.
- **Stable-vs-volatile separation.** Durable architecture (interfaces, patterns, invariants) is kept distinct from volatile detail (line numbers, default constants). Line numbers are anchors to confirm, not contracts.
- **LBI-oriented (rebuild blueprint).** The analysis drives the from-scratch rebuild. Each doc ends with **LBI takeaways**; the phased build order lives in [`references/analysis_results.md`](references/analysis_results.md).

When adding or changing analysis docs, keep the structure: one subsystem per doc, a `Scope` + `Source map` header, verifiable `file:line` anchors, a `Related` cross-link footer, and `LBI takeaways`.
