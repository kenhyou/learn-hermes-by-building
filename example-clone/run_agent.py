import os
import sys
from typing import Any

# Bootstrap-first: put workspace/ (this file's dir) on sys.path so the flat
# imports below resolve no matter how we're launched — `python run_agent.py`,
# `python -m run_agent`, or imported by a test. Mirrors Hermes's hermes_bootstrap.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.provider import Provider, build_provider


class AIAgent:
    """Platform-agnostic orchestrator shell."""

    def __init__(
        self,
        provider: Provider,
        max_iterations: int = 10,
        db=None,
        session_id=None,
        compressor=None,
        tool_whitelist=None,
    ) -> None:
        self.provider = provider
        self.max_iterations = max_iterations
        self.history: list[dict[str, Any]] = []
        self.db = db
        self.session_id = session_id
        self.compressor = compressor
        self.tool_whitelist = tool_whitelist

        from tools.discovery import discover_tools
        from tools.registry import registry

        discover_tools()
        defs = registry.get_definitions()
        if tool_whitelist is not None:
            defs = [d for d in defs if d["function"]["name"] in tool_whitelist]
        self.tool_definitions = defs

        from agent.memory_manager import MemoryManager

        self.memory = MemoryManager()

        # Persistence: resume an existing session, or create a new one.
        if self.db is not None and self.session_id is not None:
            if self.db.get_session(self.session_id) is None:
                self.db.create_session(
                    self.session_id, model=getattr(provider, "model", None)
                )
            else:
                self.history = self.db.load_messages(self.session_id)

    def _persist(self, msg: dict) -> None:
        """Write one message to the session DB, if persistence is configured."""
        if self.db is not None and self.session_id is not None:
            self.db.add_message(self.session_id, msg)

    def run(self, message: str) -> str:
        from agent.conversation_loop import run_conversation

        return run_conversation(self, message)


if __name__ == "__main__":
    user_message = sys.argv[1] if len(sys.argv) > 1 else "hello"
    agent = AIAgent(build_provider())
    print(agent.run(user_message))
