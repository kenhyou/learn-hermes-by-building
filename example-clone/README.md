# example-clone/ — a finished reference implementation

This is a **completed, committed** worked example of the full
[`../docs/LBI_roadmap.md`](../docs/LBI_roadmap.md) curriculum (Phases 0–10) — the
Hermes agent rebuilt from scratch. Unlike [`../workspace/`](../workspace/) (the
git-ignored scratch dir where a learner writes their own clone), this directory
is **tracked in git** so it can serve as a reference to compare against.

> Learning the material? Write your own code in `../workspace/`, not here. The
> progress harness (`python .lbi/check_progress.py`) runs `workspace/tests/`,
> not this snapshot.

## Layout — mirrors Hermes's flat root

Matches the reference structure (`references/hermes-agent/`):

```
example-clone/
├── run_agent.py        # the AIAgent shell / entry + provider/loop wiring
├── conftest.py         # puts this dir on sys.path so tests use flat imports
├── agent/              # conversation_loop, context_compressor, system_prompt,
│                       #   memory_manager, session_db, background_review, skills, ...
├── tools/              # registry, discovery, calculator, skill_manage
├── gateway/            # platforms/ (base + slack), stream_consumer, gateway
└── tests/              # one acceptance test per phase (test_phase0..10)
```

## Running the tests standalone

This snapshot is self-contained — run its suite directly:

```sh
python -m pytest example-clone/tests -q        # 34 tests, all green
```

## Trying it against a real backend

The seams are ready for live use:

- **LLM:** `GEMINI_API_KEY=... PROVIDER=gemini python example-clone/manual_gemini_check.py`
  (or `PROVIDER=openai` with `OPENAI_API_KEY`).
- **Messenger:** the `gateway/` Slack adapter takes an injected transport; wire a
  real `slack_sdk` client to `SlackAdapter(transport, bot_token=...)`.
