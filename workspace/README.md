# workspace/ — your Hermes clone lives here

This is where **you** (the learner) write the code as you work through
[`../docs/LBI_roadmap.md`](../docs/LBI_roadmap.md). It is intentionally **git-ignored**
(except this README) so your in-progress clone never dirties the template's history —
anyone can clone the repo and start fresh.

## Layout — mirror Hermes's flat root

Match the reference structure (`references/hermes-agent/`) so finishing the
curriculum also makes you fluent in the real codebase:

```
workspace/
├── run_agent.py        # the AIAgent shell / entry
├── agent/              # conversation_loop.py, context_compressor.py, system_prompt.py, ...
├── tools/              # registry.py, tool_executor.py, ...
├── gateway/            # platform adapters, stream consumer
└── tests/              # one acceptance test per phase
    ├── test_phase0.py
    ├── test_phase1.py
    └── ...
```

## Acceptance tests

Each phase has an acceptance test at `workspace/tests/test_phase<N>.py` (see the
phase's "Acceptance test" line in the roadmap). The progress checker runs them:

```sh
python .lbi/check_progress.py        # run phase tests + show where you are
```

A passing test is **necessary but not sufficient** — your mentor also asks the
phase's comprehension questions before marking it done
(see [`../docs/LBI_guidelines.md`](../docs/LBI_guidelines.md) §7).
