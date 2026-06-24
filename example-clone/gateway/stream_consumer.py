"""Stream consumer — scrub internal 'thinking', chunk the rest for delivery.

Trimmed mirror of references/hermes-agent/gateway/stream_consumer.py. Models emit
reasoning inside <think>...</think> meant for themselves, not the user. The
consumer strips that (internal channel) and chunks the remaining commentary
(external channel) for incremental delivery.
"""

import re

THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class StreamConsumer:
    def __init__(self, chunk_size: int = 200) -> None:
        self.chunk_size = chunk_size

    def consume(self, text: str) -> list[str]:
        """User-facing chunks: thinking removed, long text split into pieces."""
        visible = THINK_BLOCK.sub("", text).strip()
        if not visible:
            return []
        return [
            visible[i : i + self.chunk_size]
            for i in range(0, len(visible), self.chunk_size)
        ]
