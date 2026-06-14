# Hermes Agent Analysis: Provider & LLM Client Adapter Layer

This document details how the Hermes Agent abstracts different Large Language Model (LLM) APIs, translates prompt structures, manages token-streaming callbacks, and resolves API compatibility quirks.

**Scope:** the `(provider, model)` resolver, per-vendor adapters, credential sourcing, and quirk sanitization.

**Source map**
- `agent/conversation_loop.py` — adapter dispatch point; `agent/chat_completion_helpers.py` — OpenAI-compatible wrapper + retries.
- `agent/anthropic_adapter.py`, `gemini_native_adapter.py`, `gemini_cloudcode_adapter.py`, `codex_responses_adapter.py`, `bedrock_adapter.py` — per-vendor adapters.
- `agent/credential_sources.py`, `agent/credential_pool.py` — credential seeding & pooling.
- `agent/error_classifier.py` — API error classification / failover; `tools/schema_sanitizer.py` — per-vendor schema quirks.

**Credential sources** (`agent/credential_sources.py:3-15`): the pool is seeded from many readers — `env:<VAR>` (`os.environ` / `~/.hermes/.env`), `hermes_pkce` (`~/.hermes/.anthropic_oauth.json`), `qwen-cli` (`~/.qwen/oauth_creds.json`), `config:<name>` (custom providers), and `model_config` (`model.api_key` when `model.provider == "custom"`). Each source has its own `credential_pool._seed_from_*` reader, and `hermes auth remove <provider> <N>` must keep a removed entry gone.

> Related: [02-runtime-and-state.md](02-runtime-and-state.md) (`api_mode` detection drives adapter choice), [11-media-voice-image-video.md](11-media-voice-image-video.md) (same provider/registry shape for media), [14-glossary-and-conventions.md](14-glossary-and-conventions.md) (`api_mode` definition).

---

## 1. Unified Adapter Interface & Request Serialization

Hermes Agent translates its internal OpenAI-style message schema into provider-specific payloads. This translation is managed in transport and adapter modules (located in `agent/` and `providers/` directories).

```
               [AIAgent.run_conversation]
                           |
                           v
               [agent/conversation_loop.py]
                           |
                           v
              [chat_completion_helpers.py]
                           |
                           +---> (Build Args: build_api_kwargs)
                           +---> (Execute Call: interruptible_api_call)
                           |
            +--------------+--------------+
            |                             |
            v                             v
[agent/anthropic_adapter.py]   [agent/chat_completion_helpers.py]
            |                             |
            v                             v
   Anthropic Messages API       OpenAI-Compatible Providers
   (Claude 3.x, 4.x, Bedrock)   (DeepSeek, Moonshot, LM Studio, etc.)
```

### A. Payload Builders (`build_api_kwargs`)
* **Standardizing Inputs:** Translates standard conversation arrays (containing `role` and `content`) and `tools` lists.
* **Token Budget Management:** Normalizes `max_tokens` requests to ensure they are positive, finite integers (which prevents HTTP 400 errors, especially in the Anthropic Messages API).
* **Speed Overrides:** Supports dynamic speed selection (e.g. `speed: "fast"` fast-mode beta for Opus 4.6).

---

## 2. Dynamic Provider Adapters

### A. Anthropic Messages Adapter (`agent/anthropic_adapter.py`)
This adapter handles native Anthropic API keys, OAuth tokens, and AWS Bedrock/Azure Foundry proxies.

#### 1. OAuth and Bearer Authorization
* **OAuth Detection:** Identifies OAuth tokens (using prefix signatures like `sk-ant-oat-*`, `cc-`, or `eyJ`) and wraps requests in Bearer auth.
* **Claude Code Spoofing:** OAuth requests require Claude Code CLI user-agent headers. Hermes dynamically checks the local version of `claude` (using `_detect_claude_code_version`) to match current API expectations.
* **Entra ID Refresh (Azure Foundry):** If Microsoft Entra ID authentication is used on Azure, the adapter injects an `httpx` hook that fetches fresh JSON Web Tokens (JWT) on every outbound request, bypassing static SDK key limits.

#### 2. Adaptive Thinking & Budgets
* **Effort Mapping:** Maps Hermes's reasoning effort levels (`max`, `xhigh`, `high`, `medium`, `low`) to Anthropic's adaptive-thinking `output_config.effort` options.
* **Sampling Parameter Stripping:** On Opus 4.7+, when adaptive thinking is active, passing temperature, `top_p`, or `top_k` returns a 400 error. The adapter strips these parameters entirely from the request.
* **Thinking Tokens Calculation:** Thinking tokens count against the overall output token ceiling. The adapter looks up maximum outputs (e.g., 128k for Opus 4.7/4.8) to automatically expand output limits when reasoning is enabled.

#### 3. Bedrock Claude Integration (`build_anthropic_bedrock_client`)
Instead of routing Bedrock Claude requests through the basic AWS Converse API, Hermes uses the native `AnthropicBedrock` client. This unlocks:
* Anthropic prompt caching (reducing prompt cost by ~75%).
* Thinking budgets and adaptive reasoning.
* 1M-context window expansions (using the `context-1m-2025-08-07` beta header).

---

## 3. Compatibility Quirks & Sanitization Matrix

Different LLM providers enforce distinct constraints on schemas and message replays. Hermes implements dynamic workarounds for these quirks:

| Provider / Endpoint | Detected Constraint | Hermes Resolution / Workaround |
| :--- | :--- | :--- |
| **xAI (`api.x.ai` / responses)** | Rejects JSON Schema validations containing `pattern` or `format`. Rejects enum values containing `/`. | deep-copies tool definitions and strips `pattern`, `format`, and `/` enums using `tools/schema_sanitizer.py`. |
| **Kimi / Moonshot / DeepSeek** | Replay turns require prior thinking blocks (`reasoning_content`) to prevent HTTP 400 ("thinking must be passed back"). | Identifies Kimi/DeepSeek endpoints and replays unsigned thinking blocks verbatim during tool turns. |
| **MiniMax (`/anthropic`)** | Fails requests that include `fine-grained-tool-streaming` and `context-1m` beta headers. Requires Bearer Auth. | Strips these beta headers from the client configuration and wraps credentials in Bearer authorization. |
| **Azure AI Foundry** | Requires `api-version` parameters and rejects standard Anthropic auth headers. | Injects default query `{"api-version": "2025-04-15"}` and uses Bearer authorization. |
| **Ollama** | Small context sizes crash tool-use completions. | Warns users if Ollama's `num_ctx` is under 65,536 tokens. |

---

## 4. Streaming Callbacks & TTS Pipelines

The streaming execution path in `agent/conversation_loop.py` uses callbacks to stream text chunk-by-chunk. This is crucial for:
1. **Low-Latency Text-to-Speech (TTS):** Streaming deltas are passed directly to speech generators to start voice synthesis before the entire assistant response is compiled.
2. **Commentary Scrubbing:** In voice or gateway modes, the scrubbers (`StreamingContextScrubber` and `StreamingThinkScrubber`) process streamed characters in a buffer to remove background updates and internal reasoning blocks from the user's audio or text channel in real-time.
