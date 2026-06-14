# Hermes Agent Analysis: Context Compression & Budget Management

This document details how the Hermes Agent avoids context window exhaustion on long conversations using lossy compression algorithms, and how it tracks execution budgets to prevent runaway loops.

**Scope:** two-stage in-session context reduction (deterministic pruning + LLM summarization) and the per-agent iteration budget.

**Source map**
- `agent/context_compressor.py` — pre-pass pruning + head/tail/middle summarization.
- `agent/conversation_compression.py` — vision-aware conversation summarization.
- `agent/iteration_budget.py` — `IterationBudget`, consume/refund.

**Budget anchors** (`agent/iteration_budget.py:5-29`): the parent's `IterationBudget` is capped at `max_iterations` (**default 90**); each delegated subagent gets an independent budget capped at `delegation.max_iterations` (**default 50**), so total iterations across parent + subagents can exceed the parent's cap. `execute_code` (programmatic tool calling) iterations are **refunded** via `refund()` so they don't eat the budget.

> Related: [02-runtime-and-state.md](02-runtime-and-state.md) (preflight compression in the loop), [13-batch-and-eval.md](13-batch-and-eval.md) (the offline trajectory compressor — same head/tail/middle instinct, different lifecycle).

---

## 1. Context Compression Engine (`agent/context_compressor.py`)

When conversation turns accumulate, the token payload can overwhelm LLM endpoints or become excessively expensive. Hermes implements a two-stage context reduction mechanism: a cheap pre-pass parser followed by an LLM-driven summarizer.

```
                    [Context Token Threshold Reached]
                                   |
                                   v
                      [Pruning Pass (Deterministic)]
                      ├── Prune old tool results -> 1-line summary
                      ├── Deduplicate identical read_file calls
                      └── Truncate large tool arguments JSON
                                   |
                                   v
                     [Summarization Pass (LLM-driven)]
                      ├── Keep head (System + first exchange)
                      ├── Keep tail (Most recent budget window)
                      └── Summarize middle window via auxiliary model
                                   |
                                   v
                     [Reconstruct Message History]
                      └── [Summary Preamble] + [Summary Text] + [Tail turns]
```

### A. Pre-Pass Pruning (No LLM Cost)
Before calling the summarization LLM, the agent runs a fast, deterministic cleanup pass:
1. **Tool Result Summarization (`_summarize_tool_result`)**: Instead of deleting old tool outcomes or replacing them with generic placeholders, it replaces long results with informative 1-line summaries describing the actions (e.g. `[terminal] ran 'pytest' -> exit 0, 14 lines output`).
2. **Read Deduplication:** If the model read a file multiple times throughout the history, the compressor drops the older, identical read results and retains only the latest full content block.
3. **Safe Argument Truncation (`_truncate_tool_call_args_json`)**: Large arguments (such as long file contents passed inside a `write_file` tool call) are truncated to save token space. The helper parses the arguments, truncates only the string fields, and re-serializes the JSON. This ensures the JSON formatting remains valid, preventing HTTP 400 validation failures from endpoints.

### B. Conversation Segments & LLM Summarization
If pruning is not enough, the compressor divides the message history into three distinct segments:
* **Head (System & First Exchange)**: Preserved to keep the initial goal and system framing clear.
* **Tail (Most Recent Turns)**: Preserved up to a configurable token budget (`tail_token_budget`, e.g. 20K tokens) to retain the immediate short-term context.
* **Middle (Turns to Compact)**: The turns between the Head and Tail are summarized.

An auxiliary model (or the main model as fallback) is called with a structured system prompt, prompting it to produce a Markdown summary detailing the following sections:
* `## Active Task`
* `## Resolved User Asks`
* `## Pending User Asks`
* `## Remaining Work`
* `## Key System/Environment Facts`
* `## Workspace Code / Directory Facts`

### C. Summary Injection & Reference Alignment
* **Reference Preamble**: The generated Markdown summary is prefixed with `SUMMARY_PREFIX` (which warns the LLM to treat the summary strictly as *background reference* rather than active instructions, avoiding repeating completed tasks).
* **Iterative Summaries**: If context compression is triggered again later, the previous summary is passed back to the summarizer, allowing it to iteratively update the summary without losing key context from earlier runs.
* **Thrashing Backoff**: If compression does not free up at least 10% of the token space, the controller halts compression, avoiding infinite compaction loops.

---

## 2. Iteration & Budget Management (`agent/iteration_budget.py`)

To prevent subagent delegation or recursive tool calling from looping indefinitely, the execution runs under a thread-safe `IterationBudget` tracker.

* **Consume-and-Limit**: At every turn in `conversation_loop.py`, the agent calls `budget.consume()`. If the total turns exceed the maximum limit (default 90 for the main agent, default 50 for subagents), the consumer returns `False`, halting tool execution.
* **Turn Refunds (`refund()`)**: Certain housekeeping tasks or code executions that act as minor checks rather than distinct turns can request an iteration refund. This prevents administrative tools from consuming the model's action budget.
* **Budget Grace Call**: When the budget is fully exhausted, the loop does not fail silently. Instead, the agent injects a warning message and grants **one final API call** (`_budget_grace_call`), requesting a text-only summary from the model to explain the current state.

## LBI takeaways

1. Keep context compression as a two-stage pipeline: deterministic pruning first, LLM summarization only when needed.
2. Preserve head and tail messages verbatim; summarize the middle where long-running context usually accumulates.
3. Make summaries explicitly background reference, not new active instructions.
4. Use compression locks and session lineage so compaction is safe under gateway/background concurrency.
5. Track iteration budget separately from token budget; runaway tool loops and context overflow need different controls.
