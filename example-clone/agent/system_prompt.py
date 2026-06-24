import os
import time
from pathlib import Path

DEFAULT_AGENT_IDENTITY = "You are Hermes, a helpful autonomous agent."

# First-match-wins priority for project context files (looked up in cwd).
CONTEXT_FILE_PRIORITY = [
    ".hermes.md",
    "HERMES.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".cursorrules",
]


def _hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))


def load_soul_md() -> str | None:
    soul = _hermes_home() / "SOUL.md"
    if soul.exists():
        content = soul.read_text(encoding="utf-8").strip()
        if content:
            return content
    return None


def discover_context_file(cwd: str | None = None) -> tuple[str, str] | None:
    """Highest-priority context file in cwd as (filename, content), or None.
    First match wins — only ONE source is ever injected."""
    base = Path(cwd or os.getcwd())
    for name in CONTEXT_FILE_PRIORITY:
        path = base / name
        if path.exists():
            content = path.read_text(encoding="utf-8").strip()
            if content:
                return name, content
    return None


def build_system_prompt(agent, cwd: str | None = None) -> str:
    """Assemble (once) and cache the three-tier system prompt on the agent."""
    cached = getattr(agent, "_cached_system_prompt", None)
    if cached is not None:
        return cached  # cache-once: never rebuilt mid-session

    stable = load_soul_md() or DEFAULT_AGENT_IDENTITY  # ── stable: identity

    parts = [stable]
    found = discover_context_file(cwd)  # ── context: one file
    if found:
        name, content = found
        parts.append(f"## Project context ({name})\n\n{content}")

    # memory snapshot if available
    mem = getattr(agent, "memory", None)
    if mem is not None:
        snap = mem.snapshot()
        if snap:
            parts.append(f"## Memory\n\n{snap}")

    parts.append(
        f"Session started: {time.strftime('%Y-%m-%d %H:%M:%S')}"
    )  # ── volatile: last

    prompt = "\n\n".join(parts)
    agent._cached_system_prompt = prompt
    return prompt
