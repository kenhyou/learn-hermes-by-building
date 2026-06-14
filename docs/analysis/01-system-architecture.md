# Hermes Agent Analysis: System Architecture & Data Flows

This document provides a high-level architectural overview of the Hermes Agent, detailing its system topology, component mapping, core data flows, and foundational design patterns.

**Scope:** the whole-system map — local, gateway, API/editor, cron, and batch surfaces converging on `AIAgent`, component topology, and end-to-end data flows. This is the orientation doc; every other file zooms into one box on this map.

**Source map**
- `run_agent.py` — the `AIAgent` orchestrator all entry points instantiate.
- `cli.py`, `ui-tui/`, `tui_gateway/` — local terminal surfaces.
- `gateway/run.py`, `gateway/session.py`, `gateway/platforms/api_server.py`, `gateway/platforms/`, `plugins/platforms/` — messaging gateway and HTTP/OpenAI-compatible server surfaces.
- `acp_adapter/entry.py`, `acp_adapter/server.py` — editor-facing Agent Client Protocol.
- `cron/scheduler.py`, `cron/jobs.py`, `batch_runner.py`, `mini_swe_runner.py` — scheduled and research/eval entry paths.
- `agent/conversation_loop.py` — the extracted core loop; `agent/tool_executor.py` — dispatch.
- `hermes_state.py` — session persistence shared across entry points.

**Design invariants** (per upstream architecture docs): a platform-agnostic core (one `AIAgent` serves CLI, gateway, API server, ACP, cron, and batch), **prompt stability** (the system prompt is restored from SQLite and only rebuilt on explicit invalidation paths such as compression), **observable execution** (tool calls visible via callbacks), **interruptibility** (cancellable API/tool ops), and **profile isolation** (named profiles run concurrently with separate config/sessions/gateway).

> Related: read [15-request-lifecycle.md](15-request-lifecycle.md) for an end-to-end walkthrough, then [02-runtime-and-state.md](02-runtime-and-state.md) for the loop internals; see [00-README.md](00-README.md) for the dependency map across all docs.

---

## 1. System Topology & Component Diagram

Hermes uses a decoupled, event-driven architecture that separates user-facing surfaces from the stateful execution engine (agent core). Some surfaces are interactive (CLI/TUI, gateway, ACP, API server); others are autonomous or research-facing (cron, batch/eval).

```mermaid
graph TD
    %% Surfaces & Intake
    User([User / External Client]) --> TUI[ui-tui / CLI Shell]
    User --> Gateways[Gateway / Platform Adapters]
    User --> API[API Server / OpenAI-compatible HTTP]
    User --> ACP[ACP Editor Adapter]
    Cron[Cron Scheduler] --> SessionMgr
    Batch[Batch / SWE Eval] --> AgentShell
    
    %% Session & Shell Layer
    TUI --> SessionMgr[SessionManager]
    Gateways --> SessionMgr
    API --> SessionMgr
    ACP --> SessionMgr
    SessionMgr --> SessionState[(Session Database: SQLite)]
    
    %% Agent Core Execution Layer
    SessionMgr --> AgentShell[AIAgent run_agent.py]
    AgentShell --> CoreLoop[Conversation Loop conversation_loop.py]
    
    %% Helper Subsystems
    CoreLoop --> Providers[Provider Adapter Layer]
    CoreLoop --> ToolSystem[Tool Dispatcher & Registry]
    CoreLoop --> ContextComp[Context Compressor]
    CoreLoop --> Skills[Skill Manager]
    
    %% Integrations
    Providers --> LLM[External LLM Providers]
    ToolSystem --> Exec[Tool Execution Threads]
```

---

## 2. Key Component Responsibilities

| Component / Layer | Primary Files | Responsibility |
| :--- | :--- | :--- |
| **CLI / TUI Shell** | `cli.py`, `ui-tui/` | Renders user interfaces, manages input buffers, handles keystrokes, and executes local commands (e.g. `/quit`). |
| **Multi-Platform Gateways** | `gateway/`, `plugins/platforms/` | Bridges external messengers (Slack, Telegram, Matrix, Discord plugin, etc.) to the agent session pipeline. |
| **API / Editor Surfaces** | `gateway/platforms/api_server.py`, `acp_adapter/` | Exposes HTTP/WebSocket, OpenAI-compatible chat, and Agent Client Protocol views over the same sessions. |
| **Autonomous / Research Surfaces** | `cron/`, `batch_runner.py`, `mini_swe_runner.py` | Runs scheduled jobs and large-scale eval/data generation while reusing `AIAgent`. |
| **Session & State Store** | `hermes_state.py` | Manages the SQLite database containing message history, configuration profiles, file checkpoints, and active locks. |
| **Agent Interface** | `run_agent.py` | Exposes the high-level agent runtime shell (`AIAgent`), loads environment settings, and binds diagnostic logging. |
| **Core Conversation Loop** | `agent/conversation_loop.py` | Manages multi-turn execution loops, parses tool invocations, handles errors, and streams tokens. |
| **Context Compression** | `agent/context_compressor.py` | Measures token budget and performs deterministic file pruning and LLM-driven mid-turn summarization. |
| **Extensible Tool Registry** | `tools/registry.py`, `agent/tool_executor.py` | Dispatches dynamically registered functions, enforces security paths, and controls parallel thread pools. |
| **Skill Engine** | `tools/skills_tool.py`, `tools/skill_manager_tool.py` | Integrates Markdown instruction guidelines and manages local autonomous skill updates. |

---

## 3. Core Execution Data Flow

The sequence below illustrates a single user interaction turn, from the initial input event to the streaming of the final response:

```
[User Input]
     │
     ▼
[Platform Adapter] (Intake, media extraction, and formatting)
     │
     ▼
[Session Manager] (Acquires sqlite lock, resumes session transcript)
     │
     ▼
[Conversation Loop] (Tracks iteration budget, starts active turn)
     │
     ├─► [Context Compressor] (Truncates paths, summarizes middle if near limit)
     │
     ├─► [LLM Client Adapter] (Assembles prompt, calls API, parses tools payload)
     │
     ▼
[Tool Dispatcher] (Executes functions, handles exceptions, returns results)
     │
     ├─► Yes (Next loop iteration with tool outcome history) ───► [Conversation Loop]
     │
     └─► No (Generation complete, text finalized)
             │
             ▼
[Stream Consumer] (Handles fresh-final or edits-in-place, flushes buffers)
             │
             ▼
[User UI / Output Channel]
```

### Detailed Sequence Phase Breakdown

#### A. Intake & Session Setup
1. A surface receives input: CLI prompt, gateway event, API request, ACP editor turn, cron fire, or batch prompt.
2. Surface-specific code normalizes media, platform metadata, and delivery context into the session pipeline; gateway adapters use markers such as `MEDIA:<path>` for temporary media.
3. The session manager queries SQLite for active state, current directory (`cwd`), selected model configuration, cached system prompt, and historical transcript when the surface is session-backed.

#### B. Execution & Tool Evaluation
1. The `conversation_loop` starts and registers an execution turn with the `IterationBudget` tracker.
2. The `ContextCompressor` checks the current token count. If it exceeds the safety threshold, it runs a pre-pass truncation followed by an LLM summarization of past turns.
3. Provider runtime resolution selects provider/model/credentials and `api_mode`; the active adapter merges the system prompt, historical messages, and available tool schemas into the target vendor's API payload.
4. The LLM response is parsed. If tool arguments are returned, the `ToolExecutor` validates parameters against schemas, runs security checks, and spawns execution threads (executing up to 8 non-overlapping tasks concurrently).
5. Tool outputs are captured, sanitized of surrogate characters, and appended to the message history. The loop then runs another turn.

#### C. Delivery & Termination
1. Once the model outputs a final text response instead of further tool calls, the conversation loop terminates.
2. The final text is routed through the `GatewayStreamConsumer`, which formats code blocks, splits long chunks, and flushes the text to the chat window.
3. The session manager updates the SQLite database with the new conversation history and releases runtime execution locks.

---

## 4. Key Design Patterns & Guiding Principles

* **Registry-Based Extension**: Tools and adapters are not hardcoded. They register dynamically via Python decorators (`@registry.register`), allowing modules to be modified without altering the core loop.
* **Progressive Disclosure**: Detailed skill descriptions are not loaded into the system prompt by default. Instead, only a lightweight index is exposed initially. The agent must call a `skill_view` tool to fetch full instruction sets, saving prompt token space.
* **Atomic Operations**: State updates write to temporary files first before atomic replacement, protecting against database corruption in the event of hard crashes.
* **UTF-8 Conformity & OS Abstraction**: All file accesses explicitly declare UTF-8 encoding (enforcing Ruff `PLW1514`), and system process utilities rely on cross-platform abstractions (`psutil` instead of `os.killpg`), ensuring compatibility across macOS, Linux, and Windows.

## LBI takeaways

1. Start with `AIAgent` as the platform-agnostic core, then add surfaces around it instead of forking one loop per UI.
2. Treat CLI, gateway, API server, ACP, cron, and batch as different intake/delivery shells over the same runtime contract.
3. Keep provider calls, tool dispatch, compression, prompt assembly, and persistence as separable subsystems with explicit handoffs.
4. Preserve prompt stability and observability from the first implementation phase; both affect correctness and cost.
