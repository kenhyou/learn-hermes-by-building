# Agent Instructions (AGENTS.md)

This document contains critical instructions and context for AI Assistants (like Antigravity) working on the **LBI-HermesClone** repository.

## Project Goal
- **Learn By Implementation (LBI):** The developer is building a custom clone of the **Hermes Agent** from scratch to learn its architecture and code patterns.
- Do not generate or write the entire codebase at once. Guide the developer step-by-step.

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
