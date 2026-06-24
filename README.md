# Learn Hermes by Building

## Project Overview
**Learn Hermes by Building** is a **Learn By Implementation (LBI)** project: rebuild the **Hermes Agent** from scratch, step by step, to deeply understand its architecture, design patterns, and internal workflows.

> **Disclaimer:** This is an **independent, unofficial learning project** and is **not affiliated with or endorsed by Nous Research**. The code under `references/hermes-agent/` is a third-party snapshot of their Hermes Agent (see [License & Attribution](#license--attribution)).

## Reference Material
A copy of the official Hermes Agent repository is bundled locally to serve as the read-only reference implementation.

- **Reference Directory:** `references/hermes-agent/`
- **Target Version:** Hermes Agent `v0.16.0`
- **Git Tag:** `v2026.6.5` (snapshot; see [`references/hermes-agent/SOURCE_PROVENANCE.md`](references/hermes-agent/SOURCE_PROVENANCE.md))

## Getting Started (learners)
This repo is a reusable **LBI template**: clone it and rebuild Hermes one phase at a time, with an AI assistant as your mentor.

1. Create and activate a Python **virtual environment** at the repo root (required — never use the system Python), then install `pytest`:
   ```sh
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install pytest
   ```
2. Open the repo with your AI coding assistant (Claude Code, etc.) — it reads [AGENTS.md](AGENTS.md) and follows the **Session Start Protocol** automatically.
3. See where you are and what's next (with the venv active):
   ```sh
   python .lbi/check_progress.py
   ```
4. Follow the current phase in the curriculum, writing your code in [`workspace/`](workspace/) (git-ignored, so your work never dirties the template).

- **Curriculum (what to build, phase by phase):** [docs/LBI_roadmap.md](docs/LBI_roadmap.md)
- **Principles, mentor loop & evaluation rubric:** [docs/LBI_guidelines.md](docs/LBI_guidelines.md)
- **Reference subsystem analyses:** [docs/analysis/00-README.md](docs/analysis/00-README.md)
- **Finished sample implementation (compare against, don't copy):** [`example-clone/`](example-clone/) — the full curriculum (Phases 0–10) completed and **tracked in git** as a worked reference. It is self-contained: `python -m pytest example-clone/tests -q` → 34 passing. Write your own code in `workspace/`; reach for `example-clone/` only to check yourself.

## Agent Instructions
Instructions, constraints, and guidelines for AI Assistants (like Antigravity) are documented in [AGENTS.md](AGENTS.md). Every session begins with the **Session Start Protocol** defined there.

## License & Attribution
- The **original work in this repository** (the LBI curriculum, documentation under `docs/`, and the progress tooling in `.lbi/`) is licensed under the [MIT License](LICENSE) © 2026 Ken Hoegun You.
- The **reference code** under [`references/hermes-agent/`](references/hermes-agent/) is the **Hermes Agent by Nous Research**, redistributed unmodified under its own MIT license — see [`references/hermes-agent/LICENSE`](references/hermes-agent/LICENSE). Copyright (c) 2025 Nous Research. This project is not affiliated with Nous Research.

