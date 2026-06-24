"""Built-in memory + a manager that allows at most one external provider.

Trimmed mirror of references/hermes-agent/agent/memory_manager.py. The built-in
provider reads MEMORY.md / USER.md from HERMES_HOME; the manager combines all
providers (built-in always first) into one snapshot for the prompt's volatile tier.
"""
import os
from pathlib import Path
from typing import Protocol


def _hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))


class MemoryProvider(Protocol):
    name: str

    def snapshot(self) -> str: ...


class BuiltinMemoryProvider:
    """Reads USER.md + MEMORY.md from HERMES_HOME for the prompt snapshot."""

    name = "builtin"

    def snapshot(self) -> str:
        home = _hermes_home()
        parts = []
        for fname in ("USER.md", "MEMORY.md"):          # user profile, then memory
            path = home / fname
            if path.exists():
                content = path.read_text(encoding="utf-8").strip()
                if content:
                    parts.append(f"### {fname}\n\n{content}")
        return "\n\n".join(parts)


class MemoryManager:
    """Built-in provider is always first; at most one external provider."""

    def __init__(self) -> None:
        self._providers: list[MemoryProvider] = [BuiltinMemoryProvider()]
        self._has_external = False

    def add_provider(self, provider: MemoryProvider) -> None:
        if provider.name == "builtin":
            return                                       # built-in already present
        if self._has_external:
            raise ValueError(
                f"Rejected memory provider '{provider.name}': one external "
                "memory provider is already registered."
            )
        self._providers.append(provider)
        self._has_external = True

    def snapshot(self) -> str:
        """Combined memory text — built-in first, externals after."""
        snaps = [p.snapshot() for p in self._providers]
        return "\n\n".join(s for s in snaps if s)
