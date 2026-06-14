# Hermes Agent Analysis: Coding Conventions & Platform Compatibility

This document outlines the coding style, language standards, dependency rules, security practices, and cross-platform compatibility guidelines observed in the reference Hermes Agent codebase.

**Scope:** cross-cutting engineering conventions every module obeys — linting/typing, dependency policy, Windows-safe patterns, and input sanitization. Honor these in the LBI clone too.

**Source map**
- `pyproject.toml` — Ruff (`PLW1514`) + `ty` config, exact pins, optional extras.
- `tools/lazy_deps.py` — runtime lazy install (`ensure`, `security.allow_lazy_installs`).
- `agent/message_sanitization.py` — surrogate scrubbing (`_SURROGATE_RE`, `_sanitize_surrogates`).
- `tools/path_security.py` — path-traversal/symlink containment (`Path.resolve()` + `relative_to`).
- `tools/process_registry.py`, `cron/scheduler.py` — Windows-safe process/signal/locking patterns.
- `scripts/check-windows-footguns.py` — automated Windows-footgun linter.
- `hermes_bootstrap.py` — first-import UTF-8 stdio bootstrap.

> Related: [14-glossary.md](14-glossary.md) for terminology; [00-README.md](00-README.md) for the reading guide; [12-security-and-safety.md](12-security-and-safety.md) for runtime threat controls.

---

## 1. Code Style & Linting Policies

### A. PEP 8 & Ruff Configuration
* **PEP 8 as a soft convention; only one *enforced* lint**: The code reads as PEP 8, but Ruff's lint set is deliberately narrowed to **just `PLW1514`** — `select = ["PLW1514"]` with a comment that "All other lints are intentionally disabled" (`pyproject.toml:314-322`). Notably, **line length (`E501`) is not enforced**, so lines wrap for readability rather than to a hard column. There is no `black`/`isort` config.
* **Type checking via Astral `ty`, not mypy**: Static typing is checked with `ty` (`[tool.ty.environment]` / `[tool.ty.rules]`, `pyproject.toml:304-308`), targeting `python-version = "3.13"`.
* **Self-Documenting Comments**: Comments should focus on explaining non-obvious intent, architectural trade-offs, and external API quirks. Avoid redundant comments that simply repeat what the code does (e.g. `# increment counter`).
* **Error Handling & Stack Traces**: Implement specific exception catching rather than broad `except Exception:`. Unexpected errors should be logged with `logger.error(..., exc_info=True)` to ensure stack traces are captured in application logs.

### B. Strict UTF-8 Encoding Lint (`PLW1514`)
* The Ruff linter is configured with `preview = true` to enable the preview rule **`PLW1514` (unspecified-encoding)**.
* Open, read, and write calls on text files **must** explicitly specify an encoding parameter (`encoding="utf-8"`). 
* **Rationale**: Bare `open("file.txt")` defaults to the system locale on Windows (e.g. `CP1252` on US setups), causing silent encoding errors and file corruption when processing non-ASCII unicode payloads.
* Config files (like `config.yaml`) that may have been edited by Windows GUI tools should be read with `encoding="utf-8-sig"` to safely strip the UTF-8 Byte Order Mark (BOM).
* **Scoped exemptions**: `PLW1514` is waived only where locale behavior is intentional or the code is user-authored — `tests/**`, `skills/**`, `optional-skills/**`, and `plugins/**` (`pyproject.toml:324-330`).

---

## 2. Dependency Management & Security Rules

### A. Exact-Pinning Policy (`pyproject.toml`)
* All core dependencies are strictly pinned to exact versions (e.g., `openai==2.24.0`, `rich==14.3.3`) rather than using ranges.
* **Rationale**: This limits the blast radius of transitive package supply-chain attacks. If a transitive package is compromised, it will not be pulled into fresh installs unless the version is intentionally updated and checked into `uv.lock`.

### B. Eager vs. Lazy Dependency Loading
* Only packages required by **every** Hermes session (such as `openai`, `rich`, `tenacity`, `pydantic`, `psutil`) reside in the base dependencies list.
* Heavy or provider-specific libraries (like `anthropic==0.86.0`, `firecrawl-py`, `mautrix` for Matrix, or `faster-whisper` for STT) are kept in `[project.optional-dependencies]` extras (`pyproject.toml:96-129`).
* **Runtime lazy *install*, not just lazy import**: backends call `ensure("feature.name")` at the top of their first-import path (`tools/lazy_deps.py`). If the deps are missing, `ensure` checks the `security.allow_lazy_installs` config flag (default **true**) and runs a **venv-scoped pip install**; if the user disabled it, `ensure` raises `FeatureUnavailable` with a clear message instead of crashing. This keeps the base install lean while letting optional backends self-provision on demand.

---

## 3. Cross-Platform Compatibility (Windows-Safe Guidelines)

Because Hermes runs across macOS, Linux, and Windows, contributors must follow strict OS-agnostic rules:

### A. Process & Signal Management
* **Never call `os.kill(pid, 0)` for liveness checking**: On Windows, `sig=0` is treated as `CTRL_C_EVENT` (**[bpo-14484](https://bugs.python.org/issue14484)**) — it is **not** a no-op and can deliver Ctrl+C to the console process group, killing the calling agent or unrelated processes. The codebase calls this out repeatedly (e.g. `tools/process_registry.py:411`, `tools/browser_tool.py:1349`, `tools/mcp_tool.py:3883`, `hermes_cli/kanban_db.py:4962`).
  * **Windows-Safe Pattern**: Use `psutil.pid_exists(pid)`.
* **Avoid `os.killpg()`**: Process group management does not exist on Windows.
  * **Windows-Safe Pattern**: To kill a process and its children recursively, use:
    ```python
    import psutil
    try:
        parent = psutil.Process(pid)
        for child in parent.children(recursive=True):
            child.kill()
        parent.kill()
    except psutil.NoSuchProcess:
        pass
    ```
* **Invalid Windows Signals**: Reference to signals like `SIGALRM`, `SIGCHLD`, `SIGQUIT`, and `SIGKILL` will raise an `AttributeError` on Windows. Always use fallback logic: `getattr(signal, "SIGKILL", signal.SIGTERM)` (used at `tools/process_registry.py:636`, `hermes_cli/kanban_db.py:5064`).
* **Automated footgun linter + opt-out annotation**: Hermes ships `scripts/check-windows-footguns.py`, a checker that flags `os.kill(pid, 0)`, hardcoded `~/Desktop`, and similar traps. Where a POSIX-only call is intentional and already guarded by a Windows check, the line is annotated with a trailing `# windows-footgun: ok` so the checker passes (e.g. `tools/process_registry.py:637` `os.killpg(...)  # windows-footgun: ok`).

### B. Path & Script Resolution
* **Path Concatenation**: Avoid string path manipulations with forward/backward slashes. Always use `pathlib.Path`.
* **Path Resolution via `shutil.which`**: Executing extensionless command scripts (e.g. calling `agent-browser` instead of `agent-browser.cmd`) fails on Windows with a `WinError 193` invalid executable error. Always wrap executable searches using `shutil.which("command")`.
* **OneDrive Path Redirection**: Standard directories like Desktop or Documents can be redirected to `%USERPROFILE%\OneDrive\Desktop` on Windows. Never hardcode `~/Desktop`; resolve locations via the Shell Folders registry key. This exact trap is flagged by `scripts/check-windows-footguns.py:297` ("hardcoded ~/Desktop (OneDrive trap)").
* **CRLF Line Endings**: Preserve the file's existing line endings on edit rather than forcing `\n`. `tools/file_operations.py` detects the dominant ending (returning `"\r\n"` for CRLF, `"\n"` for LF; `:900`) and converts new content to CRLF before writing when the original file used CRLF (`:1271-1272`).

### C. Unix-Only Modules & Fallbacks
* Unix-specific modules like `termios` and `fcntl` must be wrapped in `ImportError` checks. When terminal menus are constructed via `simple-term-menu` (which imports `termios`), provide a numbered text input menu fallback for Windows users.
* **File locking** follows the same pattern: `fcntl` on POSIX, `msvcrt` on Windows — e.g. the cron tick lock in `cron/scheduler.py:24-32` imports `fcntl` and falls back to `msvcrt` inside an `ImportError` guard.

---

## 4. Input Sanitization & Threat Mitigation

### A. Surrogate Character Scrubbing
* Clipboard pasting or API transmissions can introduce lone surrogate code points (`U+D800`–`U+DFFF`). These are invalid in UTF-8 and crash `json.dumps()` inside the OpenAI SDK.
* The canonical scrubber is **regex-based** and replaces lone surrogates with the replacement character `U+FFFD`, with a fast no-op when none are present (`agent/message_sanitization.py:28-39`):
  ```python
  _SURROGATE_RE = re.compile(r'[\ud800-\udfff]')

  def _sanitize_surrogates(text: str) -> str:
      if _SURROGATE_RE.search(text):
          return _SURROGATE_RE.sub('�', text)  # U+FFFD replacement char
      return text
  ```
* Flat-string scrubbing is not enough: structured payloads are walked recursively by `_sanitize_structure_surrogates` / `_sanitize_messages_surrogates` (same module) to reach nested fields like `reasoning_details`. `run_agent` and the CLI apply `_sanitize_surrogates` to clipboard pastes and user input before they enter the message history.

### B. Shell Injection & Path-Traversal Prevention
* When dynamic commands are assembled for terminal shells, variables must be formatted with `shlex.quote(var)` to prevent argument injection (e.g. `tools/process_registry.py:688-691`).
* Path-traversal/symlink-escape checks are centralized in `tools/path_security.py`, which resolves targets with **`Path.resolve()`** (follows symlinks + normalizes) and verifies containment via `relative_to(root)` (`tools/path_security.py:19-30`). Tools that take paths route through these helpers rather than re-implementing `os.path.realpath` ad hoc.

---

## LBI takeaways

1. Decide encoding/Windows/threading conventions **up front** — they're invasive to retrofit.
2. Enforce the one lint that actually prevents data corruption (`PLW1514`); don't over-tool style.
3. Keep the base install lean; let optional backends **lazy-install** behind a config gate.
4. Scrub surrogates (regex → `U+FFFD`) and centralize path-traversal checks in one helper.
5. Treat Windows as a first-class target: no `os.kill(pid,0)`/`os.killpg`, use `psutil`, and lint footguns automatically.
