# Hermes Agent Analysis: Core Runtime & State Management

This document provides a deep-dive analysis of the core runtime execution flow, the multi-turn conversation loop, and the SQLite-backed state persistence system of the Hermes Agent.

**Scope:** agent initialization & `api_mode` detection, the multi-turn loop lifecycle, and SQLite session persistence (WAL, FTS5, session lineage).

**Source map**
- `run_agent.py` — `AIAgent`; `agent/agent_init.py` — init & `api_mode` resolution.
- `agent/conversation_loop.py` — the loop; `agent/iteration_budget.py` — budget (see [05](05-context-compression.md)).
- `hermes_state.py` — `SessionDB`, schema, WAL fallback, FTS5 + CJK trigram, `parent_session_id` lineage.

**Verified anchors:** `api_mode` is one of `chat_completions`, `codex_responses`, `anthropic_messages`, `bedrock_converse`, `codex_app_server`, set in `agent/agent_init.py:291`. SQLite uses **WAL** for concurrent readers + a single writer, with a `journal_mode=DELETE` fallback on NFS/SMB/FUSE mounts that reject WAL (`hermes_state.py:39-56`). Sessions split on compression via **`parent_session_id` chains** (`hermes_state.py:12`), and message search uses an FTS5 trigram index for CJK (`hermes_state.py:79-81`).

> Related: [03-tool-system.md](03-tool-system.md) (tool dispatch inside the loop), [04-provider-adapters.md](04-provider-adapters.md) (where adapters are dispatched), [05-context-compression.md](05-context-compression.md) (preflight compression).

---

## 1. Agent Initialization & Configuration Lifecycle

When an instance of `AIAgent` is instantiated (via `run_agent.py`'s `AIAgent` class or `agent/agent_init.py`'s `init_agent` function), it goes through a multi-step bootstrapping process.

```mermaid
sequenceDiagram
    participant CLI as cli.py / Main Client
    participant Init as agent/agent_init.py
    participant DB as hermes_state.py (SessionDB)
    participant Model as model_metadata.py
    
    CLI->>Init: init_agent(agent, base_url, model, key, etc.)
    Note over Init: Load env variables via load_hermes_dotenv
    Init->>Init: _install_safe_stdio() [UTF-8 on Windows]
    Init->>Init: Auto-detect api_mode (anthropic_messages, bedrock_converse, codex_responses, codex_app_server, or chat_completions)
    Init->>Model: fetch_model_metadata() [Async background thread for OpenRouter]
    Init->>Init: Set up thread-safe interrupt locks & callback variables
    Init->>Init: Initialize stream scrubbers (StreamingContextScrubber, StreamingThinkScrubber)
    Init->>DB: _ensure_db_session() [Creates SQLite session row if missing]
```

### A. Environment & Config Loading
* **Dotenv Loading:** The agent loads system and custom environment variables from `~/.hermes/.env` and the workspace root `.env` using `hermes_cli.env_loader.load_hermes_dotenv`.
* **Config Resolution:** Configuration details (like API keys, base URLs, disabled toolsets, proxy configurations) are fetched from `cli-config.yaml` or read directly from parameters.

### B. API Mode Auto-Detection
The agent dynamically assigns the `api_mode` based on the provider name and base URL structure to select the correct transport class:
1. **`anthropic_messages`**: Selected if the provider is `anthropic`, the base URL hostname is `api.anthropic.com`, or the endpoint ends with `/anthropic`.
2. **`bedrock_converse`**: Selected if the provider is `bedrock` or the hostname matches AWS Bedrock runtime endpoints.
3. **`codex_responses`**: Selected for Codex-style endpoints (like `openai-codex`, `xai`, OpenRouter's GPT-5 models).
4. **`codex_app_server`**: Selected when the runtime is driven through the Codex app-server transport.
5. **`chat_completions`**: The default fallback for standard OpenAI-compatible endpoints.

### C. Stream Scrubbers Setup
To support clean text streaming to the user while performing background processing, the agent initializes two stateful streaming scrubbers:
* **`StreamingContextScrubber`**: Replaces `<memory-context>...</memory-context>` tags containing raw memory updates, stripping them dynamically out of the user's text feed even if they are split across chunk boundaries.
* **`StreamingThinkScrubber`**: Strips out `<think>...</think>` tags (or other reasoning tokens) from the visible chat output, keeping reasoning details separated for telemetry callbacks.

---

## 2. The Multi-Turn Conversation Loop

The core execution logic resides in `agent/conversation_loop.py` under the function `run_conversation`. It manages the conversation lifecycle for a single user turn, driving the agent through cycles of model inference and tool executions.

```mermaid
graph TD
    Start([run_conversation Started]) --> CleanSurrogates[Scrub Unicode Surrogates]
    CleanSurrogates --> SystemPrompt[Restore / Build System Prompt]
    SystemPrompt --> PreFlightComp{Context near limit?}
    PreFlightComp -- Yes --> Compress[Context Compression Pass]
    Compress -- invalidates & rebuilds active prompt --> LoopStart{Iteration < max_iterations?}
    PreFlightComp -- No --> LoopStart
    
    LoopStart -- Yes --> CallLLM[Call LLM Provider]
    CallLLM --> ParseOutput[Parse Text, Reasoning, Tool Calls]
    ParseOutput --> GotTools{Tool calls present?}
    
    GotTools -- Yes --> ExecTools[Execute Tool Calls in Parallel]
    ExecTools --> FeedResults[Append Results to Message History]
    FeedResults --> LoopStart
    
    GotTools -- No --> ExitLoop([Exit Loop])
    LoopStart -- No --> SummaryPrompt[Force Summary Response]
    SummaryPrompt --> ExitLoop
    
    ExitLoop --> SaveTrajectory[Save JSONL Trajectory]
    SaveTrajectory --> DBUpdate[Update Session DB Counters]
    DBUpdate --> ReviewPrompt{Review trigger reached?}
    ReviewPrompt -- Yes --> Review[Start Background Memory Review]
    ReviewPrompt -- No --> End([Return Final Response])
```

### Detailed Loop Phases:
1. **Input Scrubbing:** Lone Unicode surrogates are stripped to prevent JSON serialization errors in SDKs.
2. **Preflight Context Compression:** Checks estimated tokens. If they exceed the model's context threshold, the compressor summarizes middle messages to shrink context size.
3. **System Prompt Caching:**
   * On first turn, the system prompt is assembled (including `SOUL.md`, the selected project-context file such as `.cursorrules`, platform constraints, etc.) and written to the SQLite DB.
   * On subsequent turns, the system prompt is loaded verbatim from SQLite. This keeps the prompt static so that Anthropic's prefix cache can hit consistently.
   * Preflight compression runs after this restore path and may return a rotated message history plus an updated active system prompt for the compressed session.
4. **LLM Inference:** Executes a request to the configured adapter.
5. **Tool Parsing and Correction:**
   * If a stream cuts off mid-tool call, a retry prompt is injected instructing the model to complete where it left off.
   * If tool arguments are malformed, JSON repair logic is triggered to clean trailing commas, mismatched quotes, or missing keys.
6. **Parallel Tool Execution:**
   * Up to 8 threads execute tool calls in parallel.
   * Overlap checks are performed: if two tool calls modify overlapping file paths, they are serialized to avoid race conditions.
   * Destructive commands are passed through guardrails for validation.
7. **Budget Handling:** If the iteration budget is exhausted (reached `max_iterations`), the agent stops calling tools, injects a warning system message, and makes a final call to prompt a text-only summary from the model.
8. **Post-Turn Trajectory saving:** Saves the full message timeline into a local JSONL trajectory file for diagnostics.

---

## 3. SQLite Session Database & Persistence

The state persistence engine is managed by `SessionDB` in `hermes_state.py`. It uses SQLite to record session histories, metadata, and token usage, enabling persistent sessions across restarts.

### A. SQLite Configuration for High Concurrency
To handle concurrent reads and writes from multiple agent processes, gateways, and background review loops:
* **Write-Ahead Logging (WAL):** Enabled via `PRAGMA journal_mode=WAL` to allow concurrent readers while a write is occurring. `PRAGMA wal_checkpoint(TRUNCATE)` is a periodic/best-effort maintenance step that flushes committed WAL frames and shrinks the WAL file.
* **Immediate Transactions:** Transactions are started with `BEGIN IMMEDIATE` to acquire the WAL write lock immediately.
* **Random-Jitter Backoff:** If the database is locked, rather than blocking for SQLite's default timeout (up to 30s), the Python code releases the lock, sleeps for a random duration (20ms - 150ms), and retries. This breaks convoys and resolves contention quickly.
* **Declarative Columns Reconciliation:** Schema column migrations are handled declaratively. On startup, `SessionDB` queries the live schema using `PRAGMA table_info` and automatically runs `ALTER TABLE ADD COLUMN` for any missing fields declared in `SCHEMA_SQL`.

### B. Core Schema Definitions

#### 1. Table: `sessions`
Stores metadata and aggregated statistics about each user conversation session. The snippet below shows the **key columns (abridged)** from the current tag's DDL, with comments added for readability — Hermes reconciles missing columns at startup via `PRAGMA table_info` + `ALTER TABLE`, so treat the full `SCHEMA_SQL` in `hermes_state.py` as the source of truth.
```sql
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,                   -- "cli", "slack", "telegram", etc.
    user_id TEXT,
    model TEXT,
    model_config TEXT,                      -- JSON representing model configuration overrides
    system_prompt TEXT,                     -- Cached system prompt for prefix cache hit
    parent_session_id TEXT,                 -- Lineage link for branched sessions
    started_at REAL NOT NULL,
    ended_at REAL,
    end_reason TEXT,                        -- "completed", "compression", "error"
    message_count INTEGER DEFAULT 0,
    tool_call_count INTEGER DEFAULT 0,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    cache_write_tokens INTEGER DEFAULT 0,
    reasoning_tokens INTEGER DEFAULT 0,
    cwd TEXT,                               -- Restorable current working directory
    billing_provider TEXT,
    billing_base_url TEXT,
    billing_mode TEXT,
    estimated_cost_usd REAL,
    actual_cost_usd REAL,
    cost_status TEXT,
    cost_source TEXT,
    pricing_version TEXT,
    title TEXT,                             -- User-visible title
    api_call_count INTEGER DEFAULT 0,
    handoff_state TEXT,
    handoff_platform TEXT,
    handoff_error TEXT,
    rewind_count INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (parent_session_id) REFERENCES sessions(id)
);
```

#### 2. Table: `messages`
Stores individual conversation turn records, supporting tool calls and LLM reasoning.
```sql
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    role TEXT NOT NULL,                     -- "user", "assistant", "system", "tool"
    content TEXT,                           -- Content string
    tool_call_id TEXT,                      -- Link to tool call block
    tool_calls TEXT,                        -- JSON-serialized list of tool calls
    tool_name TEXT,                         -- Executed tool name (for tool response messages)
    timestamp REAL NOT NULL,
    token_count INTEGER,
    finish_reason TEXT,
    reasoning TEXT,                         -- Raw reasoning text
    reasoning_content TEXT,
    reasoning_details TEXT,
    codex_reasoning_items TEXT,
    codex_message_items TEXT,
    platform_message_id TEXT,
    observed INTEGER DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1       -- 1 = active, 0 = soft-deleted (rewind/undo)
);
```

#### 3. Table: `compression_locks`
Used to prevent race conditions during context compression. If a background review thread and the main conversation thread attempt to compress context at the same time, this lock ensures only one proceeds and rotates the session ID, avoiding session splitting.
```sql
CREATE TABLE IF NOT EXISTS compression_locks (
    session_id TEXT PRIMARY KEY,
    holder TEXT NOT NULL,                   -- "pid:tid:nonce"
    acquired_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
```

### C. Full-Text Search (FTS) & CJK Text Indexing
To support quick keyword search across message histories, Hermes configures virtual tables:
* **FTS5 Table (`messages_fts`)**: Triggers populate content from `messages` (content, tool name, and arguments) upon insertion.
* **CJK Trigram Index (`messages_fts_trigram`)**: The default SQLite tokenizer splits non-ASCII characters incorrectly. Hermes creates a trigram FTS table (`tokenize='trigram'`) that indexes CJK (Chinese, Japanese, Korean) characters in overlapping 3-byte sequences, allowing native substring matches for multi-byte scripts.

## LBI takeaways

1. Restore or build the cached system prompt before compression and provider calls; session continuity depends on exact prompt bytes.
2. Keep `api_mode` as a small explicit transport enum separate from provider/model names.
3. Use SQLite WAL plus short write timeouts and jittered `BEGIN IMMEDIATE` retries for gateway-style concurrency.
4. Model compression as session lineage with `parent_session_id`, not as destructive in-place history rewriting.
5. Keep live schema snippets current or clearly marked abridged; session persistence becomes a cross-surface contract quickly.
