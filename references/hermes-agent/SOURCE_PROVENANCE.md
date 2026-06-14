# Source Provenance

This directory is a **snapshot** of the upstream Hermes Agent source, used as the read-only reference implementation for the LBI-HermesClone rebuild. Its own `.git/` history has been **removed** so it is not a nested git repository; this file records exactly where the snapshot came from.

| Field | Value |
|-------|-------|
| Upstream repository | https://github.com/NousResearch/hermes-agent.git |
| Release version | **v0.16.0** |
| Git tag | **`v2026.6.5`** |
| Commit (tag points at) | `3c231eb3979ab9c57d5cd6d02f1d577a3b718b43` |
| Commit date | 2026-06-05 17:55:43 -0700 |
| Commit subject | `chore: release v0.16.0 (2026.6.5) (#40206)` |
| Checkout state | detached HEAD at tag `v2026.6.5` |
| `.git/` removed on | 2026-06-14 |

## Notes

- Treat this directory as **read-only reference material**. Do not edit the snapshot; the LBI rebuild lives in the repository root.
- To restore the original git history or re-fetch the exact source:

  ```sh
  git clone https://github.com/NousResearch/hermes-agent.git
  cd hermes-agent
  git checkout v2026.6.5        # == commit 3c231eb3979ab9c57d5cd6d02f1d577a3b718b43
  ```

- The version/tag are also referenced in the project's [`README.md`](../../README.md) and [`AGENTS.md`](../../AGENTS.md), and analysis `file:line` anchors under [`docs/analysis/`](../../docs/analysis/) are pinned to this commit.
