# Hermes Agent Analysis: Batch & Eval

The research-facing side of Hermes: generating agent **trajectories** at scale, compressing them to a token budget for training, sampling toolsets by distribution, and running SWE-style evaluations — all reusing the same `AIAgent`.

**Scope:** the batch runner, trajectory compression, toolset distributions, and the SWE eval runner.

**Source map**
- `batch_runner.py` — multiprocessing batch runner: dataset loading, parallel batches, checkpoint/resume, trajectory output, tool-usage stats.
- `trajectory_compressor.py` — post-process trajectories to fit a token budget while preserving training signal.
- `toolset_distributions.py` — `DISTRIBUTIONS`, `get_distribution()`, `list_distributions()`; probabilistic toolset sampling per prompt.
- `mini_swe_runner.py` — SWE runner emitting Hermes trajectory format.
- `toolsets.py` — `validate_toolset` and toolset composition (shared with the runtime).

> Related: [05-context-compression.md](05-context-compression.md) (in-session compression vs. offline trajectory compression — different code, same idea), [03-tool-system.md](03-tool-system.md) (toolsets), [02-runtime-and-state.md](02-runtime-and-state.md) (the `AIAgent` each batch worker forks).

---

## 1. Batch runner

`batch_runner.py` runs the agent across many prompts from a dataset (`batch_runner.py:5-11`):
- **Dataset loading & batching** from JSONL.
- **Parallel batch processing** with **multiprocessing** (process-level, not the in-turn thread pool used for tool calls).
- **Checkpointing** for fault tolerance and **`--resume`** of interrupted runs.
- **Trajectory saving** in training format (`from`/`value` pairs).
- **Tool-usage statistics** aggregated across all batches.

```bash
python batch_runner.py --dataset_file=data.jsonl --batch_size=10 --run_name=my_run
python batch_runner.py ... --resume                       # resume an interrupted run
python batch_runner.py ... --distribution=image_gen       # sample a specific toolset mix
```

Like every entry point, it imports `hermes_bootstrap` first for Windows UTF-8 stdio, with a graceful fallback when bootstrap isn't yet installed (`batch_runner.py:23-32`; see [14-glossary-and-conventions.md](14-glossary-and-conventions.md)).

## 2. Toolset distributions

`toolset_distributions.py` controls **which toolsets each prompt gets** during data generation. A distribution maps toolset names → selection probability (%), normalized if they don't sum to 100 (`toolset_distributions.py:5-10`):

```python
# toolset_distributions.py:29
DISTRIBUTIONS = {
    "default": { "description": "All available tools, all the time", ... },
    # plus image_gen, research, science, development, safe, ...
}
```

`get_distribution(name)` and `list_distributions()` are the public API; selections are validated against real toolsets via `validate_toolset` (`toolset_distributions.py:24`). This lets a run deliberately skew toward, say, image-generation or research tools to produce targeted training data.

## 3. Trajectory compression

`trajectory_compressor.py` post-processes **completed** trajectories to fit a target token budget while preserving training signal (`trajectory_compressor.py:5-14`). The strategy parallels the in-session compressor but is offline and structural:

1. **Protect first turns** (system, human, first gpt, first tool).
2. **Protect last N turns** (final actions and conclusions).
3. **Compress middle turns only**, starting from the 2nd tool response.
4. Compress **only as much as needed** to fit under target.
5. Replace the compressed region with a **single human summary message**.
6. **Keep remaining tool calls intact** so the model continues working after the summary.

```bash
python trajectory_compressor.py --input=data/my_run
python trajectory_compressor.py --input=data/trajectories.jsonl --sample_percent=15
python trajectory_compressor.py --input=... --target_max_tokens=16000 --output=compressed.jsonl
```

Contrast with [05-context-compression.md](05-context-compression.md): the runtime compressor keeps a live conversation under the model's context window mid-session; this one shapes finished episodes for training. Same head/middle/tail instinct, different lifecycle.

## 4. SWE eval runner

`mini_swe_runner.py` runs SWE-style tasks and emits results in the **Hermes trajectory format**, so software-engineering evaluations slot into the same trajectory tooling (compression, stats) as batch generation.

---

## LBI takeaways

1. The eval/data path **reuses the same `AIAgent`** — batch is "run the agent N times in parallel processes," not a separate engine.
2. Use **multiprocessing** for batch parallelism (isolation, fault tolerance) and **checkpoint/resume** for long runs.
3. Make toolset exposure a **sampled distribution** so generated data has controllable tool diversity.
4. Keep **two** compressors: one online (context window) and one offline (training budget) — both protect head+tail and summarize the middle.
