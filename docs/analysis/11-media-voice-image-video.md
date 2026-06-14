# Hermes Agent Analysis: Media — Voice, Image & Video

How Hermes adds speech (TTS + transcription/STT), image generation, and video generation as **pluggable provider registries**, plus the interactive voice mode that ties microphone and speaker into the CLI and messaging platforms.

**Scope:** the four media provider families, their registry + active-selection/fallback pattern, and voice mode.

**Source map**
- `agent/tts_provider.py`, `agent/tts_registry.py` — text-to-speech ABC + registry (`text_to_speech` tool).
- `agent/transcription_provider.py`, `agent/transcription_registry.py` — speech-to-text ABC + registry.
- `agent/image_gen_provider.py`, `agent/image_gen_registry.py`, `agent/image_routing.py` — image generation.
- `agent/video_gen_provider.py`, `agent/video_gen_registry.py` — video generation.
- `tools/voice_mode.py` — interactive voice capture/playback; `tools/tts_tool.py`, `tools/transcription_tools.py`, `tools/image_generation_tool.py`, `tools/video_generation_tool.py`, `tools/neutts_synth.py`.
- `plugins/image_gen/`, `plugins/video_gen/` — bundled backends.

> Related: [10-mcp-and-plugins.md](10-mcp-and-plugins.md) (the same plugin mechanism), [03-tool-system.md](03-tool-system.md) (media tools register normally), [04-provider-adapters.md](04-provider-adapters.md) (analogous adapter pattern for LLMs).

---

## 1. One pattern, four media families

Each media family follows the **same provider/registry shape**, mirroring the LLM adapter design:

| Family | Provider ABC | Registry | Tool | `config.yaml` selector |
|--------|-------------|----------|------|------------------------|
| TTS | `agent/tts_provider.py` | `tts_registry` | `text_to_speech` | `tts.provider` |
| STT | `agent/transcription_provider.py` | `transcription_registry` | transcription | `stt.provider` |
| Image | `agent/image_gen_provider.py` | `image_gen_registry` | `image_generate` | `image_gen.provider` |
| Video | `agent/video_gen_provider.py` | `video_gen_registry` | `video_generate` | `video_gen.provider` |

Providers are registered **at import time** by plugins via the `PluginContext.register_*_provider()` hooks (e.g. `agent/image_gen_registry.py:5-6`), and the active one is chosen by the corresponding `config.yaml` key.

### Active selection & fallback
When the selector is unset, the registry applies fallback logic. Image generation is representative (`agent/image_gen_registry.py:12-18`):

1. If exactly **one** provider is registered, use it.
2. Otherwise, if a provider named **`fal`** is registered, use it (legacy default).
3. Otherwise return `None` and surface a helpful error pointing the user at `hermes tools`.

TTS supports two provider kinds: **built-in** (`BUILTIN_TTS_PROVIDERS`) and **command-type** providers declared under `tts.providers.<name>` in config (`agent/tts_provider.py:14-17`) — the latter shells out to a user-defined command, so new backends need no code. STT registration rejects reserved/duplicate names (`agent/transcription_provider.py:28`).

### Image→video routing
The video provider mirrors the image design; the **router is the presence of `image_url`** — if set, the call goes to the provider's image-to-video endpoint; if omitted, to text-to-video (`agent/video_gen_provider.py:20-22`). All image/video providers return a normalized dict shaped by shared `success_response` / `error_response` helpers (`agent/image_gen_provider.py:16-24`).

## 2. Voice mode

`tools/voice_mode.py` provides full voice interaction across the CLI and messaging platforms — microphone capture in, spoken replies out, and live conversation. It degrades gracefully when audio libraries are missing:
- `_import_audio()` / `_audio_available()` (`tools/voice_mode.py:32`, `:43`) lazily probe for audio support.
- `_voice_capture_install_hint()` (`tools/voice_mode.py:55`) tells the user how to enable it.
- Platform-specific paths exist, e.g. Termux microphone via the Termux:API app (`tools/voice_mode.py:61-68`).

Under the hood, capture feeds the active STT provider and replies are rendered by the active TTS provider (with `tools/neutts_synth.py` as a neural synthesis option).

---

## LBI takeaways

1. Reuse **one** provider/registry pattern across all media families — it's the same shape as the LLM adapter layer.
2. Always implement a **fallback chain** (single provider → named default → helpful error) so an unset config still works.
3. Allow **command-type providers** (shell out) so users add backends without writing code.
4. Make audio support **optional and probed**, with actionable install hints — never hard-fail when a mic/codec is absent.
