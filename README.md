# LBI-HermesClone (Learn By Implementation: Hermes Agent Clone)

## Project Overview
This project is dedicated to **Learn By Implementation (LBI)**. The core objective is to build a custom clone of the **Hermes Agent** from scratch. By writing the codebase step-by-step and replicating the agent's functionality, the developer aims to deeply understand its architecture, design patterns, and internal workflows.

## Reference Material
A copy of the official Hermes Agent repository is cloned locally to serve as the reference implementation.

- **Reference Directory:** `references/hermes-agent/`
- **Target Version:** Hermes Agent `v0.16.0`
- **Git Tag:** `v2026.6.5` (Checked out at this tag under the reference directory)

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

## Agent Instructions
Instructions, constraints, and guidelines for AI Assistants (like Antigravity) are documented in [AGENTS.md](AGENTS.md). Every session begins with the **Session Start Protocol** defined there.

