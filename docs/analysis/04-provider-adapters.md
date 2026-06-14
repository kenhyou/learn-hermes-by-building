# Hermes Agent Analysis: Provider & LLM Client Adapter Layer

This document details how the Hermes Agent abstracts different Large Language Model (LLM) APIs, translates prompt structures, manages token-streaming callbacks, and resolves API compatibility quirks.

**Scope:** runtime provider/model resolution, `api_mode` selection, model-provider plugins, credential sourcing, per-vendor adapters, and quirk sanitization.

**Source map**
- `hermes_cli/runtime_provider.py` — runtime provider/model resolution from CLI flags, config, profiles, plugins, and fallbacks.
- `providers/`, `plugins/model-providers/`, `hermes_cli/providers.py` — provider profile registry and bundled/user provider plugin discovery.
- `agent/conversation_loop.py` — adapter dispatch point; `agent/chat_completion_helpers.py` — OpenAI-compatible wrapper + retries.
- `agent/anthropic_adapter.py`, `gemini_native_adapter.py`, `gemini_cloudcode_adapter.py`, `codex_responses_adapter.py`, `bedrock_adapter.py` — per-vendor adapters.
- `agent/credential_sources.py`, `agent/credential_pool.py` — credential seeding & pooling.
- `agent/error_classifier.py` — API error classification / failover; `tools/schema_sanitizer.py` — per-vendor schema quirks.

**Credential sources** (`agent/credential_sources.py:3-15`): the pool is seeded from many readers — `env:<VAR>` (`os.environ` / `~/.hermes/.env`), `claude_code` (`~/.claude/.credentials.json`), `hermes_pkce` (`~/.hermes/.anthropic_oauth.json`), `device_code` (`auth.json` providers), `qwen-cli` (`~/.qwen/oauth_creds.json`), `gh_cli`, `config:<name>` (custom providers), `model_config` (`model.api_key` when `model.provider == "custom"`), and `manual` (`hermes auth add`). Each source has its own `credential_pool._seed_from_*` reader, and `hermes auth remove <provider> <N>` must keep a removed entry gone.

> Related: [02-runtime-and-state.md](02-runtime-and-state.md) (`api_mode` detection drives adapter choice), [11-media-voice-image-video.md](11-media-voice-image-video.md) (same provider/registry shape for media), [14-glossary-and-conventions.md](14-glossary-and-conventions.md) (`api_mode` definition).

---

## 1. Runtime Provider Resolution

Before any adapter serializes messages, Hermes resolves an effective runtime: provider id, model id, base URL, API key source, `api_mode`, context length, reasoning config, fallback providers, and auxiliary-model routes. The important split for an LBI rebuild is:

| Layer | Files | Responsibility |
|-------|-------|----------------|
| Runtime resolver | `hermes_cli/runtime_provider.py`, `hermes_cli/model_switch.py`, `hermes_cli/auth.py` | Merge CLI flags, `config.yaml`, profiles, model-switch state, credentials, and fallback provider settings into one effective runtime. |
| Provider registry | `providers/`, `plugins/model-providers/`, `hermes_cli/providers.py` | Define provider profiles and plugin-provided model families without coupling them to the conversation loop. |
| Agent init | `agent/agent_init.py` | Copy the resolved runtime onto `AIAgent` and infer `api_mode` from explicit config, provider name, and base URL. |
| Transport / adapter | `agent/transports/`, `agent/*_adapter.py`, `agent/chat_completion_helpers.py` | Serialize the normalized prompt/tools into the selected wire API and stream/parse responses. |

This separation is why provider plugins do not need to edit `conversation_loop.py`: they describe runtime profiles and quirks, while `api_mode` chooses the actual transport family.

### A. `api_mode` detection

`agent/agent_init.py:291-322` accepts an explicit `api_mode` first, then auto-detects:
1. **`codex_responses`** for `openai-codex`, `xai`, ChatGPT Codex backend URLs, and `api.x.ai`.
2. **`anthropic_messages`** for native Anthropic and `/anthropic` compatibility endpoints.
3. **`bedrock_converse`** for AWS Bedrock runtime hosts or `provider == "bedrock"`.
4. **`chat_completions`** as the OpenAI-compatible fallback.
5. **`codex_app_server`** when explicitly requested for the app-server transport.

## 2. Unified Adapter Interface & Request Serialization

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

## 3. Dynamic Provider Adapters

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

## 4. Compatibility Quirks & Sanitization Matrix

Different LLM providers enforce distinct constraints on schemas and message replays. Hermes implements dynamic workarounds for these quirks:

| Provider / Endpoint | Detected Constraint | Hermes Resolution / Workaround |
| :--- | :--- | :--- |
| **xAI (`api.x.ai` / responses)** | Rejects JSON Schema validations containing `pattern` or `format`. Rejects enum values containing `/`. | deep-copies tool definitions and strips `pattern`, `format`, and `/` enums using `tools/schema_sanitizer.py`. |
| **Kimi / Moonshot / DeepSeek** | Replay turns require prior thinking blocks (`reasoning_content`) to prevent HTTP 400 ("thinking must be passed back"). | Identifies Kimi/DeepSeek endpoints and replays unsigned thinking blocks verbatim during tool turns. |
| **MiniMax (`/anthropic`)** | Fails requests that include `fine-grained-tool-streaming` and `context-1m` beta headers. Requires Bearer Auth. | Strips these beta headers from the client configuration and wraps credentials in Bearer authorization. |
| **Azure AI Foundry** | Requires `api-version` parameters and rejects standard Anthropic auth headers. | Injects default query `{"api-version": "2025-04-15"}` and uses Bearer authorization. |
| **Ollama** | Small context sizes crash tool-use completions. | Warns users if Ollama's `num_ctx` is under 65,536 tokens. |

---

## 5. Streaming Callbacks & TTS Pipelines

The streaming execution path in `agent/conversation_loop.py` uses callbacks to stream text chunk-by-chunk. This is crucial for:
1. **Low-Latency Text-to-Speech (TTS):** Streaming deltas are passed directly to speech generators to start voice synthesis before the entire assistant response is compiled.
2. **Commentary Scrubbing:** In voice or gateway modes, the scrubbers (`StreamingContextScrubber` and `StreamingThinkScrubber`) process streamed characters in a buffer to remove background updates and internal reasoning blocks from the user's audio or text channel in real-time.

## LBI takeaways

1. Split provider runtime resolution from wire-format adapters; provider plugins should describe capabilities, not edit the loop.
2. Keep `api_mode` as the adapter dispatch key, and derive it only after provider/model/base URL are resolved.
3. Centralize credential pooling and removal so every source can be suppressed durably after `auth remove`.
4. Keep provider quirks as isolated sanitizers/adapters; never scatter schema hacks through tool definitions.
5. Preserve streaming callbacks as a first-class path because gateway delivery, TTS, and diagnostics depend on them.
