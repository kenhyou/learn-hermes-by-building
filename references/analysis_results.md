# Hermes Agent v0.16.0 (Tag v2026.6.5) - Technical Analysis Report

This document provides a comprehensive technical analysis of the reference **Hermes Agent** codebase. It acts as the definitive guide and blueprint for the **Learn By Implementation (LBI)** process, helping trace the architecture, design choices, core components, and coding conventions of the reference implementation.

---

## 1. System Architecture Overview

Hermes Agent uses a modular, event-driven, and registry-based architecture. Rather than relying on rigid frameworks, it coordinates core agent loops, pluggable provider adapters, dynamically registered tools, and metadata-driven skills.

```mermaid
graph TD
    User([User / Gateway / CLI]) --> CLI[cli.py / main]
    CLI --> AgentInit[agent/agent_init.py]
    AgentInit --> Agent[run_agent.py / AIAgent]
    
    subgraph Core Engine
        Agent --> Loop[agent/conversation_loop.py]
        Loop --> DB[(SQLite Session DB: hermes_state.py)]
        Loop --> Compressor[agent/context_compressor.py]
    end
    
    subgraph Pluggable Layers
        Loop --> ProviderAdapter{agent/providers/}
        ProviderAdapter --> Anthropic[anthropic_adapter.py]
        ProviderAdapter --> OpenAI[openai_adapter.py]
        ProviderAdapter --> Gemini[gemini_native_adapter.py]
        ProviderAdapter --> Bedrock[bedrock_adapter.py]
        
        Loop --> ToolExecutor[agent/tool_executor.py]
        ToolExecutor --> ToolRegistry[tools/registry.py]
        ToolRegistry --> Tools[Terminal, File, Web, MCP, Media, etc.]
        
        Loop --> SkillManager[tools/skills_tool.py]
        SkillManager --> SkillDocs[~/.hermes/skills/ SKILL.md]
    end
    
    ProviderAdapter --> LLM([External LLM API])
```

### Key Architectural Concepts:
1. **Separation of Core Loop and Agent Shell:** `run_agent.py` contains the `AIAgent` class wrapper, but its heavy business logic (the multi-turn conversation loop) is extracted to `agent/conversation_loop.py` to maintain a clean codebase.
2. **Registry-Driven Extensibility:** Tools are not hardcoded. They register themselves with schemas and decorators in `tools/registry.py`. The agent queries the registry to discover and execute tools.
3. **Progressive Disclosure for Skills:** To keep prompt contexts clean, skills (complex task instructions) are registered in a metadata-only index (`skills_list`). The agent loads the full Markdown contents of a skill (`skill_view`) only when it decides to activate it.
4. **Context Budgeting and Middle-Truncation:** Rather than crashing when the context window is exceeded, the agent runs a recursive compression pass (`agent/context_compressor.py`) that summarizes the middle turns of the conversation while keeping the system prompt, first few turns, and last few turns intact.
5. **Stateful SQLite Session DB:** All state (conversation history, system prompts, current directories, and metadata) is persisted in a SQLite database (`hermes_state.py`). This allows headless gateways or command-line restarts to resume exactly where they left off.

---

## 2. Core Components & Modular Breakdown

### A. The Execution Engine
* **`run_agent.py` / `agent/agent_init.py`:** Initiates the agent, loads configuration variables from `.env`, initializes callback handlers (streaming, reasoning, status, etc.), and sets up the session state.
* **`agent/conversation_loop.py`:** The heart of the agent. Drives a single user turn through the agent loop. It:
  * Manages the iteration budget (up to `max_iterations`, default 90).
  * Calls the active provider adapter.
  * Handles token-counting, cost-tracking, and pricing (`agent/usage_pricing.py`).
  * Parses LLM tool calls, recovers from malformed JSON arguments, executes tools (often in parallel), and appends results.
  * Triggers post-turn hooks, auto-saves trajectories, and prompts background memory reviews.

### B. Pluggable Providers (`agent/`)
Adapters translate the standardized request formats into provider-specific schemas and handle vendor-specific options (e.g., Anthropic's prefix prompt caching, Gemini's schema requirements, Bedrock's credential fetching):
* **`anthropic_adapter.py`**: Handles Claude native API calls and applies cache controls.
* **`gemini_native_adapter.py`**: Handles Vertex/Gemini API interactions.
* **`bedrock_adapter.py`**: Formulates requests for AWS Bedrock.
* **`codex_responses_adapter.py`**: Relays completions through Codex style relays.
* **`chat_completion_helpers.py`**: Standardizes OpenAI-compatible providers (like LM Studio, OpenRouter, DeepSeek).

### C. Extensible Tool System (`tools/` & `model_tools.py`)
* **`tools/registry.py`**: Declares `@registry.register` to capture function parameters, docstrings, and JSON-schemas automatically.
* **`agent/tool_executor.py` / `agent/tool_dispatch_helpers.py`**: Dispatches tools. If a tool call fails, it classifies the error (`agent/error_classifier.py`). It also handles parallel execution of non-overlapping commands (up to 8 threads).
* **`agent/tool_guardrails.py`**: Sanitizes command paths, blocks destructive actions, and detects malicious prompt injections.

### D. Skill-Based Self-Improvement (`skills/` & `tools/skills_tool.py`)
* Skills are represented as folders containing a `SKILL.md` file with a YAML frontmatter.
* The frontmatter specifies the name, description, compatibility platforms, and required environment variables (e.g., API keys).
* **`tools/skills_tool.py`**: Provides two main tools to the agent:
  1. `skills_list`: Returns names and summaries (highly token-efficient).
  2. `skill_view`: Returns the complete Markdown instruction set when the agent explicitly requests it.
* **`tools/skill_manager_tool.py`**: Allows the agent to dynamically create, edit, audit, and save new skills to its local database (`~/.hermes/skills/`) based on execution outcomes.

### E. Gateway and Client Transports (`gateway/` & `tui_gateway/`)
* Contains server adapters that expose the agent as a service.
* Exposes connectors for Matrix, Discord, Slack, Feishu, DingTalk, and Telegram, as well as an interactive console TUI (`cli.py`, `ui-tui/`).

---

## 3. Technology Stack & Dependencies

The project is built on **Python 3.11 to 3.13** (capped below 3.14 to prevent Rust Wheel build failures on pre-releases).

### Core Dependencies (Always Installed)
| Package | Version | Purpose |
| :--- | :--- | :--- |
| `openai` | `==2.24.0` | Standard SDK used directly and as a proxy for other OpenAI-compatible APIs |
| `pydantic` | `==2.13.4` | Data validation, settings management, and structured schema generation |
| `python-dotenv` | `==1.2.2` | Load configuration variables from `.env` files |
| `rich` | `==14.3.3` | Beautiful terminal formatting, syntax highlighting, and progress animations |
| `tenacity` | `==9.1.4` | Robust retry logic with jittered backoff for network/API failures |
| `pyyaml` & `ruamel.yaml` | `==6.0.3` / `==0.18.17` | Parse config files, skill definitions, and frontmatter |
| `prompt_toolkit` | `==3.0.52` | Drives the interactive console shell with autocompletion and menus |
| `croniter` | `==6.0.0` | Scheduling engine for recurring background jobs |
| `Markdown` | `==3.10.2` | Converts Markdown responses to HTML formats for chat clients (Matrix, Slack) |
| `psutil` | `==7.2.2` | Cross-platform process tree discovery and termination (Windows-safe) |
| `fastapi` & `uvicorn` | `>=0.104.0` / `>=0.24.0` | Powers the web dashboard, API layer, and SSE (Server-Sent Events) |

### Lazy Dependencies (Loaded dynamically to keep base install lean)
* **`anthropic` (`==0.86.0`)**: Lazy loaded for native Anthropic API usage.
* **`firecrawl-py` & `exa-py`**: Dynamic scrapers and search APIs.
* **`faster-whisper` & `edge-tts`**: Dynamic local STT (Speech-to-Text) and TTS.
* **`fal-client`**: Image generation.
* **`mautrix` & `discord.py`**: Chat platform connectors.
* **`Pillow` (`==12.2.0`)**: Soft dependency for resizing images before vision calls.

---

## 4. Coding Conventions & Best Practices

### I. Safe File Operations & Encoding
* **Strict UTF-8 Encoding:** Under Ruff rule `PLW1514`, all file reads and writes **must** specify an explicit encoding. Failure to do so defaults to the system locale on Windows (e.g., `cp1252`), which corrupts non-ASCII files.
  ```python
  # Correct
  with open("file.txt", "w", encoding="utf-8") as f:
      f.write(content)
  ```
* **Atomic Writes:** File updates are performed using temporary files and atomic replacements (`utils.atomic_json_write`) to prevent partial write corruptions in case of crashes or interruptions.

### II. Windows Compatibility
* **Process Management:** Never use POSIX-specific process mechanisms like `os.killpg` or checking PID status with `os.kill(pid, 0)`. Instead, use `psutil` which abstracts this safely across Windows, macOS, and Linux.
* **Console Bootstrapper:** `hermes_bootstrap.py` is executed as the absolute first import to force UTF-8 console output modes on Windows.

### III. Surrogate Character Scrubbing
* Clipboard pasting or rich text formatting from other editors can insert lone surrogate unicode codepoints. These crash Python's `json.dumps()` in standard SDKs.
* The codebase actively sanitizes all user messages, tools schemas, and inputs via surrogate scrubbing helpers before processing:
  ```python
  def _sanitize_surrogates(s: str) -> str:
      return s.encode("utf-8", errors="surrogateescape").decode("utf-8", errors="replace")
  ```

### IV. Safe Threading & Interrupt Handling
* Interruptions are thread-safe. Thread identifiers (`threading.current_thread().ident`) are mapped to interrupt signals so concurrent subagents running in separate threads do not interfere with each other.

---

## 5. LBI (Learn By Implementation) Blueprint

To build a custom clone of the Hermes Agent step-by-step, follow this gradual implementation roadmap:

```
[Phase 1: Chat Shell] -> [Phase 2: Single Tool] -> [Phase 3: Core Loop] -> [Phase 4: Registry] -> [Phase 5: Multi-Provider] -> [Phase 6: Advanced (Compression/Skills)]
```

### Phase 1: Basic Chat Shell
1. Initialize a clean Python project.
2. Load configuration from a `.env` file using `python-dotenv`.
3. Create a CLI runner using `prompt_toolkit` or simple `input()` loops.
4. Integrate the `openai` Python SDK to establish a simple conversational connection to an LLM (e.g., Gemini or OpenAI).

### Phase 2: Simple Tool Integration
1. Write two simple functions: `read_file(path)` and `write_file(path, content)` with explicit UTF-8 safety.
2. Pass these tools to the LLM completion API as function-calling definitions.
3. If the model output indicates a tool call, execute the corresponding function in Python and return the result.

### Phase 3: Core Conversation Loop
1. Move the execution logic into a robust while-loop (`conversation_loop`).
2. Add an **Iteration Budget** check (e.g., exit if the model performs more than 5 tool calls in a single turn).
3. Handle basic exceptions: catch API timeouts, connection drops, and invalid JSON returns from the model.

### Phase 4: Decorator-Based Tool Registry
1. Create a `tools/registry.py` module.
2. Implement a `@register` decorator that dynamically extracts Python function signatures, docstrings, and parameter types into JSON schema definitions automatically.
3. Modify the agent so that it queries the registry instead of keeping hardcoded schemas.

### Phase 5: Pluggable Provider System
1. Abstract the LLM interface. Create a base adapter class.
2. Implement two concrete provider classes: `OpenAIProvider` and `GeminiProvider` (or `AnthropicProvider`).
3. Allow the agent to dynamically switch models and providers using configuration flags.

### Phase 6: SQLite Session Database
1. Integrate a SQLite database to save message history, system prompts, and current directories.
2. Ensure that starting a new CLI session can fetch historical context from SQLite and resume execution.

### Phase 7: Context Compression
1. Track prompt token counts.
2. Implement a `ContextCompressor` class that detects when the context window is near exhaustion.
3. Have the compressor run a summary generation over the mid-section of the history and reconstruct a shorter conversation array.

### Phase 8: Markdown Skill System
1. Setup a directory structure for skills.
2. Write a parser that reads a markdown file, parses its YAML frontmatter, and extracts the name/description.
3. Implement `skills_list` and `skill_view` tools, exposing them to the agent.
4. Implement interactive credential capturing if a skill lacks required environment variables.
