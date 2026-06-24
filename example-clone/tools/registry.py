import json
from typing import Callable


class ToolEntry:
    """Metadata for one registered tool."""

    def __init__(self, name: str, schema: dict, handler: Callable[[dict], str]) -> None:
        self.name = name
        self.schema = schema
        self.handler = handler


class ToolRegistry:
    """Holds toos keyed by name. One Process-wide instance (the singleton below)."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolEntry] = {}

    def register(self, name: str, schema: dict, handler: Callable[[dict], str]) -> None:
        self._tools[name] = ToolEntry(name, schema, handler)

    def get_definitions(self, names: set[str] | None = None) -> list[dict]:
        """OpenAI-format tool schema: {"type": "function", "function": {..., "name":...}}"""
        chosen = sorted(self._tools if names is None else names)
        return [
            {"type": "function", "function": {**self._tools[n].schema, "name": n}}
            for n in chosen
            if n in self._tools
        ]

    def dispatch(self, name: str, args: dict, **kwargs) -> str:
        """Run a tool by name. Always returns a string; errors come back as JSON."""
        entry = self._tools.get(name)
        if entry is None:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            return entry.handler(args, **kwargs)
        except Exception as e:
            return json.dumps({"error": f"{type(e).__name__}: {e}"})


# Process-wide singleton + a module-level convenience so tool files can just do:
#    from tools.registry import register
registry = ToolRegistry()


def register(name: str, schema: dict, handler: Callable[[dict], str]) -> None:
    registry.register(name, schema, handler)
